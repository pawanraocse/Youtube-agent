"""Platform policy checks for channels that run without a person (AUTONOMY-PLAN §3.3).

Deterministic, like every check: a keyword list and a token overlap are crude, so they
are the floor under the studio-compliance agent, not a replacement for it. Each one
catches the failure that costs a whole channel its monetisation rather than one video.
Sources: YouTube channel monetization policies (support.google.com/youtube/answer/1311392,
read 2026-11-18) — "AI personas related to sensitive topics" and "generic or repetitive
content".
"""

from __future__ import annotations

import re
from pathlib import Path

from studio.checks import Finding
from studio.core.config import ChannelPolicy, Format

#: Words that put a topic in one of YouTube's four sensitive categories. Stems match
#: word starts ("invest" matches "investing"). A hit is a question for the producer
#: to answer with `sensitive_category`, never a verdict on its own.
SENSITIVE_TERMS: dict[str, tuple[str, ...]] = {
    "health": ("diagnos", "symptom", "treatment", "cure", "disease", "medicat", "dosage",
               "supplement", "weight loss", "diet plan", "therapy", "cancer", "diabet"),
    "legal": ("lawsuit", "legal advice", "sue ", "court case", "your rights", "visa", "immigration law",
              "contract law", "divorce"),
    "finance": ("invest", "stock", "crypto", "trading", "mortgage", "loan", "retirement",
                "tax saving", "wealth", "portfolio", "mutual fund", "credit score", "insurance"),
    "politics": ("election", "vote", "candidate", "political party", "parliament bill",
                 "campaign", "referendum"),
}

#: An AI host presenting itself as the expert, or giving the advice itself.
PERSONA_CLAIMS = (
    r"\bas (a|your) (doctor|physician|nurse|lawyer|attorney|financial advis[eo]r|accountant|ca)\b",
    r"\bi am (a|an|your) (doctor|physician|lawyer|attorney|financial advis[eo]r|accountant)\b",
    r"\byou should (buy|sell|invest in|stop taking|start taking)\b",
    r"\bguaranteed (returns?|profit|cure)\b",
    r"\bi recommend (investing|buying|taking)\b",
)

STOP = {"the", "a", "an", "of", "and", "or", "to", "in", "on", "for", "is", "are", "was", "it",
        "this", "that", "what", "why", "how", "who", "with", "about", "your", "you", "its", "at"}


def classify_topic(text: str) -> list[str]:
    low = f" {text.lower()} "
    return [cat for cat, terms in SENSITIVE_TERMS.items()
            if any(re.search(r"(?<![a-z])" + re.escape(t), low) for t in terms)]


def check_topic_policy(demand: dict, policy: ChannelPolicy, fmt: Format) -> list[Finding]:
    """A1: refuse a sensitive topic on a monetised channel whose format puts an AI host
    on screen. A channel paid by its own product (`monetised: false`) is exempt, and
    carries the pack's disclaimer instead."""
    if not policy.monetised or not fmt.host_required:
        return []
    declared = demand.get("sensitive_category", "none")
    if declared != "none":
        return [Finding("policy", f"{declared} topic with an AI host on a monetised channel: YouTube does "
                                  "not monetise AI personas on health, legal, finance or politics — "
                                  "choose another topic or a channel with monetised: false")]
    hits = classify_topic(" ".join([demand.get("topic", ""), demand.get("angle", "")]))
    if hits:
        return [Finding("policy", f"topic reads as {', '.join(hits)} but sensitive_category is 'none' — "
                                  "declare the category or reframe the topic away from advice")]
    return []


def check_persona_claims(script: list[dict], policy: ChannelPolicy) -> list[Finding]:
    """LOCK 1: the host never claims to be the expert and never gives the advice."""
    if not policy.monetised:
        return []
    out = []
    for i, c in enumerate(script):
        for pat in PERSONA_CLAIMS:
            if re.search(pat, c["text"].lower()):
                out.append(Finding("persona", f"chunk {i}: {c['text'][:60]!r} speaks as an expert or gives advice"))
                break
    return out


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9']+", text.lower()) if w not in STOP and len(w) > 2}


def _jaccard(a: str, b: str) -> float:
    x, y = _tokens(a), _tokens(b)
    return len(x & y) / len(x | y) if x and y else 0.0


def check_variety(packaging: dict, script: list[dict], history: list[dict], *,
                  limit: float = 0.7) -> list[Finding]:
    """LOCK 1: a video that reads like the last ones is what "mass-produced" means.
    `history` holds {episode, title, opening} for the channel's recent episodes."""
    title = packaging["titles"][0]
    opening = script[0]["text"] if script else ""
    out = []
    for h in history:
        if _jaccard(title, h["title"]) >= limit:
            out.append(Finding("variety", f"title is {_jaccard(title, h['title']):.0%} the same as {h['episode']}'s"))
        if opening and _jaccard(opening, h["opening"]) >= limit:
            out.append(Finding("variety", f"opening line repeats {h['episode']}'s"))
    return out


def channel_history(episode_root: Path, window: int) -> list[dict]:
    """The channel's other episodes, most recent first, as check_variety reads them."""
    import json
    eps = sorted((p for p in Path(episode_root).parent.iterdir()
                  if p.is_dir() and p != Path(episode_root) and (p / "packaging.json").exists()),
                 key=lambda p: (p / "packaging.json").stat().st_mtime, reverse=True)[:window]
    out = []
    for p in eps:
        script = json.loads((p / "script.json").read_text()) if (p / "script.json").exists() else []
        out.append({"episode": p.name, "title": json.loads((p / "packaging.json").read_text())["titles"][0],
                    "opening": script[0]["text"] if script else ""})
    return out


def check_promise(packaging: dict, script: list[dict], *, floor: float = 0.5) -> list[Finding]:
    """LOCK 3's promise check, read from the script the master speaks: the words of the
    promise must be said. A title the video never pays off is the click-bait the
    'unsatisfying content' policy names."""
    want = _tokens(packaging["promise"])
    said = _tokens(" ".join(c["text"] for c in script))
    if not want:
        return []
    covered = len(want & said) / len(want)
    if covered < floor:
        return [Finding("promise", f"only {covered:.0%} of the promise's words are said: "
                                   f"missing {sorted(want - said)[:6]}")]
    return []


def word_error_rate(reference: str, heard: str) -> float:
    """Levenshtein distance over words, divided by the reference length."""
    ref, hyp = (re.sub(r"[^\w\s']", " ", t.lower()).split() for t in (reference, heard))
    if not ref:
        return 0.0 if not hyp else 1.0
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        cur = [i] + [0] * len(hyp)
        for j, h in enumerate(hyp, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (r != h))
        prev = cur
    return prev[-1] / len(ref)


def check_publish_plan(plan: dict, platforms: tuple[str, ...], *, audience: str = "general") -> list[Finding]:
    """B10P: every platform the channel posts to has its own words, and no two
    platforms carry the identical caption (the cross-post penalty). On a kids channel
    every post is also held to YouTube's kids quality principles (`check_kids_post`)."""
    posts = plan.get("posts", {})
    out = [Finding("plan", f"no post for {p}") for p in platforms if p not in posts]
    captions = [p.get("caption", "") for p in posts.values()]
    if len(captions) > 1 and len(set(captions)) < len(captions):
        out.append(Finding("plan", "two platforms share an identical caption — write one per platform"))
    if "youtube-long" in posts and not posts["youtube-long"].get("title"):
        out.append(Finding("plan", "youtube-long needs a title"))
    if audience == "kids":
        for platform, post in posts.items():
            out += check_kids_post(platform, post)
    return out


#: Words of the "sensational or misleading" kind YouTube names among its low-quality principles
#: for kids content (support.google.com/youtube/answer/10774223, read 2026-12-25). Stems match word starts.
SENSATIONAL = ("shocking", "gone wrong", "won't believe", "wont believe", "insane", "crazy", "terrifying",
               "horror", "creepy", "prank", "extreme", "omg", "must watch", "gone viral", "you will cry")
#: Calls to features YouTube turns off on made-for-kids videos (comments, the notification bell),
#: and the engagement bait the publisher never writes on any channel.
KIDS_CALLS = (r"\bcomments?\b", r"\b(?:bell|notifications?)\b", r"\btag (?:a|your) friends?\b")
#: One word in this many tags or hashtags is the "keyword stuffing" the same principles name.
STUFFING = 4


def check_kids_post(platform: str, post: dict) -> list[Finding]:
    """A post on a kids channel, against YouTube's quality principles for kids and family content
    (Help 10774223): no sensational or misleading words, no title shouting in capitals, no keyword
    stuffing, and no call to comment or ring the bell, which made-for-kids videos do not have.
    Low-quality "made for kids" content earns limited or no ads, and a channel that focuses on it
    can be suspended from the Partner Program (Help 1311392). Words only: the picture is B9C's."""
    title, caption = str(post.get("title") or ""), str(post.get("caption") or "")
    words = [str(w).lstrip("#") for w in [*post.get("hashtags", []), *post.get("tags", [])]]
    text = f" {title} {caption} ".lower()
    out = []
    loud = [w for w in SENSATIONAL if re.search(r"(?<![a-z])" + re.escape(w), text)]
    if loud or "!!" in title or "??" in title:
        out.append(Finding("kids", f"{platform}: sensational wording {loud or ['!!']} — YouTube's kids quality "
                                   "principles mark untrue, exaggerated or bizarre packaging as low quality"))
    shouting = [w for w in re.findall(r"[A-Za-z]{3,}", title) if w.isupper()]
    if len(shouting) >= 2:
        out.append(Finding("kids", f"{platform}: the title shouts in capitals {shouting[:4]} — write it in "
                                   "sentence or title case"))
    for pat in KIDS_CALLS:
        if m := re.search(pat, text):
            out.append(Finding("kids", f"{platform}: asks for {m.group(0)!r} — made-for-kids videos have no "
                                       "comments or notification bell, and the call is engagement bait"))
    counts: dict[str, int] = {}
    for w in words:
        for token in set(re.findall(r"[^\W\d_]{3,}", w.lower())):
            counts[token] = counts.get(token, 0) + 1
    stuffed = sorted(t for t, n in counts.items() if n >= STUFFING)
    if stuffed:
        out.append(Finding("kids", f"{platform}: keyword stuffing — {stuffed[:3]} repeated across "
                                   f"{max(counts[t] for t in stuffed)} tags; keep each idea in one tag"))
    return out
