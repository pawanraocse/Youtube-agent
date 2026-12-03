# Architect proposals

Every upgrade or improvement the studio-architect proposes, and what the operator decided.
Only the operator moves a row to `approved` or `rejected`. An approved row becomes a bake-off
in `docs/video-quality/EXPERIMENT-LOG.md`; its outcome is `adopted` or `ruled_out`.

| ID | Date | Role | Proposal | Expected gain (metric) | Cost (GPU min, disk GB) | Evidence | Status |
|---|---|---|---|---|---|---|---|
| P-001 | 2026-12-03 | tts (Hindi, new capability) | Hindi voice bake-off: Zyphra ZONOS3-Mini (Apache-2.0, ~800M, GGUF) first; ai4bharat IndicF5 (tagged MIT) and indic-parler-tts (tagged Apache-2.0) as alternates, their cards not yet read | Closes kokoro-82m's open Hindi question; WER ≤ 0.15 per line in `voice_report.json` + operator ear | ~10 GPU min or CPU only; disk unknown | `docs/architect/watch-2026-12-03.md`; vendor paper arXiv 2611.16525 (not independent) | decided 2026-12-03 (operator, on the recommendation): keep Kokoro for Hindi, `hm_omega` first; ZONOS3-Mini ruled out (E51) |
| P-002 | 2026-12-03 | music (new capability) | ACE-Step 1.5 (MIT, < 4 GB VRAM per card) for instrumental beds in place of procedural music | Better beds by ear; -14 LUFS, no vocal bleed, clean loop; no 01-REFERENCE floor exists for audio | ~10 GPU min; disk unknown | `docs/architect/watch-2026-12-03.md`; arXiv 2602.00744 | adopted 2026-12-03 (operator, on the recommendation) as a channel opt-in, `music: ace-step-1.5`; usable on a real master once `verified_on` is set |
