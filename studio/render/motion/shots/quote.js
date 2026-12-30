// quote: a short quotation, its words fading in, with who said it under it.
const mark = el("div", "accent", "“"); mark.style.cssText += ";font-size:220px;line-height:0.6;font-weight:" + S.weight;
const q = el("div", "h2 fit", null);
const spans = words(P.text, q);
tl.fromTo(mark, {scale:0.5, opacity:0}, {scale:1, opacity:1, duration:ENTER, ease:EASE}, 0.1)
  .to(q.children, {opacity:1, duration:0.25, stagger:Math.min(0.12, (D - 1.6) / spans.length)}, 0.4);
const who = el("div", "body fit accent", "— " + P.source);
tl.fromTo(who, {opacity:0}, {opacity:1, duration:ENTER}, Math.min(D - 0.8, 0.6 + spans.length * 0.12));
