"""Deterministic gate checks. No LLM runs here.

These are the objective half of every review loop, and they run first — there is
no point paying a critic to read a script whose citations are missing. A finding
is a fact with a location, never an opinion.
"""

from __future__ import annotations

import json
import math
import re
import statistics
import subprocess
from dataclasses import dataclass
from pathlib import Path

from studio.core.config import Format, PlatformSpec, licences
from studio.core.likeness import signed_names, style_of
from studio.render.shotplan import graphic_still
from studio.text.normalise import to_spoken


# Words a still prompt must not carry, even negated ("unnumbered", "no labels"): the image
# model draws what a prompt names. Seen on the first real run as garbled hull names,
# fake depth numbers and "September 2026" painted across a harbour.
LETTERING = re.compile(r"\d|\b(?:un)?(?:texts?|labels?|labell?ed|signs?|signage|captions?|logos?|letters?|"
                       r"lettering|numbers?|numbered|writing|written|words?|watermarks?|headlines?|banners?)\b",
                       re.IGNORECASE)
# The image model cannot draw the world's geography: three globes on the real run fused Africa
# with Arabia, sent a Pacific route across the Atlantic and painted a ship the size of a continent.
GEOGRAPHY = re.compile(r"\b(?:globes?|world maps?|maps? of the world|continents?|earth (?:seen )?from "
                       r"(?:space|orbit)|seen from (?:space|orbit)|orbital view)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Finding:
    check: str
    detail: str
    #: A warning is reported but does not stop the stage being recorded (TODO A4).
    warn: bool = False

    def __str__(self) -> str:
        return f"{self.check}{' (warning)' if self.warn else ''}: {self.detail}"


def check_demand(demand: dict, pack: Pack, fmt: Format) -> list[Finding]:
    """A1's exit. The cheapest place to refuse a concept is before it is researched.

    Three categories destroy the revenue they generate — song mashups, film-scene
    recreation and COPPA kids content on a channel not declared `audience: kids` — so a
    producer that does not return a clear rights verdict with the paying alternative
    attached does not get to continue.
    """
    out: list[Finding] = []
    verdict = demand.get("rights_verdict")
    if verdict != "clear":
        note = demand.get("rights_notes") or "no reason recorded"
        out.append(Finding("rights", f"verdict {verdict!r}: {note}"))
        if not demand.get("paying_alternative"):
            out.append(Finding("rights", "a blocked concept must name the version that pays"))
    floor = float(pack.demand.get("min_revenue_per_gpu_hour", 4.0))
    rpgh = demand.get("revenue_per_gpu_hour")
    if rpgh is None:
        out.append(Finding("score", "revenue_per_gpu_hour not computed"))
    elif rpgh < floor:
        out.append(Finding(
            "score",
            f"${rpgh:.1f} per GPU hour is below the {pack.name} floor of ${floor:.1f}"
            f" at {fmt.gpu_budget_hours}h per episode — not worth the electricity",
        ))
    if not demand.get("evidence"):
        out.append(Finding("evidence", "no basis recorded for the RPM and volume estimates"))
    return out


def check_beats(beats: list[dict], fmt: Format, pack: Pack) -> list[Finding]:
    """Clippable moments are marked here or hunted for later at far greater cost."""
    out: list[Finding] = []
    if not beats:
        return [Finding("beats", "empty beat sheet")]
    if beats[0]["kind"] != "cold_open":
        out.append(Finding("structure", f"first beat is {beats[0]['kind']!r}, not a cold open"))
    if pack.narrative.get("end_hook") and beats[-1]["kind"] != "loop":
        out.append(Finding("structure", "pack requires an end hook; last beat is not a loop"))
    if not any(b.get("clippable") for b in beats):
        out.append(Finding("clippable", "no beat marked clippable — B10 has nothing to cut"))
    total = sum(b["target_seconds"] for b in beats) / 60
    lo, hi = fmt.length_minutes
    if not lo <= total <= hi:
        out.append(Finding("length", f"beats total {total:.1f} min, format wants {lo}-{hi}"))
    return out


def check_script(script_chunks: list[dict], packaging: dict, sources: list[dict]) -> list[Finding]:
    out: list[Finding] = []
    if not sources:
        out.append(Finding("citations", "no sources recorded for this episode"))
    promise = packaging.get("promise", "")
    if len(promise.split()) > 8:
        out.append(Finding("promise", f"{len(promise.split())} words, limit is 8"))
    if not packaging.get("thumbnail_concept"):
        out.append(Finding("packaging", "no thumbnail concept — packaging is written before script"))
    if not script_chunks:
        out.append(Finding("script", "empty script"))
    uncited = [c for c in script_chunks if c.get("needs_citation") and not c.get("source_id")]
    for c in uncited:
        out.append(Finding("citations", f"claim without a source: {c['text'][:60]!r}"))
    known = {s["id"] for s in sources}
    for c in script_chunks:
        sid = c.get("source_id")
        if sid and sid not in known:
            out.append(Finding("citations", f"unknown source id {sid!r} in {c['text'][:40]!r}"))
    return out


def check_picture(shots: list[dict], registered_character_ids: set[str],
                  fmt: Format) -> list[Finding]:
    out: list[Finding] = []
    if not shots:
        return [Finding("shots", "no shots")]
    for s in shots:
        for cid in s.get("character_ids", []):
            if cid not in registered_character_ids:
                out.append(Finding("character", f"shot {s['idx']} names unregistered {cid!r}"))
    durations = [(s["end_ms"] - s["start_ms"]) / 1000 for s in shots]
    mean = statistics.mean(durations)
    if mean > fmt.mean_shot_seconds_max:
        out.append(Finding("pacing", f"mean shot {mean:.2f}s exceeds {fmt.mean_shot_seconds_max}s"))
    gaps = [b["start_ms"] - a["end_ms"] for a, b in zip(shots, shots[1:]) if b["start_ms"] != a["end_ms"]]
    if gaps:
        out.append(Finding("timeline", f"{len(gaps)} gap(s) or overlap(s) between shots"))
    return out


def check_master(master: Path, platforms: list[str], music_track: dict | None,
                 spec: "PlatformSpec | None" = None) -> list[Finding]:
    """The production standard, enforced. Every number here is a target the plan
    states, so a master that misses one does not reach LOCK 3."""
    out: list[Finding] = []
    if not master.exists():
        return [Finding("master", f"missing file {master}")]

    a = _loudness(master)
    if not -17.0 <= a["input_i"] <= -12.0:
        out.append(Finding("loudness", f"integrated {a['input_i']:.1f} LUFS, target -14"))
    if a["input_tp"] > -1.0:
        out.append(Finding("true_peak", f"{a['input_tp']:.1f} dBTP exceeds -1.0"))
    if a["input_lra"] > 7.0:
        out.append(Finding(
            "loudness_range",
            f"LRA {a['input_lra']:.1f} exceeds 7 — quiet moments will vanish on a phone speaker"))

    # Phone speakers are mono. A mix that only survives in stereo does not survive.
    #
    # But most of the drop is arithmetic, not cancellation: BS.1770 sums channel
    # power, so two identical channels measure 10*log10(2) = 3.01 LU louder than
    # the same signal folded down. Measured on real files this session — dual mono
    # drops 3.00 LU with nothing wrong with it, fully uncorrelated L/R drops 6.00,
    # and a phase-inverted pair drops to silence. Subtract the offset and what is
    # left is the cancellation. A narration-led mix with a wide music bed lands
    # near 0.7 LU of it, which is why the limit is 1.5 and not 3.
    channels = _audio_channels(master)
    if channels == 2:
        excess = a["input_i"] - _mono_loudness(master) - 10 * math.log10(2)
        if excess > 1.5:
            out.append(Finding(
                "mono_folddown",
                f"{excess:.1f} LU lost folding to mono beyond the 3.0 LU channel-sum "
                "offset — phase cancellation is eating the dialogue"))

    v = _video_props(master)
    if spec is not None and (v["width"], v["height"]) != (spec.width, spec.height):
        out.append(Finding("geometry",
                           f"{v['width']}x{v['height']} is not the {spec.name} spec "
                           f"{spec.width}x{spec.height}"))
    if v["fps"] < 29.0 and spec is not None and spec.height > spec.width:
        out.append(Finding("framerate", f"{v['fps']:.2f} fps — vertical judders below 30"))
    if spec is not None and spec.height > spec.width and (secs := _duration(master)) > spec.max_seconds:
        out.append(Finding("duration", f"{secs:.1f} s is over the {spec.name} limit of {spec.max_seconds} s"))

    frozen = _freeze_spans(master, threshold_s=2.5)
    if frozen:
        out.append(Finding("static_frame",
                           f"{len(frozen)} frame(s) held beyond 2.5 s (first at {frozen[0]:.1f}s) "
                           "— a still frame reads as a slideshow"))

    if music_track is not None:
        cleared = set(music_track.get("cleared_for", []))
        for pl in platforms:
            if pl not in cleared:
                out.append(Finding(
                    "music_clearance",
                    f"track {music_track.get('id')!r} is not cleared for {pl} — "
                    "YouTube Audio Library terms do not carry to other platforms"))
    return out


def check_captions(captions: list[dict], spec: "PlatformSpec") -> list[Finding]:
    """Captions must clear the platform's own UI, or the viewer reads half of them."""
    out: list[Finding] = []
    safe = spec.caption_safe_area
    min_px = 56 * spec.width / 1080
    for c in captions:
        y = c.get("y_frac", 0.5)
        if y < safe.get("top", 0.0) or y > 1 - safe.get("bottom", 0.0):
            out.append(Finding("caption_safe_area",
                               f"caption at y={y:.2f} sits under the platform UI"))
        if c.get("size_px", min_px) < min_px:
            out.append(Finding("caption_size",
                               f"{c['size_px']}px is below the {min_px:.0f}px floor at this width"))
        if len(c.get("lines", [])) > 2:
            out.append(Finding("caption_lines", f"{len(c['lines'])} lines, maximum is 2"))
    return out


def check_licences(active_providers: dict[str, str]) -> list[Finding]:
    """The one check protecting actual money."""
    lic = licences()
    forbidden, allowed = lic.get("forbidden", {}), lic.get("allowed", {})
    out: list[Finding] = []
    from studio.providers import OWN_CODE
    for role, name in active_providers.items():
        if name in ("none", "mock") or name in OWN_CODE:
            continue
        if name in forbidden:
            out.append(Finding("licence", f"{role}={name} is forbidden: {forbidden[name]['reason']}"))
        elif name not in allowed:
            out.append(Finding("licence", f"{role}={name} is not in licenses.yaml at all"))
        elif allowed[name].get("verified_on") is None:
            out.append(Finding("licence", f"{role}={name} licence is unverified — read the model card"))
    return out


def check_real_media(disclosure: dict | None) -> list[Finding]:
    """F-4. A human's lock decision on a mock master is still a decision on a placeholder,
    so a real publish asks what rendered the picture and voice. Only disclosure.json,
    written from what actually ran, can answer that."""
    if disclosure is None:
        return [Finding("real_media", "no disclosure.json — cannot show the master was rendered from real media")]
    placeholders = sorted({m for m in disclosure.get("models", []) if m == "mock"}
                          | {v for v in disclosure.get("voices", []) if v.startswith("mock:")})
    if placeholders:
        return [Finding("real_media", f"master was rendered with placeholder media {placeholders} — "
                        "re-render it with --providers local or youtube before it can be published")]
    return []


def check_cohort(rows: list[dict]) -> dict:
    """The ninety-day verdict. A channel's fate is a query result, not an argument."""
    verdicts = {}
    for r in rows:
        views = sorted(r.get("views", []))
        if len(views) < 20:
            verdicts[r["channel_id"]] = ("too_early", f"{len(views)} videos, need 20")
            continue
        median, best = statistics.median(views), max(views)
        if median < 500 and best < 5000:
            verdicts[r["channel_id"]] = ("kill", f"median {median:.0f}, best {best}")
        elif median < 2000 and best >= 5000:
            verdicts[r["channel_id"]] = ("extend", f"median {median:.0f}, best {best} — change packaging only")
        else:
            verdicts[r["channel_id"]] = ("keep", f"median {median:.0f}, best {best}")
    return verdicts


def _loudnorm_measurement(proc: "subprocess.CompletedProcess[str]", path: Path) -> dict:
    """The loudnorm JSON block ffmpeg prints to stderr, or a clear error naming the
    file. These probes cannot use check=True — loudnorm exits 0 and writes to stderr —
    so a failed encode has to be caught here, or json.loads raises on an empty slice
    and a broken master looks like a broken check (was DEBT-001)."""
    start, end = proc.stderr.rfind("{"), proc.stderr.rfind("}")
    if proc.returncode != 0 or start == -1 or end < start:
        raise RuntimeError(
            f"ffmpeg loudnorm produced no measurement for {path} "
            f"(exit {proc.returncode}): {proc.stderr.strip()[-300:]}")
    return json.loads(proc.stderr[start:end + 1])


def _loudness(path: Path) -> dict:
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
         "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    data = _loudnorm_measurement(proc, path)
    return {"input_i": float(data["input_i"]), "input_tp": float(data["input_tp"]),
            "input_lra": float(data["input_lra"])}


def _mono_loudness(path: Path) -> float:
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
         "-af", "pan=mono|c0=0.5*c0+0.5*c1,loudnorm=I=-14:TP=-1:LRA=11:print_format=json",
         "-f", "null", "-"],
        capture_output=True, text=True,
    )
    return float(_loudnorm_measurement(proc, path)["input_i"])


def _audio_channels(path: Path) -> int:
    """Fold-down only means something for stereo. A mono master is trivially
    mono-compatible, and `pan=mono|c0=0.5*c0+0.5*c1` would read a channel it has
    not got."""
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=channels", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    )
    return int(proc.stdout.strip() or 0)


def _video_props(path: Path) -> dict:
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,avg_frame_rate", "-of", "json", str(path)],
        check=True, capture_output=True, text=True,
    )
    st = json.loads(proc.stdout)["streams"][0]
    num, _, den = st["avg_frame_rate"].partition("/")
    fps = float(num) / float(den or 1)
    return {"width": st["width"], "height": st["height"], "fps": fps}


def _duration(path: Path) -> float:
    proc = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
                          check=True, capture_output=True, text=True)
    return float(json.loads(proc.stdout)["format"]["duration"])


def _freeze_spans(path: Path, *, threshold_s: float) -> list[float]:
    """Timestamps where picture stopped moving for longer than the limit."""
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
         "-vf", f"freezedetect=n=-60dB:d={threshold_s}", "-map", "0:v", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    # No freezedetect output means "no freeze" only if ffmpeg actually read the file.
    # A non-zero exit means it could not, and an empty result would read a broken
    # master as clean (was part of DEBT-001).
    if proc.returncode != 0:
        raise RuntimeError(
            f"ffmpeg freezedetect could not read {path} "
            f"(exit {proc.returncode}): {proc.stderr.strip()[-300:]}")
    return [float(line.split("freeze_start:")[1].strip())
            for line in proc.stderr.splitlines() if "freeze_start:" in line]


def check_disclosure(disclosure: dict | None, platforms: list[str]) -> list[Finding]:
    """REQ-036. A master that used generated picture or voice cannot reach LOCK 3
    without a record of what generated it and the platform flag set for each
    platform that demands one. YouTube's altered-or-synthetic label is the case
    that matters today; a missing flag is a monetisation risk, not a style note."""
    if disclosure is None:
        return [Finding("disclosure", "no disclosure.json — record models, voices and platform flags")]
    out: list[Finding] = []
    if not disclosure.get("models"):
        out.append(Finding("disclosure", "no generating models recorded"))
    if disclosure.get("ai_generated") and not disclosure.get("voices"):
        out.append(Finding("disclosure", "ai_generated is set but no synthetic voice is recorded"))
    flags = disclosure.get("platform_flags", {})
    for pl in platforms:
        if disclosure.get("ai_generated") and flags.get(pl) is not True:
            out.append(Finding("disclosure", f"{pl} requires the synthetic-media flag and it is not set"))
    return out


def check_durations(alignment: list[dict], script: list[dict], *,
                    wpm_band: tuple[float, float] = (120.0, 185.0)) -> list[Finding]:
    """REQ-020, advisory. Each chunk's measured speaking rate must sit inside the
    band. A 400 wpm chunk is a TTS fault or a normaliser miss, and the ear finds it
    long before any viewer forgives it."""
    out: list[Finding] = []
    lo, hi = wpm_band
    for i, c in enumerate(script):
        start, end = c.get("start_ms"), c.get("end_ms")
        if start is None or end is None or end <= start:
            continue
        # Spoken words, as the voice says them: "702" is three words aloud, not one.
        words = len(to_spoken(c["text"]).split())
        wpm = words / ((end - start) / 60000)
        if words >= 4 and not lo <= wpm <= hi:
            out.append(Finding("duration", f"chunk {i} speaks at {wpm:.0f} wpm, band is {lo:.0f}-{hi:.0f}"))
    if alignment and script and not out:
        total_words = sum(len(c["text"].split()) for c in script)
        if len(alignment) < 0.5 * total_words:
            out.append(Finding("duration", f"alignment found {len(alignment)} words of {total_words} — "
                                           "the voice-over is missing speech"))
    return out


def check_cast(cast: list[dict], fmt: Format, voices: set[str] | None = None) -> list[Finding]:
    """A4's exit. A character without a look cannot be drawn twice the same way, and
    a voice the TTS does not have silently falls back to the narrator's."""
    out: list[Finding] = []
    ids = [c["id"] for c in cast]
    if len(set(ids)) != len(ids):
        out.append(Finding("cast", "duplicate character ids"))
    roles = [c["role"] for c in cast]
    if fmt.host_required and "host" not in roles:
        out.append(Finding("cast", "format requires a host and none is cast"))
    if fmt.cast_required and "cast" not in roles:
        out.append(Finding("cast", "format requires a recurring cast and none is cast"))
    for c in cast:
        if not c.get("canon", {}).get("look"):
            out.append(Finding("canon", f"{c['id']} has no canon 'look' — the face cannot be locked"))
        v = c.get("voice_id")
        if c["role"] == "prop":         # an object: drawn from its canon, never speaks
            if v:
                out.append(Finding("voice", f"{c['id']} is a prop and cannot have a voice_id"))
            continue
        if not v:
            out.append(Finding("voice", f"{c['id']} has no voice_id"))
        elif voices is not None and v not in voices:
            out.append(Finding("voice", f"{c['id']} voice {v!r} is not a voice the TTS has"))
    return out


def check_series_look(style: str, cast: list[dict], characters_dir: Path) -> list[Finding]:
    """A series keeps its faces. A character's portrait is drawn from the storyboard's style, so
    once a person has signed that portrait, a style that would draw a different one is refused:
    every episode would otherwise re-cast the whole cast and need a new sign-off. The way to
    change the look on purpose is to bump the character's version."""
    out: list[Finding] = []
    for c in cast:
        cdir, version = characters_dir / c["id"], c.get("version", 1)
        kept = sorted({s for n in signed_names(cdir, version) if (s := style_of(cdir / n))})
        if kept and style not in kept:
            out.append(Finding("look", f"style would draw a new face for {c['id']!r}, whose version {version} "
                                       f"portrait the operator signed; keep the series style exactly: "
                                       f"{kept[0]!r}, or bump its version to change the look on purpose"))
    return out


#: Pictures no image model draws, so prompt rules about text and maps do not apply to them.
CODE_OR_SUPPLIED = ("chart", "asset", "drawn", "graphic")


def check_storyboard(board: dict, script: list[dict], cast_ids: set[str], fmt: Format,
                     *, root: Path | None = None, sources: set[str] | None = None,
                     props: set[str] = frozenset()) -> list[Finding]:
    """B4S's exit. Every line of narration has a picture, every face on screen is
    registered, every registered prop is named by a shot (or its reference conditions
    nothing), and AI video stays inside the format's hero budget."""
    out: list[Finding] = []
    shots = board.get("shots", [])
    covered = {s["chunk"] for s in shots}
    missing = [i for i in range(len(script)) if i not in covered]
    if missing:
        out.append(Finding("coverage", f"{len(missing)} script chunk(s) have no shot, first {missing[0]}"))
    beyond = sorted({s["chunk"] for s in shots if s["chunk"] >= len(script)})
    if beyond:
        out.append(Finding("coverage", f"shots point at chunks past the script's end: {beyond[:5]}"))
    for i, s in enumerate(shots):
        for cid in s.get("character_ids", []):
            if cid not in cast_ids:
                out.append(Finding("character", f"storyboard shot {i} names unregistered {cid!r}"))
        if s.get("motion") == "chart" and sources is not None:
            missing = [x for x in (s.get("chart") or {}).get("source_ids", []) if x not in sources]
            if missing:
                out.append(Finding("chart", f"storyboard shot {i} chart cites unknown sources {missing}"))
        imagined = s.get("motion") not in CODE_OR_SUPPLIED or graphic_still(s)
        if imagined and (m := LETTERING.search(s.get("prompt", ""))):
            out.append(Finding("lettering", f"storyboard shot {i} prompt names {m.group(0)!r}: the image model "
                                            "draws it. Describe the scene with no text, numbers or dates"))
        if imagined and (m := GEOGRAPHY.search(s.get("prompt", ""))):
            out.append(Finding("geography", f"storyboard shot {i} prompt asks for {m.group(0)!r}: the image "
                                            "model draws the world's shape wrong. Show a place on the "
                                            "ground or at sea, or put the route in a chart"))
        if s.get("motion") == "presenter" and set(s.get("character_ids", [])) <= props:
            out.append(Finding("presenter", f"storyboard shot {i} is a presenter shot with no host named"))
        if s.get("motion") == "asset" and root is not None and not (root / s["asset"]).exists():
            out.append(Finding("asset", f"storyboard shot {i} asset {s['asset']!r} does not exist"))
        page = (s.get("drawn") or {}).get("page")
        if s.get("motion") == "drawn" and page and root is not None and not (root / page).is_file():
            out.append(Finding("drawn", f"storyboard shot {i} page {page!r} does not exist"))
        for name in (s.get("drawn") or {}).get("inputs") or []:
            if s.get("motion") == "drawn" and page and root is not None and not ((root / page).parent / name).is_file():
                out.append(Finding("drawn", f"storyboard shot {i} page {page!r} loads {name!r}, which does not exist"))
        image = (s.get("graphic") or {}).get("image") if s.get("motion") == "graphic" else None
        if image and "data/references/" in Path(image).as_posix():
            out.append(Finding("rights", f"storyboard shot {i} shows {image!r}, a reference's media: a "
                                         "reference is studied, never shown"))
        elif image and root is not None and not (root / image).is_file():
            out.append(Finding("graphic", f"storyboard shot {i} image {image!r} does not exist"))
    if fmt.providers.get("motion"):
        other = [i for i, s in enumerate(shots) if s.get("motion") != "graphic"]
        if other:
            out.append(Finding("motion", f"storyboard shot {other[0]} is {shots[other[0]].get('motion')!r}; every "
                                         f"shot of the {fmt.name} format is a `graphic`"))
        drawn = sum(graphic_still(s) for s in shots)
        if fmt.still_budget is not None and drawn > fmt.still_budget:
            out.append(Finding("budget", f"{drawn} graphics draw a still from their prompt, over the format's "
                                         f"still budget of {fmt.still_budget}"))
    named = {cid for s in shots for cid in s.get("character_ids", [])}
    for pid in sorted(props - named):
        out.append(Finding("prop", f"prop {pid!r} is registered but no storyboard shot names it in "
                                   "character_ids, so no still is drawn from its reference"))
    if fmt.opening_motion and shots and shots[0].get("motion") != fmt.opening_motion:
        out.append(Finding("opening", f"storyboard shot 0 is {shots[0].get('motion')!r}; the {fmt.name} format "
                                      f"opens on {fmt.opening_motion!r}"))
    hero = sum(1 for s in shots if s.get("motion") == "aivideo")
    if hero > fmt.hero_shot_budget:
        out.append(Finding("budget", f"{hero} AI-video shots exceed the format's hero budget of "
                                     f"{fmt.hero_shot_budget}"))
    still = [i for i, s in enumerate(shots) if s.get("motion", "kenburns") == "kenburns"]
    if fmt.full_motion and still:
        more = f" (and {len(still) - 1} more: {still[1:8]})" if len(still) > 1 else ""
        out.append(Finding("motion", f"storyboard shot {still[0]}{more} is a still with a camera move, but this "
                                     "channel is `motion: full` — make it `aivideo`, or `presenter` where a "
                                     "character speaks the line on screen"))
    chunks = [s["chunk"] for s in shots]
    if chunks != sorted(chunks):
        out.append(Finding("order", "storyboard shots are not in script order"))
    return out
