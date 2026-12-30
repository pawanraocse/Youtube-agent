// kinetic_text: the line as it is spoken. Each word lands on its time (word_times, from the voice timeline),
// else evenly; with highlight_word the word being said takes the accent colour.
const box = el("div", "h1 fit", null);
const spans = words(P.text, box);
const times = P.word_times.length ? P.word_times : spans.map((_, i) => 0.15 + i * Math.min(0.45, (D - 0.6) / spans.length));
spans.forEach((s, i) => {
  tl.fromTo(s, {opacity:0, y:40, scale:0.9}, {opacity:1, y:0, scale:1, duration:Math.min(ENTER, 0.35), ease:EASE}, times[i]);
  if (S.highlight_word) {
    const next = i + 1 < spans.length ? times[i + 1] : Math.min(times[i] + 0.6, D);
    tl.set(s, {color:S.accent}, times[i]).set(s, {color:S.text}, next);
  }
});
