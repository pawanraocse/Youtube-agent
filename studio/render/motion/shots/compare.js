// compare: two sides side by side (stacked in 9:16), each with its heading and up to four points.
if (P.title) el("div", "h2 fit", P.title);
const pair = el("div", null, null);
pair.style.cssText = "display:flex;gap:48px;width:100%;flex-direction:" + (TALL ? "column" : "row");
[[P.left_title, P.left], [P.right_title, P.right]].forEach(([head, lines], k) => {
  const col = el("div", null, null, pair);
  col.style.cssText = "flex:1;display:flex;flex-direction:column;gap:20px;padding:36px;border-radius:24px;border:6px solid " + (k ? S.accent : S.text);
  el("div", "h2 fit" + (k ? " accent" : ""), head, col);
  lines.forEach((l) => el("div", "body fit", l, col));
  tl.fromTo(col, {opacity:0, y:50}, {opacity:1, y:0, duration:ENTER, ease:EASE}, 0.3 + k * 0.7);
});
