// number: one figure counting up from from_value, with what it is above and who says so below.
el("div", "h2 fit", P.title);
const n = el("div", "fit accent", fmt(P.from_value));
n.style.fontSize = (TALL ? 200 : 260) + "px"; n.style.fontWeight = S.weight;
const c = {v:P.from_value};
tl.to(c, {v:P.value, duration:Math.max(0.6, Math.min(2.2, D - 1.2)), ease:EASE, onUpdate:() => { n.textContent = fmt(c.v); }}, 0.3)
  .fromTo(n, {scale:0.7}, {scale:1, duration:ENTER, ease:EASE}, 0.3);
if (P.subtitle) el("div", "body fit", P.subtitle);
if (P.source) el("div", "small fit", P.source);
