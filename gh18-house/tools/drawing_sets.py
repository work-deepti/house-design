"""Drawing sets for a revision, generated from its house file (needs matplotlib for the services set).

Usage: python3 tools/drawing_sets.py [house_r3.json]
  -> plans/<rev>/GH-18_<REV>_services.pdf     plumbing and electrical plans + schedules (A3 landscape)
  -> plans/<rev>/GH-18_<REV>_plans.dxf        the three floor plans side by side (AutoCAD R12 DXF, mm)
  -> plans/<rev>/GH-18_<REV>_floor_plans.html cover + the plans from tools/plans.py, one per A3 page
     A3 portrait (PDF: cd viewer && node scripts/html2pdf.mjs ../plans/<rev>/GH-18_<REV>_floor_plans.html ../plans/<rev>/GH-18_<REV>_floor_plans.pdf -)

Everything is drawn from the model; nothing is copied from a consultant's drawing. These are the owner's working
drawings: for discussion, not for construction or approval.
"""
import datetime
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import houselib as hl  # noqa: E402

A3 = (16.54, 11.69)
INK, MUTE, WALL, WALL_X = "#2b2622", "#8a8378", "#b9b3a8", "#6f6a62"
SOLID = ("external", "internal", "lift", "shaft", "boundary", "parapet")
FLOOR_NAME = {"GF": "Ground floor", "FF": "First floor", "SF": "Second floor (proposed)", "ROOF": "Roof"}
PIPE = {"cold": ("#1f78d1", "Cold water"), "hot": ("#d6452b", "Hot water"), "soil": ("#7a4b2a", "Soil (WC)"),
        "waste": ("#e08a1e", "Waste water"), "sewer": ("#7b3fb3", "Sewer (below ground)"), "rain": ("#1a9e8f", "Rainwater")}
# electrical point groups (as the 3D services view): colour, marker, name, kinds
GROUPS = [
    ("lights", "#f2b705", "o", "Lights and fans", ("light", "pd", "ucl", "ml", "wl", "gl", "fan")),
    ("switches", "#455a64", "s", "Switchboards (2-way at stairs, bedsides)", ("sb", "sb2w")),
    ("sockets", "#2e9d4f", "^", "6 A sockets (TV, USB, IP65)", ("s6", "s6c", "usb", "ip65", "ups", "ch", "tv")),
    ("power", "#ef6c00", "v", "16 A power (kitchen, washer, EV, pumps, lift)", ("s16", "ev", "pump", "iso", "spare")),
    ("ac", "#00a6c8", "D", "AC", ("ac",)),
    ("gy", "#d32f2f", "h", "Geysers", ("gy",)),
    ("ef", "#8d6e63", "p", "Exhaust fans", ("ef",)),
    ("lv", "#2f5fd0", "d", "Data, CCTV, door phone", ("data", "cctv", "vdp", "vdpo", "rack")),
    ("det", "#e91e63", "*", "Smoke / heat detectors", ("sd", "hd")),
    ("db", "#1b1b1b", "s", "Distribution boards, meter", ("db", "mtr")),
]
GROUP_OF = {k: g for g in GROUPS for k in g[4]}


def T(p):
    """Model (x, y) -> page: North (the road side, +y) to the right, East (-x) at the bottom."""
    return (p[1], p[0])


def rev(h):
    return h["meta"].get("revision", "R1")


def rev_name(h):
    return "Revision R1" if rev(h) == "R1" else "Version %s (%s)" % (rev(h)[1:], rev(h))


def bands(h):
    """z range (mm) of each floor for sorting pipes and conduits: from 600 below its floor to 600 below the next."""
    lv = h["levels"]
    return {"GF": (-99999, lv["FF"]["ffl"] - 600), "FF": (lv["FF"]["ffl"] - 600, lv["SF"]["ffl"] - 600),
            "SF": (lv["SF"]["ffl"] - 600, lv["ROOF"]["ffl"] - 300), "ROOF": (lv["ROOF"]["ffl"] - 300, 99999)}


def on_floor(h, fid, a, b):
    lo, hi = bands(h)[fid]
    z = (a[2] + b[2]) / 2.0 if len(a) > 2 and len(b) > 2 else 0
    return lo <= z < hi


# ------------------------------------------------------------------ services set (matplotlib)

def base_plan(ax, h, fid, names=True):
    from matplotlib.patches import Polygon, Circle
    fl = hl.floor(h, "SF" if fid == "ROOF" else fid)
    for a in fl.get("outdoor", []) if fid == "GF" else []:
        ax.add_patch(Polygon([T(p) for p in a["polygon"]], closed=True, fc="none", ec="#d8d3c8", lw=0.5, zorder=1))
    for w in fl["walls"]:
        kind = w.get("kind")
        solid, _ = hl.wall_segments(w)
        for t0, t1 in solid:
            if t1 - t0 < 1:
                continue
            poly = [T(p) for p in hl.span_polygon(w, t0, t1)]
            if kind in SOLID:
                ax.add_patch(Polygon(poly, closed=True, fc=WALL if fid != "ROOF" else "#e4e0d8", ec="none", zorder=2))
            else:
                ax.add_patch(Polygon(poly, closed=True, fc="none", ec="#9cc7dc", lw=0.5, zorder=2))
    if fid != "ROOF":
        for f in h["stair"]["flights"]:
            (sx, sy), (ex, ey) = f["start"], f["end"]
            for i in range(f["treads"] + 1):
                x = sx + (ex - sx) * i / f["treads"]
                ax.plot(*zip(T((x, sy)), T((x, ey))), color="#d2ccc0", lw=0.4, zorder=1)
        L = h.get("lift")
        if L and L.get("type") == "pneumatic":
            ax.add_patch(Circle(T(L["centre"]), L["cylinder_dia"] / 2.0, fc="#eef4fb", ec="#5b7ea6", lw=0.8, zorder=3))
            ax.text(*T((L["centre"][0], L["centre"][1])), "LIFT", fontsize=4, ha="center", va="center", color="#5b7ea6", zorder=4)
        if names:
            for r in fl["rooms"]:
                if r.get("kind") in ("lift",):
                    continue
                cx, cy = r.get("label_at") or hl.poly_centroid(r["polygon"])
                ax.text(*T((cx, cy)), r["name"].upper(), fontsize=4.2, ha="center", va="center", color="#b4ada1", zorder=1)
    else:
        for f in fl["furniture"]:
            if f.get("on_roof"):
                x, y = f["pos"]
                w, d = f["size"][0], f["size"][1]
                if f["type"] == "water_tank":
                    ax.add_patch(Circle(T((x, y)), w / 2.0, fc="#eaf3fb", ec="#1f78d1", lw=0.8, zorder=3))
                else:
                    ax.add_patch(Polygon([T(p) for p in ((x - w / 2, y - d / 2), (x + w / 2, y - d / 2), (x + w / 2, y + d / 2), (x - w / 2, y + d / 2))],
                                         closed=True, fc="#fdf0ee", ec="#d6452b", lw=0.8, zorder=3))
                ax.text(*T((x, y)), f["type"].replace("_", " "), fontsize=4.2, ha="center", va="center", color=INK, zorder=4)
    ax.set_xlim(-1700, 24300)
    ax.set_ylim(-1500, 10400)
    ax.set_aspect("equal")
    ax.axis("off")


def page(pdf, h, title, sub, draw, legend=None):
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    fig = plt.figure(figsize=A3)
    ax = fig.add_axes([0.03, 0.2, 0.94, 0.76])
    draw(ax)
    # north arrow and scale bar (plan pages)
    if legend is not None:
        ax.annotate("", xy=(23600, -900), xytext=(22200, -900), arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.2))
        ax.text(23750, -900, "N", fontsize=9, weight="bold", va="center", color=INK)
        for i in range(5):
            ax.add_patch(plt.Rectangle((16000 + i * 1000, -1000), 1000, 130, fc=INK if i % 2 == 0 else "white", ec=INK, lw=0.5))
        ax.text(16000, -1250, "0", fontsize=6, ha="center", color=INK)
        ax.text(21000, -1250, "5 m", fontsize=6, ha="center", color=INK)
        fig.legend(handles=legend, loc="lower left", bbox_to_anchor=(0.03, 0.035), ncol=4, fontsize=7, frameon=False, handlelength=2.2, columnspacing=1.6)
    title_block(fig, h, title, sub)
    pdf.savefig(fig)
    plt.close(fig)
    return Line2D


def title_block(fig, h, title, sub):
    import matplotlib.pyplot as plt
    x0, y0, w, hh = 0.73, 0.035, 0.24, 0.135
    fig.add_artist(plt.Rectangle((x0, y0), w, hh, transform=fig.transFigure, fc="white", ec=INK, lw=0.8))
    fig.text(x0 + 0.01, y0 + hh - 0.028, "GH-18", fontsize=13, weight="bold", color=INK)
    fig.text(x0 + 0.01, y0 + hh - 0.055, title, fontsize=10, color=INK)
    fig.text(x0 + 0.01, y0 + hh - 0.078, sub, fontsize=7, color=MUTE)
    fig.text(x0 + 0.01, y0 + 0.03, "%s  ·  %s" % (rev_name(h), datetime.date.today().strftime("%-d %b %Y")), fontsize=8, color=INK)
    fig.text(x0 + 0.01, y0 + 0.01, "Owner's working drawing from the house model. Not for construction.", fontsize=5.6, color="#c0601f")


def run_length(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:])) / 1000.0


def plumbing_page(pdf, h, fid):
    from matplotlib.lines import Line2D
    pl = h["services"]["plumbing"]
    used = set()

    def draw(ax):
        base_plan(ax, h, fid)
        for r in pl["runs"]:
            col = PIPE[r["kind"]][0]
            drawn = False
            for a, b in zip(r["pts"], r["pts"][1:]):
                if not on_floor(h, fid, a, b):
                    continue
                drawn = True
                if math.dist(a[:2], b[:2]) < 1:        # vertical: riser / drop
                    ax.plot(*T(a), marker="o", ms=4, mfc="white", mec=col, mew=1.1, zorder=7)
                else:
                    ax.plot(*zip(T(a), T(b)), color=col, lw=1.5 if r["dia"] >= 75 else 1.0, ls="--" if r["kind"] == "sewer" else "-", zorder=6)
            if drawn:
                used.add(r["kind"])
                seg = [(a, b) for a, b in zip(r["pts"], r["pts"][1:]) if on_floor(h, fid, a, b) and math.dist(a[:2], b[:2]) >= 1]
                if seg:
                    a, b = max(seg, key=lambda s: math.dist(s[0][:2], s[1][:2]))
                    mx, my = T(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
                    ax.text(mx, my, r["id"], fontsize=4.6, color=col, ha="center", va="bottom", zorder=9,
                            bbox=dict(fc="white", ec="none", pad=0.4, alpha=0.8))
        lo, hi = bands(h)[fid]
        for s in pl["stacks"]:
            if s["z"][0] < hi and s["z"][1] > lo:
                ax.plot(*T(s["at"]), marker="o", ms=6.5, mfc=INK, mec="white", mew=0.8, zorder=8)
                ax.text(T(s["at"])[0], T(s["at"])[1] - 330, s["id"], fontsize=5.5, weight="bold", ha="center", va="top", color=INK, zorder=9)
        if fid == "GF":
            import matplotlib.pyplot as plt
            for c in pl["chambers"]:
                x, y = T(c["at"])
                sz = c.get("size", [600, 600])
                ax.add_patch(plt.Rectangle((x - sz[1] / 2, y - sz[0] / 2), sz[1], sz[0], fc="white", ec="#7b3fb3", lw=1.0, zorder=7))
                ax.text(x, y, c["id"], fontsize=4.4, ha="center", va="center", color="#7b3fb3", zorder=9)
    handles = lambda: [Line2D([0], [0], color=PIPE[k][0], lw=1.6, ls="--" if k == "sewer" else "-", label=PIPE[k][1]) for k in PIPE if k in used] + [
        Line2D([0], [0], marker="o", ls="", mfc=INK, mec="white", ms=7, label="Soil stack (vent above the roof)"),
        Line2D([0], [0], marker="o", ls="", mfc="white", mec=INK, ms=5, label="Riser / drop (pipe runs vertically)")] + (
        [Line2D([0], [0], marker="s", ls="", mfc="white", mec="#7b3fb3", ms=7, label="Chamber / trap (id as marked)")] if fid == "GF" else [])
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=A3)
    ax = fig.add_axes([0.03, 0.2, 0.94, 0.76])
    draw(ax)
    finish_plan(fig, ax, handles())
    title_block(fig, h, "Plumbing · %s" % FLOOR_NAME[fid], pl.get("source", "")[:62])
    pdf.savefig(fig)
    plt.close(fig)


def finish_plan(fig, ax, handles):
    import matplotlib.pyplot as plt
    ax.annotate("", xy=(23700, -1000), xytext=(22300, -1000), arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.2))
    ax.text(23850, -1000, "N", fontsize=9, weight="bold", va="center", color=INK)
    for i in range(5):
        ax.add_patch(plt.Rectangle((15000 + i * 1000, -1080), 1000, 130, fc=INK if i % 2 == 0 else "white", ec=INK, lw=0.5))
    ax.text(15000, -1380, "0", fontsize=6, ha="center", color=INK)
    ax.text(20000, -1380, "5 m", fontsize=6, ha="center", color=INK)
    fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.03, 0.03), ncol=3, fontsize=7, frameon=False, handlelength=2.2, columnspacing=1.6)


CLS_COL = {"lighting": "#e0a800", "sockets": "#2e9d4f", "power": "#ef6c00", "ac": "#00a6c8", "geyser": "#d32f2f", "data": "#2f5fd0"}


def electrical_page(pdf, h, fid):
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    el = h["services"]["electrical"]
    fig = plt.figure(figsize=A3)
    ax = fig.add_axes([0.03, 0.2, 0.94, 0.76])
    base_plan(ax, h, fid)
    cls_used = set()
    for r in el["routes"]:
        col = CLS_COL.get(r["cls"], "#777777")
        for line in [r["trunk"]] + list(r.get("drops", [])):
            for a, b in zip(line, line[1:]):
                if on_floor(h, fid, a, b) and math.dist(a[:2], b[:2]) >= 1:
                    ax.plot(*zip(T(a), T(b)), color=col, lw=0.55, alpha=0.75, zorder=5)
                    cls_used.add(r["cls"])
    for s in el["submains"]:
        for a, b in zip(s["pts"], s["pts"][1:]):
            if on_floor(h, fid, a, b) and math.dist(a[:2], b[:2]) >= 1:
                ax.plot(*zip(T(a), T(b)), color="#1b1b1b", lw=1.3, ls=(0, (4, 2)), zorder=6)
    for r in el["refrigerant"]:
        for a, b in zip(r["pts"], r["pts"][1:]):
            if on_floor(h, fid, a, b) and math.dist(a[:2], b[:2]) >= 1:
                ax.plot(*zip(T(a), T(b)), color="#00a6c8", lw=1.0, ls=":", zorder=6)
    grp_used = set()
    for p in el["points"]:
        if p["floor"] != fid:
            continue
        g = GROUP_OF.get(p["kind"])
        if not g:
            continue
        grp_used.add(g[0])
        x, y = T(p["at"])
        big = g[0] == "db"
        ax.plot(x, y, marker=g[2], ms=7.5 if big else 4.6, mfc=g[1], mec="white", mew=0.5, zorder=8)
        ax.text(x + 110, y + 110, (p.get("tag") or p["id"].split("-")[1]) if not big else (p.get("tag") or p["kind"].upper()),
                fontsize=3.4 if not big else 5.5, color="#555" if not big else INK, zorder=9, weight="bold" if big else "normal")
    handles = [Line2D([0], [0], marker=g[2], ls="", mfc=g[1], mec="white", ms=7, label=g[3]) for g in GROUPS if g[0] in grp_used]
    handles += [Line2D([0], [0], color=CLS_COL.get(c, "#777"), lw=1.2, label="Conduit: %s circuits" % c) for c in sorted(cls_used)]
    handles += [Line2D([0], [0], color="#1b1b1b", lw=1.3, ls=(0, (4, 2)), label="Sub-main"), Line2D([0], [0], color="#00a6c8", lw=1.0, ls=":", label="AC refrigerant pipe")]
    finish_plan(fig, ax, handles)
    n = sum(1 for p in el["points"] if p["floor"] == fid)
    title_block(fig, h, "Electrical · %s" % FLOOR_NAME[fid], "%d points; numbers are the point ids (E01 = %s-E01)" % (n, fid))
    pdf.savefig(fig)
    plt.close(fig)


def table_page(pdf, h, title, sub, cols, rows, notes=(), size=6.4, row_h=None):
    """cols = [(heading, x in 0..1), ...]; rows = lists of strings, or a single string for a section heading."""
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=A3)
    fig.text(0.04, 0.945, title, fontsize=15, weight="bold", color=INK)
    y = 0.915
    for n in notes:
        fig.text(0.04, y, n, fontsize=7.2, color=MUTE)
        y -= 0.017
    y -= 0.008
    top = y
    rh = row_h or min(0.0165, (top - 0.2) / max(1, len(rows) + 1))
    for head, x in cols:
        fig.text(0.04 + x * 0.92, y, head, fontsize=size, weight="bold", color=INK)
    fig.add_artist(plt.Line2D([0.04, 0.96], [y - 0.004, y - 0.004], color=INK, lw=0.6))
    y -= rh
    for r in rows:
        if isinstance(r, str):
            fig.text(0.04, y, r, fontsize=size + 0.6, weight="bold", color=INK)
        else:
            for (_, x), cell in zip(cols, r):
                fig.text(0.04 + x * 0.92, y, cell, fontsize=size, color=INK)
        y -= rh
    title_block(fig, h, title, sub)
    pdf.savefig(fig)
    plt.close(fig)


def services_pdf(h, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    pl, el = h["services"]["plumbing"], h["services"]["electrical"]
    rooms = {r["id"]: r["name"] for fl in h["floors"] for r in fl["rooms"]}
    rooms.update({a["id"]: a["name"] for fl in h["floors"] for a in fl.get("outdoor", [])})
    with PdfPages(path) as pdf:
        # ---- cover
        fig = plt.figure(figsize=A3)
        fig.text(0.05, 0.9, "GH-18 — plumbing and electrical plans", fontsize=22, weight="bold", color=INK)
        fig.text(0.05, 0.865, rev_name(h) + " · " + datetime.date.today().strftime("%-d %b %Y"), fontsize=12, color=MUTE)
        kinds = [p["kind"] for p in el["points"]]
        cnt = lambda *ks: sum(kinds.count(k) for k in ks)
        lines = [
            "1  Cover and notes", "2-5  Plumbing: ground, first and second floor, roof", "6  Plumbing schedule",
            "7-9  Electrical: ground, first and second floor", "10  Circuit schedule", "11  Points by room", "",
            "· %d electrical points on %d circuits; %d light points, %d fans, %d ACs, %d geysers, %d smoke and %d heat detectors"
            % (len(el["points"]), len(el["circuits"]), cnt("light", "pd", "ml", "wl", "gl", "ucl"), cnt("fan"), cnt("ac"), cnt("gy"), cnt("sd"), cnt("hd")),
            "· %d pipe runs, %d soil stacks, %d chambers" % (len(pl["runs"]), len(pl["stacks"]), len(pl["chambers"])),
            "· Orientation on every plan: North (the road side) to the right, East at the bottom.", "",
            "Plumbing: " + pl.get("source", ""), "Electrical: " + el.get("source", ""), "",
        ]
        L = h.get("lift")
        if L and L.get("type") == "pneumatic":
            lines += ["%s only: the lift is a %s two-person pneumatic lift beside the first step of the stair (F22). The stair switches, the dining" % (rev_name(h), L["make"]),
                      "2-way switch, the pantry points and the lift isolator are placed for it; the lift circuit is noted single-phase, rating as the vendor.", ""]
        lines += ["These sheets draw the design intent recorded in the house model. Final pipe sizes, falls, the municipal sewer connection, cable sizes,",
                  "earthing, the load sanction and the test certificate are for the licensed plumber and electrical contractor.",
                  "Check every point on site before chasing walls."]
        y = 0.8
        for ln in lines:
            fig.text(0.05, y, ln, fontsize=9.5, color=INK)
            y -= 0.028
        fig.text(0.05, y - 0.01, "NOT FOR CONSTRUCTION.", fontsize=11, weight="bold", color="#c0601f")
        title_block(fig, h, "Services drawing set", "Plumbing and electrical")
        pdf.savefig(fig)
        plt.close(fig)
        # ---- plumbing
        for fid in ("GF", "FF", "SF", "ROOF"):
            plumbing_page(pdf, h, fid)
        rows = ["Stacks and chambers"]
        rows += [[s["id"], "soil stack", "%d" % s["dia"], "%.1f" % ((s["z"][1] - s["z"][0]) / 1000.0), (s.get("serves", "") + " — " + s.get("note", ""))[:150]] for s in pl["stacks"]]
        rows += [[c["id"], c["type"], "%d x %d" % tuple(c.get("size", [0, 0])), "%.1f deep" % (c.get("depth", 0) / 1000.0), (c.get("area", "") + " — " + c.get("note", ""))[:150]] for c in pl["chambers"]]
        rows += ["", "Pipe runs"]
        rows += [[r["id"], PIPE[r["kind"]][1], "%d" % r["dia"], "%.1f" % run_length(r["pts"]), (r.get("serves") or r.get("note") or "")[:150]] for r in pl["runs"]]
        table_page(pdf, h, "Plumbing schedule", "Sizes in mm, lengths in m (developed length)",
                   [("ID", 0), ("Type", 0.07), ("Dia (mm)", 0.2), ("Length (m)", 0.27), ("Serves / note", 0.35)], rows,
                   notes=["Lengths are measured along the modelled route, vertical parts included. " + pl.get("status", "")], size=6.2)
        # ---- electrical
        for fid in ("GF", "FF", "SF"):
            electrical_page(pdf, h, fid)
        byid = {p["id"]: p for p in el["points"]}
        rows = []
        for c in el["circuits"]:
            ps = [byid[i] for i in c["points"] if i in byid]
            rs = []
            for p in ps:
                n = rooms.get(p.get("serves") or p["room"], p["room"])
                if n not in rs:
                    rs.append(n)
            kw = sum(p.get("kw", 0) or 0 for p in ps)
            rows.append([c["id"], c["cls"], c["db"], str(c["mcb"]), str(c["cable"]), "RCD" if c.get("rcd") else "-", str(len(ps)), ("%.1f" % kw) if kw else "-", ", ".join(rs)[:95]])
        table_page(pdf, h, "Circuit schedule", "%d circuits" % len(el["circuits"]),
                   [("Circuit", 0), ("Class", 0.06), ("Board", 0.14), ("MCB", 0.2), ("Cable", 0.34), ("RCD", 0.44), ("Points", 0.49), ("kW", 0.54), ("Rooms served", 0.59)], rows,
                   notes=[el.get("status", "")], size=6.2)
        heads = [g[3].split(" (")[0].split(",")[0][:13] for g in GROUPS]
        rows = []
        for fl in h["floors"]:
            rows.append(FLOOR_NAME[fl["id"]])
            ids = [r["id"] for r in fl["rooms"]] + [a["id"] for a in fl.get("outdoor", [])]
            for rid in ids:
                ps = [p for p in el["points"] if p["room"] == rid]
                if not ps:
                    continue
                counts = [sum(1 for p in ps if p["kind"] in g[4]) for g in GROUPS]
                rows.append([rooms[rid][:34]] + [str(c) if c else "·" for c in counts] + [str(len(ps))])
        cols = [("Room", 0)] + [(hd, 0.26 + i * 0.066) for i, hd in enumerate(heads)] + [("Total", 0.26 + len(heads) * 0.066)]
        table_page(pdf, h, "Points by room", "Count of points placed in each room", cols, rows, size=6.2)


# ------------------------------------------------------------------ DXF (AutoCAD R12, ASCII)

LAYERS = [("0", 7), ("A-WALL", 7), ("A-WALL-LOW", 8), ("A-GLAZ", 4), ("A-DOOR", 2), ("A-DOOR-IDEN", 30), ("A-FLOR-STRS", 8), ("A-FLOR-LIFT", 1),
          ("A-FURN", 8), ("A-AREA", 9), ("A-AREA-IDEN", 7), ("A-SITE", 3), ("A-ANNO-TEXT", 7), ("A-ANNO-TTLB", 7)]


class Dxf:
    def __init__(self):
        self.e = []
        self.ext = [1e12, 1e12, -1e12, -1e12]

    def _pt(self, x, y):
        self.ext = [min(self.ext[0], x), min(self.ext[1], y), max(self.ext[2], x), max(self.ext[3], y)]
        return "%.1f" % x, "%.1f" % y

    def line(self, layer, a, b):
        ax, ay = self._pt(*a)
        bx, by = self._pt(*b)
        self.e += ["0", "LINE", "8", layer, "10", ax, "20", ay, "30", "0.0", "11", bx, "21", by, "31", "0.0"]

    def poly(self, layer, pts, closed=True):
        self.e += ["0", "POLYLINE", "8", layer, "66", "1", "10", "0.0", "20", "0.0", "30", "0.0", "70", "1" if closed else "0"]
        for p in pts:
            x, y = self._pt(*p)
            self.e += ["0", "VERTEX", "8", layer, "10", x, "20", y, "30", "0.0"]
        self.e += ["0", "SEQEND", "8", layer]

    def circle(self, layer, c, r):
        x, y = self._pt(*c)
        self._pt(c[0] - r, c[1] - r)
        self._pt(c[0] + r, c[1] + r)
        self.e += ["0", "CIRCLE", "8", layer, "10", x, "20", y, "30", "0.0", "40", "%.1f" % r]

    def text(self, layer, p, s, height=150, centre=True):
        x, y = self._pt(*p)
        s = s.encode("ascii", "replace").decode().replace("?", "-")
        self.e += ["0", "TEXT", "8", layer, "10", x, "20", y, "30", "0.0", "40", "%.1f" % height, "1", s]
        if centre:
            self.e += ["72", "1", "11", x, "21", y, "31", "0.0"]

    def write(self, path):
        x0, y0, x1, y1 = self.ext
        out = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "9", "$INSBASE", "10", "0.0", "20", "0.0", "30", "0.0",
               "9", "$EXTMIN", "10", "%.1f" % x0, "20", "%.1f" % y0, "30", "0.0", "9", "$EXTMAX", "10", "%.1f" % x1, "20", "%.1f" % y1, "30", "0.0",
               "9", "$LUNITS", "70", "2", "9", "$MEASUREMENT", "70", "1", "0", "ENDSEC",
               "0", "SECTION", "2", "TABLES", "0", "TABLE", "2", "LTYPE", "70", "1",
               "0", "LTYPE", "2", "CONTINUOUS", "70", "0", "3", "Solid", "72", "65", "73", "0", "40", "0.0", "0", "ENDTAB",
               "0", "TABLE", "2", "LAYER", "70", str(len(LAYERS))]
        for name, col in LAYERS:
            out += ["0", "LAYER", "2", name, "70", "0", "62", str(col), "6", "CONTINUOUS"]
        out += ["0", "ENDTAB", "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"] + self.e + ["0", "ENDSEC", "0", "EOF"]
        with open(path, "w", newline="\r\n") as fp:
            fp.write("\n".join(out) + "\n")


def dxf_plans(h, path):
    """Three floors side by side, 13 m apart; model x to the right, model y down the sheet (the road side at the bottom), in mm."""
    d = Dxf()
    L = h.get("lift")
    for i, fl in enumerate(h["floors"]):
        ox = i * 13000.0
        P = lambda p: (p[0] + ox, -p[1])
        if fl["id"] == "GF":
            for a in fl.get("outdoor", []):
                d.poly("A-SITE", [P(p) for p in a["polygon"]])
                c = a.get("label_at") or hl.poly_centroid(a["polygon"])
                d.text("A-AREA-IDEN", P(c), a["name"].upper(), 110)
        for w in fl["walls"]:
            kind = w.get("kind")
            layer = "A-WALL" if kind in ("external", "internal", "lift", "shaft") else "A-WALL-LOW" if kind in ("boundary", "parapet", "railing") else "A-GLAZ"
            solid, cuts = hl.wall_segments(w)
            for t0, t1 in solid:
                if t1 - t0 >= 1:
                    d.poly(layer, [P(p) for p in hl.span_polygon(w, t0, t1)])
            for s, e, o in cuts:
                glazed = o["type"] in ("window", "glass_door", "sliding_door")
                lay = "A-GLAZ" if glazed else "A-DOOR"
                half = w["t"] / 2.0
                for t in (s, e):                                     # jambs
                    d.line(lay, P(hl.wall_point(w, t, +half)), P(hl.wall_point(w, t, -half)))
                n = max(1, int((e - s) / 150)) if "arc" in w else 1
                for off in ((0.0,) if not glazed else (-25.0, 25.0)):  # leaf line; glazing as a double line
                    pts = [P(hl.wall_point(w, s + (e - s) * k / n, off)) for k in range(n + 1)]
                    d.poly(lay, pts, closed=False)
                mid = hl.wall_point(w, (s + e) / 2.0, half + 260)
                d.text("A-DOOR-IDEN", P(mid), o.get("mark", o["id"]), 110)
        for r in fl["rooms"]:
            poly = r["polygon"]
            if r.get("kind") == "lift":
                c = hl.poly_centroid(poly)
                if L and L.get("type") == "pneumatic":
                    d.circle("A-FLOR-LIFT", P(L["centre"]), L["clear_dia"] / 2.0)
                    d.circle("A-FLOR-LIFT", P(L["centre"]), L["cylinder_dia"] / 2.0)
                    d.circle("A-FLOR-LIFT", P(L["centre"]), L["cabin_dia"] / 2.0)
                    d.text("A-FLOR-LIFT", P((L["centre"][0], L["centre"][1] + 700)), "%s LIFT %d DIA" % (L["make"].upper(), L["cylinder_dia"]), 100)
                else:
                    d.poly("A-FLOR-LIFT", [P(p) for p in poly])
                    d.text("A-FLOR-LIFT", P(c), "LIFT", 150)
                continue
            d.poly("A-AREA", [P(p) for p in poly])
            c = r.get("label_at") or hl.poly_centroid(poly)
            d.text("A-AREA-IDEN", P(c), r["name"].upper(), 150)
            if r.get("kind") != "shaft":
                A = hl.poly_area(poly)
                d.text("A-AREA-IDEN", P((c[0], c[1] + 260)), "%.0f SQ FT (%.1f SQ M)" % (hl.sqft(A), hl.sqm(A)), 90)
        for f in fl["furniture"]:
            if f.get("on_roof") or f["type"] in ("rug", "pendant_statement", "shower_head", "hood", "wall_cabinet", "mirror_round", "car_model"):
                continue
            d.poly("A-FURN", [P(p) for p in hl.furniture_corners(f)])
        for f in h["stair"]["flights"]:
            (sx, sy), (ex, ey) = f["start"], f["end"]
            d.poly("A-FLOR-STRS", [P((sx, sy)), P((ex, sy)), P((ex, ey)), P((sx, ey))])
            for k in range(1, f["treads"]):
                x = sx + (ex - sx) * k / f["treads"]
                d.line("A-FLOR-STRS", P((x, sy)), P((x, ey)))
        d.poly("A-FLOR-STRS", [P(p) for p in h["stair"]["landing"]["polygon"]])
        d.text("A-ANNO-TTLB", (ox + 4700, -23600), "GH-18 %s - %s PLAN - 1:1 IN MM" % (rev_name(h).upper(), fl["name"].upper()), 300)
    d.text("A-ANNO-TTLB", (4700, -24400), "OWNER'S WORKING DRAWING FROM THE HOUSE MODEL - NOT FOR CONSTRUCTION - ROAD (NORTH) SIDE AT THE BOTTOM", 180, centre=False)
    d.write(path)


# ------------------------------------------------------------------ floor plan set (HTML -> PDF)

def floor_plans_html(h, out_dir, path, cover_image=None):
    L = h.get("lift")
    news = ""
    if rev(h) != "R1" and L and L.get("type") == "pneumatic":
        news = ("<h2>What is new in %s</h2><ul>"
                "<li>Lift: a %s two-person pneumatic lift (%d mm cylinder, no shaft, pit or roof overrun) stands beside the first step of the stair, entered from the corridor.</li>"
                "<li>Ground floor: the old lift bay opens to the dining.</li><li>First floor: the old lift bay is the pantry, open to the lobby.</li>"
                "<li>Second floor: the old lift bay joins the lobby.</li></ul>" % (rev_name(h), L["make"], L["cylinder_dia"]))
    img = ('<img class="cover" src="%s">' % cover_image) if cover_image else ""
    pages = "".join('<div class="pg"><img class="plan" src="%s.svg"></div>' % f for f in ("GF", "FF", "SF"))
    html = """<!doctype html><html><head><meta charset="utf-8"><title>GH-18 %s floor plans</title><style>
@page{size:A3 portrait;margin:0}body{margin:0;font-family:Inter,"DejaVu Sans",sans-serif;color:#2b2622}
.pg{width:297mm;height:419.5mm;page-break-after:always;position:relative;overflow:hidden}
.plan{position:absolute;left:6mm;top:10mm;width:285mm}
.c{padding:22mm 24mm}h1{font-size:30pt;margin:0 0 3mm}h2{font-size:13pt;margin:8mm 0 2mm}p,li{font-size:11pt;line-height:1.5}
.sub{color:#8a8378;font-size:13pt}.cover{display:block;width:249mm;margin-top:10mm;border:0.3mm solid #cfc9bd}
.warn{color:#c0601f;font-weight:bold;margin-top:8mm}
</style></head><body>
<div class="pg"><div class="c"><div><h1>GH-18 — floor plans</h1><div class="sub">%s · %s</div>
<h2>Sheets</h2><ol><li>Cover</li><li>Ground floor plan</li><li>First floor plan</li><li>Second floor plan (proposed)</li></ol>%s
<p>Each plan carries its room areas, the legend and the dimensions measured from the house model. Feet-inches with metres in brackets. The road (north) side is at the bottom of every plan.</p>
<p class="warn">Owner's working drawings from the house model. For discussion only; not for construction or approval.</p></div>%s</div></div>
%s</body></html>
""" % (rev(h), rev_name(h), datetime.date.today().strftime("%-d %b %Y"), news, img, pages)
    with open(path, "w") as fp:
        fp.write(html)


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "house_r3.json"
    h = hl.load(os.path.join(hl.ROOT, src))
    out_dir = os.path.join(hl.ROOT, "plans", hl.rev_tag(src))
    R = rev(h)
    dxf_plans(h, os.path.join(out_dir, "GH-18_%s_plans.dxf" % R))
    print("wrote", os.path.join(out_dir, "GH-18_%s_plans.dxf" % R))
    cover = "GH-18_%s_3d_front.png" % R
    floor_plans_html(h, out_dir, os.path.join(out_dir, "GH-18_%s_floor_plans.html" % R), cover if os.path.exists(os.path.join(out_dir, cover)) else None)
    print("wrote", os.path.join(out_dir, "GH-18_%s_floor_plans.html" % R))
    if h.get("services"):
        services_pdf(h, os.path.join(out_dir, "GH-18_%s_services.pdf" % R))
        print("wrote", os.path.join(out_dir, "GH-18_%s_services.pdf" % R))


if __name__ == "__main__":
    main()
