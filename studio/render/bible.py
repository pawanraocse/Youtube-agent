"""The series bible: one Markdown document holding a whole series as the stages left it.

The operator gives a topic; lane A researches it, maps it into seasons and episodes and casts
it; lane B writes and boards each episode. Each stage writes its own JSON, which is right for
the next stage and hard for a person to read in one sitting. This module turns those
artefacts into `channels/<slug>/BIBLE.md`: why the series is worth making, the research, every
season and episode, the cast and their voices, the look, every script line by speaker, and how
long the picture will take. It reads artefacts only and invents nothing; a stage that has not
run is named as not done yet, with the agent that owes it.
"""

from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path

from studio.core.config import ChannelPolicy

#: Measured wall seconds per shot on this machine, for the render estimate. Wan 2.2 I2V A14B:
#: about 700 s a clip (EXPERIMENT-LOG E53/E54, Hindi cartoon pilot; 198-319 s when the weights are
#: warm). LongCat-Video-Avatar 1.6, one 93-frame talking segment: 891.7 s (E55). Stills, parallax,
#: charts and drawn cutaways take minutes, not hours, and are left out.
SECONDS_PER_SHOT = {"aivideo": 700.0, "presenter": 892.0}

LOCKS = ("LOCK1_SCRIPT", "LOCK2_PICTURE", "LOCK3_MASTER")


def _read(path: Path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def _episode_dir(season: int, number: int) -> str:
    """The folder name `studio expand` gives an episode (season 1 keeps EPnn)."""
    return f"EP{number:02d}" if season == 1 else f"S{season:02d}EP{number:02d}"


def _pilot(channel_dir: Path) -> Path:
    """The episode that holds the series artefacts: the first with a series map, else the first
    with a demand verdict."""
    episodes = sorted(p for p in (channel_dir / "episodes").glob("*") if p.is_dir()) \
        if (channel_dir / "episodes").is_dir() else []
    for name in ("series.json", "demand.json"):
        for p in episodes:
            if (p / name).exists():
                return p
    raise FileNotFoundError(f"{channel_dir} has no demand.json yet — start the series with "
                            f"`studio make \"<topic>\" --channel {channel_dir.name}`")


def _cell(text) -> str:
    return " ".join(str(text if text is not None else "").split()).replace("|", "\\|")


def _todo(stage: str, agent: str) -> str:
    return f"_{stage} not done yet: owed by `{agent}`._\n"


def _score(demand: dict, policy: ChannelPolicy, format_name: str, pack_name: str) -> tuple[float, float, float] | None:
    """(revenue per GPU hour, GPU hours an episode, the pack's floor) as A1 ingest computes them on
    this channel, since the producer's file does not carry the score; None without the inputs."""
    if format_name == "unknown" or pack_name == "unknown" or not all(
            isinstance(demand.get(k), (int, float)) for k in ("projected_rpm", "demand_volume", "competition_density")):
        return None
    from studio.core.briefs import _score_demand
    from studio.core.config import Format, Pack
    fmt = policy.apply(Format.load(format_name))
    floor = float(Pack.load(pack_name).demand.get("min_revenue_per_gpu_hour", 4.0))
    return _score_demand(dict(demand), fmt)["revenue_per_gpu_hour"], fmt.gpu_budget_hours, floor


def render_bible(channel_dir: Path, states: dict[str, dict], *, format_name: str, pack_name: str) -> str:
    """The bible's Markdown. `states` maps an episode folder name (EP01, S02EP01) to
    {id, state, locks: {gate: (decided_by, decided_at)}} as the store holds them."""
    channel_dir = Path(channel_dir)
    pilot = _pilot(channel_dir)
    policy = ChannelPolicy.load(channel_dir)
    demand = _read(pilot / "demand.json", {})
    sources = _read(pilot / "sources.json")
    series = _read(pilot / "series.json")
    cast = _read(pilot / "cast.json")
    topic = (series or {}).get("topic") or demand.get("topic") or channel_dir.name
    out: list[str] = [f"# {topic} — series bible", ""]

    audience = {"kids": "kids (made for kids on YouTube)", "family": "family (all ages; not made for kids)",
                "general": "general"}[policy.audience]
    out += ["| | |", "|---|---|",
            f"| Channel | `{channel_dir.name}` |",
            f"| Audience | {audience} |",
            f"| Motion | {policy.motion} |",
            f"| Language | {policy.language or 'not set'} |",
            f"| Platforms | {', '.join(policy.platforms)} |",
            f"| Format · pack | {format_name} · {pack_name} |",
            f"| Written | {time.strftime('%Y-%m-%d %H:%M')} from the stage artefacts; regenerate with "
            f"`studio bible --channel {channel_dir.name}` |", ""]

    out += ["## 1. Why this series (A1, studio-producer)", ""]
    if demand:
        out += [f"**Angle.** {demand.get('angle') or 'not stated'}", "",
                f"**Rights.** {demand.get('rights_verdict', 'not stated')} — {demand.get('rights_notes') or ''}".rstrip(" —"),
                ""]
        if demand.get("paying_alternative"):
            out += [f"**The version that pays.** {demand['paying_alternative']}", ""]
        score = _score(demand, policy, format_name, pack_name)
        out += ["| Views per video (expected) | RPM (USD) | Competition (0-1) | Revenue per GPU hour (USD) |",
                "|---|---|---|---|",
                f"| {_cell(demand.get('demand_volume', '—'))} | {_cell(demand.get('projected_rpm', '—'))} | "
                f"{_cell(demand.get('competition_density', '—'))} | "
                f"{_cell(score[0] if score else demand.get('revenue_per_gpu_hour', '—'))} |", ""]
        if score and score[0] < score[2]:
            st = states.get(pilot.name) or {}
            done = (st.get("locks") or {}).get("A1_COMMISSION")
            eid = st.get("id") or f"{channel_dir.name}-{pilot.name}"
            out += [f"**Commission.** ${score[0]:.1f} per GPU hour at {score[1]:g} GPU hours an episode is under "
                    f"the {pack_name} floor of ${score[2]:.1f}. "
                    + (f"Commissioned anyway by {done[0]} on {done[1]}." if done else
                       f"Nothing past A1 runs until the operator commissions it: "
                       f"`studio approve {eid} A1_COMMISSION --as <name>`."), ""]
        if demand.get("competitors"):
            out += [f"**Already serving it.** {', '.join(map(str, demand['competitors']))}", ""]
    else:
        out.append(_todo("A1", "studio-producer"))

    out += ["## 2. Research (A2, studio-researcher)", ""]
    if sources is None:
        out.append(_todo("A2", "studio-researcher"))
    else:
        if (pilot / "research.md").exists():
            out += [f"Full notes: `{(pilot / 'research.md').relative_to(channel_dir.parent.parent)}`", ""]
        out += ["| id | tier | source | year | supports |", "|---|---|---|---|---|"]
        out += [f"| {_cell(s.get('id'))} | {_cell(s.get('tier'))} | [{_cell(s.get('title'))}]({s.get('url', '')}) "
                f"{_cell(s.get('publisher'))} | {_cell(s.get('year'))} | {_cell(s.get('supports'))} |" for s in sources]
        out.append("")

    out += ["## 3. Seasons and episodes (A3, studio-producer)", ""]
    entries = (series or {}).get("episodes", [])
    if not entries:
        out.append(_todo("A3", "studio-producer"))
    seasons: dict[int, list[dict]] = {}
    for e in entries:
        seasons.setdefault(int(e.get("season", 1)), []).append(e)
    for season in sorted(seasons):
        out += [f"### Season {season}", "",
                "| # | Title | Promise | What it does | Cliffhanger | Status |", "|---|---|---|---|---|---|"]
        for e in seasons[season]:
            st = states.get(_episode_dir(season, int(e["number"])), {})
            out.append(f"| {e['number']} | {_cell(e.get('title'))} | {_cell(e.get('promise'))} | "
                       f"{_cell(e.get('arc_position'))} | {_cell(e.get('cliffhanger'))} | "
                       f"{_cell(st.get('state', 'not created — `studio expand`'))} |")
        out.append("")

    out += ["## 4. Cast and voices (A4, studio-director)", ""]
    names: dict[str, str] = {}
    if cast is None:
        out.append(_todo("A4", "studio-director"))
    else:
        out += ["| id | name | role | look | voice | portrait |", "|---|---|---|---|---|---|"]
        for c in cast:
            names[c["id"]] = c.get("name") or c["id"]
            look = "; ".join(f"{k}: {v}" for k, v in (c.get("canon") or {}).items())
            signed = (channel_dir / "characters" / c["id"] / "likeness.json").exists()
            portrait = "—" if c.get("role") == "prop" else (
                "signed off" if signed else f"not signed off — `studio cast-attest --channel {channel_dir.name} "
                                            f"--character {c['id']}`")
            out.append(f"| {_cell(c['id'])} | {_cell(c.get('name'))} | {_cell(c.get('role'))} | {_cell(look)} | "
                       f"{_cell(c.get('voice_id') or '—')} | {portrait} |")
        out += ["", "Hear the voices before casting: `studio audition --voices <a,b,c>`.", ""]

    out += ["## 5. Look and sound (STYLE.md)", ""]
    style = channel_dir / "STYLE.md"
    if style.exists():
        body = style.read_text(encoding="utf-8").strip().splitlines()
        out += [("#" * 2 + line) if line.startswith("#") else line for line in body] + [""]
    else:
        out += ["_No `STYLE.md` yet: the look every episode keeps is written there once, before episode one._", ""]

    out += ["## 6. Episodes and scripts", ""]
    total_s = 0.0
    for season in sorted(seasons):
        for e in seasons[season]:
            folder = _episode_dir(season, int(e["number"]))
            root = channel_dir / "episodes" / folder
            st = states.get(folder, {})
            out += [f"### S{season}E{e['number']} · {e.get('title', '')}", ""]
            facts = [f"State: {st.get('state', 'not created')}"]
            locks = [f"{g} by {d[0]}" for g, d in (st.get("locks") or {}).items() if d]
            facts.append("Locks open: " + (", ".join(locks) if locks else "none"))
            if (root / "master.mp4").exists():
                facts.append(f"Master: `{(root / 'master.mp4').relative_to(channel_dir.parent.parent)}`")
            out += [" · ".join(facts), ""]
            pack = _read(root / "packaging.json")
            if pack:
                out += [f"**Titles.** {' / '.join(pack.get('titles', []))}  ", f"**Promise.** {pack.get('promise', '')}  ",
                        f"**Thumbnail.** {pack.get('thumbnail_concept', '')} — “{pack.get('thumbnail_text', '')}”", ""]
            board = _read(root / "storyboard.json")
            if board:
                shots = board.get("shots", [])
                kinds = Counter(s.get("motion", "kenburns") for s in shots)
                seconds = sum(SECONDS_PER_SHOT.get(k, 0.0) * n for k, n in kinds.items())
                total_s += seconds
                out += [f"**Storyboard.** {len(shots)} shots ({', '.join(f'{k} {n}' for k, n in sorted(kinds.items()))}); "
                        f"picture render about {seconds / 3600:.1f} GPU hours at the measured rates "
                        "(AI video ~12 min and a talking shot ~15 min each).", ""]
            script = _read(root / "script.json")
            if script:
                out += [f"{i + 1}. **{names.get(c.get('speaker') or '', 'Narrator') if c.get('speaker') else 'Narrator'}:** "
                        f"{' '.join(str(c.get('text', '')).split())}" for i, c in enumerate(script)]
                out.append("")
            else:
                out += ["_Script not written yet (B1-B3, `studio-writer`)._", ""]
    if total_s:
        out += [f"**Picture render for every storyboarded episode: about {total_s / 3600:.1f} GPU hours.**", ""]
    return "\n".join(out).rstrip() + "\n"


def write_bible(channel_dir: Path, states: dict[str, dict], *, format_name: str, pack_name: str) -> dict:
    """Write `channels/<slug>/BIBLE.md` and say what it holds."""
    md = render_bible(channel_dir, states, format_name=format_name, pack_name=pack_name)
    path = Path(channel_dir) / "BIBLE.md"
    path.write_text(md, encoding="utf-8")
    series = _read(_pilot(Path(channel_dir)) / "series.json", {}) or {}
    entries = series.get("episodes", [])
    scripts = sum(1 for e in entries if (Path(channel_dir) / "episodes" /
                                         _episode_dir(int(e.get("season", 1)), int(e["number"])) / "script.json").exists())
    return {"bible": str(path), "episodes": len(entries), "scripts": scripts}
