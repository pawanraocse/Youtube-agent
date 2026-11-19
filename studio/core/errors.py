"""Stops that are not failures.

A lock waiting on a human and a stage waiting on an agent are both the pipeline
working correctly. Recording them as failures makes `studio status` unreadable at
exactly the moment an operator needs it: after a long run, the one thing they must
know is whether the thing that stopped needs a decision or needs debugging.
"""

from __future__ import annotations


class PipelineHalt(RuntimeError):
    """The run stopped on purpose and is waiting for someone. Never a defect."""


class GateBlocked(PipelineHalt):
    """A lock did not open. Either a check failed or no human has decided yet."""


class AwaitingAgent(PipelineHalt):
    """A judgement stage has no ingested artefact yet.

    Not a failure. The run has walked as far as determinism can take it and is
    waiting for a Claude Code agent to do the thinking and hand the result back
    through `studio ingest`.
    """

    def __init__(self, stage: "Stage", agent: str, episode_id: str) -> None:
        self.stage, self.agent = stage, agent
        super().__init__(
            f"{stage.value} is owned by {agent} — run"
            f" `studio brief --episode {episode_id} --stage {stage.value} --json`"
        )
