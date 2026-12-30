// list: a heading and two to six points, each sliding in with its number in the accent colour.
el("div", "h2 fit accent", P.title);
const ul = el("div", null, null); ul.style.cssText = "display:flex;flex-direction:column;gap:28px;align-items:flex-start;max-width:100%";
const step = Math.min(0.8, (D - 1.0) / P.items.length);
P.items.forEach((item, i) => {
  const row = el("div", "body fit", null, ul); row.style.textAlign = "left"; row.style.opacity = 0;
  el("span", "accent", (i + 1) + ".  ", row); el("span", null, item, row);
  tl.fromTo(row, {x:-80, opacity:0}, {x:0, opacity:1, duration:ENTER, ease:EASE}, 0.4 + i * step);
});
