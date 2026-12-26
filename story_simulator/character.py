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

A god's model is not called at every check-in, only when something new
has reached it since its last choice (`news`: speech it hears, a contact,
a character coming into or leaving sight, an event involving it ending,
e.g. arriving at a walk's destination), or at a wake check-in it or the
plan step asked for with `continue: <who> [in N s]` (`wants_call`).
Otherwise `choose` returns `CARRIES_ON` and the god carries on with what it
was doing. Where it last chose, and who was in sight then, is kept on its
check-ins as `check_in_attention` rows, in the registry, so a server
restart forgets nothing.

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
_PERSONA_COMPONENTS = ("description", "gender", "form", "memory", "name_source", "character_energy", "quirk")
# Accumulating logs: every row stays current, so read them uncollapsed.
_LOG_COMPONENTS = ("memory", "name_source", "quirk")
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


def _hears(row: dict, who: str, positions: dict) -> bool:
    """Whether `who` hears speech `row`: its own, named in heard_by, or (no
    heard_by recorded) its speaker within EARSHOT_M of `who` now.

    A whisper (type whisper) never reaches anyone by earshot alone: only
    a recipient its heard_by names, and only while within EARSHOT_M of
    the speaker (or with no position recorded).

    Components
    ----------
    - how: How is what a god perceives built from the registry?
    """
    speaker = row["alias"]
    if speaker == who:
        return True
    heard_by = str(row.get("heard_by") or "").split()
    here, pos = positions.get(who), positions.get(speaker)
    near = here is not None and pos is not None and math.dist(here, pos) <= EARSHOT_M
    if _is_whisper(row):
        return who in heard_by and (near or here is None or pos is None)
    if heard_by:
        return who in heard_by
    return near


def _is_whisper(row: dict) -> bool:
    """Whether speech `row` is a whisper (type whisper; chat by default).

    Components
    ----------
    - how: How is what a god perceives built from the registry?
    """
    return str(row.get("type") or "chat").strip() == "whisper"


def _heard(registrar, who: str, now: float, positions: dict) -> list[tuple[bool, str]]:
    """Lines of speech `who` heard in the SPEECH_WINDOW_S seconds before `now`, as (whisper?, line).

    A line counts when it started strictly before `now` and `_hears`
    says `who` heard it. A whisper reads 'X whispered to you: "..."' (or
    'you whispered to Y: "..."' for `who`'s own).

    Components
    ----------
    - how: How is what a god perceives built from the registry?
    """
    heard = []
    rows = sorted(_rows(registrar, "speech", current=False), key=lambda r: float(r.get("start_time", 0.0)))
    for row in rows:
        start = row.get("start_time")
        if start is None or not (now - SPEECH_WINDOW_S <= float(start) < now):
            continue
        if not _hears(row, who, positions):
            continue
        speaker = row["alias"]
        text = row.get("heard") or row.get("text", "")
        cut = " (cut off)" if row.get("heard") else ""
        if not _is_whisper(row):
            heard.append((False, f'- t {float(start):g} s, {speaker}: "{text}"{cut}'))
        elif speaker == who:
            to = " ".join(a for a in str(row.get("heard_by") or "").split() if a != who) or "no one"
            heard.append((True, f'- t {float(start):g} s, you whispered to {to}: "{text}"{cut}'))
        else:
            heard.append((True, f'- t {float(start):g} s, {speaker} whispered to you: "{text}"{cut}'))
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


def _in_sight(registrar, who: str, positions: dict) -> list[str]:
    """The characters within SIGHT_RANGE_M of `who`, sorted by alias.

    Components
    ----------
    - how: How is what a god perceives built from the registry?
    """
    here = positions.get(who)
    if here is None:
        return []
    types = {r["alias"]: r.get("type") for r in _rows(registrar, "object")}
    return sorted(
        other for other, pos in positions.items()
        if other != who and types.get(other) in _CHARACTER_TYPES and math.dist(here, pos) <= SIGHT_RANGE_M
    )


def _contacts(registrar, who: str, since: float, now: float, inclusive: bool) -> list[dict]:
    """`who`'s collision rows from `since` up to `now` (`now` itself only if `inclusive`).

    Components
    ----------
    - how: How is what a god perceives built from the registry?
    """
    return [
        r for r in _rows(registrar, "collision", who, current=False)
        if r.get("time") is not None and since <= float(r["time"]) and (float(r["time"]) <= now if inclusive else float(r["time"]) < now)
    ]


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
    felt = [
        f"- t {float(r['time']):g} s: contact with {r.get('other', '?')}"
        + (f" on your {r['body_part']}" if r.get("body_part") else "")
        + (f", {float(r['damage']):g} J lost" if r.get("damage") is not None else "")
        for r in sorted(_contacts(registrar, who, now - SPEECH_WINDOW_S, now, False), key=lambda r: float(r["time"]))
    ]
    if felt:
        lines.append("Contacts you felt recently:\n" + "\n".join(felt))
    heard = _heard(registrar, who, now, positions)
    latest = heard[-1] if heard else None
    lines.append("Speech you heard recently:\n" + ("\n".join(l for w, l in heard[:-1] if not w) or "- none"))
    whispers = [l for w, l in heard[:-1] if w]
    if whispers:
        lines.append("Whispers (private messages):\n" + "\n".join(whispers))
    if latest:
        kind = " (a whisper)" if latest[0] else ""
        lines.append(f"The latest message{kind}, not yet answered by you:\n" + latest[1])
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
        f"everyone within {EARSHOT_M:g} m (strictly) the instant you send it. To whisper "
        "instead (a private message only the one you name gets, if within "
        f"{EARSHOT_M:g} m; no one else, however close), write a line 'whisper <alias>: \"...\"'. Others' choices "
        "for this same instant are not visible to you yet.\n\n"
        "Decide what you do right now. If the latest message asks something of you or of "
        "everyone, respond to that directly before anything else. Answer in a few short sentences, first person: what "
        "you visibly do (or that you wait), and any message you send, in quotes. Only what "
        "others could see or read -- no private thoughts. Describe only your eyes, hands, body "
        "and what you hold; say nothing else about your face. You will be asked again whenever "
        "something new reaches you (a message, a contact, someone coming into or leaving sight, "
        "your own action finishing, e.g. arriving where you walked to); meanwhile you carry on "
        "with what you are doing. To act again with nothing new, end with a line "
        f"'continue: {who}', or 'continue: {who} in <seconds> s' to wait first."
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


# `choose`'s answer when a model-driven character's model is not called: nothing new
# has reached them, so they carry on with what they were doing.
CARRIES_ON = "(nothing new has reached them: they carry on with what they were doing)"

_TERMINAL_STATES = ("complete", "interrupted")


def _event_ends(registrar) -> dict[str, tuple[float, float]]:
    """(start_time, end_time) per fully timed event.

    Components
    ----------
    - how: When is a god's model called?
    """
    ends = {}
    for row in _rows(registrar, "event"):
        if row.get("start_time") is not None and row.get("duration") is not None:
            start = float(row["start_time"])
            ends[row["alias"]] = (start, start + float(row["duration"]))
    return ends


def _attention(registrar) -> dict[str, dict]:
    """Every check-in's check_in_attention rows, merged per check-in.

    Components
    ----------
    - how: When is a god's model called?
    """
    merged: dict[str, dict] = {}
    for row in _rows(registrar, "check_in_attention", current=False):
        merged.setdefault(row["alias"], {}).update({k: v for k, v in row.items() if k != "alias"})
    return merged


def last_choice(registrar, who: str, exclude: str | None = None) -> tuple[float, set[str]] | None:
    """When `who`'s model was last called, and who was in sight then; None if never.

    The latest end time among `who`'s check-ins marked `chose` (other than
    `exclude`), read from the registry, so it survives a server restart.
    A check-in's `heard_through` (speech stamped past its end that it was
    scheduled for) counts as its end, so that speech isn't news twice.

    Components
    ----------
    - how: When is a god's model called?
    """
    ends = _event_ends(registrar)
    best = None
    for alias, row in _attention(registrar).items():
        if alias == exclude or not row.get("chose") or alias not in ends:
            continue
        if not alias.startswith(f"{who}_check_in_"):
            continue
        end = max(ends[alias][1], float(row.get("heard_through") or -math.inf))
        if best is None or end > best[0]:
            best = (end, set(str(row.get("in_sight") or "").split()))
    return best


def news(
    registrar, who: str, now: float, exclude: str | None = None, inclusive: bool = False,
    first: bool = True, speech_upto: float | None = None,
) -> list[str]:
    """What has newly reached `who` since its last choice, up to `now`: [] if nothing.

    Counts speech it hears from others, contacts (collision rows), a
    character coming into or leaving sight, and a non-check-in event
    involving it ending (its own action finishing, e.g. a walk's arrival).
    `now` itself counts only if `inclusive`: a check-in at `now` can't see
    what started at that same instant, but code sweeping after an event
    resolves at `now` must notice it. Speech counts up to `speech_upto`
    instead when given (the sweep passes inf: a line its resolve recorded
    may be stamped just after `now`). Never chosen yet (no
    check_in_attention row): ["first check-in"] if `first`, else what
    reached it since its latest check-in ended (sight changes need a
    choice to compare with, so they don't count).

    Components
    ----------
    - how: When is a god's model called?
    """
    last = last_choice(registrar, who, exclude)
    ends = _event_ends(registrar)
    if last is None:
        if first:
            return ["first check-in"]
        mine = [
            end for alias, (_, end) in ends.items()
            if alias.startswith(f"{who}_check_in_") and alias != exclude and end <= now
        ]
        since, seen_then = max(mine, default=-math.inf), None
    else:
        since, seen_then = last

    def within(t: float, upto: float = now) -> bool:
        return since <= t and (t <= upto if inclusive else t < upto)

    positions = _positions(registrar)
    found = [
        f"{row['alias']} said something"
        for row in _rows(registrar, "speech", current=False)
        if row["alias"] != who and row.get("start_time") is not None
        and within(float(row["start_time"]), now if speech_upto is None else speech_upto)
        and _hears(row, who, positions)
    ]
    found += [f"contact with {r.get('other', '?')}" for r in _contacts(registrar, who, since, now, inclusive)]
    if seen_then is not None:
        seen_now = set(_in_sight(registrar, who, positions))
        found += [f"{c} came into sight" for c in sorted(seen_now - seen_then)]
        found += [f"{c} left sight" for c in sorted(seen_then - seen_now)]
    states = {r["alias"]: r.get("value") for r in _rows(registrar, "event_state")}
    involved = {r["alias"] for r in _rows(registrar, "involved_entity", current=False) if r.get("value") == who}
    found += [
        f"{event} ended"
        for event in sorted(involved)
        if "_check_in_" not in event and states.get(event) in _TERMINAL_STATES
        and event in ends and within(ends[event][1])
    ]
    return found


def latest_heard(registrar, who: str) -> float:
    """The latest start_time of speech from others that `who` hears; -inf if none.

    Components
    ----------
    - how: When is a god's model called?
    """
    positions = _positions(registrar)
    return max(
        (
            float(row["start_time"]) for row in _rows(registrar, "speech", current=False)
            if row["alias"] != who and row.get("start_time") is not None and _hears(row, who, positions)
        ),
        default=-math.inf,
    )


def wants_call(registrar, who: str, alias: str, now: float) -> bool:
    """Whether `who`'s model is called at its check-in `alias` (at `now`).

    Yes if it was already called there (a replayed turn), if `alias` is a
    wake check-in (asked for) with no choice of `who`'s since it was
    scheduled, or if something new has reached `who` (`news`).

    Components
    ----------
    - how: When is a god's model called?
    """
    mine = _attention(registrar).get(alias, {})
    if mine.get("chose"):
        return True
    if mine.get("wake"):
        start = _event_ends(registrar).get(alias, (now, now))[0]
        last = last_choice(registrar, who, exclude=alias)
        if last is None or last[0] <= start:
            return True
    return bool(news(registrar, who, now, exclude=alias))


def _write(registrar, yaml_text: str) -> None:
    """Default registry write for `choose`: merge `yaml_text`.

    Components
    ----------
    - how: When is a god's model called?
    """
    from emc2p.mcp_server import SOURCE_KEY

    registrar.update(yaml_strings={SOURCE_KEY: yaml_text})


async def choose(
    registrar, session, who: str, alias: str, now: float, replay: TurnReplay, write=None
) -> str | None:
    """`who`'s own choice at check-in `alias`, or None if the world soul decides for them.

    The player pauses for input ("human"); a model-driven character
    answers through `call_character` (responder "character") only when
    `wants_call` says so -- otherwise it returns `CARRIES_ON` without any
    call. Before the call it marks `alias` `chose` (with who is in sight),
    through `write` (a yaml-text writer; plain registrar.update by
    default). Either answer is banked in `replay` like any judgment call.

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
        if not wants_call(registrar, who, alias, now):
            return CARRIES_ON
        if not _attention(registrar).get(alias, {}).get("chose"):
            sight = " ".join(_in_sight(registrar, who, _positions(registrar)))
            (write or (lambda text: _write(registrar, text)))(
                f"{alias}:\n    - check_in_attention:\n        chose: true\n        in_sight: '{sight}'\n"
            )
        request = JudgmentRequest(
            prompt=build_prompt(registrar, session, who, alias, now), origin="choose_action", character=who
        )
        return await replay.resolve(request, responder="character", session=session)
    return None
