// chart: horizontal bars, so long labels and a tall frame both fit; each bar grows to its value.
el("div", "h2 fit", P.title);
const max = Math.max(...P.values.map(Math.abs)) || 1;
const wrap = el("div", null, null); wrap.style.cssText = "display:flex;flex-direction:column;gap:22px;width:100%";
P.items.forEach((label, i) => {
  const row = el("div", null, null, wrap); row.style.cssText = "display:flex;align-items:center;gap:24px;width:100%";
  const name = el("div", "body", label, row); name.style.cssText += ";flex:0 0 " + (TALL ? "38%" : "28%") + ";text-align:right";
  const track = el("div", null, null, row); track.style.cssText = "flex:1;display:flex;align-items:center;gap:18px";
  const bar = el("div", null, null, track); bar.style.cssText = "height:56px;width:0;border-radius:10px;background:" + (i === 0 ? S.accent : S.text);
  const num = el("div", "body", fmt(P.values[i]), track); num.style.opacity = 0;
  tl.to(bar, {width: (Math.abs(P.values[i]) / max * 80) + "%", duration:0.9, ease:EASE}, 0.4 + i * 0.18)
    .to(num, {opacity:1, duration:0.3}, 1.0 + i * 0.18);
});
el("div", "small fit", P.source);
