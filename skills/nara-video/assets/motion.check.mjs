// Checks for motion.js figure() against a recorded fake canvas: `node motion.check.mjs` (exit 1 on failure).
import { ambience, figure } from './motion.js';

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
frame({ size: 143, label: '지민', steps: [{ at: 0, pose: 'walk', dx: 100, dur: 1 }] }, 0.5);
check(texts.length === 1 && texts[0][0] === '지민' && texts[0][1] === 150 && texts[0][2] < 500 - 45 - 82 - 16,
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
console.log(failed ? `${failed} failed` : 'motion checks passed');
process.exitCode = failed ? 1 : 0;
