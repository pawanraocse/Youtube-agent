"""CLI lane behaviour found by the durability samples: the A1 commission and the
season-aware episode resolve. Known-bad and known-good for each."""

import json
from pathlib import Path

import pytest

import studio.__main__ as cli
from studio.core.state import Store


@pytest.fixture
def studio_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "DB", tmp_path / "s.db")
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    return tmp_path


def _episode(tmp, season=1, fmt="ai-film"):
    eid, sid, root = cli.episode_paths("film", season, 1)
    st = Store(tmp / "s.db")
    st.upsert_channel(id="film", name="film", pack="mythology", format=fmt, status="live")
    st.upsert_series(id=sid, channel_id="film", topic="A fable")
    st.create_episode(eid, sid, 1, "A fable")
    st.close()
    root.mkdir(parents=True)
    return eid, root


def _demand(root, *, verdict="clear", rpm=0.5):   # below any floor at any budget
    p = root / "demand.json"
    p.write_text(json.dumps({"topic": "A fable", "rights_verdict": verdict, "rights_notes": "n",
                             "paying_alternative": "adult framing", "projected_rpm": rpm,
                             "demand_volume": 4000, "competition_density": 0.7, "angle": "a",
                             "evidence": ["e"]}))
    return p


def _ingest(eid, path, *extra):
    return cli.main(["--json", "ingest", "--episode", eid, "--stage", "A1", "--input", str(path), *extra])


def test_below_floor_blocks_and_says_who_can_commission_it(studio_dir, capsys):
    eid, root = _episode(studio_dir)
    assert _ingest(eid, _demand(root)) == 4
    assert "A1_COMMISSION --as <name>" in capsys.readouterr().out


def test_a_human_commission_records_a_below_floor_film(studio_dir):
    eid, root = _episode(studio_dir)
    path = _demand(root)
    assert _ingest(eid, path) == 4
    assert cli.main(["--json", "approve", eid, "A1_COMMISSION", "--as", "pawan"]) == 0
    assert _ingest(eid, path) == 0
    st = Store(studio_dir / "s.db")
    assert any(r["stage"] == "A1" for r in st.episode_steps(eid))
    st.close()


def test_a_commission_never_overrules_rights(studio_dir):
    eid, root = _episode(studio_dir)
    path = _demand(root, verdict="needs_change")
    assert _ingest(eid, path, "--auto-approve", "dev") == 4


def test_an_agent_score_alone_never_commissions(studio_dir):
    eid, root = _episode(studio_dir)
    path = _demand(root)
    _ingest(eid, path)
    _ingest(eid, path)
    st = Store(studio_dir / "s.db")
    assert st.gate_is_open(eid, "A1_COMMISSION") is False
    st.close()


def test_brief_for_a_later_season_reads_that_season_folder(studio_dir, capsys):
    eid, root = _episode(studio_dir, season=2)
    assert root.name == "S02EP01"
    assert cli.main(["--json", "brief", "--episode", eid, "--stage", "A1"]) == 0
    assert json.loads(capsys.readouterr().out)["write_to"] == str(root / "demand.json")


DIMS = ["source_fidelity", "hook_strength", "stakes_and_arc", "character_voice", "pacing", "sensitivity"]


def _critique(root, iteration, score=79.0, dims=DIMS, sha="current"):
    from studio.core.briefs import script_sha
    p = root / "critique.json"
    p.write_text(json.dumps({"gate": "LOCK1_SCRIPT", "iteration": iteration, "total": score,
                             "dimensions": {d: score for d in dims}, "passed": score >= 80,
                             "script_sha": script_sha(root) if sha == "current" else sha}))
    return p


def _b4(eid, path):
    return cli.main(["--json", "ingest", "--episode", eid, "--stage", "B4", "--input", str(path)])


def test_a_failing_critique_loops_to_the_writer_then_escalates_at_the_cap(studio_dir):
    """Found by the fable sample: 71.3 → 77.8 → 79.3 and then no way forward at all,
    because ingest refused every below-threshold critique and LOCK 1 was unreachable."""
    eid, root = _episode(studio_dir, fmt="character-narrative")
    (root / "script.json").write_text("[]")
    assert _b4(eid, _critique(root, 1, 71.0)) == 4
    assert _b4(eid, _critique(root, 2, 77.0)) == 4
    assert _b4(eid, _critique(root, 3, 79.0)) == 0
    saved = json.loads((root / "critique.json").read_text())
    assert saved["escalated"] is True and saved["trend"] == [71.0, 77.0, 79.0]
    st = Store(studio_dir / "s.db")
    assert st.gate_is_open(eid, "LOCK1_SCRIPT") is False       # escalation is not a decision
    st.close()


def test_a_malformed_critique_is_never_escalated(studio_dir):
    eid, root = _episode(studio_dir, fmt="character-narrative")
    (root / "script.json").write_text("[]")
    assert _b4(eid, _critique(root, 3, 79.0, dims=DIMS[:5])) == 4


def test_the_critic_cannot_declare_itself_at_the_cap(studio_dir):
    eid, root = _episode(studio_dir, fmt="character-narrative")
    (root / "script.json").write_text("[]")
    assert _b4(eid, _critique(root, 9, 40.0)) == 4


def test_malformed_critiques_do_not_use_up_iterations(studio_dir):
    eid, root = _episode(studio_dir, fmt="character-narrative")
    (root / "script.json").write_text("[]")
    _b4(eid, _critique(root, 1, 79.0, dims=DIMS[:5]))
    _b4(eid, _critique(root, 2, 79.0, dims=DIMS[:5]))
    assert _b4(eid, _critique(root, 3, 60.0)) == 4       # first real score goes back to the writer


def test_a_critique_of_an_older_draft_is_rejected_at_ingest(studio_dir, capsys):
    eid, root = _episode(studio_dir, fmt="character-narrative")
    (root / "script.json").write_text('["draft one"]')
    old = _critique(root, 1, 85.0)
    (root / "script.json").write_text('["draft two"]')
    capsys.readouterr()
    assert _b4(eid, old) == 4
    assert "stale" in capsys.readouterr().out


def test_a_dev_decision_never_satisfies_a_real_publish(tmp_path):
    from studio.core.state import Store
    st = Store(tmp_path / "s.db")
    st.record_gate("ep", "LOCK3_MASTER", 1, {"total": 90}, decided_by="auto:dev")
    assert st.gate_is_open("ep", "LOCK3_MASTER") is True
    assert st.gate_is_open("ep", "LOCK3_MASTER", human_only=True) is False
    st.record_gate("ep", "LOCK3_MASTER", 2, {"total": None}, decided_by="pawan")
    assert st.gate_is_open("ep", "LOCK3_MASTER", human_only=True) is True
    st.close()


def test_redo_reruns_from_a_stage_and_resets_only_later_locks(studio_dir, capsys):
    """After a fix to post, the master must be rebuilt and LOCK 3 re-decided; LOCK 1
    and LOCK 2 stand. Nothing is deleted and the decision history survives."""
    from studio.core.schemas import Stage
    eid, root = _episode(studio_dir, fmt="character-narrative")
    st = Store(studio_dir / "s.db")
    for s in ("B5", "B6", "B8", "B9"):
        with st.step(eid, Stage(s), "h") as out:
            out[0] = "x"
    for g in ("LOCK2_PICTURE", "LOCK3_MASTER"):
        st.record_gate(eid, g, 1, {"total": 90}, decided_by="pawan")
    st.close()
    assert cli.main(["--json", "redo", "--episode", eid, "--from", "B8"]) == 0
    st = Store(studio_dir / "s.db")
    assert st.completed(eid, Stage("B6"), "h") and not st.completed(eid, Stage("B8"), "h")
    assert st.gate_is_open(eid, "LOCK2_PICTURE") and not st.gate_is_open(eid, "LOCK3_MASTER")
    assert st.gate_iterations(eid, "LOCK3_MASTER") == 1      # history kept
    st.close()


def test_audition_speaks_one_passage_per_voice(tmp_path, capsys):
    """REQ-019, through the mock voice so it runs without weights."""
    assert cli.main(["--json", "audition", "--voices", "am_michael,bm_george", "--providers", "mock",
                     "--out", str(tmp_path)]) == 0
    files = json.loads(capsys.readouterr().out)["files"]
    assert set(files) == {"am_michael", "bm_george"} and all(Path(f).exists() for f in files.values())


def test_reingesting_a_storyboard_reruns_the_picture_and_resets_later_locks(studio_dir, monkeypatch):
    """EP02, 2026-11-29: a changed storyboard was ingested and `make` went straight to B9
    on the old picture, because B6 and B7 still read as done. A recorded ingest must
    supersede every later stage and lock; earlier ones stand."""
    from studio.core import briefs
    from studio.core.schemas import Stage
    eid, root = _episode(studio_dir, fmt="character-narrative")
    st = Store(studio_dir / "s.db")
    for s in ("B4S", "B5", "B6", "B7", "B8"):
        with st.step(eid, Stage(s), "h") as out:
            out[0] = "x"
    for g in ("LOCK1_SCRIPT", "LOCK2_PICTURE", "LOCK3_MASTER"):
        st.record_gate(eid, g, 1, {"total": 90}, decided_by="pawan")
    st.close()
    monkeypatch.setattr(briefs, "validate", lambda spec, raw, **kw: (raw, []))
    board = root / "storyboard.json"
    board.write_text(json.dumps({"shots": [{"chunk": 0, "prompt": "a changed shot"}]}))
    assert cli.main(["--json", "ingest", "--episode", eid, "--stage", "B4S", "--input", str(board)]) == 0
    st = Store(studio_dir / "s.db")
    assert not any(st.completed(eid, Stage(s), "h") for s in ("B5", "B6", "B7", "B8"))
    assert st.gate_is_open(eid, "LOCK1_SCRIPT")
    assert not st.gate_is_open(eid, "LOCK2_PICTURE") and not st.gate_is_open(eid, "LOCK3_MASTER")
    st.close()


def test_lock2_refuses_an_edit_review_of_another_picture(studio_dir):
    """The B7E review must name the picture that is on disk now, not one rendered before."""
    from studio.core.briefs import target_sha
    from studio.core.config import ChannelPolicy, Format, Pack
    from studio.core.schemas import Stage
    from studio.pipeline import AwaitingAgent, Context, _review
    eid, root = _episode(studio_dir, fmt="character-narrative")
    (root / "picture.mp4").write_bytes(b"old picture")
    (root / "edit_review.json").write_text(json.dumps(
        {"target_sha": target_sha(Stage.B7E_EDIT_REVIEW, root), "passed": True, "score": 100}))
    (root / "picture.mp4").write_bytes(b"new picture")
    ctx = Context(episode_id=eid, topic="t", root=root, store=Store(studio_dir / "s.db"), cas=None,
                  fmt=Format.load("character-narrative"), pack=Pack.load("mythology"), providers={},
                  text_mode="agent", policy=ChannelPolicy.for_episode(root))
    with pytest.raises(AwaitingAgent) as e:
        _review(ctx, Stage.B7E_EDIT_REVIEW)
    assert e.value.agent == "studio-editor"


def test_reingesting_an_identical_storyboard_keeps_later_steps_and_locks(studio_dir, monkeypatch):
    """Only a changed artefact invalidates what was built from it; the same bytes again
    must not make the operator re-approve LOCK 2 and LOCK 3."""
    from studio.core import briefs
    from studio.core.schemas import Stage
    eid, root = _episode(studio_dir, fmt="character-narrative")
    monkeypatch.setattr(briefs, "validate", lambda spec, raw, **kw: (raw, []))
    board = root / "board-in.json"
    board.write_text(json.dumps({"shots": [{"chunk": 0, "prompt": "a shot"}]}))
    ingest = ["--json", "ingest", "--episode", eid, "--stage", "B4S", "--input", str(board)]
    assert cli.main(ingest) == 0
    st = Store(studio_dir / "s.db")
    for s in ("B5", "B6", "B7", "B8"):
        with st.step(eid, Stage(s), "h") as out:
            out[0] = "x"
    for g in ("LOCK2_PICTURE", "LOCK3_MASTER"):
        st.record_gate(eid, g, 1, {"total": 90}, decided_by="pawan")
    st.close()
    assert cli.main(ingest) == 0
    st = Store(studio_dir / "s.db")
    assert all(st.completed(eid, Stage(s), "h") for s in ("B5", "B6", "B7", "B8"))
    assert st.gate_is_open(eid, "LOCK2_PICTURE") and st.gate_is_open(eid, "LOCK3_MASTER")
    st.close()
    board.write_text(json.dumps({"shots": [{"chunk": 0, "prompt": "a changed shot"}]}))
    assert cli.main(ingest) == 0
    st = Store(studio_dir / "s.db")
    assert not any(st.completed(eid, Stage(s), "h") for s in ("B5", "B6", "B7", "B8"))
    assert not st.gate_is_open(eid, "LOCK2_PICTURE") and not st.gate_is_open(eid, "LOCK3_MASTER")
    st.close()
