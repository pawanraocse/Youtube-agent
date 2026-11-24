# 09: The landscape: what others do, and what we can borrow for free

A research note for the video-quality project. It compares the Claude Code video skills,
repositories and directory plugins that others have published, and the video models available in
three cost tiers. It then ranks what we could borrow against the operator's rule that **nothing may
cost money beyond the existing Claude Code subscription**. Nothing was installed, downloaded or run
for this note. Every fact is from a page read on **2026-11-23**: a README, a model card, a licence
file, a skill file or a vendor page. Each is cited as `[S#]` (sources in §8). Free tiers change
often, so every quota below is dated.

Confidence marks follow the project's convention:

- **[HIGH]**: read in a primary source (the repository, the model card, the licence or the vendor's
  own page).
- **[MEDIUM]**: a secondary source, or a primary source that contradicts itself.
- **[UNVERIFIED]**: a third-party or SEO blog only, or not checked.

Star counts and last-push dates come from the GitHub API on 2026-11-23.

---

## 1. Short answer

- **No paid video model comes with Claude Code** (§2). Every hosted route that produces
  dialogue with lip-sync at the reference reel's level costs money for commercial use: Veo 3.1,
  Seedance 2.x, Kling 4.0 / Avatar 2.0, OmniHuman, Grok Imagine and Sora 2. Their free tiers have
  ended or are watermarked and non-commercial (Kling, Hailuo). The exception is Dreamina's daily
  credits, whose commercial terms are unclear (§4.3).
- **The people who get sample-level acted scenes all pay for cloud models.** They use Seedance 2.0
  most often, then Kling, Veo and OmniHuman. Every acted-scene repo in §3 is a cloud wrapper, or an
  open-model wrapper running on a paid GPU. The one fully local acted-scene line we found
  (OpenShorts on MiniMax-H3 at 2 bits) is a self-declared draft that "cannot hold a two-person
  composition" [S5].
- **The biggest zero-cost lever is technique, not a model.** The reference reel's look comes
  from coverage, cross-cut singles, short lines, cutaways, camera moves and per-shot stills. All of
  that is free to adopt (§6).
- **The biggest zero-cost model finding: our installed LongCat-Video-Avatar 1.6 weights already do
  two-person dialogue.** The model card ships a multi-person audio-to-video script and calls 1.6
  "single- and multi-character audio-driven video generation" [S20]. WanGP, a free low-VRAM runner,
  added LongCat Avatar 1.6 "with one or two people" and a KV-cache accelerator on 2026-11-17, and
  claims 8 GB cards are enough to start [S30]. Neither claim has been tested on this machine.
- **Sample-level acted scenes are not reachable for free on this hardware with any reliability.**
  The closest free path takes two stages. First, render the acted motion without audio (an open
  image-to-video model, or a performance transferred from a phone video with Wan-Animate-2).
  Second, put the lips on with an audio-driven video-to-video pass (InfiniteTalk V2V or LongCat
  continuation), and cut the result as single-person shots (§7).

## 2. Do paid models come with Claude Code? No

The Claude Code subscription pays for Claude: the model, its usage limits and its tools.
Anthropic does not publish a video-generation model **[MEDIUM: our knowledge, consistent with
every plugin below routing to a third party]**.

The video plugins in Claude Code's plugin directory ("Anthropic Directory") are all listed with
publisher tier `community` and basis `directory_review`. None is from Anthropic. Those that
generate video connect to the plugin vendor's own account (§3.2) **[HIGH: the directory listing
seen through the plugin search on 2026-11-23]**.

The subscriptions that do bundle video belong to other companies, so each would be an extra
payment:

- Google AI Pro / Ultra (Veo in the Gemini app) [S40];
- SuperGrok (Grok Imagine) [S43];
- ChatGPT Plus / Pro (Sora) [S44].

Reel-video's claim of "no extra generation fees beyond the plans you already pay for" means an
**xAI plan that includes the Grok Build CLI** (for images and 6 s or 10 s videos) plus, optionally,
a **ChatGPT plan with the Codex CLI** (for stills). Gemini is not involved [S6]. For us that would
be a new subscription.

---

## 3. Existing repos, skills and plugins

### 3.1 Repositories and skills

"Talk / Act / Multi" means a talking person with lip-sync / an acted scene / more than one
character in the same shot.

| Repo (stars, last push) | Video models, where they run | Cost model | Licence | Talk / Act / Multi | How it checks quality | Notable techniques |
|---|---|---|---|---|---|---|
| **0xadvait/ai-video-skill** (10, 2026-06-09) [S1] | Cloud only: Seedance 2.0 (Replicate), Kling 3.0 Omni (fal), Wan 2.7 i2v (Replicate), Veo 3.1 (Gemini API), OmniHuman 1.5 (fal), VEED Fabric (fal). Stills from Flux, Imagen 4 or Nano Banana; ElevenLabs voice | Your API keys, pay per call | MIT | Yes / yes / cross-cut singles, not two-shots | **Watch-and-learn loop.** `review.py` makes a contact sheet, first and last frames and a probe. Claude scores prompt fidelity, consistency, motion and audio, then appends a one-line cause→effect lesson to `LESSONS.md`, which is read before the next prompt. No re-render is needed for the skill to improve | 5-part order (Subject→Action→Camera→Style→Constraints, "earlier tokens win"). Time-coded blocks `[00:00-00:05]` as hard cuts that re-anchor identity. "Restraint improves lip-sync": delivery before the line, 4–10 words, lock the camera. A catalogue of 15 failure modes with fixes. A 6–9 image identity set (front neutral; "front, slight smile, mouth slightly open" as the **lip-sync calibration frame**). Production stacks A–D for dialogue [S1a][S1b] |
| **digitalsamba/claude-code-video-toolkit** (2,713, 2026-11-22) [S2] | Open models on **your Modal or RunPod account**: SoulX-FlashHead (default talking head), SadTalker, LTX-2.3 / 2.5 (ambient audio, "won't produce speech"), FLUX.2, Qwen3-TTS, ACE-Step, ProPainter, upscalers. Remotion and optional Blender for the edit | "Mostly free": Modal Starter's $30/month of credits, but **every GPU app needs a payment method** (seen 2026-10-02) | MIT | Yes (SoulX, head only) / 3-D Blender characters from a JSON spec / no | `qc.py`: loudness (−14 LUFS), still stretches > 3 s, black gaps, **"motion that stops dead"** (an i2v clip that ran out and held its last frame), an empty first frame, and the opening 2 s of Shorts | Picked SoulX over EchoMimicV3 by measuring **sharpness drift over 80 s** (97% vs 50% at 70 s) [S2a]. `ltx_extend.py` continues a clip by i2v from its last good frame, with a cross-fade. "When an agent works out how to do something, the method is written into the docs in the same change" |
| **jnMetaCode/openshorts** (76, 2026-11-01) [S5] | Narrated explainers: CC stock footage, Edge TTS and local FLUX.1-schnell (Apache-2.0). Mini-drama: **MiniMax-H3 UD-Q2 run locally through stable-diffusion.cpp** (640×384, 2.33 s, 4 steps), or the Agnes cloud | Explainers $0; local drama $0; cloud billed per second | MIT | Its "talking head" (口播) is narration over footage, with **no lip-synced avatar** in the tree / yes, 3-shot mini-dramas / two-person failed locally ("the 2-bit draft cannot hold a two-person composition") | **Vision acceptance:** each candidate frame is scored 0–10 against the shot's intent (≥ 6 leads, 4–5 fills, < 4 rejected). The QC is itemised and reports facts only. One shot can be re-rendered from feedback while every other step is reused byte for byte | An "atmosphere lock block" is copied verbatim into all three shot prompts (5-part method from ai-shortfilm-prompts). The character sheet is the first frame of every shot. **Its local model's licence excludes the US, EU, UK and Korea (§4.1)** |
| **patraxo/ltx2-vidgen-skill** (8, 2026-06-11) [S3] | LTX-2.3 22B in bf16 on **your Modal** RTX PRO 6000 (96 GB) | About $0.019 per 5 s clip warm; Modal's $30/month credits | MIT code; LTX weights under Lightricks' licence | No speech lip-sync (synced ambient audio) / i2v, **keyframe interpolation between two stills**, v2v retake, IC-LoRA pose/depth/canny control / no | Frame inspection; every speed-up must show zero visual loss (blackdetect, PSNR/SSIM, audio) | `--variations N` to take the best of N; keyframe interpolation for "start pose → end pose" shots; "same-prompt benchmarks never exercise the text-encoder memory path" |
| **AsadMoulviDev/reel-video** (31, 2026-08-09) [S6] | **Grok Imagine** through the Grok Build CLI (`reference_to_video` on 2–7 stills, 6 or 10 s only); optional Codex stills | The user's existing **Grok Build** login plus an optional **Codex** login; video needs coding-data retention opted in | MIT | Grok has native audio (lip-sync not tested here) / yes / not stated | A human reviews a local board; the agent only scaffolds | One multi-panel storyboard still, then each scene's **first, middle and last frames** locked to the board, then video. "Longer story = more scenes, not longer clips" |
| **Johnson-Jia/video-clipforge** (49, 2026-08-24) [S7] | No generative video: HyperFrames (HTML → MP4) with edge-tts | Free | Apache-2.0 | No / no / no | A machine-score gate, then **real platform analytics fed back**. It found the machine score was *negatively* correlated with views (a batch of near-perfect scores lost 99.7% of plays), so it added a freshness penalty and 85/15 explore/exploit | Calibrate the automatic score against an outcome, or it optimises for sameness |
| **lemomo-ai/lemo-opuscar** (added 2026-11-24; last push 2026-11-23) [S55] | **No generative video.** A page draws each frame with a deterministic `render(t)` (canvas or WebGL), headless Chrome captures it frame by frame, and ffmpeg joins the frames. 99 styles: whiteboard, data and maps, watercolour, newsreel, 3D miniature and others | Free and local. Kokoro TTS for English; edge-tts (online) for Chinese | Code MIT. The style docs are CC BY-NC 4.0, with an extra permission to use them for your own films, commercial ones included, but not inside "a product or service run for commercial advantage". Copyright moved to SecondFirst Pty Ltd on 2026-11-23 | No / no (2.5D puppet rigs only) / no | Contact sheets, two full passes; an ASR check of every TTS line, re-voiced until it passes; ebur128 and blackdetect on the final file | **Code-drawn cutaways** that need no GPU. Each style is split into its invariants (`STYLE.md`) and one demo (`DEMO.md`). The agent writes its own treatment before reading the demo, and must differ from it in at least 4 of 6 aspects |
| **intelligent-iterations/ii-content-engine** (17, 2026-08-08) [S8] | Grok Imagine (xAI API key **or browser cookies taken from Chrome**) | xAI per use, with budget and cap variables | MIT | Dialogue in clips / multi-clip story arcs / not stated | An approval queue | Chain: **hero portrait → reference sheet → portrait scene-start frame → clip → stitched final**. Every clip has Continuity Anchors, an Image Prompt, a Video Prompt and a softer **Fallback Video Prompt**. "One dominant action per clip; action before dialogue; if dialogue hurts acting quality, shorten it" [S8a]. Cookie reuse of the consumer web app is a likely terms-of-service problem **[UNVERIFIED]** |
| **Higgsfield gist** by AKCodez (created 2026-04-13, updated 2026-10-04) [S9] | Higgsfield web UI driven by **Playwright MCP**: Soul 2.0 stills → Seedance 2.0 video | Higgsfield credits ("free tier works" **[UNVERIFIED]**) | None stated | UGC talking clips / short ads / no | Screenshots after each UI action; asks before every Generate (costs credits) | 15–25-line prompts with a 2 s hook, camera, light and sound. `SESSION-RESUME.md` for crash recovery. Automating a web UI may break the site's terms **[UNVERIFIED]** |
| **zhuyansen/awesome-claude-video-skills** (2,574, 2026-11-22) [S10] | 540 repos, each security-graded. Its "Avatars" section has 9 entries, almost all HeyGen or other cloud services | — | Not asserted | — | Ran 16 skills on one 15 s brief: all passed, and none needed a paid model *for motion graphics* | Worth a look from it: **cclank/lanshu-create-ai-presenter-video** (3,073, MIT): provider-neutral, the narration is the master clock, a low-cost pilot first, task-ID recovery to avoid duplicate charges [S11]. **LordVayron/video-factory** (71, MIT): micro-dramas and sitcoms for $2–5 an episode through Seedance resellers; a "radio cut" of voices sets every shot length before picture is paid for; **one generation per scene** with the camera travelling between views; a vision judge checks identity against a locked face, jumps, unplanned cuts, painted words and things that multiply, then re-checks across every cut [S12] |

Two techniques recur across the acted-scene repos. **Silicon Mania-style dialogue** (analysed in
ai-video-skill's `real-person.md`) avoids two-shots:

- "When two figures interact it's almost always cross-cut singles, not a two-shot."
- Shots are 2–6 s and lines are 4–10 words.
- Long lines continue over a **B-roll cutaway**, so there is no mouth to fail.
- One grade is added in post so that mismatched generations match [S1b].

### 3.2 Plugins in Claude Code's plugin directory

All are community-published (§2). The source was read where it is public.

| Plugin (author; source) | What generates the picture | Account / cost | Free for us? | Worth borrowing |
|---|---|---|---|---|
| **Remotion** (Remotion) [S13] | React code rendered to video, locally; no generative model | None. Remotion's own licence is free for individuals and for-profit companies with up to 3 employees [S13a] | Yes | Composition and captions only. The studio's edit stage already does this job |
| **Motion Reel** (Aries Spring; `Aries-Spring/motion-reel`, MIT, 7 stars, 2026-11-20) [S14] | Canvas 2-D and three.js 3-D drawn in code. **No generative video model** | "No accounts or API keys"; an optional ElevenLabs add-on | Yes | **How its lip-sync works:** procedurally, on a drawn or cut-out character, not photoreal. A forced alignment gives each word's timing; each sound maps to a **viseme class** (closed M/B/P, F/V bite, rounded O/U, wide E/I, open A, default consonant). Mouth height follows a **100 Hz loudness envelope** of the processed voice. Neighbouring visemes are blended over **±40 ms** (coarticulation). A raster portrait is cut into a clean plate with a vector mouth at the lip seam and a jaw that slides the lower face down; blinks and nods are seeded on phrase onsets. Its own rule: "a singer who only lip-syncs reads as a puppet" [S14a]. **Critique loop:** at least 3 rounds on contact sheets, half-size "phone" pages and motion-blurred strips across every transition. Scores 1–10 for hook, readability, motion, variety, brand and sound sync (hits within 20 ms of onsets), plus pass/fail checks. Output is the "worst three, most damaging first: WHAT → WHY → FIX (concrete: which value changes on screen)", and READY only when every score is ≥ 8, no check fails and it is round 3 or later [S14b] |
| **kling-ai-prompt-generator** (Maciej Dzierżek; `maciejdzierzek/kling-ai-prompt-generator`, MIT, 36 stars, 2026-11-06) [S15] | None: a skill for writing Kling prompts, verified against Kling's documentation on 2026-11-06 | Kling itself: the Basic (free) tier is **not for commercial use** [S15b] | The skill is free; Kling is not | The prompt grammar, which transfers to our open models (§6, items 4 and 5). **Omni structure:** `[Asset Roles] [Overall Settings] [Sequence of Events 0–X s …] [Audio]`, and declare every reference's job. **Descriptive, not abstract** ("side backlighting outlines the edges", not "premium look"). Minimise negatives; on 4.0 they "can increase the chance of errors". **Sequential actions with motion endpoints** ("first she looks up, then turns, finally smiles"; "then settles back"). One main action per shot; spatial language; a **CHARACTER ACTING** block of observable behaviour ("gaze, breath, gesture, irregular blinks"). **Positive constraints** ("Exactly one woman … throughout"). Realism habits: "a human operator with visible imperfection instead of a stabilized camera, one motivated light source", "organic film grain, no digital sharpening". Multi-speaker audio: "when one person is speaking, the others remain silent. No interruptions or overlapping dialogue". **Avatar 2.0 prompts are 20–50 words, framing and tone only; the audio does the work** [S15a][S15c] |
| **Kling AI** (KLING AI Pte Ltd) | Kling 4.0 / 3.0 / Avatar 2.0 / Motion Control | A Kling account and credits | No (free tier non-commercial) | — |
| **AI Avatar Presenter & Explainer Video Maker** and **Cinematic AI Video Maker with Camera Moves** (ManyMotions) [S16] | Hosted presenters; the cinematic plugin offers "61 named camera moves" rendered on Veo, Kling, Seedance or Wan | A ManyMotions account; plans from about $29/month, monthly-credit tiers [S16a] | No | Only the list of named camera moves is public, as a vocabulary. No plugin named exactly "ManyMotions AI Video Editor" turned up in the directory search; ManyMotions' site describes a "Media Studio" editor, and its clipping costs no credits |
| **Creative Claw** (Creative Claw Co.; marketplace repo public) [S17] | Seedance 2.5, Gemini Omni, Nano Banana 2, MiniMax H3 Max, HeyGen lip-sync and avatars, ElevenLabs, Mureka | An account; 100 free credits at sign-up, then $10 per 1,000 credits. One 5 s 1080p animated still costs 146 credits [S17a] | No | Its public per-model prompt references. Its routing rule: a still portrait goes to an avatar model; "if you need a new scene, camera move, body performance or background, generate the footage first, then lip-sync the finished clip" [S17b]. That is the two-stage route of §7 |
| **CellCog** [S18] | Hosted "AI employee" for images, video and more | An account; credit plans plus a monthly fee per AI employee; top-ups at 90 credits per $1 | No | Nothing specific to video |

---

## 4. Video-model options by cost tier

"Fits zero-cost" means it can be used commercially without paying anything beyond Claude Code.

### 4.1 Free and local on our hardware (8 GB VRAM, 20 GB WSL RAM)

| Model (latest open release) | Talking / acting relevance | Multi-person | Licence and terms | Fits 8 GB? | Fits zero-cost |
|---|---|---|---|---|---|
| **LongCat-Video-Avatar 1.6** (2026-11-13) [S20] | In use for close-ups. Ranked 2nd of 6 in the vendor's 33,051-vote arena, behind OmniHuman-2.0 and ahead of HeyGen and Kling Avatar 2.0 (vendor claim). Has speech+text→video (`at2v`), speech+image→video (`ai2v`) and video continuation | **Yes, in the same weights** (`run_demo_avatar_multi_audio_to_video.py`) | MIT on the card ("Nothing in this Model Card should be interpreted as altering or restricting the terms"). The 1.6 project page was reported by a fetch summary to call outputs "for academic use only" (**[UNVERIFIED]**: the page renders by JavaScript and the phrase could not be found in its HTML). The licence row stays for the operator to verify | Yes, measured here (6.9 GB through ComfyUI int8, 05-SELECTION) | **Yes** |
| **Wan2.2-S2V-14B** [S21] | In use (Q4); dropped for medium shots in presenter-v1.1 (08-MOUTH) | No | Apache-2.0 | Yes, measured | Yes |
| **InfiniteTalk** (2025-08-19) [S22] | Audio-driven **image-to-video and video-to-video dubbing**: lips, head, posture and expression from audio. In V2V "the model mimics the original video's camera movement, though not identically". Claims better lip-sync than MultiTalk; audio CFG 3–5 | **Yes** (separate multi-person weights) | Apache-2.0 ("We claim no rights over your generated contents") | Officially fp8 plus `--num_persistent_param_in_dit 0`; 8 GB through WanGP **[UNVERIFIED]** | Yes |
| **MultiTalk** [S22] | Predecessor of InfiniteTalk | Yes | Apache-2.0 | 8 GB through Wan2GP (community note) **[UNVERIFIED]** | Yes, but superseded |
| **HunyuanVideo-Avatar** (2025-05) [S23] | High-dynamic, **emotion-controllable** (from an emotion reference image), multi-character dialogue | Yes | Tencent Hunyuan community licence; the HF card has no licence tag. Territory limits are believed to exist **[UNVERIFIED]** | 10 GB through Wan2GP (official README); the minimum otherwise is 24 GB | Not on 8 GB; licence unchecked |
| **OmniAvatar-14B**, **FantasyTalking**, **StableAvatar**, **HuMo** (all 2025) [S24] | Earlier open talking-avatar models; HuMo conditions on text, image and audio together | Not checked | Apache-2.0, Apache-2.0, MIT, Apache-2.0 (HF tags) | Not checked | Licence yes; quality not compared |
| **SoulX-FlashHead 1.3B** (Pro and Lite) [S25] | Real-time streaming **head-only** talking video; chosen by the toolkit for long-form drift resistance | No | Pro all Apache-2.0; Lite uses the LTX-0.9 VAE under Open-RAIL-M | Lite about 6.4 GB on a 4090 **[UNVERIFIED press figure]**; Pro peaked at 17.5 GB [S2a] | Yes for presenter work; no body acting |
| **daVinci-MagiHuman** (2026-03) [S26] | Single-stream audio+video model: animates a start image with **generated speech or supplied audio** | Not stated | Apache-2.0; its T5-Gemma encoder carries Google's terms | In WanGP **[UNVERIFIED for 8 GB]** | Probably; check the Gemma terms |
| **Ovi 1.1** (Character.AI) [S27] | Video **with its own speech**: talking characters, multi-person conversation (community) | Community reports only | Apache-2.0 | Official 24 GB with fp8 and CPU offload; 6–8 GB claims are community-only | No on 8 GB, officially |
| **MiniMax H3** (weights 2026-08-03; Pruned 20B and 33B) [S28] | Text, start frame or end frame → video with **native stereo audio**. Ref2VA takes up to 3 audio references; FL2VA "can follow an uploaded soundtrack". Has its own Face Refiner | Multi-person examples | **MiniMax H3 Community Licence: the "Excluded Territories" are the EU, UK, Korea and the US.** "You may not use, reproduce, modify, distribute, or **display** the MiniMax H3 Works **or any of their Outputs** … outside the Applicable Territory." "Powered by MiniMax H3" must be shown, and written authorisation is needed above $20 M revenue [S28a] | WanGP claims 15 s at 1080p on 8 GB, and 5.9 GB with its "Extreme Chunker" (2026-11-22) [S30] | **No.** Publishing worldwide displays outputs inside the excluded territories, which the licence forbids |
| **LTX-2.5** [S29] | Audio+video; rejected in Task 5 for lip-sync, identity and sharpness | — | LTX-2.x Community Licence: free under $10 M revenue, commercial included [S2b] | Measured in 04-LTX | Yes, rejected on quality |
| **Wan2.2-Animate-2-14B** (2026-08-07) [S31] | **Character animation driven by a video**: transfers a driving performance (body, and in v1 also the face) onto a character image, with strong identity preservation | One subject per pass **[MEDIUM]** | Apache-2.0 | 14B at Q4 behaves like S2V **[UNVERIFIED]** | **Yes**: the key to acted scenes (§7) |
| **TaoMate-FVSR** (2026-11-02) [S32] | An **audio-conditioned face-video restorer**: "lips and teeth come out sharp and follow the audio"; it also re-dubs a face to new speech | Up to 5 faces (WanGP) | **No licence on the HF card**; depends on GPEN-BFR, whose licence was not found **[UNVERIFIED]** | 10.3 GB weights **[UNVERIFIED]** | Unknown until the licences are verified |
| **Wan 2.5 / 2.6 / 2.7** | Newer Wan releases | — | **No open weights**: Wan-AI's newest Hugging Face repos are Wan2.2-Animate-2 and Wan-Dancer (2026-07/08) [S33]. Despite ai-video-skill's label, Wan 2.7 is only reachable through paid APIs | — | No |

**WanGP / Wan2GP** (`deepbeepmeep/WanGP`, 12,152 stars, pushed 2026-11-23) is a single local runner
for most of the rows above [S30]. Its licence is "WanGP Community License 2.0": "You may use WanGP
to create outputs and you may sell or license those outputs". Credit WanGP when you directly sell
an output. The licence forbids reselling WanGP itself [S30a].

Since 2026-11 it has:

- LongCat Avatar 1.6 with one or two people, plus a KV cache;
- InfiniteTalk and MultiTalk, MagiHuman, Ovi, LTX-2.5, H3 and Wan-Animate-2;
- the two audio-guided face refiners (H3 Face Refiner and TaoMate-FVSR);
- "Showrunner", which chains shots ("Go on from the shot before it") and offers a 480p draft then
  a final render.

Its claims about VRAM and RAM are its own. Our host's 20 GB WSL cap and its crashes under
sustained load are the real limit. "Select models can run with about 6 GB of VRAM, but that is
not a promise" [S30b].

**Identity-preserving stills** (for a new angle, distance and setting per shot):

| Model | Licence | Note |
|---|---|---|
| FLUX.2 klein 4B (in the studio) [S34] | Apache-2.0 | Task 6 drew wider stills at identity 0.60–0.62 (06-PIPELINE) |
| Qwen-Image-Edit-2511 [S34] | Apache-2.0 | Multi-image edit: "same person, new angle / room / light" from the canonical portrait **[MEDIUM: capability from the model family, not tested]** |
| USO (ByteDance) [S34] | Apache-2.0 | Subject and style reference |
| InfiniteYou (ByteDance) [S34] | **CC-BY-NC-4.0** | Not usable |
| FLUX.2-dev, FLUX.1 + PuLID [S34][S1b] | FLUX dev licences are non-commercial **[MEDIUM]** | Not usable |

### 4.2 Free cloud compute

See §5.

### 4.3 Cloud video models: paid, free tiers and bundles

| Model | Native audio and dialogue lip-sync | Free tier or free credits (dated) | Bundled with a consumer plan | Commercial use / disclosure | Fits zero-cost |
|---|---|---|---|---|---|
| **Veo 3.1** (Google) | Yes | Gemini app: the no-plan column shows a non-check icon for video [S40]. Several sources say free accounts get no Veo **[MEDIUM]**. Gemini API image models: "Free Tier: Not available" [S41] | Google AI Pro: about 3 videos a day on Veo 3.1 Fast; Ultra: 5 a day (Google help plus third parties, **[MEDIUM]**) [S40a] | Plan terms; SynthID watermark **[UNVERIFIED]** | No |
| **Seedance 2.0 / 2.5** (ByteDance) | Yes, with reference audio (up to 3 clips of ≤ 15 s) [S1b] | **Dreamina: "120 daily credits" as the published August 2026 baseline** (Dreamina's own page, which says to check the account) [S42]. Seedance 2.0 Mini is offered as a low-credit option | CapCut/Dreamina paid tiers | Dreamina "supports commercial creation subject to applicable terms, plan or model conditions" [S42]. Real-human verification is required for real faces [S1b] | **Maybe**, manually: verify the terms and how many seconds 120 credits buy **[UNVERIFIED]** |
| **Kling 4.0 / 3.0 / Avatar 2.0** | Yes. Avatar 2.0 is one image + your audio, up to 5 min, 1080p [S15a] | About 66 credits a day for free accounts (third parties, **[UNVERIFIED]**) [S46]; a 5 s 720p clip is about 30 credits | — | "Basic (free) tier: generated content is NOT for commercial use"; watermarked [S15b] | No |
| **Hailuo (MiniMax)** | Yes (Hailuo 03) | One-time welcome credits that vary by source **[UNVERIFIED]** [S47] | — | Free tier non-commercial and watermarked **[UNVERIFIED]** | No |
| **OmniHuman 1.5 / 2.0** | Audio-driven avatar with gestures; tops LongCat's arena | Not confirmed on Dreamina's free credits | — | — | No (fal is paid) |
| **Grok Imagine 1.5** | Native audio with "synchronized dialogue with accurate lip-sync" (third party) | Free access ended (reported for 2026-03-19, **[UNVERIFIED]**) [S43] | SuperGrok / X Premium+ | — | No |
| **Sora 2** | Yes | Free generations suspended in January 2026 (third parties, **[UNVERIFIED]**) [S44] | ChatGPT Plus / Pro | The Plus watermark and commercial terms conflict across sources | No |
| **Meta Vibes** | Often no audio | Free with shifting caps (third parties, **[UNVERIFIED]**) [S45] | — | Not checked | Not suitable (no lip-sync) |
| **HeyGen** | Avatar lip-sync | 3 watermarked videos a month, up to 1 min, no card (search result, **[UNVERIFIED]**) | — | Watermark | No |
| **Runway** | — | Not researched | — | — | No |

AI disclosure is the studio's own rule and each platform's policy, whatever the model. The studio
already writes it at B9 (06-PIPELINE). H3's "Powered by" notice and Kling's watermark would come
on top of that.

---

## 5. Free compute options, terms and caveats

| Provider | What is free (dated) | GPU and VRAM | Session and limits | Terms that matter | Usable for us? |
|---|---|---|---|---|---|
| **Modal** (Starter) | "$30 / month free credits" [S50]. **A payment method is required:** Modal's billing docs and the toolkit both say so ("Please add a payment method to use A10G GPU functions", 2026-10-02) [S2b][S50a] | T4 $0.000164/s, L4 $0.000222/s, A10 $0.000306/s, L40S $0.000542/s, A100-80 GB $0.000694/s, H100 $0.001097/s, RTX PRO 6000 $0.000842/s [S50] | Serverless with scale to zero. $30 buys about 12 h of A100-80 GB or 9.9 h of RTX PRO 6000 | Commercial terms not read. Measured elsewhere: LTX-2.3 5 s clip ≈ $0.019 [S3]; SoulX ≈ $0.0024 per output second on an A10G [S2a] | **Only if the operator accepts a card on file.** Spending stays at $0 under the credit, but a runaway job bills the card, so a hard budget would be needed **[UNVERIFIED that Modal offers one]**. That bends the rule |
| **Kaggle notebooks** | About 30 GPU hours a week, reset Saturdays (third parties); the docs give no number [S51] | T4 ×2 (16 GB each) or P100. A P100 retirement on 2026-09-15 is claimed **[UNVERIFIED]** | 12 h sessions | Terms not read **[UNVERIFIED]** | Possible for batch tests. A T4 has no bf16, so 14B video models would be slow **[MEDIUM]**, and LongCat's official scripts use 2 GPUs |
| **Google Colab (free)** | Unpublished limits; GPU types "vary over time" [S52] | Usually a T4 **[UNVERIFIED]** | Up to 12 h; idle timeouts | Disallowed on free runtimes: "remote control such as SSH shells", "bypassing the notebook UI to interact primarily via a web UI", distributed workers. On every runtime: "**creating deepfakes**" [S52] | Poor. ComfyUI-style automation through a web UI is banned on free runtimes, and a synthetic presenter sits close to the deepfake clause |
| **Hugging Face ZeroGPU** | Free accounts: **5 min/day** of GPU through ZeroGPU Spaces; PRO gets ×8 [S53] | Half an RTX Pro 6000 Blackwell (48 GB), or the full card at 2× quota | Resets 24 h after first use. A free account can host 2 ZeroGPU Spaces once it is 30 days old | — | No. Five minutes a day is about one short clip |
| **Lightning AI** | Moving to a one-time grant (about 30 credits, or 50 starter GPU hours, Nov 2026) (third parties, **[UNVERIFIED]**) [S54] | T4-class **[UNVERIFIED]** | Restarts of the always-on Studio | Not read | Only for a one-off test |

Free compute does not remove the real bottleneck, which is our render rate and host stability.
Its only zero-card option at useful scale (Kaggle) runs on GPUs older than ours.

---

## 6. What we can borrow, ranked by expected impact against cost

All items cost nothing to adopt. "Cost" here means our effort and render time. The tasks are:

- **T9:** a livelier presenter;
- **T10:** a full episode;
- **T11:** acted scenes like the reference reel.

| # | Technique | Where it comes from | Gap it attacks (01-REFERENCE, 07-VALIDATION) | Cost to us | Tasks |
|---|---|---|---|---|---|
| 1 | **Coverage from per-shot stills**: a new angle, distance, room and motivated light per shot, made from the canonical portrait through a reference-sheet chain (portrait → reference sheet → scene-start frame → clip). Every still has a declared role, and the sheet's identity anchors are restated verbatim | ii-content-engine [S8]; reel-video's first/middle/last frames [S6]; OpenShorts' "lock block" [S5]; Kling's asset roles [S15a]; ai-video-skill's identity set [S1b] | "It is one shot repeated" (07 §8 item 1), the look (luma 153 vs 83), face size, invisible cuts | Stills only (FLUX.2 klein or Qwen-Image-Edit-2511, both Apache-2.0), plus identity re-scoring | **T9, T10, T11** |
| 2 | **Cross-cut singles, 4–10-word lines, cutaways over long lines.** Never a two-shot for dialogue. The back half of a long line plays over B-roll, so render only the seconds where a mouth is on screen | Silicon Mania analysis in ai-video-skill [S1b]; video-factory's radio cut [S12] | Acted-scene shot structure; render cost (fewer lip-synced seconds) | Edit and storyboard rules only | **T10, T11** |
| 3 | **Two-stage acting: motion first, lips second.** Make the acted shot (driving, walking, a door) without audio, either with an open i2v model from the shot's still or by **transferring a performance from a phone video with Wan-Animate-2**. Then lip-sync it with **InfiniteTalk V2V** (follows the camera move) or LongCat continuation | ai-video-skill Stack B/C [S1b]; Creative Claw's routing rule [S17b]; InfiniteTalk V2V [S22]; Wan-Animate-2 [S31] | Acted scenes with real body motion, the moving camera, head yaw | New weights (InfiniteTalk, Animate-2) and a new graph; the largest effort here | **T11** |
| 4 | **Acting direction in the prompt, written as observable, timed behaviour**: sequential actions with endpoints ("looks down at the notes, then up to camera on 'thirty-six', a short nod, settles back"); a CHARACTER ACTING line (gaze, breath, irregular blinks, one brow raise); one dominant action; positive constraints. Drop "natural head movement…" boilerplate. Our LongCat and S2V prompts both say "Static camera / steady camera". Our LongCat path runs at **cfg 1.0** (presenter-v1.yaml), so its long negative prompt has no effect: only the positive prompt can steer it | Kling prompt skill [S15a][S15c]; ai-video-skill 5-part order and "negatives as positives" [S1a]; ii-content-engine motion rules [S8a] | Head yaw 12–15° vs 20° floor; expression | One prompt A/B on lines A–C with the scorer (3 renders per variant) | **T9**, then T11 |
| 5 | **A critique loop that names the worst three with a concrete fix, plus a lessons file.** Run per shot and per cut on contact sheets and on strips across each cut. Stop only when every score clears its bar after ≥ 3 rounds. Then distil one cause→effect lesson into a file read before the next prompt | Motion Reel's critique pass [S14b]; ai-video-skill's LESSONS.md [S1a]; video-factory's continuity judge [S12]; OpenShorts' 0–10 acceptance [S5] | QC that finds what the metrics miss (the "empty mouth" was found by eye) | A prompt file plus a lessons file; no render | **T9, T10, T11** |
| 6 | **Camera moves in post, matched to the shot.** Add a slow push or drift on the finished clip (already 07's next step), and parallax from a depth map made with Depth-Anything-V2-**Small** (Apache-2.0; Large is CC-BY-NC). Keep the generation camera locked, because "restraint improves lip-sync: lock the camera" | ai-video-skill [S1a]; Kling realism habit "a human operator with visible imperfection" [S15c]; Depth-Anything licences [S34] | Camera 0.006–0.03 px/s vs ≥ 2 | Post only; re-check SyncNet and identity after the move | **T9, T10**, T11 |
| 7 | **Two people in one shot from LongCat 1.6** (multi-person script, two audio tracks), only for the few shots where a two-shot is essential | LongCat 1.6 card [S20]; WanGP's 1.6 support with two people [S30] | Multi-person framing (reference shot 3) | It is on disk; ComfyUI PR support for multi-person is **[UNVERIFIED]** | **T11** |
| 8 | **A cheap viseme check beside SyncNet**: from the forced word alignment we already make, mark bilabial closures (M/B/P) and require a closed mouth (inner-lip gap < threshold) at those instants. This is the same viseme classes and ±40 ms window that Motion Reel animates with | Motion Reel [S14a] | An independent lip-sync check, and closure errors (line C is bilabial-heavy) | A scorer function on existing landmarks | T9, T10, T11 |
| 9 | **Mouth interior**: route everything to LongCat (done in presenter-v1.1, mouth_detail 5.67 → 8.44, 08-MOUTH). Hold an **audio-guided face refiner** (TaoMate-FVSR or H3 Face Refiner) as a later option. TaoMate's licence and GPEN dependency are unverified, and H3's licence fails §4.1 | WanGP processing docs [S30c]; TaoMate card [S32] | Teeth and tongue | Licence verification first | T9 |
| 10 | **An identity calibration frame.** Add a "slight smile, mouth slightly open" version of the portrait to the still set, so the model has seen teeth. Use reference images with a clean, unobstructed mouth | ai-video-skill [S1b] | Mouth interior, lip-sync | One still, plus re-attestation (memory: a change of look needs a new face and re-attest) | T9 |
| 11 | **Measure drift over long takes** (sharpness and identity at 30/50/70 s as a share of frame 0) before trusting any model for long segments | The toolkit's SoulX/EchoMimic test [S2a] | Long presenter segments in a full episode | Scorer runs only | T10 |
| 12 | **Calibrate the automatic score against an outcome** (operator rubric now, platform retention later), or it rewards sameness | ClipForge [S7] | Every gate | Process | T10 |
| 13 | **Code-drawn cutaways.** Explainer graphics, diagrams, maps and data drawn by a deterministic `render(t)` page, captured frame by frame by headless Chrome. This is the picture source for item 2's cutaways. It runs on the CPU, not the GPU, so it adds no GPU crash risk, and any frame can be re-rendered after a crash. Use Lemo-Opuscar's MIT code; write our own style docs rather than shipping its CC BY-NC ones inside the studio | Lemo-Opuscar [S55]; also Remotion and Motion Reel (§3.2) | Render time per episode; on-screen variety; no mouth to fail during long lines | A Node and headless Chrome toolchain; one style built for the channel | T10 |
| 14 | **Re-voice a line that fails the ASR check.** The studio already measures heard-vs-written WER per line (`studio/stages/media.py`) and flags lines over the limit (`studio/checks/quality.py`). Lemo-Opuscar regenerates the line until it passes. Before building this, check whether the studio already re-voices failing lines; so far I have only seen it re-voice for pace (REQ-020) | Lemo-Opuscar [S55] | Spoken accuracy | Small | T10 |
| 15 | **Keep invariants apart from one example, and require a fresh treatment.** Keep the channel's look rules in one file and a single example in another. The writer drafts the shot plan before reading the example, and must differ from it in at least 4 of 6 aspects. This works against the sameness item 12 warns about | Lemo-Opuscar [S55] | Episode-to-episode variety | Process | T10 |

## 7. Recommendation under the zero-cost rule

**Stay local; borrow technique; add at most two open models.**

1. **T9 (livelier presenter).**
   - Keep presenter-v1.1 (all LongCat).
   - Run a prompt A/B first: item 4, timed acting direction, with "Static camera" removed. It needs
     no install and attacks the yaw floor directly.
   - Add the post camera drift (item 6) and a smile/mouth-open calibration still (item 10).
   - Defer face refiners until a licence clears.
2. **T10 (full episode).**
   - Make per-shot stills (item 1) and apply the cross-cut and cutaway rules (item 2), so only
     on-camera speech is lip-synced. At 457–508 s of render per output second (07), every second
     moved to B-roll saves about 8 minutes of GPU.
   - Add the critique loop and lessons file (item 5) to the B7E/B9Q reviewers.
   - Draw the cutaways in code (item 13), and score one segment with cutaways against the
     presenter-only version. Re-voice lines that fail the ASR check (item 14), and require a
     fresh treatment for each episode (item 15).
3. **T11 (acted scenes).**
   - Change the plan from "one model acts and talks" to the **two-stage route** (item 3).
   - Test LongCat 1.6's own multi-person mode only for unavoidable two-shots (item 7).
   - The candidates to download are InfiniteTalk (Apache-2.0) and Wan2.2-Animate-2 (Apache-2.0).
     Each needs a `licenses.yaml` row and a bake-off under the guard. WanGP is the low-VRAM route
     to both, but it is a large new stack on a host that crashes. Treat it as an option to
     evaluate after this GPU job ends, not a default.
4. **Do not adopt:**
   - MiniMax H3, by licence: its "display of outputs" ban covers the EU, UK, Korea and the US;
   - InfiniteYou and Depth-Anything-V2-Large (both non-commercial);
   - Colab free for automation (terms);
   - any cookie- or browser-automation access to consumer video apps (terms).
5. **Free cloud.** It is not a fit under the strict rule: Modal needs a card. If the operator
   accepts a card with a hard cap, Modal's $30 a month is the only free burst capacity worth
   having. It would be enough for a few hundred seconds of a 14B model's output at most
   **[UNVERIFIED throughput]**.

**Honest statement.** Sample-level acted scenes are **not reachable for free with reliability on
this hardware**. The reel has people driving, leaning out of a car door and walking across a car
park while talking, a moving camera, two people in one frame and a new set-up per shot. Others
reach that only with paid Seedance, Kling, Veo or OmniHuman.

The closest free path gives:

- **single-person** acted shots of 2–4 s, with the motion from a transferred phone performance or
  an i2v model, and lips laid on by InfiniteTalk V2V or LongCat;
- **cross-cut** singles rather than two-shots;
- a camera move added in post;
- per-shot stills for coverage.

Expect hours of render per minute of finished video. Expect fast actions, hands on objects and
two-person frames to fail more often than they pass. The one possibly-free hosted route,
Dreamina's daily credits with Seedance, is manual. Its commercial terms and real per-day yield are
unverified, so check it before counting on it.

**What changes for Tasks 9–11.**

- **T9:** unchanged in goal. Run the prompt A/B before any new model.
- **T10:** unchanged, plus the cutaway rule as a cost lever.
- **T11:** changes method (two-stage, single-person cross-cuts, two new Apache-licensed models to
  evaluate) and should carry this note's honest ceiling in its acceptance criteria.

---

## 8. Sources

All read on 2026-11-23 unless a date is given.

- [S1] https://github.com/0xadvait/ai-video-skill (README)
- [S1a] https://raw.githubusercontent.com/0xadvait/ai-video-skill/HEAD/LESSONS.md
- [S1b] https://raw.githubusercontent.com/0xadvait/ai-video-skill/HEAD/reference/real-person.md
- [S1c] https://raw.githubusercontent.com/0xadvait/ai-video-skill/HEAD/reference/failure-modes.md
- [S2] https://github.com/digitalsamba/claude-code-video-toolkit (README)
- [S2a] https://raw.githubusercontent.com/digitalsamba/claude-code-video-toolkit/HEAD/docker/modal-soulx/README.md
- [S2b] https://raw.githubusercontent.com/digitalsamba/claude-code-video-toolkit/HEAD/docs/modal-setup.md and `docs/ltx2.md`, `docs/qc.md`
- [S3] https://github.com/patraxo/ltx2-vidgen-skill (README, LICENSE)
- [S5] https://github.com/jnMetaCode/openshorts (README, README.en.md, `docs/cases/drama-convenience-store/README.md`, `src/pipeline/drama-local.mjs`)
- [S6] https://github.com/AsadMoulviDev/reel-video (README, `docs/zdr.md`)
- [S7] https://github.com/Johnson-Jia/video-clipforge (README)
- [S8] https://github.com/intelligent-iterations/ii-content-engine (README)
- [S8a] https://raw.githubusercontent.com/intelligent-iterations/ii-content-engine/HEAD/.claude/rules/grok-video-prompting.md
- [S9] https://gist.github.com/AKCodez/0d3f9874d0e147bd75a097ca0cc1dcc3
- [S10] https://github.com/zhuyansen/awesome-claude-video-skills (README)
- [S11] https://github.com/cclank/lanshu-create-ai-presenter-video (README)
- [S12] https://github.com/LordVayron/video-factory (README)
- [S13] Claude Code plugin directory listing "Remotion" (plugin search, 2026-11-23)
- [S13a] https://raw.githubusercontent.com/remotion-dev/remotion/main/LICENSE.md
- [S14] https://github.com/Aries-Spring/motion-reel (`skills/motion-reel/SKILL.md`)
- [S14a] same repo: `references/voiceover.md`, `references/lyrics.md`, `references/examples/lipsync_rig.js`
- [S14b] same repo: `prompts/critique-pass.txt`
- [S15] https://github.com/maciejdzierzek/kling-ai-prompt-generator
- [S15a] same repo: `skills/kling-ai/SKILL.md` (verified by its author against Kling docs on 2026-11-06)
- [S15b] same repo: `skills/kling-ai/references/pricing.md`
- [S15c] same repo: `skills/kling-ai/references/prompt-templates.md`
- [S16] Claude Code plugin directory listings for ManyMotions (plugin search, 2026-11-23)
- [S16a] https://www.manymotions.com/pricing
- [S17] https://github.com/CreativeClawCo/creative-claw-marketplace (README)
- [S17a] https://creativeclaw.co/pay-as-you-go-ai-video-generator/ and README pricing table
- [S17b] same repo: `plugins/creative-claw/skills/creativeclaw-ad-variations/references/video/heygen-lipsync.md`
- [S18] https://cellcog.ai/pricing
- [S20] https://huggingface.co/meituan-longcat/LongCat-Video-Avatar-1.6 (card); https://meigen-ai.github.io/LongCat-Video-Avatar-1.6-Page/
- [S21] https://huggingface.co/Wan-AI/Wan2.2-S2V-14B
- [S22] https://github.com/MeiGen-AI/InfiniteTalk; https://huggingface.co/MeiGen-AI/InfiniteTalk; https://docs.comfy.org/tutorials/video/wan/wan-infinitetalk
- [S23] https://raw.githubusercontent.com/Tencent-Hunyuan/HunyuanVideo-Avatar/main/README.md
- [S24] HF API: OmniAvatar/OmniAvatar-14B, acvlab/FantasyTalking, FrancisRing/StableAvatar, bytedance-research/HuMo
- [S25] https://huggingface.co/Soul-AILab/SoulX-FlashHead-1_3B (card, component licences); https://arxiv.org/abs/2602.07449
- [S26] https://huggingface.co/GAIR/daVinci-MagiHuman; https://arxiv.org/abs/2603.21986
- [S27] https://github.com/character-ai/Ovi; https://replicate.com/character-ai/ovi-i2v/readme
- [S28] https://huggingface.co/MiniMaxAI/MiniMax-H3
- [S28a] https://huggingface.co/MiniMaxAI/MiniMax-H3/raw/main/LICENSE; https://rits.shanghai.nyu.edu/ai/minimax-ships-h3-weights-with-the-us-and-eu-excluded/
- [S29] https://huggingface.co/Lightricks/LTX-2.5
- [S30] https://github.com/deepbeepmeep/WanGP (README, release notes 2026-11-08 to 2026-11-22)
- [S30a] https://raw.githubusercontent.com/deepbeepmeep/WanGP/main/LICENSE.txt
- [S30b] https://raw.githubusercontent.com/deepbeepmeep/WanGP/main/docs/MODELS.md
- [S30c] https://raw.githubusercontent.com/deepbeepmeep/WanGP/main/docs/PROCESSING.md
- [S31] https://huggingface.co/Wan-AI/Wan2.2-Animate-2-14B
- [S32] https://huggingface.co/TaoLiveAIGC/TaoMate-FVSR; https://comfyui-wiki.com/en/news/2026-11-14-taomate-fvsr
- [S33] HF API `models?author=Wan-AI` (newest first)
- [S34] HF API licence tags: black-forest-labs/FLUX.2-klein-4B, Qwen/Qwen-Image-Edit-2511, bytedance-research/USO, ByteDance/InfiniteYou, black-forest-labs/FLUX.2-dev, depth-anything/Depth-Anything-V2-Small and -Large
- [S40] https://support.google.com/gemini/answer/16275805
- [S40a] https://support.google.com/gemini/answer/16126339; https://www.tomsguide.com/ai/google-and-openai-are-cutting-back-free-usage-for-gemini-3-pro-and-sora-2-here-are-the-new-limits
- [S41] https://aistudio.google.com/docs/pricing
- [S42] https://dreamina.capcut.com/ai-video/free-ai-video-generator-usable-clips-guide-2026; https://dreamina.capcut.com/seedance/seedance-2-0-lite
- [S43] https://www.latestly.com/socially/technology/xai-restricts-grok-imagine-image-and-video-generation-to-supergrok-subscribers-ends-free-access-7365341.html; https://www.buildfastwithai.com/blogs/grok-imagine-video-1-5-review-2026
- [S44] https://flowith.io/blog/sora-2-access-guide-public-release; https://licenseorg.com/blog/sora-licensing-guide-2026
- [S45] https://magichour.ai/blog/meta-ais-vibes-feed
- [S46] Kling free tier: https://whichoneisreal.com/posts/kling-ai-free-tier-2026/; https://eesel.ai/blog/kling-ai-pricing
- [S47] Hailuo: https://wavespeed.ai/blog/cost-and-billing/hailuo-ai-pricing-2026/
- [S50] https://modal.com/pricing
- [S50a] https://frontend-deadbeef.modal.com/docs/guide/billing (Modal billing docs: "must have a payment method on file")
- [S51] https://gpuperhour.com/blog/free-cloud-gpus-and-credits; https://aimultiple.com/free-cloud-gpu
- [S52] https://research.google.com/colaboratory/faq.html
- [S53] https://huggingface.co/docs/hub/spaces-zerogpu
- [S54] https://www.usagepricing.com/blueprint/activity/lightning-ai-2026-09-21-gpu-rate-card-reprice; https://pricingsaas.com/companies/lightning/diffs/2026W46
- [S55] https://github.com/lemomo-ai/lemo-opuscar (README.md, TECHNIQUE.md, LICENSE; read 2026-11-24)
