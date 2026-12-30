// title: the hook or a section title. Words rise in one by one; an accent bar draws under them.
const t1 = el("div", "h1 fit", null);
words(P.title, t1);
const bar = el("div", "bar");
tl.fromTo(t1.children, {y:60, opacity:0}, {y:0, opacity:1, duration:ENTER, ease:EASE, stagger:Math.min(0.12, 1.2 / t1.children.length)}, 0.1)
  .to(bar, {width: TALL ? "60%" : "40%", duration:0.8, ease:EASE}, 0.1 + ENTER);
if (P.subtitle) { const sub = el("div", "h2 fit", P.subtitle); tl.fromTo(sub, {opacity:0, y:30}, {opacity:1, y:0, duration:ENTER, ease:EASE}, 0.5 + ENTER); }
