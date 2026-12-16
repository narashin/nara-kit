// Show themes before the full deck is built.
//   node preview.mjs <deck.json> --slide <n> --themes a,b,c --out <dir>   one core slide (n counts the cover as 1) in each theme
//   node preview.mjs --gallery --out <dir>                                 every theme, the 10-slide test deck, one gallery.html
// Both write a self-contained HTML (images inline) plus PNG/JPEG files. --themes-dir adds company themes as in build.mjs.
// Exit: 0 written, 2 bad arguments or spec, 3 runtime missing.
import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync } from 'fs';
import { homedir } from 'os';
import path from 'path';
import { pathToFileURL, fileURLToPath } from 'url';
import { THEMES } from './themes.mjs';
import { validateSpec, renderDeck } from './deck.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const opt = (name) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : undefined; };
const outDir = opt('--out');
const gallery = args.includes('--gallery');
const specPath = gallery ? path.join(here, 'sample-deck.json') : args.find((a, i) => !a.startsWith('--') && !['--out', '--slide', '--themes', '--themes-dir'].includes(args[i - 1]));
if (!outDir || !specPath || (!gallery && (!opt('--slide') || !opt('--themes')))) {
  console.error('usage: node preview.mjs <deck.json> --slide <n> --themes a,b,c --out <dir> | --gallery --out <dir>'); process.exit(2);
}
const home = process.env.NARA_PRESENTATION_HOME || path.join(homedir(), '.cache', 'nara-presentation');
const modules = path.join(home, 'node_modules');
if (!existsSync(path.join(modules, 'playwright-core'))) { console.error(`runtime missing in ${home}. Run: python3 ${path.join(here, 'preflight.py')}`); process.exit(3); }
const chrome = ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable'].find(existsSync);
if (!chrome) { console.error('Google Chrome not found'); process.exit(3); }

const themes = { ...THEMES };
const themesDir = opt('--themes-dir');
if (themesDir) for (const f of readdirSync(themesDir).filter((x) => x.endsWith('.mjs')))
  Object.assign(themes, (await import(pathToFileURL(path.resolve(themesDir, f)).href)).THEMES);

const spec = JSON.parse(readFileSync(specPath, 'utf8'));
const ids = gallery ? Object.keys(themes) : opt('--themes').split(',').map((x) => x.trim());
for (const id of ids) { const e = validateSpec({ ...spec, theme: id }, themes); if (e.length) { console.error(`${id}: ${e.join('; ')}`); process.exit(2); } }
const n = gallery ? 0 : Number(opt('--slide'));
if (!gallery && !(n >= 2 && n <= spec.slides.length + 1)) { console.error(`--slide: pick a content slide, 2 to ${spec.slides.length + 1}`); process.exit(2); }

const { chromium } = await import(pathToFileURL(path.join(modules, 'playwright-core', 'index.mjs')).href);
const browser = await chromium.launch({ executablePath: chrome });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: gallery ? 0.5 : 1 });
mkdirSync(path.join(outDir, '.work'), { recursive: true });
const shots = {};
for (const id of ids) {
  const file = path.resolve(outDir, '.work', `${id}.html`);
  writeFileSync(file, renderDeck({ ...spec, theme: id }, themes, modules, 'html'));
  await page.goto(pathToFileURL(file).href + '#static');
  await page.evaluate(() => document.fonts.ready);
  const els = await page.$$('.slide');
  shots[id] = [];
  for (const [k, el] of els.entries()) {
    if (!gallery && k !== n - 1) continue;
    const buf = await el.screenshot(gallery ? { type: 'jpeg', quality: 80 } : { type: 'png' });
    const name = gallery ? `${id}-${String(k + 1).padStart(2, '0')}.jpg` : `${id}.png`;
    writeFileSync(path.join(outDir, name), buf);
    shots[id].push(`data:image/${gallery ? 'jpeg' : 'png'};base64,${buf.toString('base64')}`);
  }
}
await browser.close();

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
const css = `*{box-sizing:border-box;margin:0}body{font:15px/1.6 system-ui,sans-serif;background:#f1f2f4;color:#1b1d21;padding:24px}
h1{font-size:22px}p{color:#555b66;margin:6px 0 18px}#g{display:grid;gap:20px;grid-template-columns:repeat(auto-fill,minmax(${gallery ? 420 : 560}px,1fr))}
.c{background:#fff;border:1px solid #dfe2e7;border-radius:10px;overflow:hidden}.c img{display:block;width:100%;cursor:zoom-in}
.s{display:grid;grid-template-columns:repeat(10,1fr);gap:3px;padding:6px 6px 0}.m{padding:10px 14px 14px}.m b{font-size:16px}.m span{color:#6a707b}
#v{position:fixed;inset:0;background:#000e;display:none;align-items:center;justify-content:center;flex-direction:column;gap:10px;color:#fff}#v.on{display:flex}#v img{max-width:94vw;max-height:86vh}`;
const card = (id, i) => {
  const t = themes[id], imgs = shots[id];
  const main = gallery ? imgs[3] ?? imgs[0] : imgs[0];
  return `<div class="c" data-t="${i}"><img src="${main}" data-n="${gallery ? 4 : 1}" alt="">${gallery ? `<div class="s">${imgs.map((x, k) => `<img src="${x}" data-n="${k + 1}" alt="">`).join('')}</div>` : ''}
<div class="m"><b>${i + 1}. ${esc(t.name)}</b> <span>(${esc(id)})</span>${t.fit ? `<div>${esc(t.fit)}</div>` : ''}</div></div>`;
};
const title = gallery ? `테마 목록 (${ids.length}개)` : `${n}장을 테마 ${ids.length}개로`;
const lead = gallery ? '같은 10장 시험 덱을 테마마다 만든 결과입니다. 그림을 누르면 크게 보이고, 좌우 방향키는 장, 위아래 방향키는 테마를 넘깁니다.' : '같은 장을 테마마다 그렸습니다. 고른 테마의 이름(괄호 안)을 알려 주세요.';
const html = `<!doctype html><html lang="ko"><meta charset="utf-8"><title>${title}</title><style>${css}</style><body>
<h1>${title}</h1><p>${lead}</p><div id="g">${ids.map(card).join('\n')}</div><div id="v"><img alt=""><div></div></div>
<script>const T=${JSON.stringify(ids.map((id) => themes[id].name))};const v=document.getElementById('v'),vi=v.querySelector('img'),vc=v.querySelector('div');let t=0,k=1;
const imgs=t=>[...document.querySelectorAll('.c')[t].querySelectorAll('${gallery ? '.s img' : 'img'}')];
function show(a,b){t=(a+T.length)%T.length;const l=imgs(t);k=(b-1+l.length)%l.length+1;vi.src=l[k-1].src;vc.textContent=(t+1)+'. '+T[t]+'  '+k+' / '+l.length;v.classList.add('on')}
document.getElementById('g').onclick=e=>{const im=e.target.closest('img[data-n]');if(im)show(+im.closest('.c').dataset.t,+im.dataset.n)};v.onclick=()=>v.classList.remove('on');
addEventListener('keydown',e=>{if(!v.classList.contains('on'))return;if(e.key==='Escape')v.classList.remove('on');if(e.key==='ArrowRight')show(t,k+1);if(e.key==='ArrowLeft')show(t,k-1);if(e.key==='ArrowDown')show(t+1,k);if(e.key==='ArrowUp')show(t-1,k)})</script></body></html>`;
const file = path.join(outDir, gallery ? 'gallery.html' : 'compare.html');
writeFileSync(file, html);
console.log(`wrote ${file} (${ids.length} themes)`);
