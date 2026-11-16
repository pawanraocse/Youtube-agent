# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-16. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

# Session Snapshot — 2026-11-16 (close)

## Session Summary
The operator asked for a commit, and the work is committed as `92e0852` on `feat/real-media-studio`. It is not pushed and not merged. The commit holds:
- all studio code and tests;
- formats, packs and rubric, and `licenses.yaml`;
- the director agent and the studio-make skill;
- gate docs 05–08, the snapshot and the memory facts;
- the fable sample's text artefacts.

Rendered media under `channels/` (about 958 MB) is now git-ignored. It can be regenerated from the committed artefacts.

Left uncommitted on purpose:
- the agent-spec tooling changes that predate this session (`.agent-spec/bin`, graph, metrics, `.cursor`, `TODO.md`, `team.yaml`);
- the stopped example runs `channels/gstbuddy/` and `channels/ramayana/`.

## Current Pipeline Gate
Gate 8 recorded: SHIP to the operator. No requirement is FAIL, and 201 tests pass with the GPU suite.

## Open Items
- **The film is not published.** The /goal stop hook keeps blocking on the publish step. The operator chose "Not now" for all three operator-only steps:
  1. read the 5 model cards and set `verified_on` in `licenses.yaml`;
  2. save a Desktop OAuth client at `data/youtube/client_secret.json`, then run `studio youtube-auth`;
  3. run `studio approve fablelab-EP01 LOCK1_SCRIPT|LOCK2_PICTURE|LOCK3_MASTER --as <name>`.

  After those, the upload is `studio run --topic "The Lion and the Mouse: an Aesop fable as an AI short film" --channel fablelab --format ai-film --pack mythology --providers youtube`. It goes up unlisted and flagged as synthetic.
- **The agent must not do any of these steps.** Setting `verified_on` or approving locks itself would break CONSTITUTION §3–4.
- **No PR opened, nothing merged.** Merging is a hard stop in CLAUDE.md.

## Corrections to My Own Earlier Work
The earlier "(later)" section says "Not committed". That is superseded by `92e0852`.

## Next Session: Load These Files
`.agent-spec/sdlc/08-VALIDATION.md`, `licenses.yaml`, `.claude/skills/studio-make/SKILL.md`

## Open Decisions Requiring Developer Input
- Publish the fable now, or start a real series (Ramayana, gst-buddy) first?
- Push the branch and open a PR?

---

