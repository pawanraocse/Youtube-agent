---
id: 20261128-stills-with-unwanted-fig-5818a3
type: gotcha
subject: Stills with unwanted figures: crop, and move the clip
created: 2026-11-28
source: conversation
---
Prompt wording does not clear swimmers or bathers from an empty-sea still, because NO_FACES adds small distant figures. Negations such as 'no swimmers, no boats' even planted the objects they named (autotest-EP02 shots 14 and 82, 2026-11-28). What worked was cropping the clean region of the still to 1280x720 and writing it over the same file in stills/. A clip's cache key is the still's file name (studio/stages/media.py:310), so the old clip must be moved out of clips/ before studio redo --from B6 and make.
