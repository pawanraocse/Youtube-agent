// map: a map picture (ours) with pins that drop in one after another, each with its label.
if (P.title) el("div", "h2 fit", P.title);
const frame = el("div", null, null); frame.style.cssText = "position:relative;flex:1 1 0;min-height:0;width:100%;display:flex;align-items:center;justify-content:center";   // min-height 0: a flex child may shrink below the picture's own size
const img = document.createElement("img"); img.src = P.image;
img.style.cssText = "max-width:100%;max-height:100%;border-radius:20px"; frame.appendChild(img);
const layer = document.createElement("div"); layer.style.cssText = "position:absolute;"; frame.appendChild(layer);
function place() {
  const r = img.getBoundingClientRect(), f = frame.getBoundingClientRect();
  layer.style.left = (r.left - f.left) + "px"; layer.style.top = (r.top - f.top) + "px";
  layer.style.width = r.width + "px"; layer.style.height = r.height + "px";
}
place(); img.addEventListener("load", place);
P.pins.forEach((p, i) => {
  const pin = el("div", null, null, layer);
  pin.style.cssText = "position:absolute;left:" + (p.x * 100) + "%;top:" + (p.y * 100) + "%;transform:translate(-50%,-100%);display:flex;flex-direction:column;align-items:center";
  const tag = el("div", "body", p.label, pin); tag.style.cssText += ";background:" + S.background + ";padding:6px 18px;border-radius:12px;white-space:nowrap";
  const dot = el("div", null, null, pin); dot.style.cssText = "width:34px;height:34px;border-radius:50%;background:" + S.accent + ";border:6px solid " + S.text;
  tl.fromTo(pin, {y:-80, opacity:0}, {y:0, opacity:1, duration:ENTER, ease:"back.out(2)"}, 0.4 + i * 0.5);
});
