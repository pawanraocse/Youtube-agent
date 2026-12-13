"""Durable state and the resume rule.

Renders take hours and will crash. The whole recovery story is one line:

    a step is skipped if and only if a `steps` row exists with a matching
    input_hash and status='ok'

Everything else here exists to make that line true and queryable.
"""

from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from studio.core.errors import PipelineHalt
from studio.core.schemas import GATES, NEW, Stage

SCHEMA = """
CREATE TABLE IF NOT EXISTS cohorts (
    id TEXT PRIMARY KEY, started_at TEXT, evaluated_at TEXT, verdict_json TEXT);

CREATE TABLE IF NOT EXISTS channels (
    id TEXT PRIMARY KEY, cohort_id TEXT, name TEXT, pack TEXT, format TEXT,
    niche_score REAL, platforms_json TEXT, affiliate_json TEXT,
    status TEXT DEFAULT 'live');

CREATE TABLE IF NOT EXISTS series (
    id TEXT PRIMARY KEY, channel_id TEXT, topic TEXT, demand_json TEXT,
    projected_rpm REAL, status TEXT DEFAULT 'active');

CREATE TABLE IF NOT EXISTS episodes (
    id TEXT PRIMARY KEY, series_id TEXT, number INTEGER, promise TEXT,
    state TEXT DEFAULT 'NEW', updated_at TEXT);

CREATE TABLE IF NOT EXISTS steps (
    episode_id TEXT, stage TEXT, input_hash TEXT, output_path TEXT,
    status TEXT, attempts INTEGER DEFAULT 0, error TEXT, wall_seconds REAL,
    PRIMARY KEY (episode_id, stage));

CREATE TABLE IF NOT EXISTS gates (
    episode_id TEXT, gate TEXT, iteration INTEGER, score_json TEXT,
    decided_by TEXT, decided_at TEXT, notes TEXT,
    PRIMARY KEY (episode_id, gate, iteration));

CREATE TABLE IF NOT EXISTS assets (
    sha256 TEXT PRIMARY KEY, kind TEXT, path TEXT, meta_json TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE IF NOT EXISTS characters (
    id TEXT PRIMARY KEY, name TEXT, role TEXT, version INTEGER DEFAULT 1,
    lora_path TEXT, trigger_token TEXT, voice_id TEXT, canon_json TEXT);

CREATE TABLE IF NOT EXISTS shots (
    episode_id TEXT, idx INTEGER, beat_id TEXT, character_ids TEXT,
    start_ms INTEGER, end_ms INTEGER, prompt_hash TEXT,
    still_sha TEXT, clip_sha TEXT, PRIMARY KEY (episode_id, idx));

CREATE TABLE IF NOT EXISTS posts (
    episode_id TEXT, platform TEXT, asset_sha TEXT, scheduled_at TEXT,
    posted_at TEXT, external_id TEXT, impressions INTEGER, views INTEGER,
    ctr REAL, watch_seconds REAL, revenue_cents INTEGER, variant TEXT,
    PRIMARY KEY (episode_id, platform, asset_sha));
"""


#: Leaves out the ids a local dry run records (MockPublish's `mock://<path>`).
_REAL_ONLY = " AND external_id NOT LIKE 'mock:%'"


@dataclass(frozen=True)
class StepResult:
    """What a stage produced, and whether it had to do any work to produce it."""

    stage: Stage
    output_path: str | None
    skipped: bool
    wall_seconds: float


class Store:
    def __init__(self, db_path: Path) -> None:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # ---- channels, series, episodes -------------------------------------

    def upsert_channel(self, **kw) -> None:
        cols = ", ".join(kw)
        marks = ", ".join("?" * len(kw))
        self.conn.execute(
            f"INSERT OR REPLACE INTO channels({cols}) VALUES ({marks})", tuple(kw.values())
        )
        self.conn.commit()

    def upsert_series(self, **kw) -> None:
        cols = ", ".join(kw)
        marks = ", ".join("?" * len(kw))
        self.conn.execute(
            f"INSERT OR REPLACE INTO series({cols}) VALUES ({marks})", tuple(kw.values())
        )
        self.conn.commit()

    def create_episode(self, episode_id: str, series_id: str, number: int, promise: str) -> None:
        self.conn.execute(
            "INSERT OR IGNORE INTO episodes(id, series_id, number, promise, state, updated_at)"
            " VALUES (?,?,?,?,?,?)",
            (episode_id, series_id, number, promise, NEW, _now()),
        )
        self.conn.commit()

    def episode_context(self, episode_id: str) -> dict | None:
        """Topic, pack and format for an episode, resolved through its channel.

        `studio brief` and `studio ingest` are handed only an episode id, and they
        must reconstruct exactly the inputs `pipeline.run` hashes — so this join,
        rather than re-passing --topic --pack --format on every call and risking a
        mismatch that silently re-runs every stage.
        """
        row = self.conn.execute(
            "SELECT e.id AS episode_id, e.number, e.series_id, s.topic, c.id AS channel_id,"
            " c.pack, c.format FROM episodes e"
            " JOIN series s ON s.id = e.series_id"
            " JOIN channels c ON c.id = s.channel_id WHERE e.id = ?",
            (episode_id,),
        ).fetchone()
        return dict(row) if row else None

    def episode_state(self, episode_id: str) -> str:
        row = self.conn.execute(
            "SELECT state FROM episodes WHERE id = ?", (episode_id,)
        ).fetchone()
        return row["state"] if row else NEW

    def set_episode_state(self, episode_id: str, state: str) -> None:
        self.conn.execute(
            "UPDATE episodes SET state = ?, updated_at = ? WHERE id = ?",
            (state, _now(), episode_id),
        )
        self.conn.commit()

    # ---- the resume rule -------------------------------------------------

    def completed(self, episode_id: str, stage: Stage, input_hash: str) -> str | None:
        """Return the recorded output path iff this exact step already succeeded."""
        row = self.conn.execute(
            "SELECT output_path FROM steps"
            " WHERE episode_id = ? AND stage = ? AND input_hash = ? AND status = 'ok'",
            (episode_id, stage.value, input_hash),
        ).fetchone()
        return row["output_path"] if row else None

    @contextmanager
    def step(self, episode_id: str, stage: Stage, input_hash: str):
        """Run a stage once. Records success, failure and wall time either way.

        Yields a one-item list the caller sets to the stage's output path.
        """
        started = time.monotonic()
        holder: list[str | None] = [None]
        self.conn.execute(
            "INSERT INTO steps(episode_id, stage, input_hash, status, attempts)"
            " VALUES (?,?,?,'running',1)"
            " ON CONFLICT(episode_id, stage) DO UPDATE SET"
            "   input_hash = excluded.input_hash, status = 'running',"
            "   attempts = steps.attempts + 1, error = NULL",
            (episode_id, stage.value, input_hash),
        )
        self.conn.commit()
        try:
            yield holder
        except Exception as exc:
            # A halt is the pipeline working: a lock waiting on a human, or a stage
            # waiting on an agent. It still bars `completed`, which matches 'ok'
            # alone, so the stage re-runs — it is only reported differently.
            status = "blocked" if isinstance(exc, PipelineHalt) else "failed"
            self.conn.execute(
                "UPDATE steps SET status = ?, error = ?, wall_seconds = ?"
                " WHERE episode_id = ? AND stage = ?",
                (status, str(exc), time.monotonic() - started, episode_id, stage.value),
            )
            self.conn.commit()
            raise
        self.conn.execute(
            "UPDATE steps SET status = 'ok', output_path = ?, wall_seconds = ?, error = NULL"
            " WHERE episode_id = ? AND stage = ?",
            (holder[0], time.monotonic() - started, episode_id, stage.value),
        )
        self.set_episode_state(episode_id, stage.value)
        self.conn.commit()

    # ---- gates -----------------------------------------------------------

    def record_gate(
        self, episode_id: str, gate: str, iteration: int, score: dict,
        decided_by: str | None = None, notes: str = "",
    ) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO gates"
            "(episode_id, gate, iteration, score_json, decided_by, decided_at, notes)"
            " VALUES (?,?,?,?,?,?,?)",
            (episode_id, gate, iteration, json.dumps(score),
             decided_by, _now() if decided_by else None, notes),
        )
        self.conn.commit()

    def gate_iterations(self, episode_id: str, gate: str) -> int:
        row = self.conn.execute(
            "SELECT COUNT(*) AS n FROM gates WHERE episode_id = ? AND gate = ?",
            (episode_id, gate),
        ).fetchone()
        return row["n"]

    def gate_is_open(self, episode_id: str, gate: str, *, human_only: bool = False,
                     allow_gates: bool = False) -> bool:
        """A lock opens only on a recorded decision. Never on a score alone.

        `--auto-approve` decisions are stored as `auto:<name>` so that they stay
        distinguishable forever: a real publish asks with human_only=True, and a dev
        run's stand-in decision can then never carry an episode onto a platform.
        `gates:<agents>` is the decision an `auto` channel records when every check
        passed; a real publish counts it only when the channel's policy says so
        (allow_gates). A `veto:` row is the operator stopping one, and never opens."""
        excl = ""
        if human_only:
            excl += " AND decided_by NOT LIKE 'auto:%'"
            if not allow_gates:
                excl += " AND decided_by NOT LIKE 'gates:%'"
        row = self.conn.execute(
            "SELECT 1 FROM gates WHERE episode_id = ? AND gate = ?"
            " AND decided_by IS NOT NULL AND decided_by != 'agent'"
            " AND decided_by NOT LIKE 'superseded:%' AND decided_by NOT LIKE 'veto:%'"
            + excl + " LIMIT 1",
            (episode_id, gate),
        ).fetchone()
        return row is not None

    def gate_vetoed(self, episode_id: str, gate: str) -> bool:
        """True once the operator has vetoed this lock: the gates may not reopen it."""
        return self.conn.execute(
            "SELECT 1 FROM gates WHERE episode_id = ? AND gate = ? AND decided_by LIKE 'veto:%' LIMIT 1",
            (episode_id, gate)).fetchone() is not None

    def gate_decision(self, episode_id: str, gate: str) -> tuple[str, str] | None:
        """(decided_by, decided_at) of the latest decision that holds the lock open."""
        row = self.conn.execute(
            "SELECT decided_by, decided_at FROM gates WHERE episode_id = ? AND gate = ?"
            " AND decided_by IS NOT NULL AND decided_by != 'agent'"
            " AND decided_by NOT LIKE 'superseded:%' AND decided_by NOT LIKE 'veto:%'"
            " ORDER BY iteration DESC LIMIT 1", (episode_id, gate)).fetchone()
        return (row[0], row[1]) if row else None

    def veto(self, episode_id: str, gate: str, by: str, note: str = "") -> None:
        """Stop an automatically opened lock: its open decisions are superseded and a
        `veto:` row stays, so the gates cannot open it again. A person still can."""
        self.conn.execute(
            "UPDATE gates SET decided_by = 'superseded:' || decided_by WHERE episode_id = ?"
            " AND gate = ? AND decided_by IS NOT NULL AND decided_by NOT LIKE 'superseded:%'"
            " AND decided_by NOT LIKE 'veto:%'", (episode_id, gate))
        self.record_gate(episode_id, gate, self.gate_iterations(episode_id, gate) + 1,
                         {"total": None, "veto": True}, decided_by=f"veto:{by}", notes=note)

    def channel_status(self, channel_id: str) -> str | None:
        row = self.conn.execute("SELECT status FROM channels WHERE id = ?", (channel_id,)).fetchone()
        return row[0] if row else None

    def set_channel_status(self, channel_id: str, status: str) -> bool:
        n = self.conn.execute("UPDATE channels SET status = ? WHERE id = ?", (status, channel_id)).rowcount
        self.conn.commit()
        return n > 0

    def supersede(self, episode_id: str, stages: list[str], gates: list[str]) -> int:
        """Make these steps run again and these locks need a fresh decision.

        Nothing is deleted: a step keeps its row with status 'superseded' (which the
        resume rule does not match), and a decision keeps its name prefixed
        'superseded:' (which `gate_is_open` does not count), so the history of who
        approved what, and when, survives a redo."""
        if not stages:
            return 0
        marks = ",".join("?" * len(stages))
        n = self.conn.execute(
            f"UPDATE steps SET status = 'superseded' WHERE episode_id = ? AND stage IN ({marks})",
            (episode_id, *stages)).rowcount
        if gates:
            gmarks = ",".join("?" * len(gates))
            self.conn.execute(
                f"UPDATE gates SET decided_by = 'superseded:' || decided_by WHERE episode_id = ?"
                f" AND gate IN ({gmarks}) AND decided_by IS NOT NULL"
                " AND decided_by NOT LIKE 'superseded:%'", (episode_id, *gates))
        self.conn.commit()
        return n

    def gate_trend(self, episode_id: str, gate: str) -> list[float]:
        rows = self.conn.execute(
            "SELECT score_json FROM gates WHERE episode_id = ? AND gate = ? ORDER BY iteration",
            (episode_id, gate),
        ).fetchall()
        return [json.loads(r["score_json"]).get("total", 0.0) for r in rows]

    # ---- reporting -------------------------------------------------------

    def posted_id(self, episode_id: str, platform: str, asset_sha: str, real: bool = False) -> str | None:
        """The idempotency key for publishing (REQ-046): a confirmed external id for
        this exact file on this platform means the upload already happened. On a real
        publish a local dry run's `mock:` id does not count: it never reached the platform."""
        row = self.conn.execute(
            "SELECT external_id FROM posts WHERE episode_id=? AND platform=? AND asset_sha=?"
            " AND external_id IS NOT NULL" + _REAL_ONLY * real, (episode_id, platform, asset_sha)).fetchone()
        return row[0] if row else None

    def next_post_slot(self, channel_id: str, platform: str, cap: int, gap_minutes: float) -> str | None:
        """None when the channel may post to `platform` now; otherwise the local time
        (`%Y-%m-%dT%H:%M:%S`) it may next post, under at most `cap` posts in any 24 hours
        and at least `gap_minutes` between two posts. Counts every episode of the channel."""
        rows = [r[0] for r in self.conn.execute(
            "SELECT p.posted_at FROM posts p JOIN episodes e ON e.id = p.episode_id"
            " JOIN series s ON s.id = e.series_id WHERE s.channel_id = ? AND p.platform = ?"
            " AND p.external_id IS NOT NULL AND p.posted_at >= ? ORDER BY p.posted_at DESC",
            (channel_id, platform, _at(time.time() - 86400)))]
        if cap <= 0:
            return "never (daily cap is 0)"
        now, due = time.time(), 0.0
        if rows:
            due = time.mktime(time.strptime(rows[0], "%Y-%m-%dT%H:%M:%S")) + gap_minutes * 60
        if len(rows) >= cap:
            due = max(due, time.mktime(time.strptime(rows[cap - 1], "%Y-%m-%dT%H:%M:%S")) + 86400)
        return _at(due) if due > now else None

    def record_post(self, episode_id: str, platform: str, asset_sha: str, external_id: str,
                    slot: str | None = None) -> None:
        """Written only on a confirmed id, never before the upload returns. `slot` names the
        file's place in the episode (master.mp4, v00.mp4) and is kept in `variant`."""
        self.conn.execute(
            "INSERT OR REPLACE INTO posts(episode_id, platform, asset_sha, posted_at, external_id, variant)"
            " VALUES (?,?,?,?,?,?)", (episode_id, platform, asset_sha, _now(), external_id, slot))
        self.conn.commit()

    def slot_post(self, episode_id: str, platform: str, slot: str, real: bool = False) -> str | None:
        """The external id already live in this slot, whatever cut it was: a re-cut master
        has a new sha, and posting it again would put the same video on the channel twice.
        On a real publish a `mock:` id from a local dry run is not live anywhere."""
        row = self.conn.execute(
            "SELECT external_id FROM posts WHERE episode_id=? AND platform=? AND variant=?"
            " AND external_id IS NOT NULL" + _REAL_ONLY * real + " ORDER BY posted_at LIMIT 1",
            (episode_id, platform, slot)).fetchone()
        return row[0] if row else None

    def upsert_character(self, c: dict) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO characters(id, name, role, version, canon_json, voice_id)"
            " VALUES (?,?,?,?,?,?)",
            (c["id"], c["name"], c["role"], c.get("version", 1), json.dumps(c.get("canon", {})),
             c.get("voice_id")))
        self.conn.commit()

    def character_ids(self) -> set[str]:
        return {r[0] for r in self.conn.execute("SELECT id FROM characters")}

    def episode_steps(self, episode_id: str) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT stage, status, attempts, wall_seconds, error FROM steps WHERE episode_id = ?",
            (episode_id,),
        ).fetchall()

    def list_episodes(self, channel_id: str | None = None) -> list[sqlite3.Row]:
        """Every episode, newest first, with its channel; only one channel's when named."""
        return self.conn.execute(
            "SELECT e.id, e.series_id, e.number, e.state, e.updated_at, e.promise, s.channel_id"
            " FROM episodes e LEFT JOIN series s ON s.id = e.series_id"
            + (" WHERE s.channel_id = ?" if channel_id else "") + " ORDER BY e.updated_at DESC",
            (channel_id,) if channel_id else ()).fetchall()

    def latest_gate(self, episode_id: str, gate: str) -> sqlite3.Row | None:
        """The newest iteration of a lock, whatever its decision: score_json and decided_by."""
        return self.conn.execute(
            "SELECT score_json, decided_by FROM gates WHERE episode_id = ? AND gate = ?"
            " ORDER BY iteration DESC LIMIT 1", (episode_id, gate)).fetchone()

    def episode_posts(self, episode_id: str) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            "SELECT platform, external_id, views FROM posts WHERE episode_id = ?", (episode_id,))]

    def live_posts(self) -> list[dict]:
        """Every post with a real platform id (not a mock), with its channel."""
        return [dict(r) for r in self.conn.execute(
            "SELECT p.episode_id, p.platform, p.external_id, p.posted_at, s.channel_id AS channel FROM posts p"
            " LEFT JOIN episodes e ON e.id = p.episode_id LEFT JOIN series s ON s.id = e.series_id"
            " WHERE p.external_id IS NOT NULL AND p.external_id NOT LIKE 'mock://%'")]

    def set_post_views(self, views: list[tuple[str, str, int]]) -> None:
        """(platform, external_id, views) for each post, written in one commit."""
        self.conn.executemany("UPDATE posts SET views = ? WHERE external_id = ? AND platform = ?",
                              [(v, ext, plat) for plat, ext, v in views])
        self.conn.commit()


def gate_for(stage: Stage) -> str | None:
    return GATES.get(stage)


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _at(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(epoch))
