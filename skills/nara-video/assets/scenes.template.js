// Skeleton for an explainer's scenes.js: copy it, keep the structure, replace every angle-quoted placeholder and the
// pictures; scene_check.py fails while one is left. One scene = one topic, one line = one beat: fill `beat` with the
// scene's line `at` values from timeline.json, and at each beat make one thing happen on screen (something enters,
// something leaves with `out`, a mark, a number, a sound). A scene whose picture never changes reads as a slide.
import { ambience, glow, pulse, flow, neonCard, appWindow, layers, headline, bubble } from './motion.js';

function frame(s) {
  const { left, top, w, h } = s.safe;
  return { left, top, w, h, u: Math.min(w, h) / 100 };
}

// Darkens the stage between `from` and `to` seconds, for numbers and charts inside a scene that otherwise shows
// the story's place (a table, a desk). Switching inside the scene keeps the place; a new scene would lose it.
function darkStage(s, from, to) {
  const F = s.full, fade = 0.45;
  s.draw({ at: -1, camera: false, sfx: false }, (ctx) => {
    const k = Math.max(0, Math.min(1, (s.t - from) / fade, (to - s.t) / fade));
    if (k <= 0) return;
    ctx.fillStyle = `rgba(7, 10, 15, ${0.96 * k})`;
    ctx.fillRect(F.x, F.y, F.w, F.h);
  });
}

export default {
  // A scene with three beats: things appear, one of them is marked, then the claim replaces them.
  «scene_one»(s) {
    const { left, top, w, h, u } = frame(s);
    const beat = [«timeline.json 이 장면 lines[].at, 예: 0.3, 3.1, 6.0»];
    ambience(s, { wash: '99, 102, 241' });
    glow(s, [left + w * 0.5, top + h * 0.5], { color: '99, 102, 241', r: u * 40 });
    // beat 1: the picture of the first sentence. It leaves just before beat 3 so the claim has the stage.
    const a = neonCard(s, [left + w * 0.3, top + h * 0.5], { at: beat[0], glyph: 'lines', label: '«이름표»', out: beat[2] - 0.2 });
    const b = neonCard(s, [left + w * 0.7, top + h * 0.5], { at: beat[0] + 0.6, glyph: 'bars', color: '#f97316', color2: '#ec4899', label: '«이름표»', out: beat[2] - 0.2 });
    flow(s, [a.x + a.w / 2, a.y], [b.x - b.w / 2, b.y], { at: beat[0] + 1, out: beat[2] - 0.2 });
    // beat 2: mark the one that matters, with a sound
    s.annotate({ x: b.x, y: b.y, w: b.w * 1.1, h: b.h * 1.1 }, { type: 'circle', at: beat[1], out: beat[2] - 0.2 });
    s.sfx('pop', beat[1]);
    // beat 3: the scene's claim, big
    headline(s, '«이 장면의 한마디»', [left + w * 0.5, top + h * 0.45], { at: beat[2] });
    s.sfx('ding', beat[2] + 0.2);
  },

  // A scene that leaves its place for a number, then comes back: the number is drawn, not just stated.
  «scene_two»(s) {
    const { left, top, w, h, u } = frame(s);
    const beat = [«timeline.json 이 장면 lines[].at, 예: 0.3, 2.8, 6.2, 9.0»];
    ambience(s, { wash: '34, 211, 238' });
    // beat 1: someone does something in the story's place
    appWindow(s, [left + w * 0.4, top + h * 0.5], { at: beat[0], title: '«앱 이름»', type: '«입력한 글자»', out: beat[1] - 0.2 });
    bubble(s, [left + w * 0.8, top + h * 0.25], '«짧은 반응»', { at: beat[0] + 1.2, toward: [left + w * 0.6, top + h * 0.4], out: beat[1] - 0.2 });
    // beats 2-3: the stage goes dark and the number grows into its picture
    darkStage(s, beat[1] - 0.3, beat[3] - 0.2);
    const gx = left + w * 0.15, gy = top + h * 0.2, gw = w * 0.6, gh = h * 0.55;
    s.draw({ at: beat[1], out: beat[3] - 0.2, box: { x: gx + gw / 2, y: gy + gh / 2, w: gw, h: gh } }, (ctx) => {
      // «draw the number's picture: a line that settles, bars that grow, dots that fill»
      const p = Math.max(0, Math.min(1, (s.t - beat[1]) / 2.5));
      ctx.strokeStyle = 'rgba(203, 213, 225, 0.5)'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(gx, gy); ctx.lineTo(gx, gy + gh); ctx.lineTo(gx + gw, gy + gh); ctx.stroke();
      ctx.strokeStyle = '#fbbf24'; ctx.lineWidth = u * 0.6; ctx.shadowColor = '#fbbf24'; ctx.shadowBlur = u * 1.5;
      ctx.beginPath(); ctx.moveTo(gx, gy + gh); ctx.lineTo(gx + gw * p, gy + gh * (1 - 0.7 * p)); ctx.stroke();
    });
    s.number(«값», { from: «시작 값», decimals: 1, suffix: '%', x: left + w * 0.85, y: top + h * 0.4, size: u * 16, color: 'yellow', at: beat[2], dur: 1.8, out: beat[3] - 0.2 });
    pulse(s, [left + w * 0.85, top + h * 0.4], { at: beat[2] + 1.8, out: beat[3] - 0.2, color: '#fbbf24', r: u * 14 });
    // beat 4: back in the place, the next layer of the story
    layers(s, [left + w * 0.5, top + h * 0.5], { at: beat[3], every: 0.5, items: [{ label: '«위층»', sub: '«설명»' }, { label: '«아래층»' }] });
  },
};
