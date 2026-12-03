---
id: 20261130-graph-caches-block-stash-12ba1a
type: gotcha
subject: graph caches block stash pop
created: 2026-11-30
source: conversation
---
After a branch checkout the SessionStart hook rebuilds the five .agent-spec/graph files, so a later git stash pop aborts with "would be overwritten"; they are generated, so git restore .agent-spec/graph/ then pop again is safe.
