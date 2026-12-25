"""Agent mode end to end, through the real CLI.

The load-bearing risk in M1 is that `studio ingest` computes a different
`input_hash` from the one `pipeline.run` hashes. Nothing would error — every
stage would simply re-run forever, and the resume rule is the invariant the whole
recovery story rests on. So it is tested through `main()` rather than in units.
"""

import json

import pytest

from studio import __main__ as cli


@pytest.fixture
def studio(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "DB", tmp_path / "studio.db")
    monkeypatch.setattr(cli, "ROOT", tmp_path)

    def call(*argv) -> tuple[int, dict]:
        code = cli.main(["--json", *argv])
        return code, json.loads(capsys.readouterr().out)

    return call


DEMAND = {
    "topic": "t", "rights_verdict": "clear", "rights_notes": "checked",
    "projected_rpm": 8.0, "demand_volume": 20000, "competition_density": 0.4,
    "angle": "the one nobody took", "evidence": ["comparable videos"],
}


def _run(studio):
    return studio("run", "--topic", "t", "--channel", "ch", "--providers", "agent")


def test_the_walk_stops_at_the_first_judgement_stage(studio):
    code, out = _run(studio)
    assert code == 4
    assert out["awaiting"] == "A1"
    assert out["agent"] == "studio-producer"


def test_an_ingested_stage_is_skipped_on_the_next_walk(studio, tmp_path):
    """The resume rule holds across the skill boundary, or every stage re-runs."""
    _run(studio)
    inp = tmp_path / "demand-in.json"
    inp.write_text(json.dumps(DEMAND))
    code, out = studio("ingest", "--episode", "ch-EP01", "--stage", "A1", "--input", str(inp))
    assert code == 0 and out["recorded"] is True
    assert out["computed"]["revenue_per_gpu_hour"] == 160.0

    code, out = _run(studio)
    assert out["awaiting"] == "A2"          # A1 was skipped, not re-run


def test_findings_record_nothing_so_the_stage_stays_undone(studio, tmp_path):
    _run(studio)
    inp = tmp_path / "bad.json"
    inp.write_text(json.dumps(DEMAND | {"projected_rpm": 0.5, "demand_volume": 100}))
    code, out = studio("ingest", "--episode", "ch-EP01", "--stage", "A1", "--input", str(inp))
    assert code == 4 and out["recorded"] is False

    code, out = _run(studio)
    assert out["awaiting"] == "A1"          # still owed


def test_a_gate_stage_may_not_be_ingested_as_a_step(studio, tmp_path):
    """B4 records no step, so the walk always reaches the gate and the lock."""
    _run(studio)
    _, out = studio("brief", "--episode", "ch-EP01", "--stage", "B4")
    assert out["agent"] == "studio-critic"
    from studio.core.briefs import SPECS
    from studio.core.schemas import Stage
    assert SPECS[Stage.B4_SCRIPT_REVIEW].records_step is False


def test_mock_mode_walks_every_stage_unattended(tmp_path, studio):
    """M0's acceptance, and the invariant M1 could have broken.

    This stopped at B9 between commits ff509e7 and the DEBT-003/004 fix: the mono
    fold-down check counted a BS.1770 channel-sum offset as phase cancellation,
    and the mock held a single frame that the freeze check rightly called a
    slideshow. B10 and B11 had no end-to-end coverage for that whole stretch.
    """
    code, out = studio("run", "--topic", "t", "--channel", "mk", "--providers", "mock",
                       "--auto-approve", "test")
    assert code == 0 and out["ok"] is True
    assert "awaiting" not in out
    assert out["ran"][-1] == "B11"
    assert out["verticals"] == 4     # one per run of a clippable beat, not one per sentence


def test_a_lock_waiting_on_a_human_is_blocked_not_failed(studio, tmp_path):
    """`status` must distinguish a decision the pipeline is waiting for from a
    defect, or an operator cannot tell which of the two they are looking at."""
    studio("run", "--topic", "t", "--channel", "mk", "--providers", "mock")
    _, out = studio("status")
    ep = next(e for e in out["episodes"] if e["episode"] == "mk-EP01")
    assert ep["blocked"] == ["B4"]
    assert ep["failed"] == []


def test_a_blocked_step_still_re_runs(studio, tmp_path):
    """'blocked' must never satisfy the resume rule — that would skip the gate."""
    from studio.core.schemas import Stage
    from studio.core.state import Store
    studio("run", "--topic", "t", "--channel", "mk", "--providers", "mock")
    store = Store(cli.DB)
    row = store.conn.execute(
        "SELECT status, input_hash FROM steps WHERE episode_id='mk-EP01' AND stage='B4'"
    ).fetchone()
    assert row["status"] == "blocked"
    assert store.completed("mk-EP01", Stage.B4_SCRIPT_REVIEW, row["input_hash"]) is None
    store.close()


def test_a_critique_counts_only_for_the_script_it_scored(tmp_path):
    """Found by the fable sample: a rejected first-draft critique left on disk let a
    rewritten script walk straight to LOCK 1 carrying the old, failing score."""
    from studio.core.briefs import script_sha
    from studio.pipeline import AwaitingAgent, Context, _critic_score
    ctx = Context(episode_id="e", topic="t", root=tmp_path, store=None, cas=None, fmt=None,
                  pack=None, providers={}, text_mode="agent")
    (tmp_path / "script.json").write_text('[{"text": "draft one"}]')
    (tmp_path / "critique.json").write_text(json.dumps({"total": 71.3}))       # rejected: never stamped
    with pytest.raises(AwaitingAgent):
        _critic_score(ctx)
    (tmp_path / "critique.json").write_text(json.dumps({"total": 84.0, "script_sha": script_sha(tmp_path)}))
    assert _critic_score(ctx) == 84.0
    (tmp_path / "script.json").write_text('[{"text": "draft two"}]')           # rewritten after scoring
    with pytest.raises(AwaitingAgent):
        _critic_score(ctx)


def test_make_picks_format_and_pack_and_stops_at_the_first_agent(studio, tmp_path):
    """F-3: `studio make` is `run` with the skill's shape table. It never thinks: it stops
    at A1 and names the producer and the brief, and a second call resumes, not restarts."""
    code, out = studio("make", "The Ramayana", "--kind", "epic", "--providers", "agent")
    assert code == 4 and out["awaiting"] == "A1" and out["agent"] == "studio-producer"
    assert out["episode"] == "the-ramayana-EP01"
    from studio.core.state import Store
    st = Store(tmp_path / "studio.db")
    row = st.conn.execute("SELECT format, pack FROM channels WHERE id='the-ramayana'").fetchone()
    st.close()
    assert tuple(row) == ("character-narrative", "mythology")
    code, again = studio("make", "The Ramayana", "--kind", "epic", "--providers", "agent")
    assert code == 4 and again["awaiting"] == "A1"


def test_a_critique_under_the_pass_mark_blocks_lock1_even_with_the_scripts_hash(tmp_path):
    """Found by the kids pilot: the critic copied script_sha from its brief, ingest refused its
    77.6, and the run opened LOCK 1 anyway as auto:<dev>."""
    from studio.core.briefs import script_sha
    from studio.core.config import Pack
    from studio.pipeline import Context, _critique_findings
    pack = Pack.load("mythology")
    dims = pack.rubric()["dimensions"]
    ctx = Context(episode_id="e", topic="t", root=tmp_path, store=None, cas=None, fmt=None,
                  pack=pack, providers={}, text_mode="agent")
    (tmp_path / "script.json").write_text('[{"text": "draft"}]')

    def critique(score, **extra):
        (tmp_path / "critique.json").write_text(json.dumps(
            {"total": score, "dimensions": {d: score for d in dims}, "script_sha": script_sha(tmp_path), **extra}))
    critique(77.6)
    assert [f.check for f in _critique_findings(ctx)] == ["score"]
    critique(84.0)
    assert _critique_findings(ctx) == []
    critique(79.0, escalated=True)                         # the cap: a person decides, not a finding
    assert _critique_findings(ctx) == []
