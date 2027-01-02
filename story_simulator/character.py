"""Characters' own choices at their check-ins: a model-driven god's
choice through one tool-less LLM call, the player's through a pause for input.

A check-in (`<who>_check_in_<n>`) is a character's own moment to act.
Before the world soul resolves it, `choose` asks who that character is
for what they do or say:

- the player (`object.type: player`) always pauses for the connected
  human's own reply (responder "human"), whatever
  `config.event_responder()` is -- the world soul never answers for them;
- a model-driven character (`model_characters`, the gods by
  configuration) answers through the "keyed_subagent" responder, on
  `config.character_model()` (DeepSeek by default) with no tools at all,
  so it can't read or write the registry; the world soul then records
  what it chose;
- anyone else gets no separate step: the world soul decides for them
  inside resolve, as before.

The god's prompt is rebuilt from the registry every time (`build_prompt`):
its persona card (description, gender, sexual orientation, form, memory,
name sources, energy), what it perceives now (its own check-in's description,
characters in sight with their positions) and the recent speech it heard
-- lines within earshot finished before this instant, and who is still busy
saying one (see `story_simulator.speech`). Private notes (e.g.
a god's secret number) come only from `configure`, are held in this
process's memory, and go into that god's own prompt alone: nothing here
writes them to the registry, so they become known only if the god says them.

When a character has a turn is Concordia's business
(`story_simulator.turns`): whenever something new reaches it, or when it
or the plan step asked with `continue: <who> [in N s]`.

Components
----------
- how: How does a character's own choice reach the world soul?
- how_parent: story_sim_ai_judgment
"""

from __future__ import annotations

import math
import re
from typing import Any

import yaml

from story_simulator.config import instant_speech, model_driven_characters
from story_simulator.debug_log import Span, timed
from story_simulator.resolve import JudgmentRequest, TurnReplay
from story_simulator.speech import WORDS_PER_S, Spoken, heard_at, so_far, spoken

EARSHOT_M = 20.0
# A shout (speech type shout) reaches everyone strictly within this range.
SHOUT_RANGE_M = 100.0
SIGHT_RANGE_M = 100.0
SPEECH_WINDOW_S = 120.0
_PERSONA_COMPONENTS = ("description", "gender", "sexual_orientation", "form", "memory", "name_source", "character_energy", "quirk")
# How many of its own latest private thoughts a character is shown again.
THOUGHTS_SHOWN = 12
# A line of an answer that nobody else gets: a thought, or something to keep for good.
_PRIVATE_LINE = re.compile(r"^[ \t]*(think|remember):[ \t]*(.+?)[ \t]*$\n?", re.I | re.M)
# Accumulating logs: every row stays current, so read them uncollapsed.
_LOG_COMPONENTS = ("memory", "name_source", "quirk")
_CHARACTER_TYPES = ("god", "player", "character", "person", "npc", "enemy")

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


def model_characters(session, registrar=None) -> list[str]:
    """This session's model-driven characters, else the configured default.

    Given the `registrar`, what the save itself records wins: a
    character's `played_by` row (`model`, `host` or `nobody`), and an
    enemy with none is played by the model. Being world data, that can be
    changed on an open save and outlives a restart.

    Components
    ----------
    - how: How does the host choose which characters a model plays?
    """
    chosen = _settings.get(session, {}).get("characters")
    listed = list(chosen if chosen is not None else model_driven_characters())
    if registrar is None:
        return listed
    played = played_by(registrar)
    enemies = [r["alias"] for r in _rows(registrar, "object") if r.get("type") == "enemy"]
    listed += sorted({*enemies, *(a for a, by in played.items() if by == "model")} - set(listed))
    return [who for who in listed if played.get(who, "model") == "model"]


def played_by(registrar) -> dict[str, str]:
    """Who plays each character with a `played_by` row: model, host or nobody.

    Components
    ----------
    - how: How does the host choose which characters a model plays?
    """
    return {r["alias"]: str(r.get("value") or "").strip() for r in _rows(registrar, "played_by")}


def sitting_out(registrar) -> set[str]:
    """The characters nobody plays for now, who take no turns; never a player.

    Components
    ----------
    - how: How is a character left out of the turns for a while?
    """
    out = {who for who, by in played_by(registrar).items() if by == "nobody"}
    return {who for who in out if _object_type(registrar, who) != "player"}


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
    ("ann" would otherwise also match "ann_check_in_1"). Read once between
    writes while the event loop runs (`TimedRegistrar.row_cache`).

    Components
    ----------
    - how: How does a character's prompt read the registry?
    """
    cache = getattr(registrar, "row_cache", None)
    rows = None if cache is None else cache.get((component, current))
    if rows is None:
        view = registrar.safe_view_current if current else registrar.safe_view_live
        rows = []
        for record in view(component).to_pandas().to_dict("records"):
            row = {"alias": record.get("entity_id.display_alias")}
            for key, value in record.items():
                if key.startswith(f"{component}.") and value is not None and value == value:
                    row[key.split(".", 1)[1]] = value
            rows.append(row)
        if cache is not None:
            cache[component, current] = rows
    return [dict(row) for row in rows if who is None or row["alias"] == who]


def _object_type(registrar, who: str) -> str | None:
    """`who`'s current object.type, or None.

    Components
    ----------
    - how: How does a character's prompt read the registry?
    """
    return next((r.get("type") for r in _rows(registrar, "object", who)), None)


def _gone(registrar) -> set[str]:
    """Things cleared from the world: their current `dimensions` row gives no size.

    Components
    ----------
    - how: How is a thing that was cleared away told from one still there?
    """
    return {r["alias"] for r in _rows(registrar, "dimensions") if not any(axis in r for axis in ("x", "y", "z"))}


def _positions(registrar) -> dict[str, tuple[float, ...]]:
    """Current (x, y, z) per alias, for every entity with a position that is still in the world (`_gone`).

    Components
    ----------
    - how: How does a character's prompt read the registry?
    """
    gone = _gone(registrar)
    return {
        row["alias"]: tuple(float(row.get(axis, 0.0) or 0.0) for axis in ("x", "y", "z"))
        for row in _rows(registrar, "position") if row["alias"] not in gone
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


def split_private(answer: str) -> tuple[str, list[dict]]:
    """`answer` without its private lines, and those lines as `thought` and `memory` rows (no time yet).

    Components
    ----------
    - how: How does a character keep private thoughts?
    """
    rows = [
        {"thought": {"text": text}} if kind.lower() == "think" else {"memory": {"content": text}}
        for kind, text in _PRIVATE_LINE.findall(answer)
    ]
    return (_PRIVATE_LINE.sub("", answer).strip() or "I wait.") if rows else answer, rows


def _thoughts(registrar, who: str) -> str:
    """`who`'s latest private thoughts as a section of its prompt; "" if it has none.

    Components
    ----------
    - how: How does a character keep private thoughts?
    """
    rows = sorted(_rows(registrar, "thought", who, current=False), key=lambda r: r["time"])[-THOUGHTS_SHOWN:]
    if not rows:
        return ""
    return "\n\nYour own latest private thoughts (no one else knows them):\n" + "\n".join(
        f"- t {r['time']:g} s: {r['text']}" for r in rows)


def _hears(row: dict, who: str, positions: dict) -> bool:
    """Whether `who` hears speech `row`: its own, named in heard_by, or (no
    heard_by recorded) its speaker within EARSHOT_M of `who` now (strictly
    within SHOUT_RANGE_M for a shout, type shout).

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
    if _speech_type(row) == "shout":
        near = here is not None and pos is not None and math.dist(here, pos) < SHOUT_RANGE_M
    if _is_whisper(row):
        return who in heard_by and (near or here is None or pos is None)
    if heard_by:
        return who in heard_by
    return near


def _speech_type(row: dict) -> str:
    """Speech `row`'s type: chat (the default), whisper or shout.

    Components
    ----------
    - how: How is what a god perceives built from the registry?
    """
    return str(row.get("type") or "chat").strip()


def _is_whisper(row: dict) -> bool:
    """Whether speech `row` is a whisper (type whisper; chat by default).

    Components
    ----------
    - how: How is what a god perceives built from the registry?
    """
    return _speech_type(row) == "whisper"


def _spoken_rows(registrar) -> list[tuple[dict, Spoken]]:
    """Every speech row with a start_time, with how it came out, in the order they were sent.

    Slow on a long save: a caller asking several things of the same moment
    reads it once and passes it on (`said`).

    Components
    ----------
    - how: How is what a god perceives built from the registry?
    """
    rows = [r for r in _rows(registrar, "speech", current=False) if r.get("start_time") is not None]
    return sorted(((r, spoken(r)) for r in rows), key=lambda x: float(x[0]["start_time"]))


def speaking_until(registrar, who: str, now: float, said: list[tuple[dict, Spoken]] | None = None) -> float | None:
    """When the line `who` is saying at `now` ends; None if `who` isn't speaking.

    Components
    ----------
    - how: How is a speaker kept to one line at a time?
    """
    return max(
        (s.end for row, s in (_spoken_rows(registrar) if said is None else said) if row["alias"] == who and float(row["start_time"]) <= now < s.end),
        default=None,
    )


def _heard(
    registrar, who: str, now: float, positions: dict, own: bool = False, said: list[tuple[dict, Spoken]] | None = None
) -> list[tuple[bool, str, float]]:
    """Lines of speech `who` heard in the SPEECH_WINDOW_S seconds before `now`, as (whisper?, line, when).

    When is `heard_at`, or the line's start for `who`'s own.

    A line counts when that is strictly before `now` and `_hears` says `who` heard it. A whisper reads 'X whispered to you: "..."' (or
    'you whispered to Y: "..."' for `who`'s own); a shout 'X shouted: "..."'
    ('you shouted: "..."').

    Components
    ----------
    - how: How is what a god perceives built from the registry?
    """
    heard = []
    for row, line in _spoken_rows(registrar) if said is None else said:
        start = row["start_time"]
        when = float(start) if own else heard_at(row)
        if not (now - SPEECH_WINDOW_S <= when < now):
            continue
        if not _hears(row, who, positions):
            continue
        speaker = row["alias"]
        if (speaker == who) != own:
            continue
        text = line.text
        cut = " (you are still busy saying this)" if own and line.end > now else " (cut off)" if line.cut else ""
        if _speech_type(row) == "shout":
            who_shouted = "you shouted" if speaker == who else f"{speaker} shouted"
            heard.append((False, f'- t {float(start):g} s, {who_shouted}: "{text}"{cut}', when))
        elif not _is_whisper(row):
            heard.append((False, f'- t {float(start):g} s, {speaker}: "{text}"{cut}', when))
        elif speaker == who:
            to = " ".join(a for a in str(row.get("heard_by") or "").split() if a != who) or "no one"
            heard.append((True, f'- t {float(start):g} s, you whispered to {to}: "{text}"{cut}', when))
        else:
            heard.append((True, f'- t {float(start):g} s, {speaker} whispered to you: "{text}"{cut}', when))
    return sorted(heard, key=lambda x: x[2])


# Words that address everyone present, so a line with one still wakes a god mid-exchange.
_EVERYONE = re.compile(r"\b(everyone|everybody|all of you|you all|y'all|both of you|you two|anyone|anybody)\b", re.IGNORECASE)


def _name_in(who: str) -> re.Pattern:
    """Finds a line speaking to or of `who`; "the player" only speaks of them, so it doesn't count.

    Components
    ----------
    - how: Who is a line of speech meant for?
    """
    return re.compile(rf"(?<!\bthe )\b{re.escape(who)}\b", re.IGNORECASE)


def _addressed(registrar, lines: list[tuple[float, dict]], types: dict, positions: dict) -> list[set[str] | None]:
    """Whom each of `lines` (oldest first) is meant for; None for everyone who hears it.

    A whisper is for the ones it names as hearers. Any other line is for
    the characters it names, and for everyone if it says so. One that does
    neither is for whoever its speaker is dealing with: the one they last
    named, or who asked them something by name since, or everyone they have
    traded blows with since; within SPEECH_WINDOW_S. A shout, or a speaker
    dealing with nobody who hears the line, reaches everyone.

    Components
    ----------
    - how: Who is a line of speech meant for?
    """
    names = {who: _name_in(who) for who, kind in types.items() if kind in _CHARACTER_TYPES}
    blows = sorted(
        (float(r["time"]), r["alias"], str(r["other"])) for r in _rows(registrar, "collision", current=False)
        if r.get("time") is not None and r.get("other") in names
    )
    dealing: dict[str, tuple[float, set[str]]] = {}
    found: list[set[str] | None] = []
    for t, row in lines:
        speaker, text = row["alias"], str(row.get("text") or "")
        if _is_whisper(row):
            found.append(set(str(row.get("heard_by") or "").split()) - {speaker})
            continue
        named = {who for who, name in names.items() if who != speaker and name.search(text)}
        if _EVERYONE.search(text):
            found.append(None)
        elif named:
            found.append(named)
        elif _speech_type(row) == "shout":
            found.append(None)
        else:
            at, partners = dealing.get(speaker, (-math.inf, set()))
            since = max(at, t - SPEECH_WINDOW_S)
            fought = {b if a == speaker else a for when, a, b in blows if since <= when <= t and speaker in (a, b)} - {speaker}
            partners = fought or (partners if t - at <= SPEECH_WINDOW_S else set())
            found.append({who for who in partners if _hears(row, who, positions)} or None)
        if named:
            dealing[speaker] = (t, named)
            if "?" in text:
                dealing.update({who: (t, {speaker}) for who in named})
        elif found[-1]:
            dealing[speaker] = (t, found[-1])
    return found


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

    An enemy pays no heed to anyone sitting out (`sitting_out`).

    Components
    ----------
    - how: How is what a god perceives built from the registry?
    """
    here = positions.get(who)
    if here is None:
        return []
    types = {r["alias"]: r.get("type") for r in _rows(registrar, "object")}
    ignored = sitting_out(registrar) if types.get(who) == "enemy" else set()
    return sorted(
        other for other, pos in positions.items()
        if other != who and other not in ignored and types.get(other) in _CHARACTER_TYPES and math.dist(here, pos) <= SIGHT_RANGE_M
    )


# How many of its own latest lines a character is shown. Shown six, Anhes named the same
# shielded target again in 17 of 48 replayed answers; shown one, in none of 48.
# Its own whispers are all shown: nothing else tells it who it told what.
OWN_LINES_SHOWN = 1


def _contact_lines(registrar, who: str, now: float) -> list[str]:
    """`who`'s recent contacts, on its own body and on others' by it, oldest first.

    The second kind tells a character how its own action came out: a blow
    that met a shield shows as 0 J lost there.

    Components
    ----------
    - how: How is what a god perceives built from the registry?
    """
    since = now - SPEECH_WINDOW_S
    timed = [
        r for r in _rows(registrar, "collision", current=False)
        if r.get("time") is not None and since <= float(r["time"]) < now and who in (r["alias"], r.get("other"))
    ]
    lines = []
    for r in sorted(timed, key=lambda r: float(r["time"])):
        mine = r["alias"] == who
        part = f" on your {r.get('body_part')}" if mine else f" on their {r.get('body_part')}"
        lost = f", {float(r['damage']):g} J lost by {'you' if mine else 'them'}" if r.get("damage") is not None else ""
        lines.append(
            f"- t {float(r['time']):g} s: contact with {r.get('other', '?') if mine else r['alias']}"
            + (part if r.get("body_part") else "") + lost
        )
    return lines


def _ground_motion(registrar, now: float) -> dict[str, tuple[float, float, float]]:
    """(vx, vy, seconds since its position was recorded) per alias moving along the ground.

    Components
    ----------
    - how: How is what a god perceives built from the registry?
    """
    recorded = {r["alias"]: r.get("time") for r in _rows(registrar, "position")}
    motion = {}
    for row in _rows(registrar, "velocity"):
        vx, vy = (float(row.get(axis, 0.0) or 0.0) for axis in ("x", "y"))
        since = recorded.get(row["alias"])
        if math.hypot(vx, vy) > 0:
            motion[row["alias"]] = (vx, vy, max(0.0, now - float(since)) if since is not None else 0.0)
    return motion


def _seen_lines(registrar, who: str, now: float, positions: dict) -> list[str]:
    """A line per character `who` sees: how far, where by `now`, and how it moves.

    Components
    ----------
    - how: How is what a god perceives built from the registry?
    """
    here = positions.get(who)
    if here is None:
        return []
    types = {r["alias"]: r.get("type") for r in _rows(registrar, "object")}
    ignored = sitting_out(registrar) if types.get(who) == "enemy" else set()
    motion = _ground_motion(registrar, now)
    seen = []
    for other, pos in sorted(positions.items()):
        if other == who or other in ignored or types.get(other) not in _CHARACTER_TYPES:
            continue
        moving = ""
        if other in motion:
            vx, vy, elapsed = motion[other]
            pos = (pos[0] + vx * elapsed, pos[1] + vy * elapsed, *pos[2:])
            closing = (here[0] - pos[0]) * vx + (here[1] - pos[1]) * vy
            way = "toward" if closing > 0 else "away from"
            moving = f", moving at {math.hypot(vx, vy):.1f} m/s, {way} you"
        distance = math.dist(here, pos)
        if distance <= SIGHT_RANGE_M:
            seen.append(f"- {other}: {distance:.1f} m away, at x {pos[0]:.2f}, y {pos[1]:.2f}{moving}")
    return seen


def perception(
    registrar, who: str, alias: str, now: float, said: list[tuple[dict, Spoken]] | None = None
) -> str:
    """What `who` perceives at `now`: its check-in's description, characters in sight, speech heard.

    Someone moving is shown where they are by `now`, with their speed and
    whether they are coming closer: only a move's start is recorded.

    Components
    ----------
    - how: How is what a god perceives built from the registry?
    """
    said = _spoken_rows(registrar) if said is None else said
    positions = _positions(registrar)
    here = positions.get(who)
    lines = [f"World time now: {now:g} s."]
    if here is not None:
        lines.append(f"You are at x {here[0]:g}, y {here[1]:g}, z {here[2]:g} (metres).")
    moment = next((r.get("value") for r in _rows(registrar, "description", alias)), None)
    if moment:
        lines.append(f"This moment: {_undrawn(str(moment).strip())}")
    seen = _seen_lines(registrar, who, now, positions)
    lines.append("Characters in sight:\n" + ("\n".join(seen) or "- none"))
    talking = [
        f"- {row['alias']}" if instant_speech() else f'- {row["alias"]}: "{so_far(s.text, (now - float(row["start_time"])) / (s.end - float(row["start_time"])))}..."' for row, s in said
        if row["alias"] != who and float(row["start_time"]) < now < s.end + (0 if instant_speech() else 1e-9) and _hears(row, who, positions)
    ]
    if talking:
        lines.append(("Still busy saying their last line, so they can't start another yet" if instant_speech()
                      else "Still speaking, with what you have heard of it so far") + ":\n" + "\n".join(talking))
    lines.insert(0, "The story so far:\n" + ("\n".join(_story_so_far(registrar, now)) or "- nothing yet"))
    felt = _contact_lines(registrar, who, now)
    if felt:
        lines.append("Contacts recently, yours and what your own did to others:\n" + "\n".join(felt))
    mine = _heard(registrar, who, now, positions, own=True, said=said)
    own = [line for i, (whisper, line, _) in enumerate(mine) if whisper or i >= len(mine) - OWN_LINES_SHOWN]
    if own:
        lines.append(
            "What you have said lately (said and done: don't repeat its wording, nor its choice unless it is "
            "still your best one):\n" + "\n".join(own)
        )
    heard = _heard(registrar, who, now, positions, said=said)
    latest = heard[-1] if heard else None
    if latest and any(whisper == latest[0] and when >= latest[2] for whisper, _, when in mine):
        latest = None  # `who` has spoken since: it is answered
    earlier = heard[:-1] if latest else heard
    lines.append("Speech you heard recently:\n" + ("\n".join(l for w, l, _ in earlier if not w) or "- none"))
    whispers = [l for w, l, _ in earlier if w]
    if whispers:
        lines.append("Whispers (private messages):\n" + "\n".join(whispers))
    if latest:
        kind = " (a whisper)" if latest[0] else ""
        lines.append(f"The latest message{kind}, not yet answered by you:\n" + latest[1])
    elif heard:
        lines.append("No message is waiting for your answer.")
    return "\n".join(lines)


def _room_to_talk(registrar, who: str, now: float, said: list[tuple[dict, Spoken]] | None = None) -> str:
    """The sentence telling `who` it is still speaking, and until when; "" if it isn't.

    Components
    ----------
    - how: How is a speaker kept to one line at a time?
    """
    until = speaking_until(registrar, who, now, said)
    if until is None:
        return ""
    left = math.ceil((until - now) * 10 - 1e-6) / 10  # rounded up, so waiting that long is enough
    return (
        f"You are still saying your last line, for {left:.1f} s more: send no message now. If you will have "
        f"something to say once it is done, end with 'continue: {who} in {left:.1f} s'. "
    )


def build_prompt(registrar, session, who: str, alias: str, now: float) -> str:
    """The whole prompt for model-driven `who` at check-in `alias` (`enemy.enemy_prompt` for an enemy).

    Components
    ----------
    - how: How is a god asked for its own choice?
    """
    from story_simulator import enemy

    if enemy.is_enemy(registrar, who):
        return enemy.enemy_prompt(registrar, who, alias, now)
    said = _spoken_rows(registrar)
    note = _private_note(session, who)
    private = f"\n\nPrivate to you (no one else knows this unless you say it):\n{note}" if note else ""
    return (
        f"You are {who}. Stay in character. Your persona:\n{persona_card(registrar, who)}"
        f"{private}{_thoughts(registrar, who)}\n\n"
        f"What you perceive:\n{perception(registrar, who, alias, now, said)}\n\n"
        "Rules: you communicate only by speaking aloud, heard by everyone within "
        f"{EARSHOT_M:g} m (strictly). Saying a line takes time, about {WORDS_PER_S:g} words a second, and it is {'heard at once all the same' if instant_speech() else 'only heard whole once you are done'}: "
        "you stay free to move and act meanwhile, but can't start another until then. " + _room_to_talk(registrar, who, now, said) + "To whisper "
        "instead (a private message only the one you name gets, if within "
        f"{EARSHOT_M:g} m; no one else, however close), write a line 'whisper <alias>: \"...\"'. To shout "
        f"(heard by everyone within {SHOUT_RANGE_M:g} m, strictly), write a line 'shout: \"...\"'. Others' choices "
        "for this same instant are not visible to you yet.\n\n"
        "If you are in a fight or a contest, try to win it, in your own way: aim where it will tell, and if what "
        "you tried did nothing, try something else.\n\n"
        # After Agents of Glass (github.com/chris-arsenault/agents-of-glass, prompt-guard-ledger.md, A1): its agents
        # took the system's record-keeping for what a scene is about until told otherwise.
        "The world itself keeps the rules, the counts and the records: nothing needs to be defined, priced or written "
        "down before anyone acts, and none of that is what this moment is about. What the player has said is settled: "
        "react to it as a person would, with what you want, like or dislike. Ask only if you can't act without the answer, and "
        "never what someone has already asked. When a matter is between others, leave it to them: say nothing about what "
        "they still have to settle, and don't tell them to.\n\n"
        "Decide what you do right now. If the latest message asks you something, answer it, plainly and once. "
        "Silence is normal: say something only when it "
        "matters, in as few words as the moment has time for (a word or two in a fight, more at a table). "
        "Answer briefly, first person: what you visibly do (or that you wait), and any message you send, in quotes. Only what "
        "others could see or read -- no private thoughts in it. Describe only your eyes, hands, body "
        "and what you hold; say nothing else about your face. You will be asked again whenever "
        "something new reaches you (a message, a contact, someone coming into or leaving sight, "
        "your own action finishing, e.g. arriving where you walked to); meanwhile you carry on "
        "with what you are doing. To act again with nothing new, end with a line "
        f"'continue: {who}', or 'continue: {who} in <seconds> s' to wait first.\n\n"
        "Before that, on a line of its own, add one private thought: 'think: <a sentence or two>', what you make of this, "
        "feel, want or mean to do. No one else ever sees it, and you will be shown your latest ones again. If something should "
        "stay with you for good, add a line 'remember: <one sentence>' too; do so seldom."
    )


# A backstop to chatter between gods: at most this many turns woken only by other
# gods' speech between player check-ins; past it their talk gives no more turns.
MAX_GOD_WAKES_PER_ADVANCE = 8

_TERMINAL_STATES = ("complete", "interrupted")


def _event_ends(registrar) -> dict[str, tuple[float, float]]:
    """(start_time, end_time) per fully timed event.

    Components
    ----------
    - how: How are turns given for talk alone counted?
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
    - how: How are turns given for talk alone counted?
    """
    merged: dict[str, dict] = {}
    for row in _rows(registrar, "check_in_attention", current=False):
        merged.setdefault(row["alias"], {}).update({k: v for k, v in row.items() if k != "alias"})
    return merged


def god_speech_wakes(registrar, now: float) -> int:
    """Model calls woken only by gods' speech since the latest player check-in ended by `now`.

    Counted from the check_in_attention `speech_only` rows, so the count
    survives a restart.

    Components
    ----------
    - how: How are turns given for talk alone counted?
    """
    ends = _event_ends(registrar)
    states = {r["alias"]: r.get("value") for r in _rows(registrar, "event_state")}
    since = max(
        (end for alias, (_, end) in ends.items()
         if alias.startswith("player_check_in_") and states.get(alias) in _TERMINAL_STATES and end <= now),
        default=-math.inf,
    )
    return sum(
        1 for alias, row in _attention(registrar).items()
        if row.get("chose") and row.get("speech_only") and alias in ends and ends[alias][1] > since
    )


def _write(registrar, yaml_text: str) -> None:
    """Default registry write for `choose`: merge `yaml_text`.

    Components
    ----------
    - how: How is a choice recorded when the caller has no writer of its own?
    """
    from emc2p.mcp_server import SOURCE_KEY

    registrar.update(yaml_strings={SOURCE_KEY: yaml_text})


def _turn_note(who: str, turn) -> str:
    """What `turn` (`story_simulator.turns.Turn`) tells its character: a turn asked for that this one replaced; "" if none.

    Components
    ----------
    - how: How does a character learn that a turn asked for is lost?
    """
    if turn is None or turn.instead_of is None or (left := turn.instead_of - turn.expiry) <= 0:
        return ""
    return (
        f"(The turn {who} had asked for at {turn.instead_of:g} s is replaced by this one; if it is still needed, e.g. to "
        f"arrive somewhere, 'continue: {who} in {left:.2f} s' asks for it again.) "
    )


@timed("step")
async def choose(
    registrar, session, who: str, alias: str, now: float, replay: TurnReplay, write=None, turn=None
) -> str | None:
    """`who`'s own choice at check-in `alias`, or None if the world soul decides for them.

    The player pauses for input ("human"); a model-driven character
    answers through "keyed_subagent" (its own model, no tools). Before
    the call `alias` is marked `chose` through `write` (a yaml-text
    writer; plain registrar.update by default). Either answer is banked
    in `replay` like any judgment call. `turn`
    (`story_simulator.turns.Turn`) says why they have a turn now.

    Components
    ----------
    - how: How does a character's own choice reach the world soul?
    """
    reasons = "; ".join(turn.reasons) if turn else ""
    Span.current().note(why=reasons or None)
    if _object_type(registrar, who) == "player":
        until = speaking_until(registrar, who, now)
        still = "" if until is None else f"({who} is still speaking until {until:g} s: no new line before then.) "
        why = f"(New: {reasons}.) " if reasons else ""
        request = JudgmentRequest(
            prompt=(
                f"{who}'s check-in at world time {now:g} s: what does {who} do or say now? {why}{still}{_turn_note(who, turn)}"
                "Answer with their own choice only; the resolve step that follows records "
                "what comes of it."
            ),
            origin="choose_action",
        )
        return await replay.resolve(request, responder="human", session=session)
    # One already asked here (a turn paused before who plays them changed) is replayed as it began.
    chose = _attention(registrar).get(alias, {}).get("chose")
    if chose and replay.call_index < len(replay.answers):
        return await replay.resolve(JudgmentRequest(prompt="", character=who), responder="keyed_subagent", session=session)
    if chose or who in model_characters(session, registrar):
        if not chose:
            speech_only = str(bool(turn and turn.speech_only)).lower()
            (write or (lambda text: _write(registrar, text)))(
                f"{alias}:\n    - check_in_attention:\n        chose: true\n        speech_only: {speech_only}\n"
            )
        prompt = build_prompt(registrar, session, who, alias, now)
        if note := _turn_note(who, turn):
            prompt += "\n\n" + note.strip()
        fresh = replay.call_index >= len(replay.answers)
        answer = await replay.resolve(
            JudgmentRequest(prompt=prompt, origin="choose_action", character=who), responder="keyed_subagent", session=session)
        if fresh:
            # Taken out before the answer is banked, so neither the host nor a replay ever holds it.
            answer, private = split_private(answer)
            replay.answers[-1] = answer
            if private:
                rows = [{kind: {**fields, "time": float(now)}} for row in private for kind, fields in row.items()]
                (write or (lambda text: _write(registrar, text)))(yaml.safe_dump({who: rows}, allow_unicode=True, sort_keys=False))
        return answer
    return None
