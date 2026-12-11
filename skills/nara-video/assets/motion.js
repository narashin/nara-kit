// Continuous motion for explainer scenes (Explainroo 0.6.2 scenes.js).
// Copy this file next to scenes.js and import what you use, e.g.
// `import { ambience, glow, flow, pulse, timer, figure, wave, phone, gauge, stack } from './motion.js';`.
// Each helper draws with s.draw and makes no entrance sound. Explainroo 0.6.2 ignores camera: false on s.draw,
// so flow, pulse and wave may draw the automatic camera toward them; place them on the scene's hero.
// Alpha is multiplied, never assigned, so Explainroo's own fade in and out still applies.
// Points are frame pixels ([x, y]); take them from s.safe like the rest of the scene.
// After changing a helper, run `node motion.check.mjs` next to this file.

// Drifting, twinkling particles over the whole frame. Call first in every scene so the picture never sits still.
// wash tints the whole frame per scene and grid adds a moving floor, so scenes stop sharing one backdrop.
export function ambience(s, { count = 130, rgb = '125, 211, 252', size = 1.3, wash, grid = false } = {}) {
  s.draw({ at: -1, camera: false, sfx: false }, (ctx) => {
    if (wash) {
      for (const [fx, fy, ph] of [[0.15, 0.2, 0], [0.85, 0.8, 2]]) {
        const cx = s.W * (fx + 0.05 * Math.sin(s.t * 0.4 + ph)), cy = s.H * (fy + 0.05 * Math.cos(s.t * 0.3 + ph));
        const g = ctx.createRadialGradient(cx, cy, 0, cx, cy, s.W * 0.6);
        g.addColorStop(0, `rgba(${wash}, 0.22)`);
        g.addColorStop(1, `rgba(${wash}, 0)`);
        ctx.fillStyle = g;
        ctx.fillRect(0, 0, s.W, s.H);
      }
    }
    if (grid) {
      const horizon = s.H * 0.62, vx = s.W / 2, base = ctx.globalAlpha;
      ctx.strokeStyle = `rgba(${wash || rgb}, 0.18)`;
      ctx.lineWidth = 1.5;
      for (let k = -12; k <= 12; k++) {
        ctx.beginPath(); ctx.moveTo(vx + k * s.W * 0.02, horizon); ctx.lineTo(vx + k * s.W * 0.16, s.H); ctx.stroke();
      }
      for (let j = 0; j < 8; j++) {
        const z = ((j + (s.t * 0.5) % 1) / 8) ** 2, y = horizon + (s.H - horizon) * z;
        ctx.globalAlpha = base * Math.min(1, z * 4);
        ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(s.W, y); ctx.stroke();
      }
      ctx.globalAlpha = base;
    }
    for (let i = 0; i < count; i++) {
      const speed = 10 + 25 * s.rand(i + 300);
      const x = (s.rand(i) * s.W + s.t * speed) % s.W;
      const y = (((s.rand(i + 100) * s.H - s.t * speed * 0.6) % s.H) + s.H) % s.H;
      const alpha = 0.2 + 0.5 * (0.5 + 0.5 * Math.sin(s.t * (1 + 2 * s.rand(i + 200)) + i));
      ctx.fillStyle = `rgba(${rgb}, ${alpha})`;
      ctx.beginPath();
      ctx.arc(x, y, size * (1.5 + 3 * s.rand(i + 500)), 0, Math.PI * 2);
      ctx.fill();
    }
  });
}

// A soft pool of light that slowly breathes, behind the hero of a scene. Gives depth to a flat dark background.
export function glow(s, center, { at = -1, out, color = '56, 189, 248', r = 420, strength = 0.28 } = {}) {
  s.draw({ at, out, camera: false, sfx: false, enter: 'fade' }, (ctx) => {
    const k = strength * (0.85 + 0.15 * Math.sin(s.t * 1.3));
    const g = ctx.createRadialGradient(center[0], center[1], 0, center[0], center[1], r);
    g.addColorStop(0, `rgba(${color}, ${k})`);
    g.addColorStop(1, `rgba(${color}, 0)`);
    ctx.fillStyle = g;
    ctx.fillRect(center[0] - r, center[1] - r, r * 2, r * 2);
  });
}

// Glowing packets travelling from one point to another, for requests, data or money moving.
// bounce: true sends them most of the way and back in red, for a call that fails.
export function flow(s, from, to, { at = 0, out, color = '#38bdf8', count = 4, speed = 0.7, r = 7, bounce = false } = {}) {
  s.draw({ at, out, camera: false, sfx: false, enter: 'fade' }, (ctx, life) => {
    const base = ctx.globalAlpha;
    for (let k = 0; k < count; k++) {
      const q = (life.local * speed + k / count) % 1;
      const back = bounce && q > 0.5;
      const p = bounce ? (back ? (1 - q) * 1.6 : q * 1.6) : q;
      ctx.globalAlpha = base * (bounce ? Math.min(1, 4 * Math.min(q, 1 - q)) : Math.sin(q * Math.PI));
      ctx.shadowColor = back ? '#f87171' : color;
      ctx.shadowBlur = r * 3;
      ctx.fillStyle = back ? '#f87171' : color;
      ctx.beginPath();
      ctx.arc(from[0] + (to[0] - from[0]) * p, from[1] + (to[1] - from[1]) * p, r, 0, Math.PI * 2);
      ctx.fill();
    }
  });
}

// A ring that fills over `seconds`, for waiting, timeouts and back-off delays. Starts at `at`.
export function timer(s, center, { at = 0, out, seconds = 1, r = 60, color = '#22d3ee', width = 10 } = {}) {
  s.draw({ at, out, camera: false, sfx: false, enter: 'fade' }, (ctx, life) => {
    const p = Math.min(1, life.local / seconds);
    ctx.lineWidth = width;
    ctx.lineCap = 'round';
    ctx.strokeStyle = 'rgba(148, 163, 184, 0.25)';
    ctx.beginPath();
    ctx.arc(center[0], center[1], r, 0, Math.PI * 2);
    ctx.stroke();
    ctx.strokeStyle = color;
    ctx.shadowColor = color;
    ctx.shadowBlur = width * 2;
    ctx.beginPath();
    ctx.arc(center[0], center[1], r, -Math.PI / 2, -Math.PI / 2 + p * Math.PI * 2);
    ctx.stroke();
  });
}

// A glowing stick figure, for the person the story is about. One figure, one call: change its pose with steps,
// never with a second figure, or both show while one fades. steps: [{ at, pose, dx, dur, face }] in scene seconds;
// pose is stand | walk | cheer | sad | point | think, dx moves it over dur seconds (walk), face is 1 (right) or -1 (left).
// pos is where the feet touch the ground; size is the whole height, head to feet.
export function figure(s, pos, { at = 0, out, size = 220, color = '#e2e8f0', steps = [], label } = {}) {
  const plan = steps.length ? [...steps].sort((a, b) => a.at - b.at) : [{ at: 0, pose: 'stand' }];
  s.draw({ at, out, camera: false, sfx: false, enter: 'fade' }, (ctx) => {
    const now = s.t, u = size / 143;
    let x = pos[0], step = { ...plan[0], dx: 0 };
    for (const st of plan) {
      if (st.at > now) break;
      step = st;
      const dur = st.dur ?? 1;
      x += (st.dx || 0) * (dur > 0 ? Math.min(1, (now - st.at) / dur) : 1);
    }
    const pose = step.pose || 'stand', face = step.face || 1, t = now - step.at;
    const moving = pose === 'walk' && t >= 0 && t < (step.dur ?? 1);
    const y = pos[1] - 45 * u - (pose === 'cheer' ? Math.abs(Math.sin(t * 6)) * 10 * u : 0);
    const swing = moving ? Math.sin(t * 9) * 0.5 : 0;
    ctx.strokeStyle = color;
    ctx.lineWidth = 7 * u;
    ctx.lineCap = 'round';
    ctx.shadowColor = color;
    ctx.shadowBlur = 12 * u;
    const neck = [x, y - 60 * u], hip = [x, y], head = pose === 'sad' ? [x + 8 * u * face, y - 76 * u] : [x, y - 82 * u];
    const line = (p1, p2) => { ctx.beginPath(); ctx.moveTo(p1[0], p1[1]); ctx.lineTo(p2[0], p2[1]); ctx.stroke(); };
    const limb = (from, len, ang) => line(from, [from[0] + Math.sin(ang) * len * face, from[1] + Math.cos(ang) * len]);
    ctx.beginPath();
    ctx.arc(head[0], head[1], 16 * u, 0, Math.PI * 2);
    ctx.stroke();
    line(neck, hip);
    limb(hip, 48 * u, 0.35 + swing);
    limb(hip, 48 * u, -0.35 - swing);
    const arms = {
      stand: [0.5, -0.5], walk: [0.4 - swing, -0.4 + swing], sad: [0.15, -0.15],
      cheer: [2.6 + Math.sin(t * 6) * 0.2, -2.6 - Math.sin(t * 6) * 0.2], point: [1.57, -0.5], think: [2.3, -0.4],
    }[pose] || [0.5, -0.5];
    limb(neck, 44 * u, arms[0]);
    limb(neck, 44 * u, arms[1]);
    if (label) {
      // A name tag that walks with the figure makes the same person recognisable across scenes.
      ctx.shadowBlur = 0;
      ctx.fillStyle = color;
      const tag = Math.max(size * 0.2, s.safe ? Math.min(s.safe.w, s.safe.h) * 0.06 : 0);
      ctx.font = `700 ${Math.round(tag)}px "${s.theme?.fonts?.body?.family ?? 'sans-serif'}", sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'bottom';
      ctx.fillText(label, x, head[1] - (pose === 'think' ? 64 : 24) * u);
    }
    if (pose === 'think') {
      ctx.shadowBlur = 0;
      ctx.fillStyle = color;
      for (let k = 0; k < 3; k++) {
        if ((t * 2) % 3 < k) continue;
        ctx.beginPath();
        ctx.arc(x + (30 + k * 18) * u * face, y - (100 + k * 16) * u, (4 + k * 2) * u, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  });
}

// Rings that keep expanding from a point, to keep the eye on the hero element of a scene.
export function pulse(s, center, { at = 0, out, color = '#22d3ee', r = 120, period = 1.4 } = {}) {
  s.draw({ at, out, camera: false, sfx: false }, (ctx, life) => {
    const base = ctx.globalAlpha;
    for (let k = 0; k < 2; k++) {
      const p = (life.local / period + k / 2) % 1;
      ctx.strokeStyle = color;
      ctx.globalAlpha = base * (1 - p);
      ctx.lineWidth = 4 * (1 - p) + 1;
      ctx.beginPath();
      ctx.arc(center[0], center[1], r * (0.6 + 0.8 * p), 0, Math.PI * 2);
      ctx.stroke();
    }
  });
}

// A moving sound-wave bar, for a voice, a signal or anything "live".
export function wave(s, center, { at = 0, out, w = 600, h = 80, bars = 48, color = '#f472b6' } = {}) {
  s.draw({ at, out, camera: false, sfx: false, enter: 'fade' }, (ctx, life) => {
    const bw = w / bars;
    ctx.fillStyle = color;
    for (let i = 0; i < bars; i++) {
      const e = Math.abs(Math.sin(life.local * 6 + i * 0.6) * Math.sin(life.local * 2.3 + i * 0.27));
      const bh = 6 + h * e * (0.4 + 0.6 * Math.sin((Math.PI * i) / bars));
      ctx.fillRect(center[0] - w / 2 + i * bw + bw * 0.2, center[1] - bh / 2, bw * 0.6, bh);
    }
  });
}

const ease = (k) => 1 - (1 - Math.min(1, Math.max(0, k))) ** 3;
const font = (s, px, weight = 700) => `${weight} ${Math.round(px)}px "${s.theme?.fonts?.body?.family ?? 'sans-serif'}", sans-serif`;
function rounded(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
}

// A phone whose screen shows a title, shimmering rows and a button; at press the button sinks, then shows result ('fail' | 'ok').
export function phone(s, center, { at = 0, out, h = 420, color = '#818cf8', title = '', button = '', press, result } = {}) {
  s.draw({ at, out, camera: false, sfx: false, enter: 'fade' }, (ctx) => {
    const w = h * 0.5, x = center[0] - w / 2, y = center[1] - h / 2, t = s.t - at;
    ctx.shadowColor = color; ctx.shadowBlur = h * 0.06;
    ctx.strokeStyle = color; ctx.lineWidth = h * 0.014;
    ctx.fillStyle = 'rgba(15, 23, 42, 0.85)';
    rounded(ctx, x, y, w, h, w * 0.14); ctx.fill(); ctx.stroke();
    ctx.shadowBlur = 0;
    ctx.fillStyle = color; rounded(ctx, center[0] - w * 0.15, y + h * 0.03, w * 0.3, h * 0.025, h * 0.012); ctx.fill();
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillStyle = '#e2e8f0'; ctx.font = font(s, h * 0.055); ctx.fillText(title, center[0], y + h * 0.14);
    for (let i = 0; i < 4; i++) {
      ctx.fillStyle = `rgba(148, 163, 184, ${0.18 + 0.12 * Math.sin(t * 3 - i * 0.8)})`;
      rounded(ctx, x + w * 0.12, y + h * (0.24 + i * 0.09), w * (i % 2 ? 0.56 : 0.76), h * 0.045, h * 0.02); ctx.fill();
    }
    if (!button) return;
    const pt = press == null ? -1 : s.t - press, sink = pt >= 0 && pt < 0.3 ? 0.92 : 1;
    const bw = w * 0.76 * sink, bh = h * 0.1 * sink, by = y + h * 0.78;
    const state = pt >= 0.6 ? result : null;
    const fill = state === 'fail' ? '#f87171' : state === 'ok' ? '#4ade80' : color;
    ctx.shadowColor = fill; ctx.shadowBlur = h * 0.04; ctx.fillStyle = fill;
    rounded(ctx, center[0] - bw / 2, by - bh / 2, bw, bh, bh * 0.3); ctx.fill(); ctx.shadowBlur = 0;
    ctx.fillStyle = '#0f172a'; ctx.font = font(s, h * 0.05);
    ctx.fillText(state === 'fail' ? '결제 실패' : state === 'ok' ? '결제 완료' : button, center[0], by);
  });
}

// A half-dial whose needle sweeps from `from` to `to` over dur seconds, with the value written under it.
export function gauge(s, center, { at = 0, out, r = 160, from = 0, to = 100, min = 0, max = 100, dur = 1.6, color = '#4ade80', suffix = '', decimals = 0 } = {}) {
  s.draw({ at, out, camera: false, sfx: false, enter: 'fade' }, (ctx) => {
    const v = from + (to - from) * (dur > 0 ? ease((s.t - at) / dur) : 1), k = max > min ? (v - min) / (max - min) : 1;
    const a0 = Math.PI, a = a0 + Math.PI * Math.min(1, Math.max(0, k));
    ctx.lineCap = 'round'; ctx.lineWidth = r * 0.12;
    ctx.strokeStyle = 'rgba(148, 163, 184, 0.25)'; ctx.beginPath(); ctx.arc(center[0], center[1], r, a0, 2 * Math.PI); ctx.stroke();
    ctx.strokeStyle = color; ctx.shadowColor = color; ctx.shadowBlur = r * 0.15;
    ctx.beginPath(); ctx.arc(center[0], center[1], r, a0, a); ctx.stroke();
    ctx.lineWidth = r * 0.03;
    for (let i = 0; i <= 10; i++) {
      const ta = a0 + Math.PI * i / 10;
      ctx.beginPath(); ctx.moveTo(center[0] + Math.cos(ta) * r * 0.78, center[1] + Math.sin(ta) * r * 0.78);
      ctx.lineTo(center[0] + Math.cos(ta) * r * 0.7, center[1] + Math.sin(ta) * r * 0.7); ctx.stroke();
    }
    ctx.lineWidth = r * 0.05; ctx.strokeStyle = '#e2e8f0'; ctx.shadowColor = '#e2e8f0';
    ctx.beginPath(); ctx.moveTo(center[0], center[1]); ctx.lineTo(center[0] + Math.cos(a) * r * 0.85, center[1] + Math.sin(a) * r * 0.85); ctx.stroke();
    ctx.shadowBlur = 0; ctx.fillStyle = color; ctx.textAlign = 'center'; ctx.textBaseline = 'top';
    ctx.font = font(s, r * 0.42); ctx.fillText(`${v.toFixed(decimals)}${suffix}`, center[0], center[1] + r * 0.12);
  });
}

// Receipts that drop one by one onto a pile; count of them, one every `every` seconds.
export function stack(s, base, { at = 0, out, count = 10, every = 0.12, w = 120, color = '#4ade80' } = {}) {
  s.draw({ at, out, camera: false, sfx: false, enter: 'fade' }, (ctx) => {
    const h = w * 0.32, t = s.t - at;
    for (let i = 0; i < count; i++) {
      const k = ease((t - i * every) / 0.35);
      if (k <= 0) break;
      const y = base[1] - i * h * 0.38 - (1 - k) * w * 1.2, tilt = (s.rand(i + 900) - 0.5) * 0.12;
      ctx.save(); ctx.translate(base[0] + (s.rand(i + 950) - 0.5) * w * 0.08, y); ctx.rotate(tilt);
      ctx.globalAlpha *= k;
      ctx.fillStyle = 'rgba(15, 23, 42, 0.9)'; ctx.strokeStyle = color; ctx.lineWidth = w * 0.025;
      ctx.shadowColor = color; ctx.shadowBlur = w * 0.08;
      rounded(ctx, -w / 2, -h / 2, w, h, h * 0.2); ctx.fill(); ctx.stroke(); ctx.shadowBlur = 0;
      ctx.fillStyle = color;
      ctx.fillRect(-w * 0.38, -h * 0.12, w * 0.45, h * 0.12); ctx.fillRect(-w * 0.38, h * 0.1, w * 0.3, h * 0.1);
      ctx.fillRect(w * 0.2, -h * 0.12, w * 0.18, h * 0.32);
      ctx.restore();
    }
  });
}
