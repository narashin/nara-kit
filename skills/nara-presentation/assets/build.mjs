// Build a deck from an approved spec: deck.html (Pretendard, self-contained, viewer), slide PNGs, and with --pptx a
// Noto Sans KR layout check, deck.pptx exported by dom-to-pptx, post-processing and an editability measurement.
// Every build writes ledger.json (hashes of what was checked); --verify compares the files on disk with it.
// Usage: node build.mjs <deck.json> --out <dir> [--pptx] [--themes-dir <dir>]
//        node build.mjs --verify <dir>
// Exit: 0 built/verified, 1 a check failed (files kept for inspection), 2 spec invalid, 3 runtime missing.
import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync, rmSync } from 'fs';
import { createHash } from 'crypto';
import { execFileSync } from 'child_process';
import { homedir } from 'os';
import path from 'path';
import { pathToFileURL, fileURLToPath } from 'url';
import { THEMES } from './themes.mjs';
import { validateSpec, renderDeck, checkPage, specStrings, contractCheck, tableRows } from './deck.mjs';
import { postprocess } from './postprocess.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const opt = (name) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : undefined; };
const sha = (file) => createHash('sha256').update(readFileSync(file)).digest('hex');
const ledgerFiles = (dir) => ['deck.html', 'deck.pptx', ...(existsSync(path.join(dir, 'slides')) ? readdirSync(path.join(dir, 'slides')).sort().map((f) => `slides/${f}`) : [])]
  .filter((f) => existsSync(path.join(dir, f)));

// ---- verify: the delivered files must be the ones the checks saw ----
if (args.includes('--verify')) {
  const dir = opt('--verify'), file = path.join(dir ?? '', 'ledger.json');
  if (!dir || !existsSync(file)) { console.error(`no ledger.json in ${dir}. Build first`); process.exit(1); }
  const led = JSON.parse(readFileSync(file, 'utf8'));
  const bad = [];
  if (!led.passed) bad.push('the last build did not pass its checks');
  if (led.spec && (!existsSync(led.spec.path) || sha(led.spec.path) !== led.spec.sha256)) bad.push(`spec changed after the build: ${led.spec.path}`);
  const now = ledgerFiles(dir);
  for (const f of new Set([...now, ...Object.keys(led.files)])) {
    if (!led.files[f]) bad.push(`${f}: not in the ledger (made after the build)`);
    else if (!existsSync(path.join(dir, f))) bad.push(`${f}: missing`);
    else if (sha(path.join(dir, f)) !== led.files[f]) bad.push(`${f}: changed after the build`);
  }
  console.log(bad.length ? `ledger mismatch:\n  ${bad.join('\n  ')}\nRebuild before delivering.` : `ledger ok: ${Object.keys(led.files).length} files match the checked build`);
  process.exit(bad.length ? 1 : 0);
}

const specPath = args.find((a, i) => !a.startsWith('--') && !['--out', '--themes-dir'].includes(args[i - 1]));
const outDir = opt('--out');
if (!specPath || !outDir) { console.error('usage: node build.mjs <deck.json> --out <dir> [--pptx] [--themes-dir <dir>] | --verify <dir>'); process.exit(2); }

const home = process.env.NARA_PRESENTATION_HOME || path.join(homedir(), '.cache', 'nara-presentation');
const modules = path.join(home, 'node_modules');
if (!existsSync(path.join(modules, 'dom-to-pptx')) || !existsSync(path.join(modules, 'playwright-core'))) {
  console.error(`runtime missing in ${home}. Run: python3 ${path.join(here, 'preflight.py')}`); process.exit(3);
}
const chrome = ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable'].find(existsSync);
if (!chrome) { console.error('Google Chrome not found'); process.exit(3); }
process.env.PUPPETEER_EXECUTABLE_PATH ||= chrome;

// company themes live outside the skill; each .mjs there exports THEMES in the same shape as themes.mjs
const themes = { ...THEMES };
const themesDir = opt('--themes-dir');
if (themesDir) for (const f of readdirSync(themesDir).filter((x) => x.endsWith('.mjs')))
  Object.assign(themes, (await import(pathToFileURL(path.resolve(themesDir, f)).href)).THEMES);

let spec;
try { spec = JSON.parse(readFileSync(specPath, 'utf8')); } catch (e) { console.error(`spec: ${e.message}`); process.exit(2); }
const errs = validateSpec(spec, themes);
if (errs.length) { console.error(errs.join('\n')); process.exit(2); }

const { chromium } = await import(pathToFileURL(path.join(modules, 'playwright-core', 'index.mjs')).href);
mkdirSync(path.join(outDir, 'slides'), { recursive: true });
// stale renders from an earlier build must not survive next to the new ones
for (const f of readdirSync(path.join(outDir, 'slides'))) if (/^slide-\d+\.png$/.test(f)) rmSync(path.join(outDir, 'slides', f));
rmSync(path.join(outDir, 'deck.pptx'), { force: true });
const browser = await chromium.launch({ executablePath: chrome });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
const pptx = args.includes('--pptx');
const strings = specStrings(spec);
const report = { theme: spec.theme, slides: spec.slides.length + 1, block: [], warn: [], files: {}, pptx: null };

async function check(file, label) {
  await page.goto(pathToFileURL(file).href + '#static');
  await page.evaluate(() => document.fonts.ready);
  const r = await page.evaluate(checkPage);
  report.block.push(...r.block.map((x) => `${label}: ${x}`), ...(await page.evaluate(contractCheck, strings)).map((x) => `${label}: ${x}`));
  report.warn.push(...r.warn.map((x) => `${label}: ${x}`));
}

const htmlFile = path.resolve(outDir, 'deck.html');
writeFileSync(htmlFile, renderDeck(spec, themes, modules, 'html'));
await check(htmlFile, 'html');
const els = await page.$$('.slide');
for (let i = 0; i < els.length; i++) await els[i].screenshot({ path: path.join(outDir, 'slides', `slide-${String(i + 1).padStart(2, '0')}.png`) });
report.files.html = htmlFile;

// dynamic HTML: the finished animation must equal the motion-off render, end within 2s, and run only on slides the outline marked
if (spec.motion) {
  const v = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  await v.goto(pathToFileURL(htmlFile).href);
  await v.evaluate(() => document.fonts.ready);
  const diffPixels = (a, b) => v.evaluate(async ([x, y]) => {
    const load = (b64) => new Promise((ok) => { const im = new Image(); im.onload = () => ok(im); im.src = 'data:image/png;base64,' + b64; });
    const [p, q] = await Promise.all([load(x), load(y)]);
    if (p.width !== q.width || p.height !== q.height) return -1;
    const c = (im) => { const cv = new OffscreenCanvas(im.width, im.height), g = cv.getContext('2d'); g.drawImage(im, 0, 0); return g.getImageData(0, 0, im.width, im.height).data; };
    const d1 = c(p), d2 = c(q); let n = 0;
    for (let k = 0; k < d1.length; k += 4) if (Math.abs(d1[k] - d2[k]) + Math.abs(d1[k + 1] - d2[k + 1]) + Math.abs(d1[k + 2] - d2[k + 2]) > 24) n++;
    return n;
  }, [a.toString('base64'), b.toString('base64')]);
  const motionSlides = [];
  for (let i = 0; i < report.slides; i++) {
    const marked = i > 0 && !!spec.slides[i - 1].motion;
    await v.evaluate((n) => { document.documentElement.classList.remove('motion'); window.__deck.show(n); }, i);
    const still = await v.screenshot();
    const t = await v.evaluate(async (n) => {
      document.documentElement.classList.add('motion'); window.__deck.show(n);
      const s = document.querySelectorAll('.slide')[n];
      const anims = document.getAnimations().filter((a) => s.contains(a.effect?.target));
      const end = Math.max(0, ...anims.map((a) => { const t = a.effect.getComputedTiming(); return t.delay + t.activeDuration; }), s.dataset.motion === 'count' ? 1200 : 0);
      await Promise.all(anims.map((a) => a.finished));
      await new Promise((r) => setTimeout(r, s.dataset.motion === 'count' ? 1400 : 100));
      return { n: anims.length + (s.dataset.motion === 'count' ? 1 : 0), end };
    }, i);
    const moved = await v.screenshot();
    if (!marked && t.n) report.block.push(`motion: slide ${i + 1} moves but the outline did not mark it`);
    if (marked && !t.n) report.block.push(`motion: slide ${i + 1} is marked "${spec.slides[i - 1].motion}" but this theme draws nothing for it to move. Use "sequence" or drop the motion`);
    if (t.end > 2000) report.block.push(`motion: slide ${i + 1} ends at ${Math.round(t.end)}ms, over 2000ms`);
    const px = await diffPixels(still, moved);
    if (px) report.block.push(`motion: slide ${i + 1} ends ${px < 0 ? 'at a different size' : `${px} pixels away`} from the motion-off render`);
    if (marked) motionSlides.push(`${i + 1}:${spec.slides[i - 1].motion} ${Math.round(t.end)}ms`);
  }
  report.motion = motionSlides;
  await v.close();
}

if (pptx) {
  // layout is fitted to Noto Sans KR: it is 5-6% wider than Pretendard, so what fits here also fits the HTML
  const work = path.resolve(outDir, '.work'); mkdirSync(work, { recursive: true });
  const notoFile = path.join(work, 'deck.noto.html');
  writeFileSync(notoFile, renderDeck(spec, themes, modules, 'pptx'));
  await check(notoFile, 'pptx');
  const rowHeights = await page.evaluate(tableRows);
  if (!report.block.length) {
    const { exportHtmlToPptx } = await import(pathToFileURL(path.join(modules, 'dom-to-pptx', 'dist', 'dom-to-pptx-node.mjs')).href);
    const raw = await exportHtmlToPptx(notoFile, { selector: '.slide', browserWidth: 1920, browserHeight: 1080, pptxOptions: { autoEmbedFonts: false, lang: 'ko-KR' } });
    const { buf, fixed } = await postprocess(raw, { modulesDir: modules, font: 'Noto Sans KR', rowHeights });
    report.files.pptx = path.resolve(outDir, 'deck.pptx');
    writeFileSync(report.files.pptx, buf);
    // editability: no pictures, one native table per table slide, every outline phrase present, nothing off the slide
    const th = themes[spec.theme], families = ['Noto Sans KR', ...['Noto Serif KR', 'Nanum Gothic Coding'].filter((f) => th.css.includes(f))];
    const expected = { slide_count: report.slides, fonts: families, slides: [{ type: 'cover', ...spec }, ...spec.slides].map((s, i) => ({ n: i + 1, kind: s.type, must: specStrings(i ? s : { title: spec.title, subtitle: spec.subtitle, date: spec.date, author: spec.author }, ['nav', 'section']) })) };
    writeFileSync(path.join(work, 'expected.json'), JSON.stringify(expected));
    execFileSync('python3', [path.join(here, 'measure_pptx.py'), report.files.pptx, '--expected', path.join(work, 'expected.json'), '--json', path.join(work, 'measure.json')]);
    const m = JSON.parse(readFileSync(path.join(work, 'measure.json'), 'utf8'));
    const tables = spec.slides.filter((s) => s.type === 'table').length;
    report.pptx = { fixed, pictures: m.locked_objects, tables: m.totals.table ?? 0, phrases: `${m.tokens_found}/${m.tokens_total}`, off_slide: m.off_slide, overlaps: m.text_box_overlaps, fonts_not_allowed: m.faces_not_allowed };
    if (m.locked_objects) report.block.push(`pptx: ${m.locked_objects} object(s) became pictures`);
    if ((m.totals.table ?? 0) !== tables) report.block.push(`pptx: ${m.totals.table ?? 0} native tables, expected ${tables}`);
    if (m.tokens_found !== m.tokens_total) report.block.push(`pptx: phrases missing ${JSON.stringify(m.missing)}`);
    if (m.off_slide) report.block.push(`pptx: ${m.off_slide} object(s) off the slide`);
    if (m.text_box_overlaps) report.block.push(`pptx: ${m.text_box_overlaps} text box overlap(s)`);
    if (m.faces_not_allowed.length) report.block.push(`pptx: fonts outside ${families.join(', ')}: ${m.faces_not_allowed.join(', ')}`);
  }
}
await browser.close();

const passed = !report.block.length;
const ledger = { passed, built: new Date().toISOString(), spec: { path: path.resolve(specPath), sha256: sha(specPath) }, files: Object.fromEntries(ledgerFiles(outDir).map((f) => [f, sha(path.join(outDir, f))])) };
writeFileSync(path.join(outDir, 'ledger.json'), JSON.stringify(ledger, null, 1));
writeFileSync(path.join(outDir, 'build.json'), JSON.stringify(report, null, 1));
// the next deck's theme preview puts this one first
if (passed) writeFileSync(path.join(home, 'last-theme.json'), JSON.stringify({ theme: spec.theme, at: ledger.built }));
console.log(`${spec.theme}: ${report.slides} slides, blocking ${report.block.length}, warnings ${report.warn.length}${report.pptx ? `, pptx pictures ${report.pptx.pictures} tables ${report.pptx.tables} phrases ${report.pptx.phrases}` : ''}`);
for (const x of [...report.block, ...report.warn.map((w) => `warn ${w}`)].slice(0, 20)) console.log(`  ${x}`);
process.exit(passed ? 0 : 1);
