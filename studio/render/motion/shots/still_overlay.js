// still_overlay: a still (ours, never a reference frame) filling the frame with a slow push in,
// a shade for contrast, and the title and line over its lower part.
shot.style.justifyContent = "flex-end"; shot.style.zIndex = "0";   // a stacking context, so the still sits behind the text
const img = document.createElement("img"); img.src = P.image;
img.style.cssText = "position:absolute;inset:0;width:100%;height:100%;object-fit:cover;z-index:-2";
shot.appendChild(img);
const shade = el("div", null, null); shade.style.cssText = "position:absolute;inset:0;z-index:-1;background:linear-gradient(to top," + S.background + "ee 0%," + S.background + "00 60%)";
tl.fromTo(img, {scale:1.0}, {scale:1.08, duration:D, ease:"none"}, 0);
if (P.title) { const t = el("div", "h1 fit", P.title); tl.fromTo(t, {opacity:0, y:40}, {opacity:1, y:0, duration:ENTER, ease:EASE}, 0.3); }
if (P.subtitle) { const s = el("div", "h2 fit", P.subtitle); tl.fromTo(s, {opacity:0, y:30}, {opacity:1, y:0, duration:ENTER, ease:EASE}, 0.6); }
