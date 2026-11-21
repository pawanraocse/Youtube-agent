# Autonomy Plan: topic in, published and monetised video out

Written 2026-11-18. It extends `IMPROVEMENT-PLAN.md` with one operator goal: the operator
supplies a topic and looks at the result; everything between those two points runs
unattended, on YouTube, Facebook, Instagram, TikTok and LinkedIn, with an AI human
presenting.

Effort: **S** under half a day, **M** a day or two, **L** several days. The two hard limits
from `IMPROVEMENT-PLAN.md` still hold: 8151 MiB of VRAM and zero marginal cost. Anything that
breaks one is marked **DECISION**.

---

## 1. What the operator does

| When | Operator action | Everything else |
|---|---|---|
| Once, at setup | Create the accounts, approve the apps, pass the platform audits, read the licences, connect payouts (section 4) | Cannot be automated: each platform requires the account holder |
| Any time | `studio make "<topic>"`, or add a line to `backlog.yaml` | Research, script, cast, voice, picture, edit, mix, QC, per-platform cut-downs, publish, analytics |
| Daily, optional | Open `studio report` | One page: what was published where, links, scores, GPU hours, 24-hour and 7-day numbers, and anything parked |
| Rarely | `studio pause <channel>`, `studio unpublish <post>` | Kill switch across every platform |

The operator is contacted only when an episode is **parked**: a gate failed more than its
iteration cap, a platform refused an upload, or a topic was refused by policy. A parked
episode is never published.

Decision recorded 2026-11-18: the operator chose topic-in, result-out. The three human locks
become agent gates on channels whose `lock_policy` is `auto` (section 3). The
non-negotiable refusals in section 3.3 stay on regardless of policy.

---

## 2. Platform research (checked 2026-11-18)

| Platform | What we post | Publishing API | Before posts can be public | Monetisation | Source |
|---|---|---|---|---|---|
| YouTube | Long master, plus Shorts | Data API `videos.insert`; since 2026-06-01 uploads have their own bucket of 100 calls a day at 1 unit each | OAuth consent and an API compliance audit; uploads from an unaudited project are restricted to private | Partner Program. No monetisation for channels where an AI persona gives health, legal, finance or politics advice, or whose videos feel templated | support.google.com/youtube/answer/1311392; developers.google.com/youtube/v3 quota reference (via outstand.so and blotato.com) |
| Instagram | Reels (9:16) | Graph API content publishing: create a container from a public video URL, poll until `FINISHED`, then publish | Business or Creator account, linked Facebook Page, Meta app review for `instagram_content_publish` | No general ad share; value is reach, affiliate links and brand deals | developers.facebook.com content-publishing; limit is 50 or 100 posts per 24 h (Meta's page states both), read it from `content_publishing_limit` |
| Facebook | Page Reels and video | Graph API, same Meta app | Same Meta app review | Content Monetization is invite-only; Reels must be at least 10 s; Meta deprioritises unoriginal and reposted content (2026-03) | facebook.com/business/help/1049081556813520; about.fb.com 2026-03 |
| TikTok | 9:16 cut-downs of at least 60 s | Content Posting API, direct post | Unaudited clients post only `SELF_ONLY` and to at most 5 users a day; an audit is required | Creator Rewards: 10,000 followers, 100,000 views in 30 days, Personal account, videos of at least 1 minute, and only in US, UK, DE, JP, KR, FR, MX, BR | developers.tiktok.com content-sharing-guidelines; support.tiktok.com creator-rewards-program |
| LinkedIn | Native video for gst-buddy (B2B) | Posts API; posting as an organisation needs Community Management API approval | Partner approval | None; value is leads for the product | outstand.so, blotato.com |
| X | Clips | Pay per use: $0.015 per post, $0.20 with a URL | Developer account | Creator revenue needs Premium | upload-post.com |

Consequences for the design:

1. **Correction to an earlier estimate:** YouTube's limit is now 100 uploads a day, not
   about 6. Upload quota is no longer a constraint.
2. **TikTok** is out of scope while the operator works from a country outside the Creator
   Rewards list, and TikTok is not available in India. Confirm the operator's country before
   any TikTok work.
3. **X** breaks zero marginal cost. **DECISION**; deferred.
4. **Cross-posting the identical file** to every platform invites the originality penalties
   on YouTube, Meta and TikTok. Each platform gets its own cut, its own hook, its own
   caption, and no other platform's watermark.
5. **Aggregators** (Upload-Post, Blotato, Ayrshare) hold the app reviews and audits for you,
   for a monthly fee. **DECISION**: it trades zero marginal cost for skipping three review
   processes. Default is direct APIs.

---

## 3. Autonomous gates

### 3.1 Lock policy

`channels/<slug>/channel.yaml` gains `lock_policy: manual | auto` and `veto_hours: <n>`
(default 0). With `auto`, a gate opens when every check in its row of 3.2 passes, recorded
as `decided_by = "gates:<agent-list>"`. `gate_is_open(..., human_only=True)` in
`studio/core/state.py` accepts `gates:` decisions only on an `auto` channel. The dev
shortcut `auto:<name>` (`Context.auto_approve_as`) still never counts for a real publish.
With `veto_hours > 0`, a passed LOCK 3 schedules the publish that many hours out and the
report shows a Stop button.

### 3.2 What opens each lock

| Lock | Opens when | Owner |
|---|---|---|
| LOCK 1, script | Critic score at or above the pack rubric's pass mark; every claim tied to a source and re-verified by the fact-checker; compliance pass; variety check pass | studio-critic, studio-factcheck, studio-compliance |
| LOCK 2, storyboard | Contact sheet (F-1) rendered; every shot has a registered character and a transition; slideshow risk under the channel threshold; presenter shots within the GPU budget | studio-director, studio-qc |
| LOCK 3, master | Measured scores replace the constants at `studio/pipeline.py:195` (88.0) and `:212` (90.0): lip-sync offset, face identity against the reference portrait, ASR word error rate of the master against the script, loudness and true peak, captions, promise check (every claim in title and hook appears in the video), real-media check, disclosure, licences; compliance re-run on the final cut | studio-qc, studio-compliance |

A gate that fails is retried upstream up to `max_iterations`, then the episode is parked.

### 3.3 Refusals that no policy turns off

- Health, legal, finance and politics advice delivered by an AI persona, on any channel
  that monetises. Checked at A1 and again at LOCK 1. The producer's guidance that steers
  toward high-RPM finance (`.claude/agents/studio-producer.md:66`) changes accordingly.
- A character that resembles a real, identifiable person (H-4).
- A realistic depiction of an event that did not happen, presented as real.
- Publishing with `containsSyntheticMedia` (or the platform's equivalent AI label) off.
- A topic the variety check finds too close to the channel's last 10 episodes.

---

## 4. One-time setup only the operator can do

| # | Step | Platform |
|---|---|---|
| S-1 | Read model licences and set `verified_on` in `licenses.yaml` (incl. lip-sync and face-embedding weights) | All |
| S-2 | Google OAuth client, `studio youtube-auth`, then the YouTube API compliance audit | YouTube |
| S-3 | Instagram Business or Creator account, linked Facebook Page, Meta app, app review for publishing permissions | Instagram, Facebook |
| S-4 | TikTok developer app and Content Posting API audit (only if in an eligible country) | TikTok |
| S-5 | LinkedIn app and Community Management API approval for the gst-buddy page | LinkedIn |
| S-6 | Payout and tax details in each monetisation programme | All |
| S-7 | A public HTTPS location for Meta and TikTok to pull video from (both fetch by URL). **DECISION** if it costs money | Instagram, Facebook, TikTok |

Platform reviews take calendar time; start S-2 to S-5 on day one, in parallel with the build.

---

## 5. The agent team

LLM agents make judgements; code and GPU models make pixels and sound. No agent is added
per rendering step.

| Agent | Owns | State |
|---|---|---|
| **studio-showrunner** | Takes the topic, walks the stages, chooses retries, parks an episode, writes the report. Never edits another agent's output | New |
| studio-producer | A1 demand and per-platform fit, A3 series map | Exists; add the sensitive-topic refusal and per-platform fit |
| studio-researcher | A2 sources tied to claims | Exists |
| **studio-factcheck** | Re-verifies every script claim against its tiered source after B3 | New |
| studio-writer | B1 to B3, plus per-platform hooks and captions for cut-downs | Exists; extend |
| studio-critic | B4 craft score | Exists |
| **studio-compliance** | Policy per platform, AI labels, likeness, variety check; at LOCK 1 and LOCK 3 | New |
| studio-director | A4 cast and look, storyboard, presenter blocking and per-line delivery tags | Exists; extend |
| **studio-editor** | After B6: trims, B-roll swaps, transitions, music cues on the rough cut | New |
| **studio-qc** | LOCK 2 and LOCK 3 measured scores | New |
| **studio-publisher** | Per-platform metadata, chapters, hashtags, schedule; calls the publish providers | New |
| **studio-analyst** | Pulls 24-hour and 7-day metrics and comments per platform; proposes next topics and lessons | New |

Headless running: the showrunner runs through `claude -p` (or the Claude Agent SDK) from a
systemd timer, with tool permissions fixed in `.claude/settings.json`, so no prompt waits on
a person. Comments are read and clustered, never answered automatically.

---

## 6. Build phases

Each phase ends with a real render the operator watches in the report before the next
starts.

| Phase | Contents | Done when | Size |
|---|---|---|---|
| 0 | Section 4 setup started; first unlisted YouTube upload; `studio doctor --live` | One real video id recorded | Operator, 1–3 weeks of review time |
| 1 | Autonomous gates and safety: lock policy, sensitive-topic guard, variety check, studio-factcheck, studio-compliance, studio-qc with measured LOCK 3 scores, `studio pause`, `studio report` | A topic goes from `studio make` to an approved master with no human command, and a finance-advice topic is refused | 2 weeks |
| 2 | AI human: talking-head spike (FLUX portrait, idle base clip, Kokoro, MuseTalk; measure VRAM and seconds per second), then show bible (H-5), identity check (H-3), presenter format (H-6), graphics (V-2), upscaling (V-7) | A supplied topic yields an episode where the host speaks on camera, lip-synced, and passes the identity check | 3 weeks, after the spike says go |
| 3 | Multi-platform: one `PublishProvider` per platform behind `studio/providers/base.py:55`; verticals wired to real masters (P-5); per-platform cuts and captions; Meta (Instagram and Facebook) first, then LinkedIn, then TikTok | One episode is live on YouTube, Instagram and Facebook with platform-specific cuts | 2 weeks |
| 4 | Scheduler: systemd timer, backlog picker, per-platform cadence, retries, quota tracking, parked-episode alerts; GPU batching by model across episodes; E-3 throughput measured | A week of backlog runs with no operator command | 1 week |
| 5 | Learning loop: studio-analyst, metrics and comment pull per platform, topic proposals into `backlog.yaml`, A/B packaging (D-3) | The report shows what worked and the next topics it chose | Ongoing |

Throughput target is set after E-3 measures GPU hours per episode; it is not guessed here.

---

## 6a. Build status (2026-11-18)

Validation: `.agent-spec/sdlc/08-VALIDATION-AUTONOMY.md`. Fast suite 299 passed, 6 skipped;
slow suite 3 passed.

| Phase | State |
|---|---|
| 0 | Not started: operator setup (section 4) |
| 1 | Built and tested: `lock_policy`, `veto_hours`, `visibility` in `channel.yaml`; `gates:` and `veto:` decisions; sensitive-topic and variety checks (`studio/checks/policy.py`); measured LOCK 2 and LOCK 3 scores (`studio/checks/quality.py`); agents studio-factcheck, -compliance, -editor, -qc; `studio pause`, `resume`, `veto`, `report` |
| 2 | Partly built: `talk` kind, `formats/presenter.yaml`, `packs/general.yaml`, presenter shots in the storyboard, MuseTalk provider slot. The MuseTalk spike was done on 2026-11-21: `command.json` is written, it peaked at 7,731 MiB and took 177.5 s per 5 s shot (IMPROVEMENT-PLAN H-2). The SyncNet lip-sync score was built the same day: the wrapper corrects MuseTalk's 3-frame lead and scores each clip, and the corrected 5 s clip scored 1.0. A licensed identity model is not done, so a real presenter master is still held at LOCK 3 for identity only |
| 3 | Built against fakes: `studio/providers/meta.py` (Instagram, Facebook), `tiktok.py`, `linkedin.py`; the `live` provider set; per-platform captions from studio-publisher (B10P), disclosure appended in code; partial-failure retry. No real upload yet |
| 4 | Built: `studio backlog`, `scripts/autopilot.sh` (flock, `claude -p /studio-autopilot`), `ops/systemd/` timers (not installed), per-platform daily caps and spacing (`daily_caps`, `min_gap_minutes` in `channel.yaml`; defaults in `config.DAILY_CAPS`). Posts over the cap wait with `scheduled:` and a later tick posts them. An episode's backlog item stays running until its last post, so the next topic starts after that |
| 5 | Built: `studio metrics` reads counts from all five platforms and the last 14 days of comments (none from TikTok, which has no API for them) into `data/metrics/latest.json`; studio-analyst reads it. Comments are never answered |

The "studio-showrunner" of section 5 is the `studio-autopilot` skill run by `claude -p`;
no separate agent file was needed. `backlog.yaml` became `channels/<slug>/backlog.json`
behind `studio backlog`.

---

## 7. Open decisions

1. **Cloud spend** for avatar and voice realism (a local 8 GB stack has a quality ceiling).
2. **Aggregator or direct APIs** for publishing.
3. **X**, at $0.015 to $0.20 per post.
4. **Public video hosting** for Meta and TikTok pull-from-URL (S-7).
5. **Operator country**, which decides TikTok.
6. **`veto_hours`** per channel: 0 is fully unattended.
