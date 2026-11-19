"""The one object every stage receives: where the episode lives, what it is made with,
and the store that records each step. Kept in `core` so the stage modules and the runner
can both import it without importing each other."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from studio.core.cas import AssetStore
from studio.core.config import ChannelPolicy, Format, Pack
from studio.core.state import Store

_REQUIRED = object()


@dataclass
class Context:
    episode_id: str
    topic: str
    root: Path            # channels/<slug>/episodes/EPnn
    store: Store
    cas: AssetStore
    fmt: Format
    pack: Pack
    providers: dict
    auto_approve_as: str | None = None   # mock/dev only; never a real publish path
    text_mode: str = "mock"              # "agent" hands the text stages to subagents
    policy: ChannelPolicy = field(default_factory=lambda: ChannelPolicy(slug=""))

    def path(self, *parts: str) -> Path:
        p = self.root.joinpath(*parts)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def write_json(self, name: str, data) -> Path:
        p = self.path(name)
        p.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return p

    def read_json(self, name: str, default=_REQUIRED):
        """The artefact `name`, parsed. With a `default`, a missing artefact returns it
        instead of raising, which is how an optional input (alignment, music) is read."""
        p = self.root / name
        if default is not _REQUIRED and not p.exists():
            return default
        return json.loads(p.read_text())

    def register_cast(self) -> list[dict]:
        """cast.json is the artefact; the characters table is the registry the picture
        checks read. In agent mode A4 arrives through ingest, so the registry is filled
        here, from the artefact, by every stage that depends on it."""
        cast = self.read_json("cast.json", [])
        for c in cast:
            self.store.upsert_character(c)
        return cast
