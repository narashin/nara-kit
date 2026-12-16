// Checks for motion.js figure() against a recorded fake canvas: `node motion.check.mjs` (exit 1 on failure).
import { ambience, figure, gauge, phone, stack, neonCard, appWindow, layers, headline, bubble, boxText } from './motion.js';

const arcs = [];
const ctx = new Proxy({}, {
  get: (o, k) => (k in o ? o[k] : (...a) => { if (k === 'arc') arcs.push(a.map(Math.round)); }),
  set: (o, k, v) => { o[k] = v; return true; },
});
function frame(opts, t) {
  let draw;
  figure({ t, draw: (_o, f) => { draw = f; } }, [100, 500], opts);
  arcs.length = 0;
  draw(ctx, { local: t });
  return arcs.map((a) => [...a]);
}

let failed = 0;
const check = (ok, name, got) => { if (!ok) { failed++; console.error(`FAIL ${name}: ${got}`); } };
check(frame({ steps: [] }, 1).length === 1, 'empty steps draws a standing figure', frame({ steps: [] }, 1).length);
const head = frame({ size: 143, steps: [{ at: 0, pose: 'stand' }] }, 1)[0];
check(head[1] === 500 - 45 - 82, 'pos is the feet, size the full height', head[1]);
const walked = frame({ steps: [{ at: 2, pose: 'sad' }, { at: 0, pose: 'walk', dx: 100, dur: 1 }] }, 1.5)[0];
check(walked[0] === 200, 'unsorted steps still walk first', walked[0]);
const jumped = frame({ steps: [{ at: 0, pose: 'stand', dx: 50, dur: 0 }] }, 0.1)[0];
check(jumped[0] === 150, 'dur 0 moves at once', jumped[0]);
const dots = [0.2, 0.7, 1.2, 1.7].map((t) => frame({ steps: [{ at: 0, pose: 'think' }] }, t).length - 1);
check(dots.join() === '1,2,3,1', 'think dots appear one by one and cycle', dots.join());
const texts = [];
ctx.fillText = (txt, x, y) => texts.push([txt, Math.round(x), Math.round(y)]);
frame({ size: 143, label: '고객', steps: [{ at: 0, pose: 'walk', dx: 100, dur: 1 }] }, 0.5);
check(texts.length === 1 && texts[0][0] === '고객' && texts[0][1] === 150 && texts[0][2] < 500 - 45 - 82 - 16,
  'label follows the figure above its head', JSON.stringify(texts));
const fills = [];
const actx = new Proxy({}, {
  get: (o, k) => (k in o ? o[k] : k === 'createRadialGradient' ? () => ({ addColorStop() {} }) : (...a) => { if (k === 'fillRect') fills.push(a); }),
  set: (o, k, v) => { o[k] = v; return true; },
});
let paint;
ambience({ t: 1, W: 1920, H: 1080, rand: () => 0.5, draw: (_o, f) => { paint = f; } }, { count: 0, wash: '248, 113, 113', grid: true });
paint(actx);
check(fills.length === 2, 'wash paints two drifting pools over the whole frame', fills.length);
const said = [];
let rects = 0;
const tctx = new Proxy({}, {
  get: (o, k) => (k in o ? o[k] : k === 'fillText' ? (txt) => said.push(txt) : k === 'roundRect' ? () => {} : (...a) => { if (k === 'arcTo') rects++; }),
  set: (o, k, v) => { o[k] = v; return true; },
});
const render = (helper, args, t) => {
  let f; said.length = 0; rects = 0;
  helper({ t, rand: () => 0.5, draw: (_o, fn) => { f = fn; } }, ...args);
  f(tctx);
};
render(gauge, [[0, 0], { at: 1, from: 97, to: 99.9, dur: 1, decimals: 1, suffix: '%' }], 5);
check(said.at(-1) === '99.9%', 'gauge settles on its target value', said.at(-1));
render(phone, [[0, 0], { button: '결제하기', press: 1, result: 'fail' }], 1.2);
check(said.at(-1) === '결제하기', 'phone button keeps its label right after the press', said.at(-1));
render(phone, [[0, 0], { button: '결제하기', press: 1, result: 'fail' }], 1.7);
check(said.at(-1) === '결제 실패', 'phone button shows the result after the press', said.at(-1));
render(stack, [[0, 0], { count: 29, every: 0.1 }], 0.55);
check(rects / 4 === 6, 'stack has dropped one receipt per interval so far', rects / 4);
render(gauge, [[0, 0], { at: 1, to: 5, dur: 0 }], 1);
check(said.at(-1) === '5', 'gauge with dur 0 shows the target at once', said.at(-1));
let alphas = [];
const gctx = new Proxy({ globalAlpha: 0.5 }, {
  get: (o, k) => (k in o ? o[k] : k === 'createRadialGradient' ? () => ({ addColorStop() {} }) : () => {}),
  set: (o, k, v) => { if (k === 'globalAlpha') alphas.push(v); o[k] = v; return true; },
});
ambience({ t: 1, W: 1920, H: 1080, rand: () => 0.5, draw: (_o, f) => { paint = f; } }, { count: 0, grid: true });
paint(gctx);
check(alphas.every((a) => a <= 0.5) && alphas.at(-1) === 0.5, 'grid multiplies the inherited alpha and restores it', alphas.join());
// Material helpers: text measured with a fake font (every glyph one em wide) must stay inside its limit,
// and each helper must declare a box so `check` sees it.
const drawn = [];
const mctx = new Proxy({ font: '10px x', globalAlpha: 1 }, {
  get: (o, k) => {
    if (k in o) return o[k];
    if (k === 'measureText') return (txt) => ({ width: [...String(txt)].length * parseFloat(/(\d+(?:\.\d+)?)px/.exec(o.font)[1]) });
    if (k === 'fillText') return (txt, x, y) => drawn.push({ txt, x, y, px: parseFloat(/(\d+(?:\.\d+)?)px/.exec(o.font)[1]) });
    if (k === 'createLinearGradient' || k === 'createRadialGradient') return () => ({ addColorStop() {} });
    return () => {};
  },
  set: (o, k, v) => { o[k] = v; return true; },
});
const scene = { t: 3, safe: { left: 0, top: 0, w: 1920, h: 871 }, rand: () => 0.5 };
const paintWith = (helper, args) => {
  let opts, fn; drawn.length = 0;
  helper({ ...scene, draw: (o, f) => { opts = o; fn = f; } }, ...args);
  fn(mctx, { local: 3 });
  return opts;
};
for (const [name, helper, args] of [
  ['neonCard', neonCard, [[960, 400], { title: '분기 보고서', label: '회의록' }]],
  ['appWindow', appWindow, [[960, 400], { title: 'Claude Code', type: '> 설명 영상 만들어줘' }]],
  ['layers', layers, [[960, 400], { items: [{ label: 'Explainroo', sub: '화면' }, { label: 'ffmpeg' }] }]],
  ['headline', headline, [[960, 200], '쓰는 속도 » 읽는 속도']],
  ['bubble', bubble, [[960, 200], '이 글자도 읽어 줘요']],
]) {
  const o = paintWith(helper, args);
  check(o.box && o.box.w > 0 && o.box.h > 0, `${name} declares a box for check`, JSON.stringify(o.box));
}
const longTitle = '아주아주 긴 제목이 들어간 카드입니다 정말로 길어요';
const inside = (d, maxW) => [...d.txt].length * d.px <= maxW + 1;
paintWith(neonCard, [[960, 400], { w: 300, title: longTitle, label: longTitle }]);
check(drawn.length === 2 && inside(drawn[0], 300 * 0.84) && inside(drawn[1], 300 * 1.4) && drawn[0].txt.endsWith('…'),
  'neonCard shrinks, then trims, a long title and label to fit', JSON.stringify(drawn));
paintWith(layers, [[960, 400], { w: 400, items: [{ label: longTitle, sub: longTitle }] }]);
check(drawn.length === 2 && drawn.every((d) => inside(d, 400 * 0.75 - 400 * 0.3 * 0.35)),
  'layers keeps labels within their column', JSON.stringify(drawn));
// A small w once stacked 캡처/주제/녹화/이야기 and their sub lines onto each other: text lines must not overlap.
paintWith(layers, [[960, 400], { w: 120, items: ['캡처', '주제', '녹화', '이야기'].map((label) => ({ label, sub: '설명' })) }]);
const rows = [...drawn].sort((a, b) => a.y - b.y);
check(rows.length === 8 && rows.every((r, i) => i === 0 || rows[i - 1].y + rows[i - 1].px / 2 <= r.y - r.px / 2 + 1),
  'layers with a small w keeps label and sub lines apart', JSON.stringify(rows.map((r) => [r.txt, Math.round(r.y), Math.round(r.px)])));
paintWith(headline, [[960, 200], '이해와 소통을 위해 영상을 활용해 보는 건 어떨까요', { maxWidth: 800 }]);
check(drawn.length >= 2 && drawn.length <= 4 && drawn.every((d) => [...d.txt].length * d.px <= 800 + 1),
  'headline wraps to two lines within maxWidth', JSON.stringify(drawn));
paintWith(bubble, [[960, 200], '짧은 말', {}]);
check(drawn.length === 1 && drawn[0].txt === '짧은 말', 'bubble keeps a short remark on one line', JSON.stringify(drawn));
// boxText: glyphs (fake font: one em wide, 0.9 em above the baseline, 0.1 below) stay inside the cell.
const cell = { o: { font: '10px x' }, out: [] };
const bctx = new Proxy(cell.o, {
  get: (o, k) => {
    if (k in o) return o[k];
    const px = () => parseFloat(/(\d+(?:\.\d+)?)px/.exec(o.font)[1]);
    if (k === 'measureText') return (txt) => ({ width: [...String(txt)].length * px(), actualBoundingBoxAscent: px() * 0.9, actualBoundingBoxDescent: px() * 0.1 });
    if (k === 'fillText') return (txt, x, y) => cell.out.push({ txt, y, px: px() });
    return () => {};
  },
  set: (o, k, v) => { o[k] = v; return true; },
});
boxText(bctx, scene, '화면 자막', [400, 100], { w: 300, h: 77, size: 67 });
const got = cell.out[0];
check(got && got.y - got.px * 0.9 >= 100 - 77 / 2 && got.y + got.px * 0.1 <= 100 + 77 / 2 && [...got.txt].length * got.px <= 300 + 1,
  'boxText keeps an oversized header inside its row', JSON.stringify(got));
console.log(failed ? `${failed} failed` : 'motion checks passed');
process.exitCode = failed ? 1 : 0;
