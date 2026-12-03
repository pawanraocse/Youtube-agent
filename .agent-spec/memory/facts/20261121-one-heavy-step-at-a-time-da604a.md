---
id: 20261121-one-heavy-step-at-a-time-da604a
type: constraint
subject: One heavy step at a time on this box
created: 2026-11-21
source: SESSION-SNAPSHOT 2026-11-21
---
Windows bugchecked (0x154 plus a WHEA fatal hardware error, also seen 2026-10-25) while two large HF downloads and a torch install ran together with WSL capped at 28GB; WSL is now capped at memory=24GB, so run one heavy download, install or render at a time and never raise the cap.
