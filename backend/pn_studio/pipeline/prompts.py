"""Motion prompts for AI clips. Always ends with the safety suffix (faces unchanged)."""

from __future__ import annotations

from pn_studio.pipeline.occasions import Recipe

BLOCKED_WORDS = ("nude", "naked", "sexy", "blood", "gore", "weapon", "kiss on")
# Small models like to invent things (first GPU test added a hand); ask them not to.
FRAME_RULES = "same scene and framing, nothing new enters the frame, no extra people or hands"


def motion_prompt(recipe: Recipe, extra: str = "") -> str:
    """Recipe prompt + optional user hint + safety suffix. User hints are filtered."""
    parts = [recipe.motion_prompt.strip()]
    hint = extra.strip()
    if hint and not any(w in hint.lower() for w in BLOCKED_WORDS):
        parts.append(hint[:200])
    parts.append(FRAME_RULES)
    parts.append(recipe.safety_suffix or "faces unchanged, natural realistic movement")
    return ", ".join(p for p in parts if p)
