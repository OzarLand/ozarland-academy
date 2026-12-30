// Renders the investigation memos: NN-memo.json (the source) -> NN-memo.png.
//   node docs/investigations/memos/render.cjs [NN ...]
// Needs Playwright with Chromium. Fails when a memo does not fit its canvas.
// Colours and type: docs/brand/README.md of OzarLand/ozarland.
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const W = 1080;
const H = 1350;
const OVERRIDES = path.join(__dirname, '../../../overrides/assets');
const data = (file, type) => `data:${type};base64,${fs.readFileSync(path.join(OVERRIDES, file)).toString('base64')}`;
const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const arrows = (s) => esc(s).replace(/→/g, '<i>→</i>');

const CSS = `
@font-face { font-family: Archivo; src: url(${data('fonts/archivo.woff2', 'font/woff2')}); font-weight: 100 900; font-stretch: 62% 125%; }
@font-face { font-family: Plex; src: url(${data('fonts/plex-mono.woff2', 'font/woff2')}); }
* { box-sizing: border-box; margin: 0; padding: 0; }
body { width: ${W}px; height: ${H}px; background: #04101e; color: #e6f3fc; font: 20px/1.4 Archivo, sans-serif;
  padding: 44px 56px 36px; display: flex; flex-direction: column; justify-content: space-between; }
header, footer, .cmd { display: flex; justify-content: space-between; align-items: center; }
header img { height: 46px; }
header p { font: 17px Plex, monospace; color: #a3bdd0; }
header b { font-weight: 400; color: #7fdcff; }
h1 { font-size: 34px; line-height: 1.22; font-weight: 600; font-stretch: 112%; }
h2 { font-size: 17px; font-weight: 600; color: #7fdcff; margin-bottom: 8px; }
.cmd { background: #020913; border: 1px solid #22425f; border-radius: 6px; padding: 18px 22px; gap: 24px; }
.cmd code { font-size: 22px; }
.tag { flex: none; font-size: 16px; color: #7fe3b8; border: 1px solid #7fe3b8; border-radius: 4px; padding: 4px 10px; }
code, .mono { font-family: Plex, monospace; font-size: 17px; line-height: 1.5; white-space: pre-wrap; }
i { font-style: normal; color: #7fdcff; }
.mist { color: #a3bdd0; }
table { border-collapse: collapse; width: 100%; }
td { padding: 2px 0; vertical-align: top; font-size: 18.5px; line-height: 1.4; }
td.k { font-family: Plex, monospace; font-size: 17px; width: 350px; padding-right: 20px; }
td.ne { width: 40px; color: #7fdcff; }
.two td.k { width: 270px; }
section.line { border-top: 1px solid #22425f; padding-top: 14px; }
footer { border-top: 1px solid #22425f; padding-top: 14px; font-size: 16px; color: #a3bdd0; }
`;

function html(m) {
  const rows = (list, ne) => list.map(([k, v]) => `<tr><td class="k">${esc(k)}</td>${ne ? '<td class="ne">≠</td>' : ''}<td>${esc(v)}</td></tr>`).join('');
  const diagram = m.diagram.map((l) => (l.startsWith('~') ? `<span class="mist">${esc(l.slice(1))}</span>` : arrows(l))).join('\n');
  return `<!doctype html><meta charset="utf-8"><style>${CSS}</style>
<header><img src="${data('images/ozarland-logo.svg', 'image/svg+xml')}" alt=""><p>Investigation memo <b>${esc(m.episode)}</b></p></header>
<h1>${esc(m.problem)}</h1>
<div class="cmd"><code>${esc(m.command)}</code><span class="tag mono">${esc(m.safety)}</span></div>
<section><h2>Where the answer comes from</h2><p>${esc(m.source_of_truth)}</p><div class="mono" style="margin-top:6px">${diagram}</div></section>
<section class="line"><h2>What to read</h2><table>${rows(m.fields)}</table></section>
<section class="line two"><h2>Do not assume</h2><table>${rows(m.do_not_assume, true)}</table></section>
<section class="line"><h2>Investigation path</h2><div class="mono">${m.path.map(esc).join(' <i>→</i> ')}</div></section>
<section class="line"><h2>Next checks</h2><div class="mono">${m.next_check.map(esc).join('\n')}</div>${m.not_yet ? `<div class="mono mist" style="margin-top:6px">${esc(m.not_yet)}</div>` : ''}</section>
<footer><span>One Command, One Investigation</span><span>academy.ozarland.com/investigations</span></footer>`;
}

(async () => {
  const wanted = process.argv.slice(2);
  const files = fs.readdirSync(__dirname).filter((f) => /^\d\d-memo\.json$/.test(f) && (!wanted.length || wanted.includes(f.slice(0, 2))));
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1.5 });
  let failed = false;
  for (const file of files) {
    await page.setContent(html(JSON.parse(fs.readFileSync(path.join(__dirname, file), 'utf8'))));
    await page.evaluate(() => document.fonts.ready);
    const [h, w] = await page.evaluate(() => [
      Math.max(document.body.scrollHeight, document.querySelector('footer').getBoundingClientRect().bottom + 36),
      Math.max(document.body.scrollWidth, ...[...document.querySelectorAll('code, .mono')].map((e) => e.getBoundingClientRect().left + e.scrollWidth)),
    ]);
    if (h > H + 1 || w > W) {
      failed = true;
      console.error(`${file}: ${Math.round(w)} x ${Math.round(h)}, larger than ${W} x ${H}`);
    }
    await page.screenshot({ path: path.join(__dirname, file.replace('.json', '.png')) });
  }
  await browser.close();
  console.log(`${files.length} memo(s)`);
  process.exit(failed ? 1 : 0);
})();
