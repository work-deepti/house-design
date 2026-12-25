import fs from 'node:fs';
import path from 'node:path';
import { defineConfig } from 'vite';
import { offlinePlugin } from './offline.js';

// house.json lives one level up; textures are served from ../assets.
// PUBLIC_BUILD=1 (the hosted site) strips the client name and address from house.json,
// so the shared model doesn't say whose house it is or where it is.
// The offline file (npm run build:offline, offline.js) strips them too unless PUBLIC_BUILD=0.
const OFFLINE = process.argv.includes('offline');   // vite build --mode offline
const PUBLIC = process.env.PUBLIC_BUILD === '1' || (OFFLINE && process.env.PUBLIC_BUILD !== '0');

const stripPrivate = {
  name: 'strip-private-house-data',
  enforce: 'pre',
  transform(code, id) {
    if (!PUBLIC || !/house(_r\d+)?\.json$/.test(id)) return null;
    const h = JSON.parse(code);
    h.meta.project = 'GH-18';
    delete h.meta.client;
    delete h.meta.source;
    return { code: JSON.stringify(h), map: null };
  },
};

// Absolute site URL for the link-preview tags in index.html (og:image must be absolute).
// Netlify sets URL during its build; the GitHub Pages workflow sets SITE_URL.
const SITE_URL = (process.env.SITE_URL || process.env.URL || '').replace(/\/?$/, '/');
const siteUrl = {
  name: 'site-url',
  transformIndexHtml: (html) => html.replaceAll('__SITE_URL__', SITE_URL === '/' ? '' : SITE_URL),
};

// Extra pages, all from the same build: each is index.html with a <base> pointing back at the site
// root (so nothing is duplicated) and a flag for main.js. A URL without the trailing slash first
// redirects to the slashed one, where the relative <base> is right.
//   /withpainting/      the family's paintings on
//   /v1/                Revision R1 (owner changes, Oct 2026) - the main site stays as it is
//   /v1/withpainting/   Revision R1 with the paintings
//   /v3/                Version 3 (Dec 2026): R1 + the Nibav lift at the start of the stairs (F22)
//   /v3/withpainting/   Version 3 with the paintings
const PAGES = [
  { dir: 'withpainting', base: '../', flags: { GH18_ART: true }, title: ' · with paintings' },
  { dir: 'v1', base: '../', flags: { GH18_REV: 'r1' }, title: ' · R1' },
  { dir: 'v1/withpainting', base: '../../', flags: { GH18_REV: 'r1', GH18_ART: true }, title: ' · R1 · with paintings' },
  { dir: 'v3', base: '../', flags: { GH18_REV: 'r3' }, title: ' · Version 3' },
  { dir: 'v3/withpainting', base: '../../', flags: { GH18_REV: 'r3', GH18_ART: true }, title: ' · Version 3 · with paintings' },
];
const extraPages = {
  name: 'extra-pages',
  apply: 'build',
  closeBundle() {
    const dist = path.resolve(__dirname, 'dist');
    const src = fs.readFileSync(path.join(dist, 'index.html'), 'utf8');
    for (const pg of PAGES) {
      const flags = Object.entries(pg.flags).map(([k, v]) => `window.${k} = ${JSON.stringify(v)};`).join(' ');
      const html = src
        .replace('<head>', `<head>
  <script>if (!location.pathname.endsWith('/')) location.replace(location.pathname + '/' + location.search + location.hash);</script>
  <base href="${pg.base}" />
  <script>${flags}</script>`)
        .replaceAll('GH-18 · 3D Home Tour', 'GH-18 · 3D Home Tour' + pg.title)
        .replace(/(og:url" content="[^"]+)/, `$1${pg.dir}/`);
      fs.mkdirSync(path.join(dist, pg.dir), { recursive: true });
      fs.writeFileSync(path.join(dist, pg.dir, 'index.html'), html);
    }
    // R1 / Version 3 materials schedules (tools/boq.py), linked from the Materials view's legend
    fs.mkdirSync(path.join(dist, 'files'), { recursive: true });
    for (const rev of ['r1', 'r3']) {
      for (const f of [`GH-18_${rev.toUpperCase()}_materials.pdf`, `GH-18_${rev.toUpperCase()}_materials.xlsx`]) {
        const src = path.resolve(__dirname, '../plans', rev, f);
        if (fs.existsSync(src)) fs.copyFileSync(src, path.join(dist, 'files', f));
      }
    }
  },
};

export default defineConfig(({ mode }) => mode === 'offline' ? {
  // one self-contained HTML file for use without internet or a server (offline.js)
  base: './',
  publicDir: false,                 // assets are embedded by offlinePlugin instead of copied
  plugins: [stripPrivate, offlinePlugin({
    assetsDir: path.resolve(__dirname, '../assets'),
    plansDir: path.resolve(__dirname, '../plans'),
    outDir: path.resolve(__dirname, 'dist-offline'),
  })],
  build: {
    outDir: 'dist-offline',
    emptyOutDir: true,
    chunkSizeWarningLimit: 4000,
    modulePreload: false,
    cssCodeSplit: false,
    assetsInlineLimit: Number.MAX_SAFE_INTEGER,
    rollupOptions: { output: { inlineDynamicImports: true } },
  },
} : {
  base: './',                       // relative paths so the site works under a sub-path (GitHub Pages)
  publicDir: '../assets',
  plugins: [stripPrivate, siteUrl, extraPages],
  server: { port: 5173, fs: { allow: ['..'] } },
  build: { outDir: 'dist', chunkSizeWarningLimit: 2000 },
});
