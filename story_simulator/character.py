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
its persona card (description, gender, form, memory, name sources,
energy), what it perceives now (its own check-in's description,
characters in sight with their positions) and the recent speech it heard
-- lines within earshot sent before this instant, and who is still busy
saying one (see `story_simulator.speech`). Private notes (e.g.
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

import math
import re
from typing import Any

from story_simulator.config import model_driven_characters
from story_simulator.debug_log import timed
from story_simulator.resolve import JudgmentRequest, TurnReplay
from story_simulator.speech import WORDS_PER_S, Spoken, spoken

EARSHOT_M = 20.0
# A shout (speech type shout) reaches everyone strictly within this range.
SHOUT_RANGE_M = 100.0
SIGHT_RANGE_M = 100.0
SPEECH_WINDOW_S = 120.0
_PERSONA_COMPONENTS = ("description", "gender", "form", "memory", "name_source", "character_energy", "quirk")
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

    When is the line's start, as it is heard at once.

    A line counts when it started strictly before `now` and `_hears` says `who` heard it. A whisper reads 'X whispered to you: "..."' (or
    'you whispered to Y: "..."' for `who`'s own); a shout 'X shouted: "..."'
    ('you shouted: "..."').

    Components
    ----------
    - how: How is what a god perceives built from the registry?
    """
    heard = []
    for row, line in _spoken_rows(registrar) if said is None else said:
        start = row["start_time"]
        if not (now - SPEECH_WINDOW_S <= float(start) < now):
            continue
        if not _hears(row, who, positions):
            continue
        speaker = row["alias"]
        if (speaker == who) != own:
            continue
        when = float(start)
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
    return heard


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


def _calls_for(row: dict, types: dict) -> bool:
    """Whether speech `row` asks its hearers for an answer even mid-exchange.

    Yes for a line from the player, a shout, a whisper (only its
    recipients hear one), a line addressing everyone, and a question or
    request (a '?' or 'please'). Naming a god counts only on a speaker's
    first line to it (see `_waking_speech`): two gods using each other's
    names would otherwise never stop.

    Components
    ----------
    - how: When is a god's model called?
    """
    text = str(row.get("text") or "")
    return (
        types.get(row["alias"]) == "player"
        or _speech_type(row) in ("shout", "whisper")
        or _EVERYONE.search(text) is not None
        or "?" in text
        or re.search(r"\bplease\b", text, re.IGNORECASE) is not None
    )


def _waking_speech(registrar, who: str, positions: dict, said: list[tuple[dict, Spoken]] | None = None) -> list[dict]:
    """The speech rows from others `who` hears that wake it (are news).

    Only a line meant for `who` can (`_addressed`); one meant for somebody
    else is still heard, and is in what `who` perceives next time.
    A line does not wake `who` in an exchange it has already answered:
    when `who` has spoken, in the same thread (or, unthreaded, to the
    same speaker), since the last line there that woke it and before
    this line began (two lines at the same instant answer neither) -- unless the
    line calls for its answer anyway (`_calls_for`), or names `who` when no
    line of that speaker's woke it in the last SPEECH_WINDOW_S. Worked out from the
    speech log alone, oldest first, so it needs no state of its own. Each
    row returned has its `at`, when the line reached its hearers.

    Components
    ----------
    - how: When is a god's model called?
    """
    types = {r["alias"]: r.get("type") for r in _rows(registrar, "object")}
    timed = sorted(
        ((float(r["start_time"]), {**r, "text": s.text, "at": float(r["start_time"])})
         for r, s in (_spoken_rows(registrar) if said is None else said)),
        key=lambda x: x[0],
    )

    def exchange(row: dict, speaker: str) -> tuple:
        thread = row.get("thread")
        return ("thread", str(thread)) if thread else ("speaker", speaker)

    spoke: dict[tuple, list[float]] = {}  # exchange -> when `who` spoke in it
    last_woke: dict[tuple, float] = {}  # exchange -> the last line there that woke `who`
    woken_by: dict[str, float] = {}  # speaker -> their last line that woke `who`
    named = _name_in(who)
    waking = []
    for (t, row), meant_for in zip(timed, _addressed(registrar, timed, types, positions)):
        if row["alias"] == who:
            # Unthreaded with no heard_by: it answers whoever was near, so any speaker.
            listeners = [a for a in str(row.get("heard_by") or "").split() if a != who] or ["*"]
            for key in {exchange(row, a) for a in listeners}:
                spoke.setdefault(key, []).append(t)
            continue
        if not _hears(row, who, positions) or (meant_for is not None and who not in meant_for):
            continue
        key = exchange(row, row["alias"])
        mine = spoke.get(key, []) + ([] if row.get("thread") else spoke.get(("speaker", "*"), []))
        since = last_woke.get(key, -math.inf)
        answered = any(since < spoke_at < t for spoke_at in mine)
        first = t - woken_by.get(row["alias"], -math.inf) > SPEECH_WINDOW_S
        if not answered or _calls_for(row, types) or (first and named.search(row["text"])):
            last_woke[key] = woken_by[row["alias"]] = t
            waking.append(row)
    return waking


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
    talking = sorted({
        row["alias"] for row, s in said
        if row["alias"] != who and float(row["start_time"]) < now < s.end and _hears(row, who, positions)
    })
    if talking:
        lines.append(f"Still busy saying their last line, so they can't send another yet: {', '.join(talking)}")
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
        f"{private}\n\n"
        f"What you perceive:\n{perception(registrar, who, alias, now, said)}\n\n"
        "Rules: you communicate only through proximity text chat, which reaches everyone within "
        f"{EARSHOT_M:g} m (strictly). A message arrives at once, but saying it keeps you busy, about {WORDS_PER_S:g} words a second: "
        "you stay free to move and act meanwhile, but can't send another until then. " + _room_to_talk(registrar, who, now, said) + "To whisper "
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
        "others could see or read -- no private thoughts. Describe only your eyes, hands, body "
        "and what you hold; say nothing else about your face. You will be asked again whenever "
        "something new reaches you (a message, a contact, someone coming into or leaving sight, "
        "your own action finishing, e.g. arriving where you walked to); meanwhile you carry on "
        "with what you are doing. To act again with nothing new, end with a line "
        f"'continue: {who}', or 'continue: {who} in <seconds> s' to wait first."
    )


# `choose`'s answer when a model-driven character's model is not called: nothing new
# has reached them, so they carry on with what they were doing.
CARRIES_ON = "(nothing new has reached them: they carry on with what they were doing)"

# A backstop to chatter between gods: at most this many model calls woken only by other
# gods' speech between player check-ins; past it, such a check-in gets `CAPPED`, no call.
MAX_GOD_WAKES_PER_ADVANCE = 8
CAPPED = (
    "(woken only by other gods' speech, past the cap of god-speech wakes between player "
    "check-ins: no model call; they carry on with what they were doing)"
)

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


def last_choice(
    registrar, who: str, exclude: str | None = None, include_seen: bool = True
) -> tuple[float, set[str]] | None:
    """When `who` last took in what had reached it, and who was in sight then; None if never.

    The latest end time among `who`'s check-ins marked `chose` (other than
    `exclude`), or, if `include_seen`, marked `seen` (a check-in that
    carried on with no call still took in its input), read from the
    registry, so it survives a server restart.
    A check-in's `heard_through` (speech stamped past its end that it was
    scheduled for) counts as its end, so that speech isn't news twice.

    Components
    ----------
    - how: When is a god's model called?
    """
    ends = _event_ends(registrar)
    best = None
    for alias, row in _attention(registrar).items():
        if alias == exclude or not (row.get("chose") or (include_seen and row.get("seen"))) or alias not in ends:
            continue
        if not alias.startswith(f"{who}_check_in_"):
            continue
        end = max(ends[alias][1], float(row.get("heard_through") or -math.inf))
        if best is None or end > best[0]:
            best = (end, set(str(row.get("in_sight") or "").split()))
    return best


def news(
    registrar, who: str, now: float, exclude: str | None = None, inclusive: bool = False,
    first: bool = True, said: list[tuple[dict, Spoken]] | None = None,
) -> list[str]:
    """What has newly reached `who` since its last choice, up to `now`: [] if nothing.

    Counts speech from others that wakes it (`_waking_speech`: not a
    plain line in an exchange it has already answered), contacts (collision rows), a
    character coming into or leaving sight, and a non-check-in event
    involving it ending (its own action finishing, e.g. a walk's arrival).
    `now` itself counts only if `inclusive`: a check-in at `now` can't see
    what started at that same instant, but code sweeping after an event
    resolves at `now` must notice it. Speech counts from when it
    is sent. Never chosen yet (no
    check_in_attention row): ["first check-in"] if `first`, else what
    reached it since its latest check-in ended (sight changes need a
    choice to compare with, so they don't count). An enemy hears nothing:
    for it, what it sees (`enemy.seen_news`) counts in place of speech.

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

    from story_simulator import enemy

    positions = _positions(registrar)
    found = enemy.seen_news(registrar, who, within) if enemy.is_enemy(registrar, who) else [
        f"{row['alias']} said something"
        for row in _waking_speech(registrar, who, positions, said)
        if within(row["at"])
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
        if "_check_in_" not in event and states.get(event) != "interrupted"
        and event in ends and within(ends[event][1])
    ]
    return found


def next_heard(registrar, who: str, now: float, said: list[tuple[dict, Spoken]] | None = None) -> float | None:
    """When the first line sent after `now` that will wake `who` is sent; None if there is none (never, for an enemy).

    Components
    ----------
    - how: How is a line recorded ahead of the moment foreseen?
    """
    if _object_type(registrar, who) == "enemy":
        return None
    times = (row["at"] for row in _waking_speech(registrar, who, _positions(registrar), said))
    return min((t for t in times if t > now), default=None)


def _call_reasons(registrar, who: str, alias: str, now: float) -> list[str]:
    """Why `who`'s model is called at its check-in `alias` (at `now`): [] if it isn't.

    "replay" if it was already called there (a replayed turn); "wake" if
    `alias` is a long action's end (`arrival`, always) or a wake check-in
    (asked for) with no choice of `who`'s since it was scheduled; and
    whatever is new (`news`).

    Components
    ----------
    - how: When is a god's model called?
    """
    mine = _attention(registrar).get(alias, {})
    if mine.get("chose"):
        return ["replay"]
    reasons = []
    if mine.get("arrival"):
        reasons.append("wake")
    elif mine.get("wake"):
        start = _event_ends(registrar).get(alias, (now, now))[0]
        last = last_choice(registrar, who, exclude=alias, include_seen=False)
        if last is None or last[0] <= start:
            reasons.append("wake")
    return reasons + news(registrar, who, now, exclude=alias)


def wants_call(registrar, who: str, alias: str, now: float) -> bool:
    """Whether `who`'s model is called at its check-in `alias` (at `now`).

    Yes if it was already called there (a replayed turn), if `alias` is a
    wake check-in (asked for) with no choice of `who`'s since it was
    scheduled, or if something new has reached `who` (`news`).

    Components
    ----------
    - how: When is a god's model called?
    """
    return bool(_call_reasons(registrar, who, alias, now))


def _speech_only(registrar, alias: str, reasons: list[str]) -> bool:
    """Whether `reasons` are only other gods' speech (no player, contact, sight, arrival or continue).

    A wake check-in counts as speech only when the news sweep made it for
    speech alone (its `woken_by_speech` row).

    Components
    ----------
    - how: When is a god's model called?
    """
    if not reasons or "replay" in reasons:
        return False
    if "wake" in reasons and not _attention(registrar).get(alias, {}).get("woken_by_speech"):
        return False
    types = {r["alias"]: r.get("type") for r in _rows(registrar, "object")}
    for reason in reasons:
        if reason == "wake":
            continue
        speaker = reason[: -len(" said something")] if reason.endswith(" said something") else None
        if speaker is None or types.get(speaker) == "player":
            return False
    return True


def god_speech_wakes(registrar, now: float) -> int:
    """Model calls woken only by gods' speech since the latest player check-in ended by `now`.

    Counted from the check_in_attention `speech_only` rows, so the count
    survives a restart.

    Components
    ----------
    - how: When is a god's model called?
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
    - how: When is a god's model called?
    """
    from emc2p.mcp_server import SOURCE_KEY

    registrar.update(yaml_strings={SOURCE_KEY: yaml_text})


@timed("step")
async def choose(
    registrar, session, who: str, alias: str, now: float, replay: TurnReplay, write=None
) -> str | None:
    """`who`'s own choice at check-in `alias`, or None if the world soul decides for them.

    The player pauses for input ("human"); a model-driven character
    answers through "keyed_subagent" (its own model, no tools) only when
    `wants_call` says so -- otherwise it returns `CARRIES_ON` without any
    call -- and, when woken only by other gods' speech, only while fewer
    than MAX_GOD_WAKES_PER_ADVANCE such calls were made since the latest
    player check-in (`god_speech_wakes`); past that it returns `CAPPED`.
    Either no-call answer marks `alias` `seen`, so its input is taken in. Before the call it marks `alias` `chose` (with who is in sight),
    through `write` (a yaml-text writer; plain registrar.update by
    default). Either answer is banked in `replay` like any judgment call.

    Components
    ----------
    - how: How does a character's own choice reach the world soul?
    """
    if _object_type(registrar, who) == "player":
        until = speaking_until(registrar, who, now)
        still = "" if until is None else f"({who} is still speaking until {until:g} s: no new line before then.) "
        request = JudgmentRequest(
            prompt=(
                f"{who}'s check-in at world time {now:g} s: what does {who} do or say now? {still}"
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
        writer = write or (lambda text: _write(registrar, text))
        reasons = _call_reasons(registrar, who, alias, now)
        speech_only = _speech_only(registrar, alias, reasons)
        if not reasons or (speech_only and god_speech_wakes(registrar, now) >= MAX_GOD_WAKES_PER_ADVANCE):
            # No call, but what reached it is taken in: it won't wake it again.
            sight = " ".join(_in_sight(registrar, who, _positions(registrar)))
            writer(f"{alias}:\n    - check_in_attention:\n        seen: true\n        in_sight: '{sight}'\n")
            return CAPPED if reasons else CARRIES_ON
        if not chose:
            sight = " ".join(_in_sight(registrar, who, _positions(registrar)))
            writer(
                f"{alias}:\n    - check_in_attention:\n        chose: true\n        in_sight: '{sight}'\n"
                f"        speech_only: {str(speech_only).lower()}\n"
            )
        request = JudgmentRequest(
            prompt=build_prompt(registrar, session, who, alias, now), origin="choose_action", character=who
        )
        return await replay.resolve(request, responder="keyed_subagent", session=session)
    return None
