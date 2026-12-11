// Checks for motion.js figure() against a recorded fake canvas: `node motion.check.mjs` (exit 1 on failure).
import { ambience, figure, gauge, phone, stack } from './motion.js';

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
console.log(failed ? `${failed} failed` : 'motion checks passed');
process.exitCode = failed ? 1 : 0;
