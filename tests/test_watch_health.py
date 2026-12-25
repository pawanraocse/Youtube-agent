"""The model watch must not fail in silence. It runs Monday and Thursday (`studio-architect-watch.timer`)
as an unattended `claude -p`; from 2026-12-17 every run died on an expired sign-in and the newest report
stayed at 2026-12-14. `studio doctor` now says when the watch is overdue, and why."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from studio.doctor import watch_check


def _report(docs: Path, day: str) -> None:
    docs.mkdir(parents=True, exist_ok=True)
    (docs / f"watch-{day}.md").write_text("# watch\n")


def _log(logs: Path, stamp: str, text: str) -> None:
    logs.mkdir(parents=True, exist_ok=True)
    (logs / f"{stamp}.log").write_text(text)


def test_a_recent_report_passes(tmp_path):
    _report(tmp_path / "docs", "2026-12-24")
    check = watch_check(tmp_path / "docs", tmp_path / "logs", today=date(2026, 12, 25))
    assert check.ok and "watch-2026-12-24.md" in check.detail


def test_an_overdue_watch_whose_last_run_could_not_sign_in_names_the_fix(tmp_path):
    _report(tmp_path / "docs", "2026-12-14")
    _report(tmp_path / "docs", "2026-12-07-rerun")           # a suffixed report still dates by its day
    _log(tmp_path / "logs", "20261221-103416", "Failed to authenticate: this login reached its time limit")
    _log(tmp_path / "logs", "20261224-090122", "Failed to authenticate: this login reached its time limit")
    check = watch_check(tmp_path / "docs", tmp_path / "logs", today=date(2026, 12, 25))
    assert not check.ok
    assert "11 days" in check.detail and "2026-12-24 09:01" in check.detail
    assert "sign-in" in check.detail and "claude setup-token" in check.detail and "watch.env" in check.detail
    assert "sweep still ran" not in check.detail
    (tmp_path / "docs" / "sweep-2026-12-24.md").write_text("# sweep\n")
    check = watch_check(tmp_path / "docs", tmp_path / "logs", today=date(2026, 12, 25))
    assert not check.ok and "the sign-in-free sweep still ran: sweep-2026-12-24.md" in check.detail


def test_an_overdue_watch_with_no_run_at_all_says_the_timer_is_not_running(tmp_path):
    _report(tmp_path / "docs", "2026-12-14")
    check = watch_check(tmp_path / "docs", tmp_path / "logs", today=date(2026, 12, 25))
    assert not check.ok and "timer" in check.detail


def test_no_report_ever(tmp_path):
    check = watch_check(tmp_path / "docs", tmp_path / "logs", today=date(2026, 12, 25))
    assert not check.ok and "/studio-architect watch" in check.detail
