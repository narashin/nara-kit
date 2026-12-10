// Continuous motion for explainer scenes (Explainroo 0.6.2 scenes.js).
// Copy this file next to scenes.js and `import { ambience, flow, pulse, wave } from './motion.js';`.
// Each helper draws with s.draw and makes no entrance sound. Explainroo 0.6.2 ignores camera: false on s.draw,
// so flow, pulse and wave may draw the automatic camera toward them; place them on the scene's hero.
// Alpha is multiplied, never assigned, so Explainroo's own fade in and out still applies.
// Points are frame pixels ([x, y]); take them from s.safe like the rest of the scene.

// Drifting, twinkling particles over the whole frame. Call first in every scene so the picture never sits still.
export function ambience(s, { count = 130, rgb = '125, 211, 252', size = 1.3 } = {}) {
  s.draw({ at: -1, camera: false, sfx: false }, (ctx) => {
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

// Glowing packets travelling from one point to another, for requests, data or money moving.
export function flow(s, from, to, { at = 0, out, color = '#38bdf8', count = 4, speed = 0.7, r = 7 } = {}) {
  s.draw({ at, out, camera: false, sfx: false, enter: 'fade' }, (ctx, life) => {
    const base = ctx.globalAlpha;
    for (let k = 0; k < count; k++) {
      const p = (life.local * speed + k / count) % 1;
      ctx.globalAlpha = base * Math.sin(p * Math.PI);
      ctx.shadowColor = color;
      ctx.shadowBlur = r * 3;
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.arc(from[0] + (to[0] - from[0]) * p, from[1] + (to[1] - from[1]) * p, r, 0, Math.PI * 2);
      ctx.fill();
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
