"""R1 and LOCK 0 of the motion format (F3, docs/video-quality/15-REFERENCE-STYLE.md).

A channel's references (`studio refs`) are measured here, in code: pace, shot lengths, words per
minute, loudness, sound hits and colour. studio-director then looks at their contact sheets and
judges what code cannot (type, captions, motion feel, hook, ending) into a `StyleRef`. The two
are written together to `channels/<slug>/style_ref.json`, with a 10 s sample clip rendered in
that style, and no episode uses the style until a person opens `LOCK0_STYLE` on it.

Measures use Hyperframes' own (`hyperframes measure cuts|look|events`, `hyperframes audio`),
which run on the CPU in seconds, plus Whisper for words and NumPy for the palette. A YouTube
reference is never downloaded, so it is measured only from what the agent supplies: its
transcript and length, and its storyboard frames as the sheet.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import statistics
import subprocess
import time
from pathlib import Path

from pydantic import ValidationError

from studio.core.config import ROOT as CONFIG_ROOT
from studio.core.schemas import StyleRef, contrast_ratio
from studio.core.state import Store

GATE = "LOCK0_STYLE"
#: The pinned Hyperframes install of P0 (gitignored). Not under the repointable ROOT: tests use the real tool.
HF_DIR = CONFIG_ROOT / "data" / "tools" / "hyperframes"
HF_ENV = {"HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "HYPERFRAMES_NO_UPDATE_CHECK": "1",
          "HYPERFRAMES_NO_AUTO_INSTALL": "1", "HYPERFRAMES_NO_OPTIONAL_INSTALL": "1"}
FONT_FILES = {"Noto Sans Devanagari": HF_DIR / "fonts" / "NotoSansDevanagari.ttf"}
GSAP = HF_DIR / "node_modules" / "gsap" / "dist" / "gsap.min.js"
SAMPLE_TEMPLATE = Path(__file__).parent / "render" / "motion" / "sample.html"
#: An onset this strong (0-1, Hyperframes' spectral flux) is counted. Syllables of a voice count too, so the
#: number compares pace between videos; it does not separate sound effects from speech.
ONSET_STRENGTH = 0.6
#: The measures averaged across references into the style; each keeps the ids it came from.
AVERAGED = ("cuts_per_min", "shot_mean_s", "shot_median_s", "shot_p90_s", "screen_changes_per_min",
            "words_per_min", "loudness_lufs", "onsets_per_min", "luma", "contrast", "saturation", "warmth")


def _cli():
    from studio import __main__ as cli   # read at call time: tests point ROOT and DB elsewhere
    return cli


#: WSL's bridge to the Windows GPU driver. Hyperframes' Chrome opened it on every render, and twice
#: (2026-12-30 11:41-12:03 and 13:00) the Windows display hung until the machine was restarted.
DXG = Path("/dev/dxg")
#: Hidden in a private mount namespace before Hyperframes starts: Chrome then draws on the CPU only.
NO_GPU = ["unshare", "-rm", "sh", "-c", 'mount --bind /dev/null "$0" && exec "$@"', str(DXG)]


def _chrome() -> str:
    """The Chrome that Hyperframes downloaded. Named explicitly because, inside the namespace, its own
    lookup refuses a home folder it reads as owned by another user."""
    found = sorted((Path.home() / ".cache" / "hyperframes" / "chrome" / "chrome-headless-shell").glob(
        "linux-*/chrome-headless-shell-linux64/chrome-headless-shell"))
    if not found:
        raise RuntimeError("Hyperframes' Chrome is not downloaded (F3 P0): run `python -c \"from studio import "
                           "style; print(style.hyperframes('doctor'))\"` once. Never `npx` here: it is Windows' Node")
    return str(found[-1])


def _node() -> str:
    """A Linux Node 22 or later. Never one under /mnt: that is Windows' Node, and a render there runs on
    the Windows desktop instead of inside WSL."""
    found = [p for p in [shutil.which("node")] if p and not p.startswith("/mnt/")]
    found += [str(p) for p in sorted((Path.home() / ".nvm" / "versions" / "node").glob("v*/bin/node"),
                                     key=lambda p: tuple(int(x) for x in re.findall(r"\d+", p.parts[-3])))[::-1]]
    for node in found:
        if int(re.match(r"v?(\d+)", subprocess.run([node, "--version"], capture_output=True, text=True,
                                                    check=True).stdout.strip()).group(1)) >= 22:
            return node
    raise RuntimeError("no Linux Node 22 or later (Windows' Node under /mnt is never used): install it with nvm")


def hyperframes(*args: str, timeout: int = 900) -> str:
    """Run the pinned Hyperframes CLI with its telemetry and update checks off, and with the Windows GPU
    out of reach (DXG); returns stdout."""
    if not (HF_DIR / "node_modules" / ".bin" / "hyperframes").exists():
        raise RuntimeError(f"Hyperframes is not installed in {HF_DIR} (F3 P0)")
    # Linux Node and the pinned script by path, never npx: on this machine npx is the Windows one.
    cmd = [_node(), str((HF_DIR / "node_modules" / ".bin" / "hyperframes").resolve()), *args]
    env = {**os.environ, **HF_ENV}
    if DXG.exists():
        cmd = [*NO_GPU, *cmd]
        env.update(HYPERFRAMES_BROWSER_PATH=_chrome(), LIBGL_ALWAYS_SOFTWARE="1")
    proc = subprocess.run(cmd, cwd=HF_DIR, env=env, capture_output=True, text=True, timeout=timeout, check=True)
    return proc.stdout


def _hf_json(*args: str) -> dict:
    return json.loads(hyperframes(*args))


# -- measures --------------------------------------------------------------------

def palette(video: Path, k: int = 5) -> list[dict]:
    """The k colours that cover most of a video's frames (one a second), largest share first."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(video), "-vf",
                          "fps=1,scale=96:54", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    px = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.float32)
    # Deterministic start: centres spread along brightness, so the same video always gives the same palette.
    order = np.argsort(px.sum(axis=1))
    centres = px[order[np.linspace(0, len(px) - 1, k).astype(int)]]
    for _ in range(12):
        label = ((px[:, None, :] - centres[None]) ** 2).sum(axis=2).argmin(axis=1)
        centres = np.array([px[label == i].mean(axis=0) if (label == i).any() else centres[i] for i in range(k)])
    shares = np.bincount(label, minlength=k) / len(px)
    rows = [{"hex": "#{:02x}{:02x}{:02x}".format(*(int(round(v)) for v in c)), "share": round(float(s), 3)}
            for c, s in zip(centres, shares) if s > 0]
    return sorted(rows, key=lambda r: -r["share"])


def whisper_words(audio: Path) -> list[dict]:
    """Words heard in a file, with times, from the studio's own Whisper (CPU)."""
    from studio.providers.whisper import WhisperAlign, _pcm16k
    segments, _ = WhisperAlign("small")._load().transcribe(_pcm16k(audio), word_timestamps=True, vad_filter=True)
    return [{"word": w.word.strip(), "start": w.start, "end": w.end}
            for seg in segments for w in (seg.words or []) if w.word.strip()]


def _per_min(n: int, seconds: float) -> float:
    return round(n / seconds * 60, 1) if seconds > 0 else 0.0


def words_per_min(words: list[dict]) -> float | None:
    """Speaking pace over the stretch where someone speaks, not over the whole video."""
    if len(words) < 5:
        return None
    return _per_min(len(words), words[-1]["end"] - words[0]["start"])


def measure_video(video: Path, transcribe=None) -> dict:
    cuts = _hf_json("measure", "cuts", str(video))
    seconds = cuts["end"] - cuts["start"]
    shots = sorted(s["seconds"] for s in cuts["shots"]) or [seconds]
    look = _hf_json("measure", "look", str(video))
    events = _hf_json("measure", "events", str(video))
    changes = sum(1 for e in events["events"] if e["type"] in ("appear", "disappear", "change"))
    out = {
        "seconds": round(seconds, 1),
        "cuts_per_min": _per_min(len(cuts["cuts"]), seconds),
        "shot_mean_s": round(statistics.fmean(shots), 2),
        "shot_median_s": round(statistics.median(shots), 2),
        "shot_p90_s": round(shots[min(len(shots) - 1, int(len(shots) * 0.9))], 2),
        "screen_changes_per_min": _per_min(changes, seconds),
        "luma": look["luma"], "contrast": look["contrast"], "saturation": look["saturation"], "warmth": look["warmth"],
        "palette": palette(video),
    }
    audio = _hf_json("audio", str(video), "--quality", "fast", "--only", "kind,onsets,loudness", "--json")["items"]
    if audio and audio[0].get("loudness"):
        a = audio[0]
        out.update(sound=a["kind"]["value"], loudness_lufs=a["loudness"]["lufsIntegrated"],
                   onsets_per_min=_per_min(sum(1 for o in a["onsets"]["events"] if o["strength"] >= ONSET_STRENGTH),
                                         seconds))
        wpm = words_per_min((transcribe or whisper_words)(video))
        if wpm is not None:
            out["words_per_min"] = wpm
    return out


def contact_sheets(video: Path, stem: Path) -> dict:
    """A 6x4 sheet of the whole video and a 4x2 strip of its first two seconds (the hook), as JPEGs."""
    seconds = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                    "default=nw=1:nk=1", str(video)], capture_output=True, text=True,
                                   check=True).stdout.strip())
    sheet, hook = stem.with_suffix(".sheet.jpg"), stem.with_suffix(".hook.jpg")
    base = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    subprocess.run([*base, "-i", str(video), "-vf", f"fps=24/{max(seconds, 1):.3f},scale=320:-2,tile=6x4",
                    "-frames:v", "1", "-q:v", "3", str(sheet)], capture_output=True, check=True)
    subprocess.run([*base, "-t", "2", "-i", str(video), "-vf", "fps=4,scale=320:-2,tile=4x2",
                    "-frames:v", "1", "-q:v", "3", str(hook)], capture_output=True, check=True)
    return {"sheet": sheet, "hook": hook}


def measure_ref(a, ref: dict) -> dict:
    """Measure one registered reference in place. A YouTube one takes the agent's transcript, length and frames."""
    cli = _cli()
    if ref.get("file"):
        video = cli.ROOT / ref["file"]
        ref["measures"] = measure_video(video)
        made = contact_sheets(video, video.with_suffix(""))
    else:
        if not (a.transcript and a.seconds and a.sheet):
            raise SystemExit(f"{ref['id']} is a {ref['platform']} link with no video: give its --transcript, "
                             "--seconds and --sheet (its storyboard frames), which are never downloaded as video")
        words = Path(a.transcript).read_text(encoding="utf-8").split()
        ref["measures"] = {"seconds": a.seconds, "words_per_min": _per_min(len(words), a.seconds)}
        dest = cli.ROOT / "data" / "references" / a.channel / f"{ref['id']}.sheet{Path(a.sheet).suffix.lower()}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(a.sheet, dest)
        made = {"sheet": dest}
    ref.update({k: str(v.relative_to(cli.ROOT)) for k, v in made.items()})
    ref["measured"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    return ref


def combine(refs: list[dict]) -> dict:
    """Each averaged measure across the references that have it, with the ids it came from."""
    out: dict = {}
    for key in AVERAGED:
        have = [(r["id"], r["measures"][key]) for r in refs if key in r.get("measures", {})]
        if have:
            out[key] = {"value": round(statistics.fmean(v for _, v in have), 2), "from": [i for i, _ in have]}
    colours = [dict(c, ref=r["id"]) for r in refs for c in r.get("measures", {}).get("palette", [])]
    if colours:
        out["palette"] = sorted(colours, key=lambda c: -c["share"])[:8]
    return out


# -- the director's brief and the style --------------------------------------------

def style_path(slug: str) -> Path:
    return _cli().ROOT / "channels" / slug / "style_ref.json"


def sample_path(slug: str) -> Path:
    return _cli().ROOT / "channels" / slug / "style" / "sample.mp4"


def study_brief(slug: str, refs: list[dict]) -> dict:
    unmeasured = [r["id"] for r in refs if "measures" not in r]
    if not refs or unmeasured:
        raise SystemExit(f"measure every reference first (`studio refs measure --id ...`): "
                         f"{', '.join(unmeasured) or 'there are none'}")
    write_to = style_path(slug).with_name("style_ref.input.json")
    return {
        "agent": "studio-director",
        "stage": "R1",
        "task": "Learn this channel's motion style from its references, as values the templates can use.",
        "channel": slug,
        "references": [{k: r.get(k) for k in ("id", "platform", "url", "note", "sheet", "hook", "measures")}
                       for r in refs],
        "measured": combine(refs),
        "rules": [
            "Open every sheet and hook image. Judge type, captions, colour, motion, the hook and the ending.",
            "Learn the style; never copy it out. No logo, character, catchphrase, font or frame of a reference.",
            "Choose background, text and accent from the measured palette where it reads well; text and accent "
            "need 4.5:1 on the background.",
            "cites names, for each judgement, the reference ids it came from. Where references disagree, say so in notes.",
            f"Fonts are limited to the licensed list in the schema; say in notes if the references need another.",
        ],
        "schema": StyleRef.model_json_schema(),
        "write_to": str(write_to),
        "then": ["studio", "refs", "style", "--channel", slug, "--input", str(write_to)],
    }


def _digest(doc: dict) -> str:
    body = {k: v for k, v in doc.items() if k not in ("written", "hash")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def write_style(slug: str, refs: list[dict], input_file: str) -> dict:
    try:
        judged = StyleRef.model_validate_json(Path(input_file).read_text(encoding="utf-8"))
    except (OSError, ValidationError) as exc:
        raise SystemExit(f"style rejected: {exc}") from None
    known = {r["id"] for r in refs}
    unknown = sorted({i for ids in judged.cites.values() for i in ids} - known)
    if unknown:
        raise SystemExit(f"style rejected: it cites {', '.join(unknown)}, which are not references of {slug}")
    doc = {"version": 1, "channel": slug, "refs": sorted(known), "measured": combine(refs),
           "judged": judged.model_dump()}
    doc["hash"] = _digest(doc)
    doc["written"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    p = style_path(slug)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    _style_md(slug, doc)
    _record_lock(slug, doc["hash"])
    return doc


MD_BEGIN, MD_END = "<!-- motion-style:begin (written by `studio refs style`) -->", "<!-- motion-style:end -->"


def _style_md(slug: str, doc: dict) -> None:
    """The style in words, in a marked section of STYLE.md; the rest of the file is the operator's and kept."""
    j, m = doc["judged"], doc["measured"]

    def val(key: str, unit: str = "") -> str:
        return f"{m[key]['value']}{unit} ({', '.join(m[key]['from'])})" if key in m else "not measured"

    body = "\n".join([
        MD_BEGIN, "## Motion style (F3)", "",
        f"Learned from {', '.join(doc['refs'])}. The values live in `style_ref.json`; change them by ingesting a "
        "new style, which needs LOCK 0 again.", "",
        "| | |", "|---|---|",
        f"| Pace | {val('cuts_per_min', ' cuts/min')}, shots {val('shot_mean_s', ' s')} on average |",
        f"| Voice | {val('words_per_min', ' words/min')}, loudness {val('loudness_lufs', ' LUFS')} |",
        f"| Sound onsets | {val('onsets_per_min', ' a minute')} (voice syllables count too) |",
        f"| Type | {j['font']} {j['weight']}: {j['type_feel']} |",
        f"| Captions | {j['caption_place']}, {j['caption_case']} case, {j['words_per_cue']} words a cue"
        f"{', spoken word in accent' if j['highlight_word'] else ''} |",
        f"| Colour | background {j['background']}, text {j['text']}, accent {j['accent']} |",
        f"| Motion | {j['transition']} between scenes, {j['ease']} over {j['enter_ms']} ms |",
        f"| Hook | {j['hook']} |", f"| Ending | {j['ending']} |",
        *([f"| Notes | {j['notes']} |"] if j["notes"] else []), MD_END])
    p = _cli().ROOT / "channels" / slug / "STYLE.md"
    text = p.read_text(encoding="utf-8") if p.exists() else ""
    if MD_BEGIN in text and MD_END in text:
        text = text[:text.index(MD_BEGIN)] + body + text[text.index(MD_END) + len(MD_END):]
    else:
        text = (text.rstrip() + "\n\n" if text.strip() else "") + body + "\n"
    p.write_text(text, encoding="utf-8")


def _record_lock(slug: str, digest: str) -> None:
    """A new style needs a fresh decision; the same style ingested again keeps the one it has."""
    store = Store(_cli().DB)
    try:
        if _latest_hash(store, slug) == digest:
            return
        store.conn.execute("UPDATE gates SET decided_by = 'superseded:' || decided_by WHERE episode_id = ? "
                           "AND gate = ? AND decided_by IS NOT NULL AND decided_by NOT LIKE 'superseded:%'",
                           (slug, GATE))
        store.record_gate(slug, GATE, store.gate_iterations(slug, GATE) + 1, {"total": None, "style_hash": digest})
    finally:
        store.close()


def _latest_hash(store: Store, slug: str) -> str | None:
    row = store.conn.execute("SELECT score_json FROM gates WHERE episode_id = ? AND gate = ? AND "
                             "score_json LIKE '%style_hash%' ORDER BY iteration DESC LIMIT 1", (slug, GATE)).fetchone()
    return json.loads(row[0])["style_hash"] if row else None


def style_status(slug: str) -> dict:
    """Whether a channel's motion style may be used: written, unchanged since, and approved by a person."""
    p = style_path(slug)
    if not p.exists():
        return {"style": None, "approved": False, "why": "no style_ref.json: run `studio refs study`"}
    doc = json.loads(p.read_text(encoding="utf-8"))
    store = Store(_cli().DB)
    try:
        recorded, is_open = _latest_hash(store, slug), store.gate_is_open(slug, GATE, human_only=True)
        decision = store.gate_decision(slug, GATE)
    finally:
        store.close()
    if _digest(doc) != doc.get("hash") or recorded != doc.get("hash"):
        return {"style": str(p), "approved": False,
                "why": "style_ref.json changed since it was ingested: ingest it again with `studio refs style`"}
    if not is_open:
        return {"style": str(p), "approved": False,
                "why": f"waiting for a person: `studio approve {slug} {GATE} --as <name>` after watching the sample"}
    return {"style": str(p), "approved": True, "decided_by": decision[0], "decided_at": decision[1]}


# -- the sample clip -----------------------------------------------------------------

def _case(text: str, how: str) -> str:
    return text.upper() if how == "upper" else text.title() if how == "title" else text[:1].upper() + text[1:]


def sample_html(doc: dict, hi: str, en: str) -> str:
    """The 10 s composition: a hook line, a number, and a caption cue, in the style's own values."""
    j = doc["judged"]
    words = hi.split()
    cue = words[:j["words_per_cue"]]
    spans = "".join(f'<span class="w" id="w{i}">{w}</span> ' for i, w in enumerate(cue))
    place = {"top": "flex-start", "center": "center", "lower_third": "flex-end", "bottom": "flex-end"}[j["caption_place"]]
    pad = {"top": "120px 0 0", "center": "0", "lower_third": "0 0 260px", "bottom": "0 0 90px"}[j["caption_place"]]
    values = {
        "BG": j["background"], "TEXT": j["text"], "ACCENT": j["accent"], "WEIGHT": str(j["weight"]),
        "HI": " ".join(f'<span class="hw">{w}</span>' for w in words), "EN": _case(en, j["caption_case"]),
        "CUE": spans, "PLACE": place, "PAD": pad, "EASE": j["ease"], "ENTER": f"{j['enter_ms'] / 1000:.2f}",
        "TRANSITION": j["transition"], "CUE_N": str(len(cue)), "HIGHLIGHT": "true" if j["highlight_word"] else "false",
    }
    html = SAMPLE_TEMPLATE.read_text(encoding="utf-8")
    for k, v in values.items():
        html = html.replace("{{" + k + "}}", v)
    if re.search(r"(?:src|href)\s*=\s*[\"']?\s*(?:https?:)?//|url\(\s*[\"']?\s*(?:https?:)?//", html):
        raise ValueError("the sample composition loads something remote; every asset must be local")
    return html


def render_sample(slug: str, hi: str, en: str) -> dict:
    p = style_path(slug)
    if not p.exists():
        raise SystemExit(f"no style for {slug}: run `studio refs study` and `refs style` first")
    doc = json.loads(p.read_text(encoding="utf-8"))
    html = sample_html(doc, hi, en)
    key = hashlib.sha256((html + doc["judged"]["font"]).encode()).hexdigest()[:12]
    project = _cli().ROOT / "data" / "cache" / "motion" / f"style-{slug}-{key}"
    (project / "assets").mkdir(parents=True, exist_ok=True)
    (project / "index.html").write_text(html, encoding="utf-8")
    shutil.copyfile(GSAP, project / "assets" / "gsap.min.js")
    shutil.copyfile(FONT_FILES[doc["judged"]["font"]], project / "assets" / "font.ttf")
    out = sample_path(slug)
    out.parent.mkdir(parents=True, exist_ok=True)
    started = time.time()
    hyperframes("render", str(project), "-o", str(out), "--strict", "--quiet")
    wall = round(time.time() - started, 1)
    sheet = contact_sheets(out, out.with_suffix(""))
    return {"sample": str(out), "sheet": str(sheet["sheet"]), "render_seconds": wall,
            "contrast": {"text": round(contrast_ratio(doc["judged"]["text"], doc["judged"]["background"]), 2),
                         "accent": round(contrast_ratio(doc["judged"]["accent"], doc["judged"]["background"]), 2)}}
