// Offline single-file build: `npm run build:offline` writes dist-offline/GH-18_offline.html.
// One self-contained page, about 20 MB: the code, house.json for every version, the textures, the
// paintings, the car model and the materials schedules are all inside it. Copy it anywhere and
// double-click it; it needs no internet and no web server.
//
// Why a special build: a page opened from disk (file://) may not load module scripts, fetch()
// files or use local images as WebGL textures. So everything is inlined, and a small runtime
// (below) answers the viewer's requests for asset paths from the embedded copies:
//   - three.js loaders (textures, paintings, the glTF car) through window.GH18_ASSETS.url,
//     hooked into THREE.DefaultLoadingManager in main.js;
//   - fetch('textures/manifest.json') through a fetch() wrapper;
//   - the Materials legend's PDF / Excel links through a click handler.
// It also adds a Version picker, since the site's /v1/ /v3/ /withpainting/ pages are not
// separate files here (the picker sets ?rev= and ?art, which main.js already reads).
import fs from 'node:fs';
import path from 'node:path';

const MIME = { '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.svg': 'image/svg+xml', '.glb': 'model/gltf-binary', '.json': 'application/json', '.pdf': 'application/pdf', '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' };

const VERSIONS = [
  ['rev=main', 'Main site'],
  ['rev=main&art', 'Main site · with paintings'],
  ['rev=r1', 'R1 (Oct 2026)'],
  ['rev=r1&art', 'R1 · with paintings'],
  ['rev=r3', 'Version 3 (Dec 2026)'],
  ['rev=r3&art', 'Version 3 · with paintings'],
];

function listFiles(dir, base = dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const p = path.join(dir, e.name);
    return e.isDirectory() ? listFiles(p, base) : [path.relative(base, p).split(path.sep).join('/')];
  });
}

// Runs before the viewer: serves embedded assets by path. A = { "textures/x.jpg": [mime, base64] }
function runtime(A) {
  window.GH18_OFFLINE = true;
  const key = (u) => {
    u = String(u);
    if (/^(data|blob):/.test(u)) return null;
    u = u.split(/[?#]/)[0].replace(/^[a-z]+:\/\/[^]*?\/(?=(textures|art|models|files)\/)/i, '').replace(/^(\.\/|\/)+/, '');
    return A[u] ? u : null;
  };
  const bytes = (k) => Uint8Array.from(atob(A[k][1]), (c) => c.charCodeAt(0));
  window.GH18_ASSETS = { url: (u) => { const k = key(u); return k ? `data:${A[k][0]};base64,${A[k][1]}` : u; } };
  const realFetch = window.fetch.bind(window);
  window.fetch = (input, init) => {
    const k = key(typeof input === 'string' ? input : input && input.url);
    return k ? Promise.resolve(new Response(bytes(k), { headers: { 'Content-Type': A[k][0] } })) : realFetch(input, init);
  };
  // Materials legend: open the embedded PDF / Excel schedule
  document.addEventListener('click', (e) => {
    const a = e.target.closest && e.target.closest('a[href]');
    const k = a && key(a.getAttribute('href'));
    if (!k) return;
    e.preventDefault();
    const url = URL.createObjectURL(new Blob([bytes(k)], { type: A[k][0] }));
    if (A[k][0] === 'application/pdf') window.open(url, '_blank');
    else { const d = document.createElement('a'); d.href = url; d.download = k.split('/').pop(); d.click(); }
  }, true);
}

// Runs before the viewer, after the panel exists: the Version picker
function picker(VERSIONS) {
  const p = new URLSearchParams(location.search);
  const cur = `rev=${p.get('rev') || 'main'}${p.has('art') ? '&art' : ''}`;
  const row = document.createElement('label');
  row.className = 'row';
  row.append('Version ');
  const sel = document.createElement('select');
  sel.id = 'offline-version';
  for (const [q, name] of VERSIONS) sel.add(new Option(name, q, false, q === cur));
  sel.addEventListener('change', () => { location.search = '?' + sel.value; });
  row.append(sel);
  const controls = document.getElementById('controls');
  controls.insertBefore(row, controls.firstChild);
}

export function offlinePlugin({ assetsDir, plansDir, outDir }) {
  return {
    name: 'offline-single-file',
    apply: 'build',
    closeBundle() {
      const dist = outDir;
      let html = fs.readFileSync(path.join(dist, 'index.html'), 'utf8');
      const read = (href) => fs.readFileSync(path.join(dist, href.replace(/^\.\//, '')), 'utf8');

      // embedded assets: everything the viewer loads at run time, plus the materials schedules
      const A = {};
      for (const rel of listFiles(assetsDir)) {
        if (!/^(textures|art|models)\//.test(rel)) continue;     // site icons, licences etc. are not loaded by the viewer
        const mime = MIME[path.extname(rel).toLowerCase()];
        if (mime) A[rel] = [mime, fs.readFileSync(path.join(assetsDir, rel)).toString('base64')];
      }
      for (const rev of ['r1', 'r3']) {
        for (const ext of ['pdf', 'xlsx']) {
          const f = `GH-18_${rev.toUpperCase()}_materials.${ext}`;
          const src = path.join(plansDir, rev, f);
          if (fs.existsSync(src)) A[`files/${f}`] = [MIME['.' + ext], fs.readFileSync(src).toString('base64')];
        }
      }
      const favicon = `data:image/svg+xml;base64,${fs.readFileSync(path.join(assetsDir, 'site/favicon.svg')).toString('base64')}`;
      const safe = (s) => s.replace(/<\/script/gi, '<\\/script').replace(/<!--/g, '<\\!--');

      // inline the bundle and the stylesheet
      html = html.replace(/<script type="module" crossorigin src="([^"]+)"><\/script>/, (_, src) =>
        `<script type="module">${safe(read(src))}</script>`);
      html = html.replace(/<link rel="stylesheet" crossorigin href="([^"]+)">/, (_, href) => `<style>${read(href)}</style>`);
      if (/<script[^>]+src=|<link rel="stylesheet"/.test(html)) throw new Error('offline build: a script or stylesheet was not inlined');

      // no network references: icons, web manifest and link-preview tags only make sense online
      html = html.replace(/\s*<link rel="(icon|apple-touch-icon|manifest)"[^>]*>/g, '')
        .replace(/\s*<!-- link previews[^]*?-->/, '')
        .replace(/\s*<meta (property="og:|name="twitter:)[^>]*>/g, '')
        .replace('</title>', `</title>\n  <link rel="icon" href="${favicon}" type="image/svg+xml" />`)
        .replaceAll('GH-18 · 3D Home Tour', 'GH-18 · 3D Home Tour · offline')
        .replace('<head>', () => `<head>\n  <script>(${runtime})(${JSON.stringify(A)});</script>`)
        .replace('</body>', () => `<script>(${picker})(${JSON.stringify(VERSIONS)});</script>\n</body>`);

      const out = path.join(dist, 'GH-18_offline.html');
      fs.writeFileSync(out, html);
      fs.rmSync(path.join(dist, 'assets'), { recursive: true, force: true });
      fs.rmSync(path.join(dist, 'index.html'));
      console.log(`offline: ${path.relative(process.cwd(), out)} (${(fs.statSync(out).size / 1e6).toFixed(1)} MB, ${Object.keys(A).length} embedded files)`);
    },
  };
}
