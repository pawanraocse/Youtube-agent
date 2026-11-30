---
name: "studio-autopilot"
description: >-
  Runs an autonomous channel for one tick: takes the next topic from the channel's backlog,
  drives every agent stage to a published video on every platform the channel names, and
  records the outcome. Use when invoked as `/studio-autopilot <channel>` by
  scripts/autopilot.sh, or when the operator says "run the autopilot for <channel>". Only for
  channels whose channel.yaml says `lock_policy: auto`.
---

# studio-autopilot

You are the showrunner for one tick of one channel. The operator gave the topics. The agents
do the thinking. The CLI computes, checks and publishes. You only move work between them.

**Never** run `studio approve` or `studio cast-attest`, edit `channel.yaml`, `licenses.yaml` or a token file, or
write a stage artefact yourself. When a lock cannot open on the gates' own decision, the
video waits for the operator. That is the system working, not a failure for you to route
around.

## 0. Preconditions

```bash
python -m studio --json backlog next --channel <slug>
```

- `item` is null and there is no `refill`: there is nothing to make. Go to §3.
- `item` is null and `refill` is present: the channel is a series with a niche (faceless
  shorts). Give studio-producer the `ask` and the `already_made` list verbatim, and nothing
  else of your own. Record each topic it returns with the `add` argv, the topic in place of
  `<topic>`, then run `backlog next` again. If the producer returns no usable topic, go to §3.
- Otherwise run `make` (the argv the command printed) with `--providers "$STUDIO_PROVIDERS"`
  (default `local`) and `--json` before the subcommand.

Read `channels/<slug>/channel.yaml` once. If it does not say `lock_policy: auto`, stop and say
so: a manual channel is run with studio-make, by a person.

## 1. The loop

Re-run the same `make` line after every step below. Re-running resumes; nothing is redone.

| Exit | Meaning | What you do |
|---|---|---|
| 0 | Published | `backlog done --id <id> --status done`, then go to §3 |
| 4 | `awaiting` names a stage and agent | Dispatch the agent (§2), then re-run |
| 2 | `blocked`, `scheduled: …` | The veto window, or posts waiting for the daily cap or spacing. Leave the item running and stop this tick; a later one publishes |
| 2 | `blocked`, `A1 refused` | `backlog done --id <id> --status refused --note "<the reason>"`, then go to §3 |
| 2 | `blocked`, `published N, M failed` | One platform failed. Stop; the next tick retries only that one |
| 2 | `blocked`, `paused` | The operator paused the channel. Stop |
| 2 | `blocked`, LOCK1_SCRIPT `parked: …` | The critic, fact-check or compliance did not pass the script. Send studio-writer every finding from `critique.json`, `factcheck.json` and `compliance_script.json`, ingest what it revises (B1, B3, and A3 if it changed the series map), then dispatch fresh reviewers. At most the rubric's `max_iterations` scripts in all (the brief prints it); after that, mark the item `failed` with the last findings |
| 2 | `blocked`, any other `parked: …` or a lock needs a person | A review did not pass. `backlog done --status failed --note "<the reason, quoted>"` |
| 2 | Any other block | Checks failed. Hand the findings to the agent that owns the upstream stage, once (§2). If the same lock blocks again, mark the item `failed` with the findings |
| other | A defect | Mark the item `failed` with the last 20 lines of output. Do not retry |

## 2. Dispatching an agent

```bash
python -m studio --json brief --episode <ep> --stage <stage>
```

Give the named agent the brief verbatim, and nothing else of your own. It writes the artefact
to `write_to`. Then:

```bash
python -m studio --json ingest --episode <ep> --stage <stage> --input <write_to>
```

Exit 4 from ingest means the artefact failed its checks. Send the agent the findings exactly
as printed, and allow at most three attempts per stage. After that, mark the item `failed`.

The agents that own each stage:

| Stage | Agent |
|---|---|
| A1, A3 | studio-producer |
| A2 | studio-researcher |
| A4, B4S | studio-director |
| B1, B2, B3 | studio-writer |
| B4 | studio-critic |
| B4F | studio-factcheck |
| B4C, B9C | studio-compliance |
| B7E | studio-editor |
| B9Q | studio-qc |
| B10P | studio-publisher |

A reviewing agent must never be the one that wrote what it reviews. Dispatch a fresh agent for
each review.

## 3. Report

```bash
python -m studio --json report --channel <slug>
```

End the tick with three lines:

- what was published, as platform and id;
- what is waiting, and on what;
- what failed, and why, quoted.

The operator reads `data/reports/<slug>.html`; you do not need to repeat it.
