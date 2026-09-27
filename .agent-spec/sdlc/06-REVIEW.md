# Review — story-to-video-creator — 2026-09-27

Gate 6 review of the T-8 spoken-form normaliser (LLD §2.1, REQ-018 / US-011):
`studio/text/normalise.py` and `tests/test_normalise.py`. Reviewed as @REVIEWER,
edge cases executed rather than reasoned about. Blast radius: none — a leaf module
nothing imports yet.

## Verdict
APPROVED (two MINOR defects found and fixed during the review; re-verified).

## Findings
| Severity | file:line | Failure scenario | Fixed |
|---|---|---|---|
| MINOR | `studio/text/normalise.py` `_int_to_words` | A number ≥ 10¹⁵ (`to_spoken("9999999999999999 items")`) raised `IndexError` on `_SCALES[scale]`, contradicting the docstring's "Never raises" and able to abort a render on arbitrary script text. Now reads digit-by-digit above a trillion — no crash, no surviving glyph. | yes |
| MINOR | `studio/text/normalise.py` decimal pass | A comma-grouped bare decimal (`"1,234.5"`) produced `"onetwo hundred thirty-four point five"`: the decimal regex ignored the thousands comma, so the integer pass swallowed the `1,` fragment. Regex now consumes commas in the integer part → `"one thousand two hundred thirty-four point five"`. The `$1,234.50` currency path was already correct. | yes |
| NIT | `studio/text/normalise.py` integer pass | A leading minus is dropped: `"-5"` → `"-five"` (the sign is read literally by TTS, not spoken as "negative"). Left unfixed: no evidence negatives appear in this content, and adding sign handling now would be speculative (SIMPLICITY-FIRST rule 2). | no |
| NIT | `studio/text/normalise.py` `to_spoken` year pass | A 4-digit quantity in 1900–2099 (`"2025 tons"`) is read year-style (`"twenty twenty-five tons"`) rather than as a cardinal. Disambiguation is impossible without context; no glyph survives, so acceptance holds. Documented in the LLD as accepted. | no |

## Passes
- **Correctness:** traced money, percent, decimal, year, ordinal and plain-integer inputs
  end-to-end by execution. The two MINORs above were the only wrong outputs; both fixed and
  re-run. No silent fallback that invents a value — the fail-open cases (unknown glyphs,
  >trillion) are deliberate and leave no digit.
- **Hard rules (CLAUDE.md / CONSTITUTION):** pure, `from __future__ import annotations`, no
  `print`, no bare `except`, imports only stdlib (import-direction test enforces it). No
  duplicated calculation — `_int_to_words` is the single number-to-words implementation.
- **The change itself:** scope held to the pure function + tests; `b5_voice` wiring
  correctly deferred to LLD §2.4. No new abstraction beyond the one requirement-named
  function. Tests cover the boundary (zero, singular dollar, >trillion, comma decimal, ids,
  names, sentence-final period), not only the happy path.
- **Style:** naming and comment density match `checks/` and `core/`. No dead code, no orphans.

## Verification
`python3 -m pytest -q` → **110 passed** (T-8 suite: 21). Both fixes carry a regression test
(`test_absurdly_large_number_does_not_raise_and_leaves_no_glyph`, and the `1,234.5` row).

## Left for the user
Nothing. Both defects were code-owned and fixed; the two NITs are documented decisions, not
pending choices.

## Next gate
`/agent-spec-testing`.
