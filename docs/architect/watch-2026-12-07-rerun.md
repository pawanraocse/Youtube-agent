# Model watch, 2026-12-07 (rerun, supplements watch-2026-12-07.md)

**1 candidate worth a bake-off (a Hindi ASR gate, not in P-001 to P-009). Nothing else new worth a bake-off.**

Limits (read first):
- The shell was denied this run, so I could not run `scripts/hf_sweep.py` or diff the sweep against 12-05 mechanically. I reused `data/architect/hf-sweep-2026-12-07.json` (written 09:19 today) and read lines 2450-3650 by hand: the part the morning report did not read (it covered about lines 1-2450). The tail from about line 3650, the 26 papers and all `beyond_hf` pages other than ComfyUI (read this morning) were NOT read. "Nothing new" for those is unverified.
- Nothing was downloaded, installed or run. `ops/model-watch.yaml` was NOT edited (coordinator instruction). The morning report `watch-2026-12-07.md` is untouched.
- Already in PROPOSALS.md and not re-proposed: P-005 VoxCPM2, P-006 Chatterbox, P-008 IndicF5, P-009 Libra-TTS.

## Candidates

### Upgrades to an existing role

| Role | Candidate | NOT in P-001..P-009? | Expected gain (metric) | Cost (GPU min, disk GB) | Evidence | Licence (quoted) | Fit | sm_120 |
|---|---|---|---|---|---|---|---|---|
| align / Hindi script gate (`voice_report.json`) | **Qwen3-ASR-1.7B** (Qwen, 2.35B params per sweep, BF16) as a possible stronger Hindi checker than faster-whisper small (WER 0.30-0.42 on every Hindi voice, E51) at lower cost than large-v3 | **Yes, new** | Hindi WER of the gate on the 10-15 E51 lines vs large-v3 (the reference used in E51); only worthwhile if it matches large-v3 and is faster | About 10 GPU min; disk about 4.7 GB (2.35B x 2 B BF16, computed) or about 1.4 GB at Q4 (sweep `q4_gb`) | Vendor card multilingual table vs Whisper large-v3 (lower is better): CommonVoice 9.18 vs 10.77, MLC-SLM 12.74 vs 15.68, News-Multilingual (includes Hindi) 12.80 vs 14.80, but Fleurs++ 12.60 vs 8.16 where Whisper wins. No Hindi-only WER. Hindi is in the supported-language list | "License: apache-2.0" https://huggingface.co/Qwen/Qwen3-ASR-1.7B | VRAM: not stated on card (unknown). RAM: unknown. 2B BF16 plausibly fits 8151 MiB, not measured | unknown; plain PyTorch, card recommends FlashAttention 2 (a compiled op, sm_120 wheel unchecked) |

Important caveat: the card says word timestamps come from a separate Qwen3-ForcedAligner-0.6B that lists 11 languages, and Hindi is not among them. So this is a candidate for the **WER gate only**, not for replacing the aligner that feeds captions. Bake-off: score the same 10-15 Hindi lines used in E51 on all voices, compare per-line WER against large-v3 and wall seconds per audio second; floor is the per-line WER <= 0.15 gate on `voice_report.json`; run under `scripts/run_capped.sh`, one job at a time.

### New capabilities

None proposed.

## Role sweep (this run's additions only)

- **align / ASR:** cohere-transcribe-03-2026 (Apache-2.0, 2.07B) dropped: card says 14 languages, Hindi not one of them, and "no timestamp" support. Reson8/Rumble-2-Flash (Apache-2.0, 0.51B), Cactus-Compute/whistle (Apache-2.0), moondream/parakeet-ultra (CC-BY-4.0, 0.63B), TheStageAI/thewhisper-large-v3-turbo (CC-BY-4.0): no Hindi or timestamp evidence read; cards not read, unassessed.
- **music:** stabilityai/stable-audio-3-small-music licence `other`, not read, unassessed. Comfy-Org/ACE-Step-1.5 is already adopted.
- **hero_video / stills:** nothing in this slice beats the current roles; LTX-2.x and MiniMax-H3 families remain ruled out or licence `other`; FLUX.2-dev and FLUX.1-Kontext-dev licence `other` (FLUX non-commercial, matches the existing `ruled_out` reason).
- **presenter:** ampixa/talkinghead (Apache-2.0, 18 likes, created 2026-11-26): no card read, no evidence of gain over LongCat 1.6; unassessed, not proposed.
- **restoration / utilities:** kandinskylab/KVAE-2D-3.0 and KVAE-Audio-Stereo (MIT, 0.09B and 0.17B autoencoders): components, no studio role.

## Leads assessed

No new leads in the brief. Standing leads unchanged.

## Dropped

- cohere-transcribe-03-2026, cohere-transcribe-arabic-07-2026: Fit to the role, no Hindi, no timestamps.
- Reverb-TTS (software-mansion): Licence, cc-by-nc-4.0.
- nvidia/NVIDIA-Nemotron-3.5-Transcribe-30B-A4B (20.2 GB at Q4), ishiki-asr-1.0 (8.0 GB at Q4, 13.3B), GigaChat3.5-Omni-432B: Fit.
- nvidia nemotron-3.5-asr-streaming, LFM3-Audio/Omni, apple/DepthPro2-H, Hi3Dv1.0: Licence `other` or no studio role.
- Reza2kn/Shenava-Rizeh-v1.5: Licence gpl-3.0 and Persian-focused.
- Sulphur-2/3, FastFrames-L (apple-amlr), MiniMax-H3 variants: Licence unknown or `other`; FastFrames and MiniMax-H3 already in `ruled_out`.
- gemma-4, MiniCPM-o-4.5, Sage-Interaction: chat or any-to-any LLMs, no studio role.

## Lines for `ops/model-watch.yaml` (not applied)

```yaml
ruled_out:
  - {name: "cohere-transcribe-03-2026", why: "no Hindi (14 languages) and no timestamps, per card (watch 2026-12-07 rerun)"}
  - {name: "software-mansion/Reverb-TTS", why: "cc-by-nc-4.0 (watch 2026-12-07 rerun)"}
```
