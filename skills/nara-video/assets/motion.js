// Continuous motion for explainer scenes (Explainroo 0.6.2 scenes.js).
// Copy this file next to scenes.js and import what you use, e.g.
// `import { ambience, glow, flow, pulse, timer, figure, wave, phone, gauge, stack } from './motion.js';`.
// Material helpers (neonCard, appWindow, layers, headline, bubble) fit their text inside themselves and declare
// their box, so `check` sees them for overlaps; give them room instead of `overlap: true`.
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

// ---- Material helpers -------------------------------------------------------------------------------------------
// One look for abstract topics: glowing gradient cards, app windows, tilted layers, big glowing words and bubbles,
// distilled 2026-12-12 from a reference explainer that drew a topic with no physical objects without falling back to
// white boxes. Text is shrunk to fit, never left to overflow, and each helper declares its box for `check`.

const unit = (s) => (s.safe ? Math.min(s.safe.w, s.safe.h) / 100 : 10);
// Width estimate for laying out before a canvas exists (box for `check`); Hangul is about a full em wide.
const guessWidth = (text, px) => [...String(text)].reduce((sum, ch) =>
  sum + px * (/[ᄀ-ᇿ㄰-㆏가-힣]/.test(ch) ? 0.95 : /[A-Z0-9%@#&]/.test(ch) ? 0.64 : ch === ' ' ? 0.3 : 0.52), 0);

// Trims text with an ellipsis until it fits maxW at the current font.
function clip(ctx, text, maxW) {
  let out = String(text);
  while (out.length > 1 && ctx.measureText(out).width > maxW) out = `${[...out].slice(0, -2).join('')}…`;
  return out;
}

// Shrinks px until text fits maxW on one line, down to 55% so it stays readable, then trims the rest.
// Leaves ctx.font set; returns { size, text } to draw.
function fitText(ctx, s, text, px, maxW, weight = 700) {
  let size = px;
  ctx.font = font(s, size, weight);
  while (size > px * 0.55 && ctx.measureText(text).width > maxW) {
    size *= 0.94;
    ctx.font = font(s, size, weight);
  }
  return { size, text: clip(ctx, text, maxW) };
}

// Text inside a shape you draw with s.draw (a table cell, a sign): `check` cannot see it, so it is fitted here.
// Caps the size at 60% of h, shrinks to w, and centers on the measured glyphs ('middle' sits Hangul high).
export function boxText(ctx, s, text, center, { w, h, size, color = '#e2e8f0', weight = 700 } = {}) {
  const fit = fitText(ctx, s, text, Math.min(size ?? h, h * 0.6), w, weight);
  const m = ctx.measureText(fit.text);
  ctx.fillStyle = color; ctx.textAlign = 'center'; ctx.textBaseline = 'alphabetic';
  ctx.fillText(fit.text, center[0], center[1] + ((m.actualBoundingBoxAscent ?? fit.size * 0.8) - (m.actualBoundingBoxDescent ?? 0)) / 2);
  return fit.size;
}

// Greedy word wrap into at most maxLines lines, shrinking the size until it fits; returns { size, lines }.
function wrapText(ctx, s, text, px, maxW, maxLines = 2, weight = 800) {
  const words = String(text).split(/\s+/).filter(Boolean);
  for (let size = px; ; size *= 0.94) {
    ctx.font = font(s, size, weight);
    const lines = [];
    for (const word of words) {
      const next = lines.length ? `${lines[lines.length - 1]} ${word}` : word;
      if (lines.length && ctx.measureText(next).width <= maxW) lines[lines.length - 1] = next;
      else lines.push(word);
    }
    const widest = Math.max(...lines.map((l) => ctx.measureText(l).width));
    if (lines.length <= maxLines && widest <= maxW) return { size, lines };
    if (size < px * 0.4) return { size, lines: [...lines.slice(0, maxLines - 1), lines.slice(maxLines - 1).join(' ')].map((l) => clip(ctx, l, maxW)) };
  }
}

const pop = (s, at, dur = 0.35) => 0.86 + 0.14 * ease((s.t - at) / dur);

// A glowing gradient card with a small picture of its content (glyph: 'bars' | 'lines' | 'pie' | 'trend' | 'none'),
// an optional title inside and a label under it. For documents, reports, slides, screens: things, not system boxes.
export function neonCard(s, center, { at = 0, out, w, h, color = '#38bdf8', color2 = '#818cf8', glyph = 'lines', title = '', label = '', labelColor = '#e2e8f0' } = {}) {
  const u = unit(s);
  w = w ?? u * 34; h = h ?? w * 0.62;
  const labelPx = Math.max(u * 6, h * 0.2);
  const tall = h + (label ? labelPx * 1.5 : 0);
  s.draw({ at, out, camera: false, sfx: false, enter: 'fade', box: { x: center[0], y: center[1] - h / 2 + tall / 2, w: Math.max(w, label ? Math.min(guessWidth(label, labelPx), w * 1.4) : 0), h: tall } }, (ctx) => {
    const k = pop(s, at);
    ctx.save(); ctx.translate(center[0], center[1]); ctx.scale(k, k);
    const x = -w / 2, y = -h / 2, r = h * 0.12;
    const g = ctx.createLinearGradient(x, y, x + w, y + h);
    g.addColorStop(0, color); g.addColorStop(1, color2);
    ctx.shadowColor = color; ctx.shadowBlur = h * 0.28;
    ctx.fillStyle = g; rounded(ctx, x, y, w, h, r); ctx.fill();
    ctx.shadowBlur = 0;
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.55)'; ctx.lineWidth = Math.max(2, h * 0.02); ctx.stroke();
    ctx.fillStyle = 'rgba(255, 255, 255, 0.92)'; ctx.strokeStyle = 'rgba(255, 255, 255, 0.92)';
    const gx = x + w * 0.12, gw = w * 0.76, gy = y + h * 0.18, gh = (title ? h * 0.42 : h * 0.64);
    rounded(ctx, gx, gy - h * 0.04, gw * 0.4, h * 0.05, h * 0.025); ctx.fill();
    if (glyph === 'bars') {
      [0.45, 0.8, 0.6, 1].forEach((v, i) => ctx.fillRect(gx + i * gw * 0.24, gy + gh * (1 - v), gw * 0.14, gh * v));
    } else if (glyph === 'pie') {
      const pr = Math.min(gh, gw * 0.4) * 0.45, pc = [gx + pr, gy + gh * 0.55];
      ctx.beginPath(); ctx.arc(pc[0], pc[1], pr, 0, Math.PI * 2); ctx.globalAlpha *= 0.45; ctx.fill(); ctx.globalAlpha /= 0.45;
      ctx.beginPath(); ctx.moveTo(pc[0], pc[1]); ctx.arc(pc[0], pc[1], pr, -Math.PI / 2, Math.PI * 0.6); ctx.closePath(); ctx.fill();
      [0.35, 0.65].forEach((v) => { rounded(ctx, gx + gw * 0.5, gy + gh * v, gw * 0.45, h * 0.05, h * 0.025); ctx.fill(); });
    } else if (glyph === 'trend') {
      ctx.lineWidth = Math.max(2, h * 0.035); ctx.lineJoin = 'round'; ctx.beginPath();
      [0.9, 0.6, 0.7, 0.35, 0.45, 0.1].forEach((v, i) => (i ? ctx.lineTo : ctx.moveTo).call(ctx, gx + gw * i / 5, gy + gh * v));
      ctx.stroke();
    } else if (glyph === 'lines') {
      [0.9, 0.75, 0.85, 0.55].forEach((v, i) => { rounded(ctx, gx, gy + gh * (0.2 + i * 0.22), gw * v, h * 0.045, h * 0.022); ctx.fill(); });
    }
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    if (title) {
      const fit = fitText(ctx, s, title, h * 0.2, w * 0.84);
      ctx.fillStyle = '#ffffff'; ctx.fillText(fit.text, 0, y + h * 0.78);
    }
    ctx.restore();
    if (label) {
      const fit = fitText(ctx, s, label, labelPx, w * 1.4);
      ctx.fillStyle = labelColor; ctx.textAlign = 'center'; ctx.textBaseline = 'top';
      ctx.fillText(fit.text, center[0], center[1] + h / 2 + labelPx * 0.35);
    }
  });
  return { x: center[0], y: center[1], w, h };
}

// An app or terminal window: title bar with three dots, then text typed out at cps characters a second with a
// blinking caret (type, '\n' for new lines), or shimmering rows when there is no text. For "I opened X and typed Y".
export function appWindow(s, center, { at = 0, out, w, h, title = '', color = '#fbbf24', type = '', typeAt, cps = 14, rows = 4 } = {}) {
  const u = unit(s);
  w = w ?? u * 82; h = h ?? w * 0.56;
  const start = typeAt ?? at + 0.5;
  s.draw({ at, out, camera: false, sfx: false, enter: 'fade', box: { x: center[0], y: center[1], w, h } }, (ctx) => {
    const k = pop(s, at);
    ctx.save(); ctx.translate(center[0], center[1]); ctx.scale(k, k);
    const x = -w / 2, y = -h / 2, bar = h * 0.11;
    ctx.shadowColor = color; ctx.shadowBlur = h * 0.08;
    ctx.fillStyle = 'rgba(15, 23, 42, 0.94)'; ctx.strokeStyle = color; ctx.lineWidth = Math.max(2, h * 0.012);
    rounded(ctx, x, y, w, h, h * 0.04); ctx.fill(); ctx.stroke();
    ctx.shadowBlur = 0;
    ctx.fillStyle = 'rgba(148, 163, 184, 0.16)'; ctx.fillRect(x + 2, y + 2, w - 4, bar);
    ['#f87171', '#fbbf24', '#4ade80'].forEach((c, i) => {
      ctx.fillStyle = c; ctx.beginPath(); ctx.arc(x + bar * (0.6 + i * 0.55), y + bar / 2 + 1, bar * 0.17, 0, Math.PI * 2); ctx.fill();
    });
    if (title) {
      const fit = fitText(ctx, s, title, bar * 0.5, w * 0.6, 600);
      ctx.fillStyle = '#e2e8f0'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(fit.text, 0, y + bar / 2 + 1);
    }
    const pad = w * 0.05, top = y + bar + h * 0.08;
    if (type) {
      // body font, not monospace: monospace stacks have no Hangul and the fallback spaces syllables apart
      const all = String(type).split('\n'), longest = all.reduce((a, b) => (b.length > a.length ? b : a), '');
      const px = fitText(ctx, s, longest, h * 0.1, w - pad * 2, 500).size;
      let left = Math.max(0, Math.floor((s.t - start) * cps));
      ctx.fillStyle = '#e2e8f0'; ctx.textAlign = 'left'; ctx.textBaseline = 'top';
      let cy = top, cx = x + pad;
      for (const line of all) {
        const shown = clip(ctx, line.slice(0, left), w - pad * 2);
        ctx.fillText(shown, x + pad, cy);
        cx = x + pad + ctx.measureText(shown).width;
        if (left <= line.length) break;
        left -= line.length + 1; cy += px * 1.45;
      }
      if (Math.floor(s.t * 2) % 2 === 0) { ctx.fillStyle = color; ctx.fillRect(cx + px * 0.1, cy, px * 0.12, px * 1.1); }
    } else {
      for (let i = 0; i < rows; i++) {
        ctx.fillStyle = `rgba(148, 163, 184, ${0.18 + 0.12 * Math.sin(s.t * 3 - i * 0.8)})`;
        rounded(ctx, x + pad, top + i * h * 0.15, (w - pad * 2) * (i % 2 ? 0.6 : 0.85), h * 0.07, h * 0.03); ctx.fill();
      }
    }
    ctx.restore();
  });
  return { x: center[0], y: center[1], w, h };
}

// Tilted planes stacked like layers of a system, dropping in one every `every` seconds, each with a label (and a
// smaller sub line) to its right. items: [{ label, sub, color }], top layer first. For "X sits on Y on Z".
export function layers(s, center, { at = 0, out, every = 0.5, w, items = [] } = {}) {
  const u = unit(s);
  w = w ?? u * 46;
  const d = w * 0.3, labelPx = Math.max(u * 6.5, d * 0.28), labelW = w * 0.75;
  // The label keeps a readable floor while d shrinks with w, so the spacing must also fit label + sub line,
  // or a small w stacks the labels onto each other (2026-12-12 Codex render).
  const gap = Math.max(d * 0.95, labelPx * (items.some((it) => it.sub) ? 1.9 : 1.25));
  const total = gap * (items.length - 1) + d;
  const left = center[0] - (w + d + labelW) / 2, top = center[1] - total / 2;
  s.draw({ at, out, camera: false, sfx: false, enter: 'fade', box: { x: center[0], y: center[1], w: w + d + labelW, h: total } }, (ctx) => {
    for (let i = items.length - 1; i >= 0; i--) {
      const it = items[i], k = ease((s.t - at - i * every) / 0.45);
      if (k <= 0) continue;
      const c = it.color ?? ['#38bdf8', '#fbbf24', '#f472b6', '#4ade80'][i % 4];
      const y0 = top + i * gap - (1 - k) * gap * 0.8;
      const pts = [[left + d, y0], [left + d + w, y0], [left + w, y0 + d], [left, y0 + d]];
      const base = ctx.globalAlpha;
      ctx.globalAlpha = base * k;
      ctx.beginPath(); pts.forEach(([px, py], j) => (j ? ctx.lineTo(px, py) : ctx.moveTo(px, py))); ctx.closePath();
      ctx.globalAlpha = base * k * 0.18; ctx.fillStyle = c; ctx.fill();
      ctx.globalAlpha = base * k; ctx.strokeStyle = c; ctx.lineWidth = Math.max(2, d * 0.04);
      ctx.shadowColor = c; ctx.shadowBlur = d * 0.25; ctx.stroke(); ctx.shadowBlur = 0;
      const lx = left + d + w + d * 0.35, ly = y0 + d * 0.3;
      ctx.strokeStyle = c; ctx.lineWidth = Math.max(1, d * 0.02);
      ctx.beginPath(); ctx.moveTo(left + d + w * 0.92, y0 + d * 0.15); ctx.lineTo(lx - d * 0.1, ly); ctx.stroke();
      ctx.fillStyle = c; ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
      const main = fitText(ctx, s, it.label ?? '', labelPx, labelW - d * 0.35, 800);
      ctx.fillText(main.text, lx, ly);
      if (it.sub) {
        ctx.fillText(fitText(ctx, s, it.sub, main.size * 0.55, labelW - d * 0.35, 600).text, lx, ly + main.size * 0.85);
      }
      ctx.globalAlpha = base;
    }
  });
  return { x: center[0], y: center[1], w: w + d + labelW, h: total };
}

// A big glowing line of words, the one thing the scene says, wrapped to at most two lines and shrunk to fit.
// Use it for the scene's claim ("쓰는 속도 » 읽는 속도"), not for sentences the caption already shows.
export function headline(s, text, center, { at = 0, out, size, color = '#67e8f9', maxWidth } = {}) {
  const u = unit(s);
  size = size ?? u * 11; maxWidth = maxWidth ?? (s.safe ? s.safe.w * 0.84 : size * 12);
  const lines = Math.min(2, Math.ceil(guessWidth(text, size) / maxWidth));
  s.draw({ at, out, camera: false, sfx: false, enter: 'fade', box: { x: center[0], y: center[1], w: Math.min(maxWidth, guessWidth(text, size)), h: size * 1.25 * lines } }, (ctx) => {
    const fit = wrapText(ctx, s, text, size, maxWidth);
    const k = pop(s, at, 0.4);
    ctx.save(); ctx.translate(center[0], center[1]); ctx.scale(k, k);
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    fit.lines.forEach((line, i) => {
      const y = (i - (fit.lines.length - 1) / 2) * fit.size * 1.2;
      ctx.shadowColor = color; ctx.shadowBlur = fit.size * 0.45; ctx.fillStyle = color; ctx.fillText(line, 0, y);
      ctx.shadowBlur = 0; ctx.fillStyle = '#f0fdff'; ctx.globalAlpha *= 0.55; ctx.fillText(line, 0, y); ctx.globalAlpha /= 0.55;
    });
    ctx.restore();
  });
}

// A speech or thought bubble sized to its text, its short tail leaning toward `toward` ([x, y]) or straight down.
// For what someone says or thinks, and for side remarks; keep it under eight words.
export function bubble(s, center, text, { at = 0, out, color = '#fde047', ink = '#1e1b4b', size, maxWidth, toward } = {}) {
  const u = unit(s);
  size = size ?? u * 6.5; maxWidth = maxWidth ?? u * 62;
  const w = Math.min(maxWidth, guessWidth(text, size)) + size * 1.4, h = size * 2;
  s.draw({ at, out, camera: false, sfx: false, enter: 'fade', box: { x: center[0], y: center[1], w, h: h * Math.min(2, Math.ceil(guessWidth(text, size) / maxWidth)) } }, (ctx) => {
    const fit = wrapText(ctx, s, text, size, maxWidth, 2, 800);
    const tw = Math.max(...fit.lines.map((l) => ctx.measureText(l).width)) + fit.size * 1.4;
    const th = fit.lines.length * fit.size * 1.25 + fit.size * 0.8;
    const k = pop(s, at, 0.3);
    ctx.save(); ctx.translate(center[0], center[1]); ctx.scale(k, k);
    const lean = toward ? Math.sign(toward[0] - center[0]) : 0;
    const bx = lean * tw * 0.25;
    ctx.shadowColor = color; ctx.shadowBlur = fit.size * 0.6; ctx.fillStyle = color;
    rounded(ctx, -tw / 2, -th / 2, tw, th, th * 0.35); ctx.fill();
    ctx.beginPath(); ctx.moveTo(bx - fit.size * 0.4, th / 2 - 1); ctx.lineTo(bx + fit.size * 0.4, th / 2 - 1);
    ctx.lineTo(bx + lean * fit.size * 0.8, th / 2 + fit.size * 0.8); ctx.closePath(); ctx.fill();
    ctx.shadowBlur = 0; ctx.fillStyle = ink; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    fit.lines.forEach((line, i) => ctx.fillText(line, 0, (i - (fit.lines.length - 1) / 2) * fit.size * 1.25));
    ctx.restore();
  });
}
