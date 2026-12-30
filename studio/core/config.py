"""Loads the config trees. Nothing here knows what a video is.

A channel is `format × pack × platform mix`. Adding a format or a pack must never
require touching core or the agent roster, which is only true if the stage list
lives in the format file rather than in code.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

import yaml

from studio.core.schemas import Stage

ROOT = Path(__file__).resolve().parents[2]
#: Every ffmpeg call starts with this: quiet unless something is wrong, and overwrite.
FFMPEG = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]


def _load(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"missing config: {path.relative_to(ROOT)}")
    return yaml.safe_load(path.read_text()) or {}


@dataclass(frozen=True)
class Format:
    name: str
    stages: list[Stage]
    length_minutes: tuple[int, int]
    gpu_budget_hours: float
    providers: dict[str, str]
    host_required: bool
    cast_required: bool
    mean_shot_seconds_max: float
    hero_shot_budget: int = 0
    shot_vocabulary: list[str] = field(default_factory=list)
    #: The platform the master is made for (`platforms/<name>.yaml`): its frame size is every still's,
    #: clip's and caption's. `vertical` makes a 9:16 master that is itself the post (faceless shorts).
    master: str = "youtube-long"
    #: `phrase` (two-line phrases in a bottom band) or a one-word style from `captions.WORD_STYLES`.
    caption_style: str = "phrase"
    #: The motion the storyboard's first shot must have (`aivideo`: an animated hook), or None.
    opening_motion: str | None = None
    #: The format's own rules for the writer and the director, given verbatim in every brief.
    notes: str = ""
    #: Set by a channel's `motion: full`: every picture shot moves (AI video, or a talking-head
    #: render for a line spoken on screen); B4S refuses a still with a camera move in their place.
    full_motion: bool = False
    #: The motion format: how many graphics may have their still drawn by the image model.
    still_budget: int | None = None

    @staticmethod
    def load(name: str) -> "Format":
        d = _load(ROOT / "formats" / f"{name}.yaml")
        return Format(
            name=d["name"],
            stages=[Stage(s) for s in d["stages"]],
            length_minutes=tuple(d["length_minutes"]),
            gpu_budget_hours=float(d["gpu_budget_hours"]),
            providers=d.get("providers", {}),
            host_required=bool(d.get("host_required", False)),
            cast_required=bool(d.get("cast_required", False)),
            mean_shot_seconds_max=float(d.get("mean_shot_seconds_max", 4.0)),
            hero_shot_budget=int(d.get("hero_shot_budget", 0)),
            shot_vocabulary=d.get("shot_vocabulary", []),
            master=d.get("master", "youtube-long"),
            caption_style=d.get("caption_style", "phrase"),
            opening_motion=d.get("opening_motion"),
            notes=d.get("notes", ""),
            still_budget=d.get("still_budget"),
        )


@dataclass(frozen=True)
class Pack:
    name: str
    research: dict
    narrative: dict
    critic: dict
    sensitivity: dict
    demand: dict = field(default_factory=dict)

    @staticmethod
    def load(name: str) -> "Pack":
        d = _load(ROOT / "packs" / f"{name}.yaml")
        return Pack(
            name=d["name"],
            research=d.get("research", {}),
            narrative=d.get("narrative", {}),
            critic=d.get("critic", {}),
            sensitivity=d.get("sensitivity", {}),
            demand=d.get("demand", {}),
        )

    def rubric(self) -> dict:
        return _load(ROOT / self.critic["rubric"])


@dataclass(frozen=True)
class PlatformSpec:
    name: str
    width: int
    height: int
    max_seconds: int
    hook_seconds: int
    loudness_lufs: float
    true_peak_dbtp: float
    caption_safe_area: dict
    targets: list[str] = field(default_factory=list)

    @staticmethod
    def load(name: str) -> "PlatformSpec":
        d = _load(ROOT / "platforms" / f"{name}.yaml")
        return PlatformSpec(
            name=d["name"], width=d["width"], height=d["height"],
            max_seconds=d["max_seconds"], hook_seconds=d["hook_seconds"],
            loudness_lufs=float(d["loudness_lufs"]),
            true_peak_dbtp=float(d["true_peak_dbtp"]),
            caption_safe_area=d.get("caption_safe_area", {}),
            targets=d.get("targets", []),
        )


#: Where a channel can publish. `youtube-long` takes the master; the rest take verticals.
PLATFORMS = ("youtube-long", "youtube_shorts", "instagram_reels", "facebook_reels", "tiktok", "linkedin")

#: Music providers a channel may name in place of its format's (`music:` in channel.yaml).
CHANNEL_MUSIC = ("procedural", "library", "ace-step-1.5")

#: Who a channel's series is for (`audience:` in channel.yaml); `kids` is made for kids on YouTube.
AUDIENCES = ("general", "family", "kids")
#: How much of the picture moves (`motion:` in channel.yaml).
MOTIONS = ("mixed", "full")
#: The hero budget under `motion: full` when the channel names none: more AI shots than any episode has.
FULL_MOTION_BUDGET = 999

#: Posts per platform in any 24 hours on an `auto` channel, unless `channel.yaml` sets
#: `daily_caps`. Kept low on purpose: a new account that posts in bursts reads as spam.
DAILY_CAPS = {"youtube-long": 1, "youtube_shorts": 3, "instagram_reels": 2, "facebook_reels": 2,
              "tiktok": 3, "linkedin": 1}


@dataclass(frozen=True)
class ChannelPolicy:
    """How much of a channel runs without a person (AUTONOMY-PLAN §3).

    No `channels/<slug>/channel.yaml` means the original studio: every lock manual, the
    master on YouTube only. `lock_policy: auto` lets a lock open on a `gates:` decision,
    recorded only when every check behind it passed; `veto_hours` holds a passed master
    that long before it publishes, so the operator can stop it."""

    slug: str
    lock_policy: str = "manual"
    veto_hours: float = 0.0
    monetised: bool = True
    platforms: tuple[str, ...] = ("youtube-long",)
    #: True when channel.yaml names its platforms: then B11 posts there only, on a manual channel
    #: too. A channel that names none keeps posting each vertical everywhere its hooks are written.
    platforms_named: bool = False
    variety_window: int = 10
    min_quality: float = 80.0
    max_slideshow_risk: float = 0.6
    require_identity_check: bool = True
    visibility: str = "unlisted"
    #: The language spoken in the videos (`hi`, `en`): YouTube's defaultLanguage and defaultAudioLanguage.
    #: None sends neither, and YouTube guesses.
    language: str | None = None
    #: YouTube's categoryId for every upload ("27" Education, "28" Science & Technology).
    category_id: str = "27"
    #: "HH:MM": a public upload goes out private and YouTube publishes it at the next such time
    #: in `timezone` (status.publishAt), when the channel's viewers are on. None publishes at once.
    publish_time: str | None = None
    timezone: str = "Asia/Kolkata"
    daily_caps: dict = field(default_factory=lambda: dict(DAILY_CAPS))
    min_gap_minutes: float = 120.0
    #: `renderers/<name>.yaml`: presenter shots rendered by a talking-head model. None keeps
    #: the original presenter path, a Ken Burns still with a MuseTalk mouth.
    presenter_render: str | None = None
    #: The style of every still with a character on screen, in place of the episode's style, so a
    #: painted episode look never paints the host. None keeps the episode's style for them too.
    host_style: str | None = None
    #: The style of every still without a character, in place of the episode's style. None keeps it.
    cutaway_style: str | None = None
    #: B6's text gate: a generated cutaway still or hero clip with lettering in it is drawn again
    #: from another seed (`checks/text_gate.py`). On unless a channel turns it off.
    text_gate: bool = True
    #: Opt-in hero renderer for `aivideo` shots, in place of the format's `providers.hero_video`
    #: (`wan-2.2-i2v-a14b`: photographic cutaways that need motion). None keeps the format's.
    hero_video: str | None = None
    #: A Real-ESRGAN model the hero's clips are upscaled to the master by, in place of a lanczos resize
    #: (`realesr-general-x4v3`, E56: the cartoon cast). Only wan-2.2-i2v-a14b takes one. None keeps lanczos.
    hero_upscale: str | None = None
    #: `aivideo` shots an episode may have, in place of the format's `hero_shot_budget`. None keeps it.
    hero_shot_budget: int | None = None
    #: A series chosen once (faceless shorts, ROADMAP F2): the narrator's Kokoro voice and the caption
    #: style in place of the format's, and the niche the producer proposes topics in when the backlog
    #: runs dry. `art_style` names a preset in `styles/art.yaml` and fills host_style and cutaway_style.
    voice: str | None = None
    caption_style: str | None = None
    niche: str | None = None
    art_style: str | None = None
    #: The `studio make` kind a backlog item gets when none is given (`faceless` for a series).
    kind: str | None = None
    #: Music provider in place of the format's (`ace-step-1.5`: a bed generated per episode, P-002 / E52).
    #: None keeps the format's. Its licence row still has to be verified before a real master opens.
    music: str | None = None
    #: Voice pace in place of the format's `tts_speed`, `pause_cap_ms` and `beat_pause_cap_ms` (P-004:
    #: cartoon dialogue sounded rushed at the narrator's 1.1 and 250/400 ms). None keeps the format's.
    tts_speed: float | None = None
    pause_cap_ms: int | None = None
    beat_pause_cap_ms: int | None = None
    #: A product channel's closing card, `{title, url, seconds}`, drawn in code after the story
    #: with the pack's disclaimer under it. None ends the master on the last shot, as before.
    end_card: dict | None = None
    #: The channel's own link, `{url, text}`: B11 puts "text url" on the line under every YouTube
    #: caption, above "Show more". `url` must be https; None adds nothing.
    link: dict | None = None
    #: False drops the "Made with AI: … (models)" line from descriptions. The platforms' own AI
    #: labels (YouTube containsSyntheticMedia, TikTok is_aigc) are always sent; a music credit stays.
    ai_notice: bool = True
    #: Who the series is for. `kids`: children are its audience, so every YouTube upload is declared
    #: made for kids, as YouTube requires under its FTC agreement and COPPA (YouTube Help 9528076), and
    #: every post is held to YouTube's quality principles for kids content (Help 10774223). `family`:
    #: all ages, children not the primary audience. `general`: the default.
    audience: str = "general"
    #: `full`: every picture shot moves — AI video, or a talking-head render for a line spoken on
    #: screen — and the hero budget is lifted to cover them. `mixed`: the format's stills, parallax
    #: and its hero budget of AI shots, as before.
    motion: str = "mixed"
    #: GPU hours an episode really takes on this channel, in place of the format's `gpu_budget_hours`,
    #: so A1's revenue per GPU hour is honest (full motion takes far longer than stills).
    gpu_budget_hours: float | None = None
    #: The episode length in minutes, `[shortest, longest]`, in place of the format's
    #: `length_minutes`; the beat sheet and script checks hold the writer to it. A kids channel keeps
    #: episodes to 3-5 minutes: what young children sit through, and what full motion renders in a day.
    length_minutes: tuple[int, int] | None = None

    @property
    def auto(self) -> bool:
        return self.lock_policy == "auto"

    @property
    def made_for_kids(self) -> bool:
        return self.audience == "kids"

    def apply(self, fmt: "Format") -> "Format":
        """The format with this channel's opt-ins: what B6 renders with and B9 checks the licences of."""
        pace = {k: v for k, v in (("tts_speed", self.tts_speed), ("pause_cap_ms", self.pause_cap_ms),
                                  ("beat_pause_cap_ms", self.beat_pause_cap_ms)) if v is not None}
        full = self.motion == "full"
        if (self.hero_video is None and self.hero_upscale is None and self.hero_shot_budget is None and self.voice is None
                and self.caption_style is None and self.music is None and not pace and not full
                and self.gpu_budget_hours is None and self.length_minutes is None):
            return fmt
        budget = fmt.hero_shot_budget if self.hero_shot_budget is None else self.hero_shot_budget
        if full and self.hero_shot_budget is None:
            budget = max(budget, FULL_MOTION_BUDGET)
        return replace(fmt, providers={**fmt.providers, **({"hero_video": self.hero_video} if self.hero_video else {}),
                                       **({"hero_upscale": self.hero_upscale} if self.hero_upscale else {}),
                                       **({"narrator_voice": self.voice} if self.voice else {}),
                                       **({"music": self.music} if self.music else {}), **pace},
                       hero_shot_budget=budget, full_motion=full or fmt.full_motion,
                       gpu_budget_hours=fmt.gpu_budget_hours if self.gpu_budget_hours is None else self.gpu_budget_hours,
                       length_minutes=self.length_minutes or fmt.length_minutes,
                       caption_style=self.caption_style or fmt.caption_style)

    @staticmethod
    def load(channel_dir: Path) -> "ChannelPolicy":
        path = Path(channel_dir) / "channel.yaml"
        d = (yaml.safe_load(path.read_text()) or {}) if path.exists() else {}
        policy = d.get("lock_policy", "manual")
        if policy not in ("manual", "auto"):
            raise ValueError(f"{path}: lock_policy must be manual or auto, got {policy!r}")
        platforms = tuple(d.get("platforms", ["youtube-long"]))
        unknown = [p for p in platforms if p not in PLATFORMS]
        if unknown:
            raise ValueError(f"{path}: unknown platforms {unknown}; known: {', '.join(PLATFORMS)}")
        visibility = d.get("visibility", "unlisted")
        if visibility not in ("private", "unlisted", "public"):
            raise ValueError(f"{path}: visibility must be private, unlisted or public, got {visibility!r}")
        language = d.get("language")
        if language is not None and not re.fullmatch(r"[a-z]{2,3}(-[A-Z]{2})?", str(language)):
            raise ValueError(f"{path}: language must be a BCP-47 code such as hi or en-IN, got {language!r}")
        category_id = str(d.get("category_id", "27"))
        if not category_id.isdigit():
            raise ValueError(f"{path}: category_id must be YouTube's numeric category, got {category_id!r}")
        publish_time = d.get("publish_time")
        if publish_time is not None:
            if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(publish_time)):
                raise ValueError(f"{path}: publish_time must be HH:MM, got {publish_time!r}")
            if visibility != "public":
                raise ValueError(f"{path}: publish_time schedules a public video; set visibility: public")
        tz = str(d.get("timezone", "Asia/Kolkata"))
        try:
            from zoneinfo import ZoneInfo
            ZoneInfo(tz)
        except Exception:
            raise ValueError(f"{path}: timezone must be an IANA name such as Asia/Kolkata, got {tz!r}") from None
        caption_style = d.get("caption_style")
        from studio.render.captions import CAPTION_STYLES
        if caption_style is not None and caption_style not in CAPTION_STYLES:
            raise ValueError(f"{path}: caption_style must be one of {', '.join(CAPTION_STYLES)}, got {caption_style!r}")
        art = d.get("art_style")
        art_prompt = None
        if art is not None:
            presets = _load(ROOT / "styles" / "art.yaml")
            if art not in presets:
                raise ValueError(f"{path}: art_style must be one of {', '.join(presets)}, got {art!r}")
            art_prompt = " ".join(str(presets[art]).split())
        music = d.get("music")
        if music is not None and music not in CHANNEL_MUSIC:
            raise ValueError(f"{path}: music must be one of {', '.join(CHANNEL_MUSIC)}, got {music!r}")
        tts_speed = None if d.get("tts_speed") is None else float(d["tts_speed"])
        if tts_speed is not None and not 0.7 <= tts_speed <= 1.3:
            raise ValueError(f"{path}: tts_speed must be 0.7 to 1.3, got {tts_speed}")
        end_card = d.get("end_card")
        if end_card is not None:
            extra = set(end_card) - {"title", "url", "seconds"}
            seconds = float(end_card.get("seconds", 3.0))
            if extra or not end_card.get("title") or not 1.5 <= seconds <= 6.0:
                raise ValueError(f"{path}: end_card needs a title, may have url and seconds (1.5 to 6), "
                                 f"got {end_card!r}")
            end_card = {"title": str(end_card["title"]), "url": end_card.get("url"), "seconds": seconds}
        link = d.get("link")
        if link is not None:
            if (not isinstance(link, dict) or set(link) - {"url", "text"}
                    or not str(link.get("url", "")).startswith("https://")):
                raise ValueError(f"{path}: link needs an https url and may have text, got {link!r}")
            link = {"url": str(link["url"]), "text": None if link.get("text") is None else str(link["text"])}
        ai_notice = d.get("ai_notice", True)
        if not isinstance(ai_notice, bool):
            raise ValueError(f"{path}: ai_notice must be true or false, got {ai_notice!r}")
        caps = {**DAILY_CAPS, **(d.get("daily_caps") or {})}
        bad = [k for k, v in caps.items() if k not in PLATFORMS or not isinstance(v, int) or v < 0]
        if bad:
            raise ValueError(f"{path}: daily_caps needs a whole number of posts per known platform, got {bad}")
        audience = d.get("audience", "general")
        if audience not in AUDIENCES:
            raise ValueError(f"{path}: audience must be one of {', '.join(AUDIENCES)}, got {audience!r}")
        motion = d.get("motion", "mixed")
        if motion not in MOTIONS:
            raise ValueError(f"{path}: motion must be one of {', '.join(MOTIONS)}, got {motion!r}")
        gpu_hours = None if d.get("gpu_budget_hours") is None else float(d["gpu_budget_hours"])
        if gpu_hours is not None and not 0 < gpu_hours <= 200:
            raise ValueError(f"{path}: gpu_budget_hours must be over 0 and at most 200, got {gpu_hours}")
        length = d.get("length_minutes")
        if length is not None:
            if (not isinstance(length, (list, tuple)) or len(length) != 2
                    or not all(isinstance(m, int) for m in length) or not 1 <= length[0] <= length[1] <= 60):
                raise ValueError(f"{path}: length_minutes must be [shortest, longest] in whole minutes "
                                 f"between 1 and 60, got {length!r}")
            length = (int(length[0]), int(length[1]))
        return ChannelPolicy(
            daily_caps=caps, min_gap_minutes=float(d.get("min_gap_minutes", 120)),
            slug=Path(channel_dir).name, lock_policy=policy,
            veto_hours=float(d.get("veto_hours", 0)), monetised=bool(d.get("monetised", True)),
            platforms=platforms, platforms_named="platforms" in d,
            variety_window=int(d.get("variety_window", 10)),
            min_quality=float(d.get("min_quality", 80)),
            max_slideshow_risk=float(d.get("max_slideshow_risk", 0.6)),
            require_identity_check=bool(d.get("require_identity_check", True)), visibility=visibility,
            language=language, category_id=category_id, publish_time=publish_time, timezone=tz,
            presenter_render=d.get("presenter_render"), host_style=d.get("host_style") or art_prompt,
            cutaway_style=d.get("cutaway_style") or art_prompt, text_gate=bool(d.get("text_gate", True)),
            voice=d.get("voice"), caption_style=caption_style, niche=d.get("niche"), art_style=art,
            kind=d.get("kind"), music=music, end_card=end_card, link=link, ai_notice=ai_notice, tts_speed=tts_speed,
            pause_cap_ms=None if d.get("pause_cap_ms") is None else int(d["pause_cap_ms"]),
            beat_pause_cap_ms=None if d.get("beat_pause_cap_ms") is None else int(d["beat_pause_cap_ms"]),
            hero_video=d.get("hero_video"), hero_upscale=d.get("hero_upscale"),
            hero_shot_budget=None if d.get("hero_shot_budget") is None else int(d["hero_shot_budget"]),
            audience=audience, motion=motion, gpu_budget_hours=gpu_hours, length_minutes=length)

    @staticmethod
    def for_episode(episode_root: Path) -> "ChannelPolicy":
        """channels/<slug>/episodes/<EP> -> the policy of <slug>."""
        return ChannelPolicy.load(Path(episode_root).parents[1])


#: What a presenter shot gets when its renderer is not installed, when the config allows it.
PRESENTER_FALLBACKS = ("kenburns-musetalk",)
#: The talking-head graphs the presenter can build (studio/providers/presenter.py GRAPHS).
RENDERER_KINDS = ("longcat",)


@dataclass(frozen=True)
class PresenterRender:
    """`renderers/<name>.yaml`: which talking-head model renders each storyboard framing, every
    setting it renders with, and the post chain that finishes its clip. One file is one
    reproducible configuration: `sha` is the file's sha256, part of every clip's cache key and
    of its record, so a changed setting can never reuse a clip made under the old one."""

    name: str
    route: dict
    default: str
    fallback: str | None
    seed_salt: str
    renderers: dict
    post: dict
    guard: dict
    score: dict | None
    sha: str
    #: framing -> a start still beside the host's reference portrait (one approved, already
    #: composed still per framing); a framing not named here starts from the storyboard's still.
    stills: dict = field(default_factory=dict)

    def renderer_for(self, framing: str) -> str:
        return self.route.get(framing, self.default)

    @staticmethod
    def load(name: str | Path) -> "PresenterRender":
        """A renderer by name from renderers/, or a renderer file by path (the tests' fixtures)."""
        path = Path(name) if str(name).endswith(".yaml") else ROOT / "renderers" / f"{name}.yaml"
        d = _load(path)
        renderers = d.get("renderers") or {}
        unknown = sorted({*d.get("route", {}).values(), d.get("default")} - set(renderers))
        if unknown:
            raise ValueError(f"{path.name}: routes to renderers it does not define: {unknown}")
        retired = sorted(k for r in renderers.values() if (k := (r or {}).get("kind")) and k not in RENDERER_KINDS)
        if retired:
            raise ValueError(f"{path.name}: renderer kinds {retired} are not built (only {RENDERER_KINDS}; "
                             "S2V-14B was retired on 2026-12-30)")
        fallback = d.get("fallback")
        if fallback is not None and fallback not in PRESENTER_FALLBACKS:
            raise ValueError(f"{path.name}: fallback must be null or one of {PRESENTER_FALLBACKS}, got {fallback!r}")
        return PresenterRender(name=path.stem, route=dict(d.get("route", {})), default=d["default"],
                               fallback=fallback, seed_salt=str(d.get("seed_salt", path.stem)),
                               renderers=renderers, post=d["post"], guard=d["guard"], score=d.get("score"),
                               sha=hashlib.sha256(path.read_bytes()).hexdigest(), stills=dict(d.get("stills") or {}))


@lru_cache(maxsize=1)
def licences() -> dict:
    return _load(ROOT / "licenses.yaml")
