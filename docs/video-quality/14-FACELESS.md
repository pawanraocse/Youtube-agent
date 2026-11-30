# Faceless shorts: how FacelessReels makes its videos

Research of 2026-11-30, for a possible side product once the studio roadmap is done
(`ROADMAP.md`, "Side product: faceless shorts").

FacelessReels (facelessreels.com) generates videos on its servers, so nothing about its
models is visible from the site. Everything below comes from what it ships publicly: the
homepage, eight showcase videos (`https://cdn.facelessreels.com/showcase/preview_1.mp4`
to `preview_8.mp4`) and two onboarding screen recordings
(`https://cdn.facelessreels.com/how-it-works-1.mp4` and `how-it-works-2.mp4`). Each claim
is marked observed or inferred.

## What the user chooses (observed, from the onboarding recordings)

A six-step wizard creates a "series", which then posts on a schedule:

1. Format: Storytelling, Top 5 Lists, or How To Guides. Then a free-text niche, for example
   "Stories about terrifying historical events".
2. Language and voice: "Adam (the well known voice of tiktok and instagram)" and "Alex (an
   upbeat and pleasant male voice)".
3. Background music: TikTok sound URLs or an uploaded MP3 or WAV.
4. Art style: Realism, Polaroid, Lego, Disney, Ghibsky, Anime, Painting, Ghibli.
5. Caption style: Bold Stroke, Red Highlight, Sleek.
6. Connect TikTok, Instagram and YouTube for automatic posting.

## What a video is (observed, from preview_1, 3 and 6)

| Property | Measurement |
|---|---|
| Length | 61.0 s, 66.0 s, 68.0 s |
| Shots | 10 to 14 per video, about 5 s each. preview_1 cuts at 5.07, 14.40, 18.63, 26.80, 28.07, 29.33, 32.50, 39.53, 44.70, 51.73 s |
| Pictures | One AI still per shot, in a single art style across the video. The same character design recurs across shots (the angel in preview_1, the pope in preview_3) |
| Motion | The first shot, about 5 s, is an animated clip: hair and lightning move, mean frame difference 10 to 13. Every later shot is a still with a slow zoom or pan: mean frame difference about 3, which is caption changes plus the zoom |
| Captions | One word at a time, uppercase, centred at about 25 to 50 % of frame height, timed to the word |
| Aspect | 9:16. The showcase files are 360x640 at 30 fps and carry no audio track, so the voice and the music were not observed |

## Inferred

- The script is an LLM-written story of about 150 words, from the niche and the format.
- "Adam" is likely the stock ElevenLabs voice of that name. This rests on the name alone.
- Character consistency comes from a fixed character description repeated in every scene
  prompt, or from a reference image. Which one is not observable.
- The first shot's animation is an image-to-video model run on still 1, used as the hook.

## How it compares with the studio

| | FacelessReels | The studio (EP02) |
|---|---|---|
| Aspect and length | 9:16, about 60 s | 16:9 master, verticals cut from it |
| Shots | 10 to 14 stills | about 80 shots, each a generated clip |
| Presenter | none | LongCat lip-synced presenter |
| Video model | one hook clip | one clip per shot |
| Captions | one word, centred | two-line phrases in a bottom band (`studio/render/captions.py`) |
| Human gates | none visible | LOCK 1, 2 and 3 and the B7E review |
| Slideshow | is the product | penalised by `max_slideshow_risk` in `ChannelPolicy` |

## What the studio already has for it

- Slow zoom and pan on a still: `studio/providers/kenburns.py`.
- Word-timed captions: `studio/render/captions.py` (needs a one-word, centred mode).
- Stills: FLUX, as used for the presenter and cutaway stills.
- Image-to-video for the hook: Wan I2V.
- Music: `studio/providers/music.py`.
- Publishing to the vertical platforms: B11 and `channel.yaml` `platforms`.

To reproduce a contact sheet, download a showcase file and run
`ffmpeg -i preview_1.mp4 -vf "fps=1/2,scale=180:-1,tile=8x4" -frames:v 1 sheet.jpg`.

## Built (2026-11-30)

ROADMAP F1 and F2 are in the studio as the `faceless` format and a series channel. How to run
them is in `docs/HOW-TO-RUN.md`; the template series is `channels/faceless-stories/channel.yaml`.
What maps to what from the wizard above:

| FacelessReels step | The studio |
|---|---|
| Format and niche | `kind: faceless`, `niche:`; studio-producer proposes topics in the niche |
| Voice | `voice:` (Kokoro; `am_adam` by default) |
| Background music | the format's procedural score, or a pinned library track |
| Art style | `art_style:`, a preset in `styles/art.yaml` (own wording, no brand names) |
| Caption style | `caption_style: bold-stroke`, `red-highlight` or `sleek` |
| Connect accounts | `platforms:` plus the existing token files; `STUDIO_PROVIDERS=live` |

Unlike FacelessReels, every episode still passes the studio's checks and reviews (fact-check,
critic, compliance, edit review, QC) and the A1 money gate.
