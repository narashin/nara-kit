// Turn a deck spec (approved outline JSON) into slide HTML for one theme, and check the rendered page.
// Layout belongs to the theme templates: the spec only carries words and numbers, never CSS.
import { readFileSync, existsSync } from 'fs';
import path from 'path';

// ---- spec validation: counts are limited to what the theme test deck proved ----
const LIMITS = { summary: [2, 4], steps: [3, 5], cards: [2, 4], plan: [2, 4], ask: [1, 3], bars: [3, 8], tableCols: [2, 6], tableRows: [1, 7], compareItems: [1, 5] };
const TYPES = ['summary', 'bignum', 'bar', 'steps', 'compare', 'table', 'cards', 'plan', 'ask'];
// the four motions the engine knows, and the slide types each one has elements for
const MOTION_FOR = { sequence: ['summary', 'steps', 'compare', 'table', 'cards', 'plan', 'ask', 'bar'], count: ['bignum'], draw: ['steps', 'plan', 'compare', 'bignum'], grow: ['bar'] };

export function validateSpec(spec, themes) {
  const errs = [];
  const str = (v, where) => (typeof v === 'string' && v.trim() ? true : (errs.push(`${where}: text is required`), false));
  const count = (arr, [lo, hi], where) => (Array.isArray(arr) && arr.length >= lo && arr.length <= hi ? true : (errs.push(`${where}: needs ${lo} to ${hi} items, got ${Array.isArray(arr) ? arr.length : 'none'}. Split the slide or merge items`), false));
  if (!spec || typeof spec !== 'object') return ['spec: not a JSON object'];
  str(spec.title, 'title');
  if (!themes[spec.theme]) errs.push(`theme: unknown "${spec.theme}". Known: ${Object.keys(themes).join(', ')}`);
  if (!Array.isArray(spec.slides) || !spec.slides.length) return [...errs, 'slides: at least one content slide is required'];
  const sections = new Set();
  spec.slides.forEach((s, i) => {
    const w = `slides[${i}]`;
    if (!TYPES.includes(s.type)) return errs.push(`${w}.type: "${s.type}" is not one of ${TYPES.join(', ')}`);
    str(s.title, `${w}.title`);
    if (s.section) sections.add(s.section);
    const items = s.items;
    if (s.type === 'summary' && count(items, LIMITS.summary, `${w}.items`)) items.forEach((x, k) => str(x.text, `${w}.items[${k}].text`));
    if (s.type === 'bignum') { str(s.before, `${w}.before`); str(s.after, `${w}.after`); }
    if (s.type === 'bar' && count(s.bars, LIMITS.bars, `${w}.bars`)) {
      s.bars.forEach((b, k) => { str(b.label, `${w}.bars[${k}].label`); if (!(typeof b.value === 'number' && b.value >= 0)) errs.push(`${w}.bars[${k}].value: a number >= 0 is required`); });
      if (s.highlight != null && s.bars[s.highlight]?.estimate) errs.push(`${w}.highlight: an estimate bar cannot take the accent. Highlight the latest actual value`);
    }
    if (['steps', 'cards'].includes(s.type) && count(items, LIMITS[s.type], `${w}.items`)) items.forEach((x, k) => str(x.name, `${w}.items[${k}].name`));
    if (s.type === 'plan' && count(items, LIMITS.plan, `${w}.items`)) items.forEach((x, k) => { str(x.when, `${w}.items[${k}].when`); str(x.text, `${w}.items[${k}].text`); });
    if (s.type === 'ask' && count(items, LIMITS.ask, `${w}.items`)) items.forEach((x, k) => str(x, `${w}.items[${k}]`));
    if (s.type === 'compare') {
      if (!Array.isArray(s.columns) || s.columns.length !== 2) errs.push(`${w}.columns: exactly 2 columns (before, after)`);
      else s.columns.forEach((c, k) => { str(c.title, `${w}.columns[${k}].title`); count(c.items, LIMITS.compareItems, `${w}.columns[${k}].items`); });
    }
    if (s.type === 'table' && count(s.head, LIMITS.tableCols, `${w}.head`) && count(s.rows, LIMITS.tableRows, `${w}.rows`))
      s.rows.forEach((r, k) => { if (!Array.isArray(r) || r.length !== s.head.length) errs.push(`${w}.rows[${k}]: needs ${s.head.length} cells`); });
  });
  if (sections.size > 5) errs.push(`section: at most 5 sections, got ${sections.size}`);
  spec.slides.forEach((s, i) => {
    if (s.notes != null && typeof s.notes !== 'string') errs.push(`slides[${i}].notes: text only`);
    (s.sources ?? []).forEach((x, k) => { if (!x?.text || !/^https?:\/\/\S+$/.test(x.url ?? '')) errs.push(`slides[${i}].sources[${k}]: needs text and an http(s) url`); });
    if (s.motion == null) return;
    if (!spec.motion) errs.push(`slides[${i}].motion: set "motion": true on the deck first (dynamic HTML is opt-in)`);
    else if (!MOTION_FOR[s.motion]) errs.push(`slides[${i}].motion: "${s.motion}" is not one of ${Object.keys(MOTION_FOR).join(', ')}`);
    else if (!MOTION_FOR[s.motion].includes(s.type)) errs.push(`slides[${i}].motion: "${s.motion}" does not apply to ${s.type}. Use it on ${MOTION_FOR[s.motion].join(', ')}`);
  });
  return errs;
}

// ---- content templates: one per slide type, shared by every theme ----
const esc = (v) => String(v ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/\n/g, '<br>');
const cell = (tag, t) => `<${tag}><div>${esc(t)}</div></${tag}>`;
const note = (t) => (t ? `<div class="frule"></div><div class="note">${esc(t)}</div>` : '');

function bars(s, th) {
  const max = Math.max(...s.bars.map((b) => b.value)) || 1;
  const cls = (b, i) => 'b' + (b.estimate ? ' est' : '') + (th.hot && i === s.highlight ? ' hot' : '');
  if (th.chart === 'H') return `<div class="hchart">${s.bars.map((b, i) => `<div class="r" style="--i:${i}"><span class="m">${esc(b.label)}</span><div><i class="${cls(b, i)}" style="display:block;width:${(b.value / max) * 100}%"></i></div><span class="v">${esc(b.text ?? b.value)}</span></div>`).join('')}</div>`;
  return `<div class="vchart">${s.bars.map((b, i) => `<div class="c" style="--i:${i}"><div class="w"><span class="v">${esc(b.text ?? b.value)}</span><i class="${cls(b, i)}" style="height:${(b.value / max) * 80}%"></i><div class="ln"></div></div><span class="m">${esc(b.label)}</span></div>`).join('')}</div>`;
}

const BODY = {
  summary: (s) => `<div class="list">${s.items.map((x, k) => `<div class="it" style="--i:${k}"><div class="dot"></div><div class="tx">${esc(x.text)}</div>${x.tag ? `<div class="hl">${esc(x.tag)}</div>` : ''}</div>`).join('')}</div>`,
  bignum: (s) => `<div class="big"><div class="n old">${esc(s.before)}</div><div class="shaft"></div><div class="n new">${esc(s.after)}</div></div>${s.text ? `<div class="desc">${esc(s.text)}</div>` : ''}${s.note ? `<div class="note">${esc(s.note)}</div>` : ''}`,
  bar: (s, th) => `${s.unit ? `<div class="unit">${esc(s.unit)}</div>` : ''}${bars(s, th)}${note(s.note)}`,
  steps: (s) => `<div class="steps" style="--n:${s.items.length}">${s.items.map((x, i) => `<div class="st" style="--i:${i}"><div class="hd"><div class="no">${i + 1}</div>${i < s.items.length - 1 ? '<div class="cn"></div>' : ''}</div><div class="nm">${esc(x.name)}</div>${x.text ? `<div class="ds">${esc(x.text)}</div>` : ''}</div>`).join('')}</div>`,
  compare: (s) => `<div class="cmp">${s.columns.map((c, i) => `<div class="col${i ? ' after' : ''}" style="--i:${i}"><div class="ch">${esc(c.title)}</div><div class="chr"></div>${c.items.map((x) => `<div class="ci">${esc(x)}</div>`).join('')}</div>`).join('')}</div>`,
  table: (s) => `<table><thead><tr>${s.head.map((x) => cell('th', x)).join('')}</tr></thead><tbody>${s.rows.map((r, i) => `<tr style="--i:${i}">${r.map((x) => cell('td', x)).join('')}</tr>`).join('')}</tbody></table>${s.note ? `<div class="note">${esc(s.note)}</div>` : ''}`,
  cards: (s) => `<div class="probs" style="--n:${s.items.length}">${s.items.map((x, i) => `<div class="pb" style="--i:${i}"><div class="pbar"></div><div class="pn">${esc(x.name)}</div>${x.text ? `<div class="pd">${esc(x.text)}</div>` : ''}</div>`).join('')}</div>`,
  plan: (s) => `<div class="plan" style="--n:${s.items.length}">${s.items.map((x, i) => `<div class="pl" style="--i:${i}"><div class="pm">${esc(x.when)}</div><div class="plr"></div><div class="pt">${esc(x.text)}</div></div>`).join('')}</div>`,
  ask: (s) => `<div class="asks">${s.items.map((x, i) => `<div class="ak" style="--i:${i}"><div class="no">${i + 1}</div><div class="tx">${esc(x)}</div></div>`).join('')}</div>${s.note ? `<div class="frule on"></div><div class="note">${esc(s.note)}</div>` : ''}`,
};
const KIND = { compare: 'cmp', cards: 'probs', ask: 'ask', summary: 'summary', bignum: 'bignum', bar: 'bar', steps: 'steps', table: 'table', plan: 'plan' };

const COVER = (spec, th) => `<div class="pad cover">${th.pre || ''}<div class="deco"></div><div class="ct">${esc(spec.title)}</div>${spec.subtitle ? `<div class="cs">${esc(spec.subtitle)}</div>` : ''}<div class="crule"></div>${spec.date || spec.author ? `<div class="cm">${[spec.date, spec.author].filter(Boolean).map((x) => `<span>${esc(x)}</span>`).join('')}</div>` : ''}</div>`;

// ---- shells: where the title and the body go. A theme picks one ----
// cited sources: short name on the slide, linked to the exact original
const sources = (s) => (s.sources?.length ? `<div class="note srcs">${s.sources.map((x) => `<a href="${esc(x.url)}">${esc(x.text)}</a>`).join('')}</div>` : '');
const body = (s, th) => `<div class="body"><div class="panel">${BODY[s.type](s, th)}${sources(s)}</div></div>`;
const page = (s, all, th) => `<div class="pad">${th.pre || ''}<h1>${esc(s.title)}</h1><div class="rule"></div>${body(s, th)}</div>`;
const SHELL = {
  page,
  split: (s, all, th) => `<div class="split"><div class="side"><div class="deco"></div><h1>${esc(s.title)}</h1><div class="vr"></div></div><div class="main">${body(s, th)}</div></div>`,
  // nav dots are real elements: a ::before dot lands on top of the label text in PPTX
  toc: (s, all, th) => `<div class="wrap"><nav>${all.filter((x) => x.nav).map((x) => `<div class="${x === s ? 'on' : ''}"><i></i><span>${esc(x.nav)}</span></div>`).join('')}</nav>${page(s, all, th)}</div>`,
  head: (s, all, th) => `<div class="head"><h1>${esc(s.title)}</h1></div><div class="prog"><i style="width:${(all.indexOf(s) / (all.length - 1)) * 100}%"></i></div><div class="pad">${body(s, th)}</div>`,
};

// frames wrap a whole slide: notebook tabs list the spec's sections, the footer repeats the deck title
function frame(th, inner, s, i, all, spec) {
  if (th.frame === 'tabs') {
    const secs = [...new Set(all.map((x) => x.section).filter(Boolean))];
    return `<div class="sheet">${inner}</div><div class="tabs">${secs.map((t, k) => `<span class="${s.section === t ? 'on' : ''}" style="background:${th.tabColors[k % th.tabColors.length]}">${[...t].map(esc).join('<br>')}</span>`).join('')}</div>`;
  }
  if (th.frame === 'footer' && i) return `${inner}<div class="foot"><span>${esc(spec.title)}</span><span>${esc(s.nav || s.section || '')}</span><span class="pgn">${i + 1} / ${all.length}</span></div>`;
  return inner;
}

// ---- base CSS: px on a 1920x1080 canvas. Lines are separate boxes because a one-sided border becomes a picture ----
const BASE = `*{box-sizing:border-box;margin:0;padding:0}
.slide{width:1920px;height:1080px;overflow:hidden;position:relative;background:var(--bg);color:var(--ink);font-family:var(--body);font-size:30px;line-height:1.5;word-break:keep-all;
 --body:var(--sans);--title:var(--body);--pad:96px;--dim:var(--ink);--line:var(--ink);--bar:var(--ink);--accent:var(--bar);--on-accent:var(--bg);--card:transparent;--cp:0px;--radius:0px;--br:0px;--ts:60px;--th-bg:var(--ink);--th-ink:var(--bg);--ch:0px}
.pad{height:100%;padding:var(--pad);display:flex;flex-direction:column;min-width:0}
h1{font-family:var(--title);font-size:var(--ts);font-weight:700;line-height:1.5}
.rule,.frule,.vr,.deco,.crule{display:none}
.body{flex:1;min-height:0;display:flex;flex-direction:column;justify-content:center;margin-top:40px}
.panel{display:flex;flex-direction:column;min-height:0}
.k-bar .body,.k-bignum .body{justify-content:stretch}.k-bar .panel,.k-bignum .panel{flex:1}
.note{color:var(--dim);font-size:24px;margin-top:24px}.srcs{display:flex;flex-wrap:wrap;gap:8px 32px}.srcs a{color:inherit}
.frule.on{display:block;height:2px;background:var(--line);margin-top:56px}
.pg{position:absolute;right:48px;bottom:32px;font-size:20px;color:var(--dim)}
.no{flex:none;width:64px;height:64px;border-radius:var(--br);background:var(--accent);color:var(--on-accent);font-weight:700;display:flex;align-items:center;justify-content:center}
.cover{justify-content:center}.ct{font-family:var(--title);font-size:92px;font-weight:700}.cs{font-size:44px;color:var(--dim);margin-top:16px}
.cm{display:flex;gap:48px;font-size:34px;margin-top:72px}
.list{display:flex;flex-direction:column;gap:72px}
.it{display:flex;align-items:center;gap:28px;background:var(--card);border-radius:var(--radius);padding:var(--cp)}
.dot{flex:none;width:16px;height:16px;background:var(--accent)}.it .tx{flex:1;font-size:44px}.hl{flex:none;font-size:48px;font-weight:700;color:var(--hl,var(--accent))}
.big{flex:1;display:flex;align-items:center;gap:56px}.n{font-family:var(--title);font-weight:700;font-size:200px}.n.old{font-size:120px;color:var(--dim)}.n.new{color:var(--hl,var(--accent))}
.shaft{width:160px;height:6px;background:var(--line)}.desc{font-size:44px}
.unit{color:var(--dim);font-size:24px}
.vchart{flex:1;min-height:0;display:flex;gap:var(--gap,56px);align-items:stretch;margin-top:16px}
.vchart .c{flex:1;display:flex;flex-direction:column;min-width:0}
.vchart .w{flex:1;min-height:0;display:flex;flex-direction:column;justify-content:flex-end;align-items:center}
.vchart .ln{align-self:stretch;flex:none;height:2px;background:var(--line)}
.vchart .v{font-size:30px;font-weight:700;margin-bottom:8px}.vchart .b{width:100%;background:var(--bar);border-radius:var(--br)}
.vchart .m{text-align:center;font-size:26px;padding-top:12px;color:var(--dim)}
.hchart{flex:1;min-height:0;display:flex;flex-direction:column;justify-content:space-evenly;margin-top:16px}
.hchart .r{display:grid;grid-template-columns:110px 1fr 90px;align-items:center;gap:24px}
.hchart .m{font-size:26px;color:var(--dim)}.hchart .b{height:44px;background:var(--bar);border-radius:var(--br)}.hchart .v{font-size:30px;font-weight:700;text-align:right}
/* an estimate is outlined on all four sides, never filled or accented */
.slide .b.est{background:transparent;border:3px dashed var(--bar)}
.steps{display:grid;grid-template-columns:repeat(var(--n,5),1fr);gap:24px}
.st{background:var(--card);border-radius:var(--radius);padding:var(--cp);display:flex;flex-direction:column;gap:28px;min-height:var(--ch)}
.hd{display:flex;align-items:center;gap:16px}.cn{flex:1;height:3px;background:var(--line)}.nm{font-weight:700;font-size:36px}.ds{font-size:28px;color:var(--dim)}
.narrow .steps{grid-template-columns:1fr;gap:64px}.narrow .st{min-height:0;display:grid;grid-template-columns:64px 300px 1fr;align-items:center;gap:28px}.narrow .cn{display:none}
.narrow .probs{grid-template-columns:1fr;gap:96px}.narrow .plan{grid-template-columns:1fr;gap:72px}.narrow .pl{min-height:0;display:grid;grid-template-columns:220px 1fr;align-items:center}.narrow .plr{display:none}.narrow .asks{gap:96px}.narrow .pb{min-height:0;display:grid;grid-template-columns:64px 340px 1fr;align-items:center;gap:28px}
.cmp{display:grid;grid-template-columns:1fr 1fr;gap:48px}
.col{background:var(--card);border-radius:var(--radius);padding:var(--cp);display:flex;flex-direction:column;gap:32px}
.ch{font-weight:700;font-size:40px}.chr{height:3px;background:var(--line)}.after .chr{background:var(--accent)}.ci{font-size:34px}
table{width:100%;border-collapse:collapse;font-size:28px}
th,td{padding:30px 20px;text-align:left;vertical-align:middle;border-bottom:1px solid var(--line)}
th{white-space:nowrap}th>div,td>div{padding-right:.4em}
th{background:var(--th-bg);color:var(--th-ink);font-weight:700;border-bottom-color:var(--th-bg)}
.probs,.plan{display:grid;grid-template-columns:repeat(var(--n,3),1fr);gap:32px}
.pb,.pl{background:var(--card);border-radius:var(--radius);padding:var(--cp);display:flex;flex-direction:column;gap:32px;min-height:var(--ch)}
.pbar{width:64px;height:6px;background:var(--accent)}.pn{font-weight:700;font-size:44px}.pd{font-size:34px;color:var(--dim)}
.pm{font-family:var(--title);font-weight:700;font-size:88px;color:var(--hl,var(--accent))}.plr{height:3px;background:var(--line)}.pt{font-size:38px}
.asks{display:flex;flex-direction:column;gap:72px;margin-bottom:40px}.ak{display:flex;align-items:center;gap:28px;background:var(--card);border-radius:var(--radius);padding:var(--cp)}.ak .tx{font-size:48px}
/* themes without card backgrounds carry the page with larger type instead */
.plain .no{width:96px;height:96px;font-size:44px}.plain .st{gap:40px}.plain .nm{font-size:40px}.plain .ds{font-size:31px}
.plain .pb{gap:44px}.plain .pbar{width:120px;height:10px}.plain .pn{font-size:56px}.plain .pd{font-size:38px}
.split{height:100%;display:grid;grid-template-columns:var(--cols,1fr 2fr)}
.split>div{padding:var(--pad);display:flex;flex-direction:column;min-width:0;position:relative}
.split .body{margin-top:0}`;

// ---- fonts: inline only the unicode-range chunks the deck's text needs, so the HTML is one self-contained file ----
const FONT_CSS = {
  Pretendard: { 400: 'pretendard/dist/web/static/Pretendard-Regular.css', 700: 'pretendard/dist/web/static/Pretendard-Bold.css' },
  'Noto Sans KR': { 400: '@fontsource/noto-sans-kr/400.css', 700: '@fontsource/noto-sans-kr/700.css' },
  'Noto Serif KR': { 400: '@fontsource/noto-serif-kr/400.css', 700: '@fontsource/noto-serif-kr/700.css' },
  'Nanum Gothic Coding': { 400: '@fontsource/nanum-gothic-coding/400.css', 700: '@fontsource/nanum-gothic-coding/700.css' },
};
const inRange = (cp, range) => range.split(',').some((r) => {
  const [a, b] = r.trim().replace(/^U\+/i, '').split('-');
  const lo = parseInt(a.replace(/\?/g, '0'), 16), hi = parseInt((b ?? a).replace(/\?/g, 'f'), 16);
  return cp >= lo && cp <= hi;
});
export function fontFaces(modulesDir, families, text) {
  const cps = [...new Set([...text, ' ', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', '/', '.'])].map((c) => c.codePointAt(0));
  let out = '';
  for (const fam of families) for (const [weight, rel] of Object.entries(FONT_CSS[fam])) {
    const file = path.join(modulesDir, rel);
    if (!existsSync(file)) throw new Error(`font CSS missing: ${file}. Run the preflight install`);
    for (const face of readFileSync(file, 'utf8').match(/@font-face\s*\{[^}]*\}/g) ?? []) {
      const range = face.match(/unicode-range:\s*([^;]+);/)?.[1];
      if (range && !cps.some((cp) => inRange(cp, range))) continue;
      const url = face.match(/url\(([^)]+\.woff2)\)/)?.[1];
      if (!url) continue;
      const data = readFileSync(path.join(path.dirname(file), url.replace(/^['"]|['"]$/g, ''))).toString('base64');
      out += `@font-face{font-family:'${fam}';font-weight:${weight};font-style:normal;src:url(data:font/woff2;base64,${data}) format('woff2')${range ? `;unicode-range:${range}` : ''}}\n`;
    }
  }
  return out;
}

// ---- viewer for the delivered HTML: one slide at a time, scaled to the window. #static shows the plain stack for checks and export ----
const VIEWER_CSS = `html.present,html.present body{height:100%;background:#000;overflow:hidden}
html.present .slide{display:none;position:absolute;left:50%;top:50%;transform-origin:center}html.present .slide.cur{display:block}
#np-notes{display:none;position:fixed;left:0;right:0;bottom:0;max-height:34vh;overflow:auto;background:#111e;color:#fff;font:18px/1.6 system-ui,sans-serif;padding:16px 28px;white-space:pre-wrap;z-index:9}
html.notes #np-notes{display:block}
@media print{@page{size:1920px 1080px;margin:0}html.present .slide{display:block;position:relative;left:0;top:0;transform:none!important;break-after:page}#np-notes{display:none!important}}`;
// motions run only on the shown slide and end within 2s. Fill mode is backwards, not both: a held final keyframe
// keeps a compositing layer and the slide ends a few pixels away from the static render the check compares against
const MOTION_CSS = `@media (prefers-reduced-motion:no-preference){
html.motion .slide.cur[data-motion=sequence] :is(.it,.st,.col,tbody tr,.pb,.pl,.ak,.vchart .c,.hchart .r){animation:np-in .6s ease-out backwards;animation-delay:calc(var(--i,0)*.12s)}
html.motion .slide.cur[data-motion=grow] .vchart .b{animation:np-up .8s ease-out backwards;transform-origin:bottom;animation-delay:calc(var(--i,0)*.1s)}
html.motion .slide.cur[data-motion=grow] .hchart .b{animation:np-right .8s ease-out backwards;transform-origin:left;animation-delay:calc(var(--i,0)*.1s)}
html.motion .slide.cur[data-motion=grow] .b.est{animation-delay:calc(var(--i,0)*.1s + .3s)}
html.motion .slide.cur[data-motion=draw] :is(.cn,.plr,.chr,.shaft){animation:np-right .7s ease-out backwards;transform-origin:left;animation-delay:calc(var(--i,0)*.15s)}}
@keyframes np-in{from{opacity:0;transform:translateY(12px)}}@keyframes np-up{from{transform:scaleY(0)}}@keyframes np-right{from{transform:scaleX(0)}}`;
const VIEWER_JS = `(()=>{if(location.hash==='#static')return;const d=document.documentElement;d.classList.add('present','motion');
const S=[...document.querySelectorAll('.slide')];let i=Math.max(0,Math.min(S.length-1,(+new URLSearchParams(location.hash.slice(1)).get('s')||1)-1));
const N=document.createElement('div');N.id='np-notes';document.body.appendChild(N);
const fit=()=>{const k=Math.min(innerWidth/1920,innerHeight/1080);S.forEach(s=>s.style.transform='translate(-50%,-50%) scale('+k+')')};
const count=s=>{if(s.dataset.motion!=='count'||!d.classList.contains('motion')||matchMedia('(prefers-reduced-motion:reduce)').matches)return;
s.querySelectorAll('.n.new').forEach(e=>{const t=e.dataset.t||(e.dataset.t=e.textContent),m=t.match(/^(\\D*)([\\d.,]+)(.*)$/);if(!m)return;
const v=parseFloat(m[2].replace(/,/g,'')),dp=(m[2].split('.')[1]||'').length,t0=performance.now();
const f=now=>{const p=Math.min(1,(now-t0)/1200);e.textContent=p<1?m[1]+(v*(1-Math.pow(1-p,3))).toFixed(dp)+m[3]:t;if(p<1&&S[i]===s)requestAnimationFrame(f);else e.textContent=t};requestAnimationFrame(f)})};
const show=n=>{i=Math.max(0,Math.min(S.length-1,n));S.forEach((s,k)=>s.classList.toggle('cur',k===i));
const t=S[i].querySelector('template[data-pptx-notes]');N.textContent=t?t.innerHTML.replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&amp;/g,'&'):'(노트 없음)';
count(S[i]);history.replaceState(null,'','#s='+(i+1))};
window.__deck={show,get i(){return i}};
addEventListener('resize',fit);addEventListener('keydown',e=>{const k=e.key;
if(['ArrowRight','PageDown',' ','Enter'].includes(k))show(i+1);else if(['ArrowLeft','PageUp','Backspace'].includes(k))show(i-1);
else if(k==='Home')show(0);else if(k==='End')show(S.length-1);else if(k==='f'||k==='F'){document.fullscreenElement?document.exitFullscreen():d.requestFullscreen()}
else if(k==='n'||k==='N')d.classList.toggle('notes');else if(k==='m'||k==='M'){d.classList.toggle('motion');show(i)}else return;e.preventDefault()});
addEventListener('click',e=>{if(!N.contains(e.target))show(i+(e.clientX<innerWidth/3?-1:1))});fit();show(i)})();`;

// mode 'html': delivered deck in Pretendard with the viewer. mode 'pptx': Noto Sans KR stack for the layout check and export.
export function renderDeck(spec, themes, modulesDir, mode) {
  const id = spec.theme, th = themes[id];
  const all = spec.slides;
  const slides = [{ type: 'cover' }, ...all];
  const css = th.css.replaceAll('.T', `.t-${id}`);
  const html = slides.map((s, i) => {
    const kind = s.type === 'cover' ? 'cover' : KIND[s.type];
    const inner = s.type === 'cover' ? COVER(spec, th) : SHELL[th.shell](s, all, th);
    const pg = i && !th.noPg ? `<div class="pg">${i + 1} / ${slides.length}</div>` : '';
    const motion = spec.motion && s.motion ? ` data-motion="${s.motion}"` : '';
    const notes = s.notes ? `<template data-pptx-notes>${esc(s.notes).replace(/<br>/g, '\n')}</template>` : '';
    return `<div class="slide t-${id} k-${kind}${th.narrow ? ' narrow' : th.css.includes('--card:') ? '' : ' plain'}"${motion}>${frame(th, inner, s, i, slides, spec)}${pg}${notes}</div>`;
  }).join('\n');
  const text = html.replace(/<[^>]+>/g, '');
  const sans = mode === 'html' ? 'Pretendard' : 'Noto Sans KR';
  const families = [sans, ...['Noto Serif KR', 'Nanum Gothic Coding'].filter((f) => css.includes(f))];
  const head = `<style>${fontFaces(modulesDir, families, text)}${BASE}\n.slide{--sans:'${sans}',sans-serif}\n${css}${mode === 'html' ? `\n${VIEWER_CSS}${spec.motion ? `\n${MOTION_CSS}` : ''}` : ''}</style>`;
  return `<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${esc(spec.title)}</title>${head}<body>\n${html}\n${mode === 'html' ? `<script>${VIEWER_JS}</script>` : ''}</body></html>`;
}

// ---- in-page check, run in the browser. Blocking: overflow, text outside its box or the slide, text over text.
// Warning: a body that leaves most of its area empty or sits off-centre ----
export const checkPage = () => {
  const block = [], warn = [];
  document.querySelectorAll('.slide').forEach((slide, i) => {
    const s = slide.getBoundingClientRect(), texts = [];
    for (const el of slide.querySelectorAll('*')) {
      if (![...el.childNodes].some((c) => c.nodeType === 3 && c.data.trim())) continue;
      const label = `slide ${i + 1} "${el.textContent.trim().slice(0, 16)}"`;
      if (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1) block.push(`${label}: overflow`);
      const r = document.createRange(); r.selectNodeContents(el);
      const t = r.getBoundingClientRect(), b = el.getBoundingClientRect();
      if (b.left < s.left - 0.5 || b.top < s.top - 0.5 || b.right > s.right + 0.5 || b.bottom > s.bottom + 0.5) block.push(`${label}: outside slide`);
      if (t.left < b.left - 0.5 || t.top < b.top - 0.5 || t.right > b.right + 0.5 || t.bottom > b.bottom + 0.5) block.push(`${label}: text outside its box`);
      if (/^T[HD]$/.test(el.parentElement?.tagName) && t.width > el.clientWidth - 6) block.push(`${label}: table cell text has no slack`);
      texts.push({ label, t });
      // a last line holding one or two characters reads as a broken line in Korean
      const lines = {};
      for (const q of r.getClientRects()) if (q.width) { const k = Math.round(q.top); lines[k] = [Math.min(lines[k]?.[0] ?? q.left, q.left), Math.max(lines[k]?.[1] ?? q.right, q.right)]; }
      const tops = Object.keys(lines).map(Number).sort((a, c) => a - c);
      const fs = parseFloat(getComputedStyle(el).fontSize);
      if (tops.length > 1 && el.children.length === 0) { const [l, rr] = lines[tops.at(-1)]; if (rr - l < fs * 2.2) warn.push(`${label}: last line holds one or two characters`); }
    }
    for (let a = 0; a < texts.length; a++) for (let c = a + 1; c < texts.length; c++) {
      const p = texts[a].t, q = texts[c].t;
      if (p.left < q.right - 0.5 && q.left < p.right - 0.5 && p.top < q.bottom - 0.5 && q.top < p.bottom - 0.5) block.push(`${texts[a].label} overlaps ${texts[c].label}`);
    }
    const bodyEl = slide.querySelector('.body');
    if (bodyEl) {
      const bb = bodyEl.getBoundingClientRect(), rs = [...bodyEl.querySelectorAll('.panel *')].map((e) => e.getBoundingClientRect()).filter((r) => r.width && r.height);
      const top = Math.min(...rs.map((r) => r.top)), bot = Math.max(...rs.map((r) => r.bottom));
      const fill = (bot - top) / bb.height, skew = ((top + bot) / 2 - (bb.top + bb.bottom) / 2) / bb.height;
      if (fill < 0.42 || Math.abs(skew) > 0.13) warn.push(`slide ${i + 1}: body fill ${Math.round(fill * 100)}%, off-centre ${Math.round(skew * 100)}%`);
    }
    const last = slide.querySelector('.pad:last-child, .main')?.lastElementChild?.getBoundingClientRect();
    if (last && last.bottom > s.bottom - 40) block.push(`slide ${i + 1}: content reaches the bottom edge`);
  });
  return { block, warn };
};

// ---- screen text contract: the approved outline is all the text a slide may show.
// Template ordinals (.no), page numbers (.pg, .pgn) and speaker notes are the only exceptions ----
// skip: keys left out, e.g. nav and section, which only some themes show
export function specStrings(spec, skip = []) {
  const out = [];
  const walk = (v, key) => {
    if (['theme', 'type', 'highlight', 'notes', 'motion', 'estimate', 'url', ...skip].includes(key)) return;
    if (typeof v === 'string' || typeof v === 'number') out.push(String(v));
    else if (Array.isArray(v)) v.forEach((x) => walk(x, key));
    else if (v && typeof v === 'object') for (const [k, x] of Object.entries(v)) walk(x, k);
  };
  walk(spec);
  return [...new Set(out.map((x) => x.replace(/\s+/g, '')).filter(Boolean))].sort((a, b) => b.length - a.length);
}
export const contractCheck = (strings) => [...document.querySelectorAll('.slide')].flatMap((slide, i) => {
  const c = slide.cloneNode(true);
  c.querySelectorAll('.no, .pg, .pgn, template, [data-pptx-notes]').forEach((e) => e.remove());
  let left = c.textContent.replace(/\s+/g, '');
  for (const s of strings) left = left.split(s).join('');
  return left ? [`slide ${i + 1}: text not in the approved outline: "${left.slice(0, 40)}"`] : [];
});

// row heights of the one table per slide, for the PPTX post-processing (dom-to-pptx writes h="0")
export const tableRows = () => Object.fromEntries([...document.querySelectorAll('.slide')].map((s, i) => [i, [...s.querySelectorAll('table tr')].map((tr) => tr.getBoundingClientRect().height)]).filter(([, h]) => h.length));
