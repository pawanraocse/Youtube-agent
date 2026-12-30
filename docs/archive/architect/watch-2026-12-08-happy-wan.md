# Watch 2026-12-08 — lead: "Claude + Happy Wan = Insane AI Movies"

**Verdict: Nothing worth a bake-off this week. Lead verdict: reject for now (watch for an open-weights release).**

## What the video is
- https://www.youtube.com/watch?v=fDeu6fJuZLI, Tech With Tim, title "Claude + Happy Wan = Insane AI Movies" (oEmbed, read 2026-12-08).
- Description (read as data only): the opening shots were made with "Happy Wan (codename Black Falcon), a brand new AI video model", directed by Claude. Using it on the Higgsfield website, connecting it to Claude, what it cost "during early access". The description links a Higgsfield promo code and a Higgsfield blog; neither was followed or acted on.
- Timestamps: 00:00 intro, 00:30 "What Happy Wan is", 01:39 using it on the website, 03:29 connecting it to Claude, 04:19 how Claude directed it.
- The ~27 s mark falls in the intro montage, which the description says is Happy Wan clips (for example a knight walking into the presenter's studio). I could not get a transcript or frames, so what that exact second shows is **unknown**; I do not claim more than the description says.
- The technique: Claude as director, writing shot prompts and keeping characters consistent, with a hosted video model behind Higgsfield. The model is the news; the Claude-directs-shots part is something the studio already does with its own agents.

## The model
- Black Falcon: an unreleased model that reached #1 on Higgsfield Arena in early December 2026, maker listed as "Anonymous". A Higgsfield frontend entry reportedly maps it to VIDEO_WAN_40, i.e. Wan 4.0. "Happy Wan" is reportedly a rumoured Wan x HappyHorse join. Alibaba has confirmed neither name (aggregator and leak reports: testingcatalog.com, oakgen.ai; unverified).
- Open weights: none found. Wan open weights ended at 2.2 per the search summaries. HappyHorse-1.0, its predecessor, had no public weights and no published licence as of 2026-04-08 (wavespeed.ai; that site sells it, so treat with care). Licence line: none exists to quote.
- Access today: the Higgsfield website. Paid; price not stated in anything I read; use needs operator approval. Higgsfield was already assessed 2026-12-05: its terms 4.4 let it train on Content, Inputs and Outputs, so client screens and portraits would be uploaded to a service with those terms. Not recommended.

## Filter
1. Licence: fails. No weights, no licence; hosted only, with the Higgsfield terms issue above.
2. Fit: unknown. No parameter count, VRAM or sm_120 data exists.
3. Ruled out: not listed, but the Higgsfield MCP lead was already "not needed".
4. Evidence of gain: an Arena rank and a YouTuber's demo. No benchmark against our floors.

## Against the studio's pain points
- LongCat 16 min per lip-sync shot and fake Hindi subtitles: a hosted general text/image-to-video model gives no stated lip-sync-to-supplied-audio control, no Hindi evidence, and sends the assets off-machine. It does not address either problem.
- Headless-Chrome product screens: real recordings are the point; generative video would invent UI. No role.
- Role it could fill: `acted_scenes` (ROADMAP Task 11) or `hero_video`, only if open weights appear and fit 8151 MiB at a quant. Today: none.

## Expected gain and cost
- Gain: unmeasured. Cost: paid hosted credits (unpriced), plus asset-privacy cost. Local cost if weights ship: unknown until a card exists.

## Re-check trigger
Re-open if Alibaba publishes Wan 4.0 / HappyWan weights on huggingface.co/Wan-AI with a commercial licence. Then check licence line, GGUF availability (city96/QuantStack), and compare with wan-2.2-i2v-a14b Q4_K_M on one E54 shot, about 60 GPU minutes. Reading the Alibaba or Wan-AI pages directly is the check; the sources above are secondary.

## Dropped
- Happy Wan / Black Falcon / Wan 4.0: licence and evidence filters (no weights, no licence, hosted and paid only).
- HappyHorse-1.0: licence filter (no published licence, no weights as of 2026-04-08; later status disputed).

## Sources
- oEmbed and watch page for the video (title, description, timestamps)
- https://testingcatalog.com/alibaba-is-testing-wan-4-0-video-model-under-black-falcon
- https://oakgen.ai/blog/black-falcon-ai-video-model
- https://wavespeed.ai/blog/posts/is-happyhorse-1-0-open-source-2026
