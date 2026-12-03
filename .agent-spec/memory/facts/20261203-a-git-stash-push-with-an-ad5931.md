---
id: 20261203-a-git-stash-push-with-an-ad5931
type: gotcha
subject: A `git stash push` with an
created: 2026-12-03
source: SESSION-SNAPSHOT 2026-12-03 — faceless shorts shipped end to end: EP01 published as a local drop
---
A `git stash push` with an untracked pathspec failed silently, and the follow-up `stash pop` tried an unrelated old stash and aborted. Nothing was lost, but never chain stash push and pop without checking the push.
