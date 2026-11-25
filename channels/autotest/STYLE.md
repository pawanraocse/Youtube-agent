# autotest — channel look rules

These rules hold for every episode on this channel. How an episode is *told* (its
treatment) changes every time; how it *looks* does not. The one example episode is in
`demo.json`. Read it only after you have written your own treatment.

## Picture

- **Series style, copied exactly.** The host's portrait and her three per-framing stills
  were signed against this sentence, so ingest refuses any other `style`:

  > Contemporary editorial illustration with a painted, lightly textured finish, muted sand, ochre, deep teal and slate palette, soft natural daylight, present-day Panama and world shipping, 35mm lens with gentle depth of field and a clear foreground, middle ground and background.

- **Palette.** Sand and ochre grounds, deep teal and charcoal for the main subject, slate for
  secondary lines, and brass or silver accents. Red and bright yellow are used only to
  highlight the one number a chart or drawn page is about.
- **Light.** Soft natural daylight from the left. No night scenes, neon or hard studio
  light.

## Host

- `host-01` (Mara, voice `af_heart`) is the only person who appears on camera. Stills never
  show anyone else's face. EP01's QC failed on a stranger's face and on a second woman in a
  still, so a crowd is drawn as distant figures with no faces, or not drawn at all.
- Presenter shots use `wide`, `medium` or `close`, the three framings with signed stills.
  She faces the camera or stands at three-quarters, alone.
- Two presenter shots at the same framing are never cut together. Put a cutaway between
  them.

## Drawn pages and charts

- 1920x1080 frames. The background is flat sand, with teal and charcoal ink and slate
  gridlines.
- Use one local or system sans-serif typeface (DejaVu Sans, the caption face), at no more
  than two sizes on a page.
- Motion: lines draw on and labels fade in, easing out over 0.4–0.8 s. Nothing bounces,
  spins or flashes. The finished state holds for at least the last second of the shot.
- Burned captions sit at the bottom centre (`studio/render/captions.py`, MarginV 151 at
  1080p). Keep the bottom third of every drawn page and chart free of labels.
- Every number is drawn from a cited source and names it in small type, top right.
- Maps are drawn, never painted. A painted still never shows a globe, a continent or a
  route.

## Sound

- Narration: Kokoro `af_heart`. Music mood `calm` or `tense`. The ambience is `water` outdoors and
  `interior` for the host's map room.

## Pitfalls already paid for

- A still never names lettering, numbers or a ship's name. Ships stay distant.
- A caption must never cover a chart's labels (EP01, shot 71).
- EP01 ran 92 shots with no host on camera. That is its treatment, not a rule of the look.
