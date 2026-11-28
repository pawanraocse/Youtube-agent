// EP02 cutaway kit: one look for every drawn page (channels/autotest/STYLE.md).
// Deterministic: a frame depends on (t, params) only. No randomness, no clock, no network.
// Flat sand ground, teal and charcoal ink, slate gridlines, brass accents; red only for the
// one number a page is about. One typeface at two sizes. Nothing is drawn below y = 650, so
// the burned captions (band top near y = 690 at 1080p) never cover a label.
(function () {
  "use strict";
  const W = 1920, H = 1080;
  const C = { sand: "#E9DFC8", teal: "#1F5E66", char: "#2B3136", slate: "#7D8B96",
              grid: "#D3C7AC", brass: "#A9844B", red: "#B5372E" };
  const BIG = 56, SMALL = 30, FONT = "'DejaVu Sans', sans-serif";
  let ctx = null;

  function canvas() {
    if (ctx) return ctx;
    document.body.style.margin = "0";
    document.body.style.background = C.sand;
    const el = document.createElement("canvas");
    el.width = W; el.height = H;
    document.body.appendChild(el);
    ctx = el.getContext("2d");
    return ctx;
  }
  const clamp = (x) => Math.max(0, Math.min(1, x));
  // Ease out over 0.6 s from `start`: lines draw on and labels fade in, nothing bounces.
  const ease = (t, start, dur) => { const x = clamp((t - start) / (dur || 0.6)); return 1 - Math.pow(1 - x, 3); };
  // Start time of item i of n so that the last one finishes by `end` seconds.
  const at = (i, n, end) => (n > 1 ? Math.max(0, (end - 0.6)) * i / (n - 1) : 0);

  // Clear, then a slow horizontal drift so no frame is ever held still (freeze check).
  function begin(t, p) {
    const g = canvas();
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.globalAlpha = 1;
    g.fillStyle = C.sand;
    g.fillRect(0, 0, W, H);
    g.setTransform(1, 0, 0, 1, 16 - 5 * t, 0);
    if (p && p.title) text(p.title, 120, 150, { size: BIG, color: C.char, alpha: ease(t, 0, 0.5) });
    if (p && p.source) text(p.source, 1800, 72, { size: SMALL, color: C.slate, align: "right", alpha: ease(t, 0, 0.5) });
    return g;
  }
  function text(s, x, y, o) {
    o = o || {};
    const g = canvas();
    g.save();
    g.globalAlpha = o.alpha === undefined ? 1 : o.alpha;
    g.fillStyle = o.color || C.char;
    g.font = (o.bold ? "bold " : "") + (o.size || SMALL) + "px " + FONT;
    g.textAlign = o.align || "left";
    g.textBaseline = o.base || "alphabetic";
    g.fillText(s, x, y);
    g.restore();
  }
  function wrap(s, maxw, size) {
    const g = canvas();
    g.save();
    g.font = size + "px " + FONT;
    const out = [];
    let line = "";
    for (const w of String(s).split(" ")) {
      const next = line ? line + " " + w : w;
      if (g.measureText(next).width > maxw && line) { out.push(line); line = w; } else { line = next; }
    }
    if (line) out.push(line);
    g.restore();
    return out;
  }
  // A polyline drawn on to fraction q of its length.
  function stroke(points, q, o) {
    o = o || {};
    const g = canvas();
    if (q <= 0 || points.length < 2) return;
    const seg = [];
    let total = 0;
    for (let i = 1; i < points.length; i++) {
      const d = Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]);
      seg.push(d); total += d;
    }
    let left = total * clamp(q);
    g.save();
    g.strokeStyle = o.color || C.teal;
    g.lineWidth = o.width || 6;
    g.lineCap = "round"; g.lineJoin = "round";
    g.globalAlpha = o.alpha === undefined ? 1 : o.alpha;
    if (o.dash) g.setLineDash(o.dash);
    g.beginPath();
    g.moveTo(points[0][0], points[0][1]);
    for (let i = 1; i < points.length && left > 0; i++) {
      const f = Math.min(1, left / seg[i - 1]);
      g.lineTo(points[i - 1][0] + (points[i][0] - points[i - 1][0]) * f,
               points[i - 1][1] + (points[i][1] - points[i - 1][1]) * f);
      left -= seg[i - 1];
    }
    g.stroke();
    g.restore();
  }
  function rect(x, y, w, h, color, alpha) {
    const g = canvas();
    g.save();
    g.globalAlpha = alpha === undefined ? 1 : alpha;
    g.fillStyle = color;
    g.fillRect(Math.min(x, x + w), y, Math.abs(w), h);
    g.restore();
  }
  function dot(x, y, r, color, alpha) {
    const g = canvas();
    g.save();
    g.globalAlpha = alpha === undefined ? 1 : alpha;
    g.fillStyle = color;
    g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill();
    g.restore();
  }
  // An arrowhead at (x, y) pointing along angle a (radians).
  function head(x, y, a, size, color, alpha) {
    const g = canvas();
    g.save();
    g.globalAlpha = alpha === undefined ? 1 : alpha;
    g.fillStyle = color;
    g.translate(x, y); g.rotate(a);
    g.beginPath(); g.moveTo(0, 0); g.lineTo(-size, -size * 0.55); g.lineTo(-size, size * 0.55); g.closePath(); g.fill();
    g.restore();
  }
  // A small side-on hull, the one ship glyph every page uses.
  function ship(x, y, a, color, alpha) {
    const g = canvas();
    g.save();
    g.globalAlpha = alpha === undefined ? 1 : alpha;
    g.translate(x, y); g.rotate(a || 0);
    g.fillStyle = color || C.teal;
    g.beginPath();
    g.moveTo(-30, -6); g.lineTo(24, -6); g.lineTo(32, 0); g.lineTo(24, 8); g.lineTo(-28, 8); g.closePath();
    g.fill();
    g.fillRect(-24, -16, 40, 10);
    g.restore();
  }
  window.K = { W, H, C, BIG, SMALL, clamp, ease, at, begin, text, wrap, stroke, rect, dot, head, ship };
})();
