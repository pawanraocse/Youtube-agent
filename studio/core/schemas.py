"""Data contracts that cross the skill/CLI boundary.

Every artefact an agent produces is validated against a model here before it is
written. An agent that emits appearance prose where a character id belongs, or a
shot list that omits timings, fails at this layer rather than at render time.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class Stage(StrEnum):
    """Pipeline stages. The subset and order a channel runs come from its format."""

    A0_CHANNEL = "A0"
    A1_VALIDATE = "A1"
    A2_RESEARCH = "A2"
    A3_SERIES = "A3"
    A4_LOOK_CAST = "A4"
    B1_PACKAGE = "B1"
    B2_BEATS = "B2"
    B3_SCRIPT = "B3"
    B4_SCRIPT_REVIEW = "B4"
    B4S_STORYBOARD = "B4S"
    B5_VOICE = "B5"
    B6_SHOTS = "B6"
    B7_ANIMATIC_REVIEW = "B7"
    B8_POST = "B8"
    B9_MASTER_QC = "B9"
    B10_MULTIPLY = "B10"
    B11_DISTRIBUTE = "B11"
    # Reviews that feed a lock on an `auto` channel (AUTONOMY-PLAN §3). They are gate
    # inputs, like the critique: never in a format's stage list, never a step.
    B4F_FACTCHECK = "B4F"
    B4C_COMPLIANCE = "B4C"
    B7E_EDIT_REVIEW = "B7E"
    B9Q_QC_REVIEW = "B9Q"
    B9C_COMPLIANCE = "B9C"
    B10P_PUBLISH_PLAN = "B10P"


#: The three gates. Only a recorded human decision advances past one.
GATES: dict[Stage, str] = {
    Stage.B4_SCRIPT_REVIEW: "LOCK1_SCRIPT",
    Stage.B7_ANIMATIC_REVIEW: "LOCK2_PICTURE",
    Stage.B9_MASTER_QC: "LOCK3_MASTER",
}

NEW = "NEW"


def _at_most_eight_words(v: str) -> str:
    if len(v.split()) > 8:
        raise ValueError(f"promise must be 8 words or fewer, got {len(v.split())}")
    return v


class Demand(BaseModel):
    """A1. What a producer judges about a topic before any work is paid for.

    The agent supplies only the estimates it is qualified to make. Every derived
    figure — niche score, revenue per GPU hour — is computed at ingest, because
    arithmetic done in an agent's head is arithmetic nobody can audit.
    """

    topic: str
    rights_verdict: Literal["clear", "blocked", "needs_change"]
    rights_notes: str = ""
    paying_alternative: str | None = Field(
        default=None,
        description="Required when the verdict is not clear: the version of this idea that pays.",
    )
    projected_rpm: float = Field(gt=0, description="USD per 1000 views in this niche.")
    demand_volume: int = Field(gt=0, description="Expected views per video at steady state.")
    competition_density: float = Field(
        ge=0.0, le=1.0, description="0 is an empty niche, 1 is saturated by incumbents."
    )
    angle: str = Field(description="The take nobody in the competitor scan has already made.")
    affiliate_angle: str | None = Field(
        default=None,
        description="A plausible non-AdSense stream, or null. Its absence lowers the score.",
    )
    competitors: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(
        default_factory=list, description="What the estimates above are based on."
    )
    sensitive_category: Literal["none", "health", "legal", "finance", "politics"] = Field(
        default="none", description="YouTube refuses to monetise an AI persona giving advice on these.")
    # Computed at ingest, never supplied by the agent.
    niche_score: float | None = None
    revenue_per_gpu_hour: float | None = None


class Source(BaseModel):
    """A2. One citable source, tiered by the pack's source hierarchy."""

    id: str
    tier: str
    title: str
    url: str
    publisher: str = ""
    year: int | None = None
    supports: str = Field(description="The specific claim this source is cited for.")


class SeriesEpisode(BaseModel):
    season: int = Field(default=1, ge=1, description="Episode numbers restart at 1 in each season.")
    number: int = Field(ge=1)
    title: str
    promise: str
    arc_position: str
    cliffhanger: str

    @field_validator("promise")
    @classmethod
    def _eight_words(cls, v: str) -> str:
        return _at_most_eight_words(v)


class SeriesMap(BaseModel):
    """A3. The episode list. No two episodes may repeat a beat."""

    topic: str
    episodes: list[SeriesEpisode] = Field(min_length=1)

    @field_validator("episodes")
    @classmethod
    def _distinct(cls, v: list[SeriesEpisode]) -> list[SeriesEpisode]:
        promises = [e.promise.strip().lower() for e in v]
        if len(set(promises)) != len(promises):
            raise ValueError("two episodes share a promise — the series repeats a beat")
        seasons = sorted({e.season for e in v})
        if seasons != list(range(1, len(seasons) + 1)):
            raise ValueError(f"seasons must run 1..{len(seasons)}, got {seasons}")
        for season in seasons:
            numbers = [e.number for e in v if e.season == season]
            if numbers != list(range(1, len(numbers) + 1)):
                raise ValueError(f"season {season} episode numbers must run 1..{len(numbers)},"
                                 f" got {numbers}")
        return v


class Character(BaseModel):
    """A host, cast member or recurring prop. Registered once at studio level, reused anywhere.

    A `prop` is a story's recurring object (the 1919 molasses tank): it has a canon and a
    reference image like a character, so every shot naming it draws the same object, but no
    voice and no face, so no likeness sign-off.

    The sign-off that a portrait resembles no real person is not stored here: it is
    `channels/<slug>/characters/<id>/likeness.json`, written by `studio cast-attest` and
    copied into the episode's `likeness.json` at B6 (DEBT-009)."""

    id: str
    name: str
    role: Literal["host", "cast", "prop"]
    version: int = 1
    canon: dict[str, str] = Field(
        default_factory=dict,
        description="Appearance, wardrobe, era, manner. Read at render, never re-invented.",
    )
    lora_path: str | None = None
    trigger_token: str | None = None
    voice_id: str | None = None

    @field_validator("id")
    @classmethod
    def _slug(cls, v: str) -> str:
        if not v or not v.replace("-", "").replace("_", "").isalnum():
            raise ValueError(f"character id must be a slug, got {v!r}")
        return v


class Beat(BaseModel):
    """One structural unit of the episode. Timings drive shot durations."""

    id: str
    kind: Literal["cold_open", "promise", "escalation", "payoff", "loop"]
    summary: str
    target_seconds: float = Field(gt=0)
    clippable: bool = Field(
        default=False,
        description="Marked here, at the beat sheet, not hunted for after the master exists.",
    )


class ScriptChunk(BaseModel):
    """One sentence plus the silence that follows it.

    Kokoro emits flat continuous speech, so pauses are authored rather than hoped
    for. Each chunk is synthesised separately and concatenated with real silence.
    """

    beat_id: str
    text: str
    pause_ms: int = Field(default=350, ge=0, le=4000)
    needs_citation: bool = Field(
        default=False, description="True for any sentence asserting a checkable fact."
    )
    source_id: str | None = Field(
        default=None, description="Must name a row in sources.json when needs_citation is set."
    )
    speaker: str | None = Field(
        default=None,
        description="Character id speaking this line in their own voice; None is the narrator.",
    )


class Shot(BaseModel):
    """One picture event, timed against the locked voice-over."""

    idx: int
    beat_id: str
    start_ms: int = Field(ge=0)
    end_ms: int = Field(gt=0)
    prompt: str
    character_ids: list[str] = Field(
        default_factory=list,
        description="Ids only. Appearance is resolved from the registry at render.",
    )
    motion: Literal["parallax", "kenburns", "aivideo", "stock", "chart"] = "parallax"

    @property
    def duration_ms(self) -> int:
        return self.end_ms - self.start_ms

    @field_validator("end_ms")
    @classmethod
    def _ordered(cls, v: int, info) -> int:
        start = info.data.get("start_ms")
        if start is not None and v <= start:
            raise ValueError(f"end_ms {v} must exceed start_ms {start}")
        return v


class Callout(BaseModel):
    """A labelled point on a line chart, revealed as the line reaches it."""

    x: float | str
    text: str = Field(min_length=1)


class ChartSpec(BaseModel):
    """One animated chart shot — the picture of a data-explainer episode.

    Every chart carries a source, because a number on screen is a claim exactly as
    a number in narration is. The credit is rendered into the frame, not left to a
    description nobody reads.
    """

    kind: Literal["bar", "line", "stat"]
    source_ids: list[str] = Field(
        min_length=1,
        description="Every source a figure on screen comes from. A comparison usually has several.",
    )
    source_label: str = Field(
        min_length=1, description="Rendered on screen, e.g. 'Panama Canal Authority, FY2025'."
    )
    title: str = ""
    subtitle: str = ""
    unit: str = Field(default="", description="'$' prefixes, '%' suffixes, anything else follows a space.")
    # bar
    labels: list[str] = Field(default_factory=list)
    values: list[float] = Field(default_factory=list)
    display: list[str] | None = Field(
        default=None,
        description="Exact strings per bar, e.g. '~$27' where a figure is an estimate.",
    )
    highlight: int | None = None
    # line
    x: list[float | str] = Field(default_factory=list)
    y: list[float] = Field(default_factory=list)
    x_label: str = ""
    callouts: list[Callout] = Field(default_factory=list)
    # stat
    value_text: str = ""
    caption: str = ""

    @model_validator(mode="after")
    def _shape(self) -> "ChartSpec":
        if not all(sid.strip() for sid in self.source_ids):
            raise ValueError("an empty source id cites nothing")
        if self.kind == "bar":
            if not self.labels or len(self.labels) != len(self.values):
                raise ValueError(f"a bar chart needs one value per label, got "
                                 f"{len(self.labels)} labels and {len(self.values)} values")
            if self.display is not None and len(self.display) != len(self.values):
                raise ValueError("display must give one string per bar")
            if self.highlight is not None and not 0 <= self.highlight < len(self.values):
                raise ValueError(f"highlight {self.highlight} is not a bar index")
        elif self.kind == "line":
            if len(self.x) < 2 or len(self.x) != len(self.y):
                raise ValueError("a line chart needs at least two points and one y per x")
            numeric = [isinstance(v, (int, float)) for v in self.x]
            if any(numeric) and not all(numeric):
                raise ValueError("x must be all numbers or all category labels, not a mix")
            if all(numeric):
                if any(b <= a for a, b in zip(self.x, self.x[1:])):
                    raise ValueError("numeric x must strictly increase")
                lo, hi = self.x[0], self.x[-1]
                for c in self.callouts:
                    if isinstance(c.x, str) or not lo <= c.x <= hi:
                        raise ValueError(f"callout at {c.x!r} is outside the x range {lo}..{hi}")
            else:
                for c in self.callouts:
                    if c.x not in self.x:
                        raise ValueError(f"callout at {c.x!r} names no category on the x axis")
        elif not self.value_text:
            raise ValueError("a stat card needs value_text")
        return self


Ambience = Literal["none", "wind", "water", "rain", "fire", "night", "crowd", "forest", "interior"]


class DrawnSpec(BaseModel):
    """A cutaway drawn in code (Task 10). The page defines `window.render(t, params)`, which
    draws the frame at `t` seconds from its arguments alone; headless Chrome captures it with
    the network off (`render/drawn.py`)."""

    page: str = Field(min_length=6, description="Path of the .html page, relative to the repository root.")
    params: dict = Field(default_factory=dict, description="Passed to render(t, params) on every frame.")
    inputs: list[str] = Field(
        default_factory=list, description="Files the page loads (product screenshots, screen recordings), "
        "relative to the page's folder. Their bytes are part of the clip's key, so a re-captured "
        "screen is drawn again.")

    @field_validator("page")
    @classmethod
    def _html(cls, v: str) -> str:
        if not v.endswith(".html"):
            raise ValueError("a drawn page must be an .html file")
        return v


class StoryboardShot(BaseModel):
    """One planned picture for one script chunk. Several may share a chunk.

    `prompt` describes setting, action, composition and light. It never describes
    what a character looks like: that is resolved from the registry at render, so a
    face cannot drift because a storyboard line paraphrased it.
    """

    chunk: int = Field(ge=0, description="Index into script.json.")
    prompt: str = Field(min_length=8)
    character_ids: list[str] = Field(default_factory=list)
    framing: Literal["establishing", "wide", "medium", "close", "insert"] = "medium"
    camera: Literal["push_in", "pull_out", "pan_left", "pan_right", "tilt_up", "tilt_down",
                    "drift"] = "push_in"
    motion: Literal["kenburns", "aivideo", "chart", "asset", "presenter", "drawn", "graphic"] = Field(
        default="kenburns", description="'presenter': the host speaks this line on camera, lip-synced. "
        "'drawn': a cutaway drawn in code by an HTML page, no GPU; the voice carries on over it. "
        "'graphic': a motion-graphics shot of the motion format, drawn by Hyperframes in the channel's "
        "approved style (LOCK 0).")
    transition: Literal["cut", "dissolve", "dip_black"] = Field(
        default="cut", description="The join into this shot. A cut is the default; a dissolve or dip "
        "is centred on the cut and never moves it, so the voice-over stays in sync.")
    asset: str | None = Field(
        default=None, description="For motion='asset': a supplied image path, e.g. a product screenshot.")
    chart: ChartSpec | None = Field(
        default=None, description="For motion='chart': the chart, drawn from cited numbers, never generated.")
    drawn: DrawnSpec | None = Field(
        default=None, description="For motion='drawn': the page that draws the cutaway, and its params.")
    graphic: dict | None = Field(
        default=None, description="For motion='graphic': a MotionShot without duration_ms, aspect or "
        "word_times, which B6 sets from the voice and the master. A still_overlay or map with no image "
        "has this shot's prompt drawn as its still.")
    ambience: Ambience | None = Field(
        default=None, description="The sound of this shot's place; omitted, the storyboard's own ambience.")
    take: int = Field(
        default=0, ge=0, description="For motion='presenter': another seed for the same shot when a "
        "render is rejected (e.g. text burned into the frame); 0 is the original.")

    @model_validator(mode="after")
    def _asset(self) -> "StoryboardShot":
        if self.motion == "asset" and not self.asset:
            raise ValueError("an asset shot must name its asset file")
        if self.motion == "chart" and self.chart is None:
            raise ValueError("a chart shot must carry its chart spec")
        if self.motion == "drawn" and self.drawn is None:
            raise ValueError("a drawn shot must name its page")
        if self.motion == "graphic":
            if self.graphic is None:
                raise ValueError("a graphic shot must carry its graphic spec")
            graphic_spec(self.graphic)
        return self


class Treatment(BaseModel):
    """B4S: how this episode is told, written before the director opens the channel's demo
    (Task 10). Each aspect is a closed choice, so "differs from the demo" is a comparison,
    not an opinion. The channel's look (`STYLE.md`) is fixed; these are what may vary."""

    structure: Literal["question_answer", "myth_vs_fact", "countdown", "story", "compare",
                       "timeline", "problem_solution"]
    opening: Literal["host", "cutaway", "picture"] = Field(
        description="What the first shot is: the host on camera, a drawn or chart cutaway, or any other picture.")
    ending: Literal["callback", "open_question", "summary", "call_to_action", "twist"]
    host_share: Literal["mostly_host", "balanced", "mostly_cutaway"]
    cutaway: Literal["diagram", "map", "data", "timeline", "annotation", "object"] = Field(
        description="The main thing the cutaways show.")
    rhythm: Literal["steady", "accelerating", "breathe", "punchy"] = Field(
        description="breathe: long and short shots alternate; punchy: short shots throughout.")


TREATMENT_ASPECTS = tuple(Treatment.model_fields)


class Storyboard(BaseModel):
    """B4S. The shot plan the operator can read and change before GPU time is spent."""

    treatment: Treatment | None = Field(
        default=None, description="Required when the channel has a demo.json; must differ from it.")

    style: str = Field(min_length=8, description="The look of every frame: medium, palette, era, lens.")
    negative: str = Field(default="text, watermark, logo, extra fingers, deformed hands, blurry")
    music_mood: Literal["devotional", "epic", "tense", "calm", "upbeat"] = "calm"
    music: str | None = Field(
        default=None, description="A-3: a track id from music/manifest.json to use instead of picking "
        "by mood. Leave empty unless the operator chose a track.")
    sfx: bool = Field(default=False, description="A-4: whooshes on dissolves and dips, clicks on product "
                      "screens, impacts on hero clips, from the CC0 sfx library.")
    ambience: Ambience = Field(default="none", description="The default bed under every shot (REQ-027).")
    shots: list[StoryboardShot] = Field(min_length=1)


class Packaging(BaseModel):
    """Written before the script. If the promise does not fit, the topic is dead."""

    titles: list[str] = Field(min_length=1)
    thumbnail_concept: str
    thumbnail_text: str | None = Field(
        default=None, description="The three words or fewer printed on the thumbnail; none of them "
        "from the lead title. Optional here so older packaging still loads; B1 ingest requires it.")
    promise: str

    @field_validator("promise")
    @classmethod
    def _eight_words(cls, v: str) -> str:
        return _at_most_eight_words(v)


class GateScore(BaseModel):
    """One critic pass. Dimensions come from the pack's versioned rubric."""

    gate: str
    iteration: int = Field(ge=1)
    dimensions: dict[str, float]
    total: float
    passed: bool
    notes: list[str] = Field(default_factory=list)


Sensitive = Literal["none", "health", "legal", "finance", "politics"]


class ClaimCheck(BaseModel):
    """One checkable claim in the script, re-read against the source it cites."""

    chunk: int = Field(ge=0)
    claim: str = Field(min_length=3)
    source_id: str | None = None
    verdict: Literal["supported", "unsupported", "contradicted", "opinion"]
    note: str = ""


class FactCheck(BaseModel):
    """B4F, studio-factcheck. Names the script it read, like the critique."""

    script_sha: str
    claims: list[ClaimCheck] = Field(min_length=1)
    passed: bool


class PolicyReview(BaseModel):
    """B4C (the script) and B9C (the master), studio-compliance."""

    target_sha: str
    category: Sensitive
    platforms: dict[str, Literal["pass", "fail"]] = Field(min_length=1)
    issues: list[str] = Field(default_factory=list)
    passed: bool


class ReviewProblem(BaseModel):
    """One of a review's three worst problems, with the change that would fix it."""

    where: str = Field(min_length=3, description="Where it is: 'shot 4', 'chunk 7', '0:42'.")
    problem: str = Field(min_length=8)
    fix: str = Field(min_length=8, description="A concrete change a redo or the next episode can make.")


class PictureReview(BaseModel):
    """B7E (studio-editor, the picture) and B9Q (studio-qc, the master).

    The critique loop (Task 10): every dimension the brief names is scored 1-10, and the
    review passes only when each is at least 8 as well as the score clearing the channel's
    floor. The three worst problems, each with its fix, go to the channel's lessons file."""

    target_sha: str
    score: float = Field(ge=0, le=100)
    dimensions: dict[str, int] = Field(description="Each dimension the brief names, scored 1-10.")
    worst: list[ReviewProblem] = Field(min_length=3, max_length=3)
    issues: list[str] = Field(default_factory=list)
    passed: bool

    @field_validator("dimensions")
    @classmethod
    def _one_to_ten(cls, v: dict[str, int]) -> dict[str, int]:
        bad = {k: n for k, n in v.items() if not 1 <= n <= 10}
        if bad:
            raise ValueError(f"dimension scores run 1-10: {bad}")
        return v


class PlatformPost(BaseModel):
    title: str | None = Field(default=None, max_length=100)
    caption: str = Field(min_length=1, max_length=2200)
    hashtags: list[str] = Field(default_factory=list, max_length=10)
    #: YouTube's search tags (`snippet.tags`), without '#'. None of them are shown to viewers;
    #: B11 falls back to the hashtags when there are none and trims to YouTube's 500 characters.
    tags: list[str] = Field(default_factory=list, max_length=30)
    #: YouTube chapters: a title per beat id of beats.json, in the video's language. B11 times
    #: them from the voice timeline and drops the list unless YouTube's rules are met.
    chapters: dict[str, str] = Field(default_factory=dict)
    #: The playlist this post joins (created on first use), usually the series: viewers who
    #: finish one episode are offered the next.
    playlist: str | None = Field(default=None, max_length=150)


class PublishPlan(BaseModel):
    """B10P, studio-publisher: what each platform's post says. Upload stays in code."""

    posts: dict[str, PlatformPost] = Field(min_length=1)


RefPlatform = Literal["youtube", "instagram", "facebook", "tiktok"]


class RefCandidate(BaseModel):
    """One public video a `studio refs find` search turned up, with its numbers as the platform
    showed them. A reference is studied for its style, never reused (F3)."""

    platform: RefPlatform
    url: str = Field(pattern=r"^https://", description="The public post's own page, not a media file.")
    creator: str = Field(min_length=1)
    views: int = Field(ge=0)
    followers: int | None = Field(default=None, ge=0, description="The creator's followers or subscribers, if shown.")
    likes: int | None = Field(default=None, ge=0)
    comments: int | None = Field(default=None, ge=0)
    duration_s: float | None = Field(default=None, gt=0)
    published: str | None = Field(default=None, description="YYYY-MM-DD.")
    why: str = Field(min_length=10, description="What in its style is worth studying for this channel.")


class RefCandidates(BaseModel):
    """`studio refs ingest`: what studio-researcher found for a channel's theme."""

    theme: str = Field(min_length=1)
    candidates: list[RefCandidate] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def _distinct(self) -> "RefCandidates":
        urls = [c.url for c in self.candidates]
        if len(set(urls)) != len(urls):
            raise ValueError("each candidate must be a different post")
        return self


#: Fonts a motion style may name: OFL families recorded in licenses.yaml, with Devanagari and Latin glyphs.
MOTION_FONTS = ("Noto Sans Devanagari",)
#: GSAP eases a motion style may name (gsap.com/docs/v3/Eases).
MOTION_EASES = ("none", "power1.out", "power2.out", "power3.out", "power4.out", "expo.out", "circ.out",
                "sine.inOut", "power2.inOut", "back.out(1.7)", "back.out(3)", "elastic.out(1, 0.5)")
#: What a judged style value must cite: the reference ids it was learned from.
STYLE_CITED = ("type", "caption", "colours", "motion", "hook", "ending")


class StyleRef(BaseModel):
    """R1, studio-director: what a channel's references look like, as values the motion
    templates read. Code measures pace, loudness and colour; this is what only eyes can say.
    It is learned from the references, never copied out of them."""

    font: Literal[MOTION_FONTS] = "Noto Sans Devanagari"
    weight: int = Field(default=700, ge=400, le=900, description="Headline weight.")
    type_feel: str = Field(min_length=10, description="The type in words: size, weight, spacing, how it sits.")
    caption_place: Literal["top", "center", "lower_third", "bottom"]
    caption_case: Literal["upper", "title", "sentence"] = Field(description="For Latin text; Devanagari has no case.")
    words_per_cue: int = Field(ge=1, le=8)
    highlight_word: bool = Field(description="The spoken word lights up in the accent colour.")
    background: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    text: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    accent: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    ease: Literal[MOTION_EASES]
    enter_ms: int = Field(ge=100, le=1500, description="How long an element takes to arrive.")
    transition: Literal["cut", "fade", "slide", "zoom", "wipe"]
    hook: str = Field(min_length=10, description="What the first two seconds do to hold a viewer.")
    ending: str = Field(min_length=10, description="How the references end: a question, a loop, a card.")
    cites: dict[str, list[str]] = Field(description="For each of type, caption, colours, motion, hook and ending: "
                                                    "the reference ids (R01...) it was learned from.")
    notes: str = ""

    @model_validator(mode="after")
    def _readable_and_cited(self) -> "StyleRef":
        missing = [k for k in STYLE_CITED if not self.cites.get(k)]
        if missing:
            raise ValueError(f"cite the references each judgement came from: {', '.join(missing)}")
        for name, colour in (("text", self.text), ("accent", self.accent)):
            if contrast_ratio(colour, self.background) < 4.5:
                raise ValueError(f"{name} {colour} on {self.background} is {contrast_ratio(colour, self.background):.2f}:1; "
                                 "text needs at least 4.5:1 to be read on a phone")
        return self


def contrast_ratio(a: str, b: str) -> float:
    """WCAG 2 contrast ratio of two #rrggbb colours."""
    def lum(h: str) -> float:
        def ch(v: float) -> float:
            return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
        r, g, b_ = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
        return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b_)
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


MOTION_TYPES = ("title", "kinetic_text", "number", "list", "chart", "compare", "quote", "still_overlay", "map")
#: What each motion shot type must be given.
MOTION_NEEDS = {"title": ("title",), "kinetic_text": ("text",), "number": ("value", "title"),
                "list": ("title", "items"), "chart": ("title", "items", "values", "source"),
                "compare": ("left_title", "left", "right_title", "right"), "quote": ("text", "source"),
                "still_overlay": ("image",), "map": ("image", "pins")}


class MapPin(BaseModel):
    x: float = Field(ge=0, le=1, description="Across the image, 0 left to 1 right.")
    y: float = Field(ge=0, le=1, description="Down the image, 0 top to 1 bottom.")
    label: str = Field(min_length=1, max_length=40)


class MotionShot(BaseModel):
    """One shot of the motion format, drawn from a template in studio/render/motion/shots/.
    Text is set as text, never parsed as HTML. Values and timings come from the storyboard."""

    type: Literal[MOTION_TYPES]
    duration_ms: int = Field(ge=800, le=20000)
    aspect: Literal["16:9", "9:16"] = "16:9"
    title: str | None = Field(default=None, max_length=90)
    subtitle: str | None = Field(default=None, max_length=120)
    text: str | None = Field(default=None, max_length=240)
    items: list[str] = Field(default_factory=list, max_length=6)
    values: list[float] = Field(default_factory=list, max_length=6)
    value: float | None = None
    from_value: float = 0
    prefix: str = Field(default="", max_length=4)
    suffix: str = Field(default="", max_length=12)
    decimals: int = Field(default=0, ge=0, le=2)
    left_title: str | None = Field(default=None, max_length=40)
    right_title: str | None = Field(default=None, max_length=40)
    left: list[str] = Field(default_factory=list, max_length=4)
    right: list[str] = Field(default_factory=list, max_length=4)
    source: str | None = Field(default=None, max_length=90, description="Shown on screen: who says so.")
    image: str | None = Field(default=None, description="A local still (FLUX or an asset), never a reference frame.")
    pins: list[MapPin] = Field(default_factory=list, max_length=5)
    word_times: list[float] = Field(default_factory=list, description="kinetic_text: when each word lands, "
                                                                      "in seconds from the shot's start.")

    @model_validator(mode="after")
    def _has_what_its_type_needs(self) -> "MotionShot":
        missing = [f for f in MOTION_NEEDS[self.type] if getattr(self, f) in (None, [], "")]
        if missing:
            raise ValueError(f"a {self.type} shot needs {', '.join(missing)}")
        if self.type == "chart" and len(self.items) != len(self.values):
            raise ValueError("a chart needs one value per label")
        if self.type == "list" and len(self.items) < 2:
            raise ValueError("a list needs at least two items")
        if self.word_times:
            words = len((self.text or "").split())
            if len(self.word_times) != words or self.word_times != sorted(self.word_times) \
                    or self.word_times[-1] > self.duration_ms / 1000:
                raise ValueError(f"word_times must be {words} rising times inside the shot")
        return self


#: Set by B6, never by the storyboard: the shot's length from the voice, the frame from the master,
#: and when each word lands from the alignment.
GRAPHIC_FILLED = ("duration_ms", "aspect", "word_times")


def graphic_spec(graphic: dict, *, duration_ms: int = 4000, aspect: str = "16:9",
                 word_times: list[float] | None = None) -> MotionShot:
    """A storyboard's graphic as the MotionShot B6 renders. With no image, a still_overlay or map
    is checked with a stand-in: B6 gives it the still drawn from the shot's prompt."""
    set_here = sorted(k for k in GRAPHIC_FILLED if k in graphic)
    if set_here:
        raise ValueError(f"a graphic's {', '.join(set_here)} is set by B6 from the voice and the master, "
                         "not by the storyboard")
    stand_in = {"image": "still.png"} if graphic.get("type") in ("still_overlay", "map") and not graphic.get("image") else {}
    return MotionShot.model_validate({**graphic, **stand_in, "duration_ms": duration_ms, "aspect": aspect,
                                      **({"word_times": word_times} if word_times else {})})

