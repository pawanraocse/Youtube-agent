"""The operator's sign-off that a character's reference portrait resembles no real person.

No face-identity model with a commercial licence is wired (DEBT-005), so a person looks at
each portrait once and `studio cast-attest` records it against the portrait's sha256. Every
shot of that character is conditioned on the portrait, so one sign-off covers every episode
until the portrait changes; a new portrait has a new sha and needs a person to look again.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from studio.core.cas import hash_inputs, sha256_file
from studio.render.shotplan import NO_TEXT, appearance

FILE = "likeness.json"      # beside the portraits: {sha256: {checked_at, by, ref, note}}


def portrait_prompt(style: str, character: dict) -> str:
    """The reference portrait's prompt. Its text is the face: changing one word here draws
    every character in every channel anew, so the wording is pinned by a test."""
    # The whole canon, setting included: this text is the face, and every signed portrait was
    # drawn from it. The setting's background is kept out of shots by the clean plate instead.
    look = ", ".join(character.get("canon", {}).values())
    return (f"{style}. Character reference portrait: {look}. Front view, head and "
            f"shoulders, even soft light, plain neutral background, sharp focus. {NO_TEXT}.")


def prop_prompt(style: str, prop: dict) -> str:
    """A recurring prop's reference: the whole object on a plain ground, drawn once from its
    canon. Plain already, so it needs no plate, and faceless, so it needs no sign-off."""
    return (f"{style}. Object reference: {appearance(prop)}. The whole object in three-quarter view, "
            f"even soft light, plain neutral background, no people, sharp focus. {NO_TEXT}.")


def reference_prompt(style: str, character: dict) -> str:
    return (prop_prompt if character.get("role") == "prop" else portrait_prompt)(style, character)


def portrait_path(char_dir: Path, character: dict, style: str) -> Path:
    """Named by the prompt, so a changed canon or style draws a new face even when the
    version was not bumped; the still keys include this path, so they follow."""
    digest = hash_inputs(reference_prompt(style, character))[:12]
    return char_dir / f"ref-v{character.get('version', 1)}-{digest}.png"


# A portrait is drawn in its canon's setting (a wall map, a temple), and a shot conditioned on
# it copied that background, its garbled lettering and at times a second copy of the person
# (A/B on the real run: the map in 6 of 6 host shots; on the plate, in none).
PLATE_PROMPT = ("The same picture of the same person, unchanged: same face, hair, clothes, pose, light "
                "and finish. The wall behind them is bare, smooth and evenly lit, with nothing on it. "
                "One single continuous full-frame image, plain unmarked surfaces.")


def plate_path(ref: Path) -> Path:
    """The portrait with its background painted out: what shots are conditioned on. The face
    stays the signed portrait's; compliance and the identity score read the portrait itself."""
    return ref.with_name(f"{ref.stem}-plate-{hash_inputs(PLATE_PROMPT)[:8]}.png")


def record_style(ref: Path, style: str) -> None:
    """Keep the style a portrait was drawn with beside it: the series look is that style."""
    ref.with_suffix(".json").write_text(json.dumps({"style": style}, indent=2), encoding="utf-8")


def style_of(ref: Path) -> str | None:
    side = ref.with_suffix(".json")
    return json.loads(side.read_text(encoding="utf-8")).get("style") if side.exists() else None


def signed_names(char_dir: Path, version: int) -> set[str]:
    """File names of this version's portraits that a person has signed off."""
    return {e["ref"] for e in _signed(char_dir).values() if e.get("ref", "").startswith(f"ref-v{version}-")}


def _signed(char_dir: Path) -> dict:
    p = char_dir / FILE
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def attest(ref: Path, by: str, note: str = "") -> dict:
    """Record one person's sign-off on one portrait. Only the CLI calls this."""
    signed = _signed(ref.parent)
    entry = {"checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "by": by, "ref": ref.name, "note": note}
    signed[sha256_file(ref)] = entry
    (ref.parent / FILE).write_text(json.dumps(signed, indent=2), encoding="utf-8")
    return entry


def status(refs: dict[str, Path]) -> list[dict]:
    """Each on-screen character's portrait and its sign-off, or None when unchecked."""
    rows = []
    for cid, ref in sorted(refs.items()):
        sha = sha256_file(ref)
        rows.append({"character_id": cid, "ref": str(ref), "sha256": sha,
                     "attested": _signed(ref.parent).get(sha)})
    return rows
