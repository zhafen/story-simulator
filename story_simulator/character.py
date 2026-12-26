"""Characters' own choices at their check-ins: a model-driven god's
choice through one tool-less LLM call, the player's through a pause for input.

A check-in (`<who>_check_in_<n>`) is a character's own moment to act.
Before the world soul resolves it, `choose` asks who that character is
for what they do or say:

- the player (`object.type: player`) always pauses for the connected
  human's own reply (responder "human"), whatever
  `config.event_responder()` is -- the world soul never answers for them;
- a model-driven character (`model_characters`, the gods by
  configuration) answers through `config.character_model()` (DeepSeek by
  default), in one completion with no tools at all, so it can't read or
  write the registry; the world soul then records what it chose;
- anyone else gets no separate step: the world soul decides for them
  inside resolve, as before.

The god's prompt is rebuilt from the registry every time (`build_prompt`):
its persona card (description, gender, form, memory, name sources,
energy), what it perceives now (its own check-in's description,
characters in sight with their positions) and the recent speech it heard
-- lines within earshot before this instant, never one started at this
same instant, since simultaneous choices stay unseen. Private notes (e.g.
a god's secret number) come only from `configure`, are held in this
process's memory, and go into that god's own prompt alone: nothing here
writes them to the registry, so they become known only if the god says them.

Components
----------
- how: How does a character's own choice reach the world soul?
- how_parent: story_sim_ai_judgment
"""

from __future__ import annotations

import json
import math
import time as _time
from pathlib import Path
from typing import Any

import re

import litellm

from story_simulator.config import character_model, model_driven_characters
from story_simulator.resolve import JudgmentRequest, TurnReplay

REPO_ROOT = Path(__file__).parent.parent
# Shared with keyed_subagent's own usage log; gitignored.
USAGE_LOG_PATH = REPO_ROOT / ".keyed_subagent_usage.jsonl"

EARSHOT_M = 20.0
SIGHT_RANGE_M = 100.0
SPEECH_WINDOW_S = 120.0
_PERSONA_COMPONENTS = ("description", "gender", "form", "memory", "name_source", "character_energy")
# Accumulating logs: every row stays current, so read them uncollapsed.
_LOG_COMPONENTS = ("memory", "name_source")
_CHARACTER_TYPES = ("god", "player", "character", "person", "npc")

# Per-session settings from `configure`: never written to the registry.
_settings: dict[Any, dict[str, Any]] = {}


def configure(session, characters: list[str] | None = None, private_notes: dict[str, str] | None = None) -> None:
    """Set this session's model-driven characters and/or private notes.

    Either argument left None keeps what was set before. Held in this
    process only, so it resets with the MCP subprocess (the
    STORY_SIM_MODEL_CHARACTERS default still applies then).

    Components
    ----------
    - how: How does the host choose which characters a model plays?
    """
    current = _settings.setdefault(session, {})
    if characters is not None:
        current["characters"] = [c.strip() for c in characters if c.strip()]
    if private_notes is not None:
        current["notes"] = dict(private_notes)


def model_characters(session) -> list[str]:
    """This session's model-driven characters, else the configured default.

    Components
    ----------
    - how: How does the host choose which characters a model plays?
    """
    chosen = _settings.get(session, {}).get("characters")
    return chosen if chosen is not None else model_driven_characters()


def _private_note(session, who: str) -> str:
    """`who`'s private note for this session, or "".

    Components
    ----------
    - how: How do a god's secrets stay out of the registry?
    """
    return _settings.get(session, {}).get("notes", {}).get(who, "")


def _rows(registrar, component: str, who: str | None = None, current: bool = True) -> list[dict]:
    """Rows of `component` (for `who`, or all), as dicts keyed by bare field name.

    Matches `who` exactly, not by the registry's substring entity match
    ("ann" would otherwise also match "ann_check_in_1").

    Components
    ----------
    - how: How does a character's prompt read the registry?
    """
    view = registrar.safe_view_current if current else registrar.safe_view
    rows = []
    for record in view(component).to_pandas().to_dict("records"):
        if who is not None and record.get("entity_id.display_alias") != who:
            continue
        row = {"alias": record.get("entity_id.display_alias")}
        for key, value in record.items():
            if key.startswith(f"{component}.") and value is not None and value == value:
                row[key.split(".", 1)[1]] = value
        rows.append(row)
    return rows


def _object_type(registrar, who: str) -> str | None:
    """`who`'s current object.type, or None.

    Components
    ----------
    - how: How does a character's prompt read the registry?
    """
    return next((r.get("type") for r in _rows(registrar, "object", who)), None)


def _positions(registrar) -> dict[str, tuple[float, ...]]:
    """Current (x, y, z) per alias, for every entity with a position.

    Components
    ----------
    - how: How does a character's prompt read the registry?
    """
    return {
        row["alias"]: tuple(float(row.get(axis, 0.0) or 0.0) for axis in ("x", "y", "z"))
        for row in _rows(registrar, "position")
    }


# How a character is drawn is the viewer's business, never the character's: clauses that
# mention it (or a mouth, which no character has) are left out of every prompt.
_DRAWING_WORDS = re.compile(r"\b(drawn|draw\w*|sprite\w*|pixel\w*|chibi|mouth\w*)\b", re.I)


def _undrawn(text: str) -> str:
    """`text` without the clauses that say how a character is drawn.

    Components
    ----------
    - how: How is a god's prompt kept free of how characters are drawn?
    """
    clauses = re.split(r"(?<=[.;,:!?])\s+", text)
    return " ".join(c for c in clauses if not _DRAWING_WORDS.search(c)).strip()


def persona_card(registrar, who: str) -> str:
    """`who`'s persona card: its own rows of the persona component types.

    Components
    ----------
    - how: How is a god's persona rebuilt every turn?
    """
    lines = []
    for component in _PERSONA_COMPONENTS:
        for row in _rows(registrar, component, who, current=component not in _LOG_COMPONENTS):
            fields = {k: v for k, v in row.items() if k not in ("alias", "time")}
            if fields:
                text = "; ".join(f"{k}: {_undrawn(str(v).strip())}" for k, v in fields.items())
                lines.append(f"- {component}: {text}")
    return "\n".join(lines) or "- (nothing recorded)"


def _heard(registrar, who: str, now: float, positions: dict) -> list[str]:
    """Lines of speech `who` heard in the SPEECH_WINDOW_S seconds before `now`.

    A line counts when it started strictly before `now` and either names
    `who` in heard_by, is `who`'s own, or (no heard_by recorded) its
    speaker is within EARSHOT_M of `who` now.

    Components
    ----------
    - how: How is what a god perceives built from the registry?
    """
    here = positions.get(who)
    heard = []
    rows = sorted(_rows(registrar, "speech", current=False), key=lambda r: float(r.get("start_time", 0.0)))
    for row in rows:
        start = row.get("start_time")
        if start is None or not (now - SPEECH_WINDOW_S <= float(start) < now):
            continue
        speaker = row["alias"]
        heard_by = str(row.get("heard_by") or "").split()
        if speaker != who:
            if heard_by and who not in heard_by:
                continue
            if not heard_by:
                pos = positions.get(speaker)
                if here is None or pos is None or math.dist(here, pos) > EARSHOT_M:
                    continue
        text = row.get("heard") or row.get("text", "")
        cut = " (cut off)" if row.get("heard") else ""
        heard.append(f'- t {float(start):g} s, {speaker}: "{text}"{cut}')
    return heard


def _story_so_far(registrar, now: float) -> list[str]:
    """The world's scene-level events (not check-ins) begun before `now`, in order.

    Components
    ----------
    - how: How does a god know what has happened so far?
    """
    descriptions = {r["alias"]: r.get("value") for r in _rows(registrar, "description")}
    events = []
    for row in _rows(registrar, "event"):
        start = row.get("start_time")
        if "_check_in_" in row["alias"] or start is None or float(start) >= now:
            continue
        text = descriptions.get(row["alias"])
        if text:
            events.append((float(start), f"- t {float(start):g} s: {_undrawn(str(text).strip())}"))
    return [line for _, line in sorted(events)]


def perception(registrar, who: str, alias: str, now: float) -> str:
    """What `who` perceives at `now`: its check-in's description, characters in sight, speech heard.

    Components
    ----------
    - how: How is what a god perceives built from the registry?
    """
    positions = _positions(registrar)
    here = positions.get(who)
    lines = [f"World time now: {now:g} s."]
    if here is not None:
        lines.append(f"You are at x {here[0]:g}, y {here[1]:g}, z {here[2]:g} (metres).")
    moment = next((r.get("value") for r in _rows(registrar, "description", alias)), None)
    if moment:
        lines.append(f"This moment: {_undrawn(str(moment).strip())}")
    types = {r["alias"]: r.get("type") for r in _rows(registrar, "object")}
    seen = []
    for other, pos in sorted(positions.items()):
        if other == who or here is None or types.get(other) not in _CHARACTER_TYPES:
            continue
        distance = math.dist(here, pos)
        if distance <= SIGHT_RANGE_M:
            seen.append(f"- {other}: {distance:.1f} m away, at x {pos[0]:g}, y {pos[1]:g}")
    lines.append("Characters in sight:\n" + ("\n".join(seen) or "- none"))
    lines.insert(0, "The story so far:\n" + ("\n".join(_story_so_far(registrar, now)) or "- nothing yet"))
    heard = _heard(registrar, who, now, positions)
    lines.append("Speech you heard recently:\n" + ("\n".join(heard[:-1]) or "- none"))
    if heard:
        lines.append("The latest message, not yet answered by you:\n" + heard[-1])
    return "\n".join(lines)


def build_prompt(registrar, session, who: str, alias: str, now: float) -> str:
    """The whole prompt for model-driven `who` at check-in `alias`.

    Components
    ----------
    - how: How is a god asked for its own choice?
    """
    note = _private_note(session, who)
    private = f"\n\nPrivate to you (no one else knows this unless you say it):\n{note}" if note else ""
    return (
        f"You are {who}. Stay in character. Your persona:\n{persona_card(registrar, who)}"
        f"{private}\n\n"
        f"What you perceive:\n{perception(registrar, who, alias, now)}\n\n"
        "Rules: you never speak aloud; you communicate only through proximity text chat, which reaches "
        f"everyone within {EARSHOT_M:g} m (strictly) the instant you send it. Others' choices "
        "for this same instant are not visible to you yet.\n\n"
        "Decide what you do right now. If the latest message asks something of you or of "
        "everyone, respond to that directly before anything else. Answer in a few short sentences, first person: what "
        "you visibly do (or that you wait), and any message you send, in quotes. Only what "
        "others could see or read -- no private thoughts. Describe only your eyes, hands, body "
        "and what you hold; say nothing else about your face. If you want another chance to act "
        f"shortly, end with a line 'continue: {who}'."
    )


def _log_usage(response: Any, who: str, latency_s: float) -> None:
    """Append this call's tokens/cost/latency to USAGE_LOG_PATH; never raises.

    Components
    ----------
    - how: How is a god's call's cost recorded?
    """
    try:
        usage = getattr(response, "usage", None)
        try:
            cost = litellm.completion_cost(completion_response=response)
        except Exception:  # noqa: BLE001 -- unknown pricing is fine
            cost = None
        record = {
            "timestamp": _time.time(),
            "actor": f"character:{who}",
            "model": getattr(response, "model", None),
            "prompt_tokens": getattr(usage, "prompt_tokens", None),
            "completion_tokens": getattr(usage, "completion_tokens", None),
            "cost_usd": cost,
            "latency_s": round(latency_s, 3),
        }
        with USAGE_LOG_PATH.open("a") as f:
            f.write(json.dumps(record) + "\n")
    except Exception:  # noqa: BLE001 -- diagnostic only
        pass


async def call_character(prompt: str, who: str) -> str:
    """One tool-less completion from `config.character_model()`: `who`'s answer.

    Components
    ----------
    - how: How is a god asked for its own choice?
    """
    messages = [{"role": "user", "content": prompt}]
    answer = ""
    for _ in range(2):
        started = _time.monotonic()
        response = await litellm.acompletion(model=character_model(), messages=messages)
        _log_usage(response, who, _time.monotonic() - started)
        answer = (response.choices[0].message.content or "").strip()
        if not _MOUTH_WORDS.search(answer):
            return answer
        # No character has a mouth: ask once more, without naming the word back to the model.
        messages = messages + [
            {"role": "assistant", "content": answer},
            {"role": "user", "content": "Rewrite that, describing only your eyes, hands, body and what you hold."},
        ]
    return answer


# Words that would give a character a mouth (none has one).
_MOUTH_WORDS = re.compile(r"\b(mouth|mouths|lips?|teeth|tongue|smil\w*|grin\w*|frown\w*|voice|aloud)\b", re.I)


async def choose(registrar, session, who: str, alias: str, now: float, replay: TurnReplay) -> str | None:
    """`who`'s own choice at check-in `alias`, or None if the world soul decides for them.

    The player pauses for input ("human"); a model-driven character
    answers through `call_character` (responder "character"); either
    answer is banked in `replay` like any judgment call.

    Components
    ----------
    - how: How does a character's own choice reach the world soul?
    """
    if _object_type(registrar, who) == "player":
        request = JudgmentRequest(
            prompt=(
                f"{who}'s check-in at world time {now:g} s: what does {who} do or say now? "
                "Answer with their own choice only; the resolve step that follows records "
                "what comes of it."
            ),
            origin="choose_action",
        )
        return await replay.resolve(request, responder="human", session=session)
    if who in model_characters(session):
        request = JudgmentRequest(
            prompt=build_prompt(registrar, session, who, alias, now), origin="choose_action", character=who
        )
        return await replay.resolve(request, responder="character", session=session)
    return None
