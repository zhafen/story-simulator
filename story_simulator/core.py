"""The event-driven simulation kernel: everything that makes
story-simulator's MCP tools possible, session state included.

`mcp_server.py` only wires this up to the MCP protocol (`@server.tool()`
functions that unpack `Context` into a plain session id and call
straight into here).

Not framework-agnostic: responders (`story_simulator.config.event_responder`,
`story_simulator.resolve`) are central to how this project works, not an
optional layer on top of it -- so this module carries the bulk of
`mcp_server.py`'s own implementation rather than staying a small
Context-free base. Splitting pieces back out (e.g. if a second host
protocol besides MCP ever needs this logic) is still open to do later,
as needed.

Components
----------
- how: How does the story move forward, one happening at a time?
- option_how_allowed: true
- how_parent: story_sim_event_driven_simulation
"""

from __future__ import annotations

__iacs__ = {
    "solution of": "story_simulator_mission.stateless_client",
}

import hashlib
import json
import math
import re
import shutil
import subprocess
import time
import urllib.parse
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pandas as pd
import psycopg
import psycopg.sql
import yaml
from emc2p.mcp_server import SOURCE_KEY, WRITE_LOG_FILENAME
from emc2p.registrar import Registrar

from story_simulator.config import (
    DEFAULT_WORLD_DIR,
    MANIFEST_DIR,
    event_responder,
    keyed_subagent_time_budget_seconds,
    registry_schema_name,
    registry_url,
    resolve_database_dsn,
)
from story_simulator.world_viewer_refresh import ViewerRefreshingSessions
from story_simulator import character, debug_log, physics
from story_simulator.debug_log import Span, TimedRegistrar, timed
from story_simulator.resolve import JudgmentRequest, NeedsExternalInput, TurnReplay

# save_dir's two export subdirectories, each holding one EC yaml file per
# original source -- directories, not fixed filenames, so a save can be split.
WORLD_DIRNAME = "world"
WORLD_HISTORY_DIRNAME = "world_history"

# The single well-known entity `process_event` writes each popped event's
# end_time onto, as a `world_clock` component -- see `_next_time_stamp`.
WORLD_CLOCK_ALIAS = "simulation_clock"


# Event-driven simulation loop -- one function per box in the turn-anatomy
# diagram (see docs/architecture.md).

_TERMINAL_EVENT_STATES = ("complete", "interrupted")


def pop_event(registrar: Registrar) -> str | None:
    """Pop event box: whichever `event` entity's end_time comes soonest, or
    None if nothing is currently scheduled. Valid? comes next.

    An event only enters consideration once it has both start_time and
    duration set -- one not yet scheduled (event_state "not started", or
    no event_state row at all yet) isn't a candidate. A terminal event
    (event_state "complete" or "interrupted") is filtered out too. end_time is
    start_time + duration, computed fresh from the registry every call --
    there's no separate reschedule write to keep in sync with it, since an
    event's own timing isn't revised once set (see this section's own
    docstring). A check-in the loop has just made counts too, even while
    its rows are still held back (`held_writes`).

    A plain read, not a destructive dequeue -- `story_simulator.resolve`'s
    replay-from-the-top mechanism depends on calling this again and again
    being safe.

    Ties on end_time are broken deterministically: the event that started
    earlier pops first (it was committed to first, e.g. a long reading
    that ends at the same instant as a check-in started later), then by
    alias, alphabetically. The sort is stable, so the result never depends
    on the order rows come back from the database.

    Components
    ----------
    - how: How is the next thing to happen chosen?
    - how_parent: story_simulator.core._run_event_loop
    """
    if "event" not in registrar.registry.component_types:
        return None
    events = registrar.view_current(["event.start_time", "event.duration"]).to_pandas()
    events = events.dropna(subset=["event.start_time", "event.duration"])
    if held := _held_rows(registrar, "event"):
        rows = [{"entity_id": a, "entity_id.display_alias": a, "event.start_time": e["start_time"],
                 "event.duration": e["duration"]} for a, e in held.items()]
        events = pd.concat([events, pd.DataFrame(rows)], ignore_index=True)
    if events.empty:
        return None
    states = registrar.safe_view_current("event_state.value").to_pandas()
    if not states.empty:
        terminal_ids = set(states[states["event_state.value"].isin(_TERMINAL_EVENT_STATES)]["entity_id"])
        events = events[~events["entity_id"].isin(terminal_ids)]
    if events.empty:
        return None
    end_time = events["event.start_time"] + events["event.duration"]
    ordered = events.assign(_end_time=end_time).sort_values(
        ["_end_time", "event.start_time", "entity_id.display_alias"], kind="stable"
    )
    return ordered.iloc[0]["entity_id.display_alias"]


def is_event_valid(registrar: Registrar, alias: str) -> bool:
    """Valid? box: is `alias` still a real, eligible entity.

    If valid, Process event comes next; if stale, back to Pop event.

    Always true today by construction -- `pop_event` re-reads current
    state fresh rather than pre-computing events into a queue, so the
    staleness problem this check exists for doesn't arise yet. Seam for a
    future lookahead/precomputed-event design to extend.

    Components
    ----------
    - how: How are stale events skipped?
    - how_parent: story_simulator.core._run_event_loop
    """
    return registrar.get_entity_id(alias) is not None


def advance_clock(registrar: Registrar, alias: str) -> float:
    """Advance clock box: the popped event's own start_time + duration
    becomes "now" for this turn. Resolve event comes next.

    Its end_time, the moment it actually resolves, not when it started.
    Only computes the value -- `process_event` is what actually persists
    it as world time's new current value (see `WORLD_CLOCK_ALIAS`/
    `_next_time_stamp`); the popped event's own timing is still the only
    source that value ever comes from.

    Components
    ----------
    - how: How does world time move?
    - how_parent: story_simulator.core.process_event
    """
    entity_id = registrar.get_entity_id(alias)
    if entity_id is None:
        return 0.0
    events = registrar.view_current(["event.start_time", "event.duration"]).to_pandas()
    events = events.dropna(subset=["event.start_time", "event.duration"])
    match = events[events["entity_id"] == entity_id]
    if match.empty:
        return 0.0
    row = match.iloc[0]
    return float(row["event.start_time"]) + float(row["event.duration"])


def _next_time_stamp(registrar: Registrar) -> float:
    """The world-time stamp for `position.time` and friends: the world's
    current in-fiction "now" (seconds since world creation).

    Reads `world_clock.value` (manifest/builtins.yaml), written in
    `process_event` from the popped event's own start_time + duration (see
    `advance_clock`) onto `WORLD_CLOCK_ALIAS` -- every write made while
    resolving one event's turn shares that same "now", the same
    world-time axis `event.start_time`/`event_state.time`/`outcome` writes
    all use, rather than a wall-clock substitute. A registry entity, not
    process memory scoped to one MCP session -- it survives a session
    reconnect the same way every other piece of world state already does.

    `world_clock` isn't itself flagged `time_dimension` (unlike
    `position.time`/`velocity.time`/...): a row's own `value` IS the world
    time, so there's no independent "when was this recorded" axis to
    backfill it against -- `Registry.view_current`'s time-dimension
    resolution has nothing to resolve against here. Takes the highest
    recorded value across every accumulated row not since retracted (so a
    rewind winds the clock back too) instead, relying on world
    time only ever moving forward (each event pop's own end_time is at
    least as late as every previously resolved one) rather than on write
    order. Falls back to 0.0 if nothing has been popped yet (e.g. a stray
    `update_registry` call before `advance_simulation` is ever run).

    Components
    ----------
    - how: How do writes get the right world time?
    - how_parent: story_simulator.core.advance_clock
    """
    df = registrar.safe_view_live("world_clock.value").to_pandas()
    held = _held_rows(registrar, "world_clock").get(WORLD_CLOCK_ALIAS, {}).get("value", 0.0)
    return float(held) if df.empty else max(float(df["world_clock.value"].max()), float(held))


# Check-in scheduling -- a character's polls ("check-ins") are timed by code,
# not by the plan step's responder, unless the responder gives times itself.

# The default range a check-in's duration is drawn from, uniformly, in
# seconds; a character's own `check_in_interval` overrides it.
DEFAULT_CHECK_IN_INTERVAL = (0.15, 0.25)

# A check-in event's alias: `<who>_check_in_<index>`, index counting from 1.
_CHECK_IN_ALIAS = re.compile(r"^(?P<who>.+)_check_in_(?P<index>\d+)$")


def check_in_duration(registrar: Registrar, who: str, index: int) -> float:
    """How long `who`'s check-in number `index` lasts: a draw from U[min, max].

    [min, max] is `who`'s own `check_in_interval`, else
    `DEFAULT_CHECK_IN_INTERVAL`. The draw is a hash of (seed, who, index),
    with the seed read from `random_seed.value` on `WORLD_CLOCK_ALIAS`
    (0 if there is none), so it is reproducible from registry data alone:
    no RNG state lives in process memory, and redrawing the same check-in
    (e.g. on a replayed turn) always gives the same value. Rounded to
    0.1 ms, matching the precision saves record times at, and clamped back
    into [min, max].

    Components
    ----------
    - how: How long does a character wait before polling again?
    - how_parent: story_sim_core_check_ins
    """
    seed = registrar.safe_view_current("random_seed.value", WORLD_CLOCK_ALIAS).to_scalar()
    seed = 0 if seed is None else int(seed)
    lo = registrar.safe_view_current("check_in_interval.min", who).to_scalar()
    hi = registrar.safe_view_current("check_in_interval.max", who).to_scalar()
    if lo is None or hi is None:
        lo, hi = DEFAULT_CHECK_IN_INTERVAL
    lo, hi = float(lo), float(hi)
    digest = hashlib.sha256(f"{seed}:{who}:{index}".encode()).digest()
    u = int.from_bytes(digest[:8], "big") / 2**64
    return min(max(round(lo + u * (hi - lo), 4), lo), hi)


def _event_aliases(registrar: Registrar) -> set[str]:
    """Every entity that looks like an event: object.type event, or any
    event/event_state row.

    Components
    ----------
    - how: How are events found, timed or not?
    - how_parent: story_sim_core_check_ins
    """
    aliases: set[str] = set()
    for column in ("object.type", "event.start_time", "event_state.value"):
        df = registrar.safe_view_current(column).to_pandas()
        if df.empty:
            continue
        if column == "object.type":
            df = df[df["object.type"] == "event"]
        aliases.update(df["entity_id.display_alias"].dropna())
    return aliases


@timed("step")
def schedule_next_check_in(
    registrar: Registrar,
    who: str,
    now: float,
    alias: str | None = None,
    start_time: float | None = None,
    duration: float | None = None,
    wake: bool = False,
    stamp: float | None = None,
    woken_by_speech: bool = False,
    arrival: bool = False,
) -> str:
    """Give `who` a timed check-in: start_time `now`, duration drawn from U[min, max].

    With no `alias`, creates `who`'s next check-in event,
    `<who>_check_in_<n+1>` after the highest n already in the registry
    (a generic description, planned, involving `who`). With `alias`, times that existing check-in
    instead. `start_time`/`duration`, when given (a plan answer's own
    explicit times), win over `now` and the draw. `wake` marks it asked
    for (a continue line): a god's model is called there even with nothing
    new (see `character.wants_call`). Writes go through the
    registrar stamped at `stamp`, else the world's current time;
    `woken_by_speech` marks a news check-in
    made for other gods' speech alone (see `character.MAX_GOD_WAKES_PER_ADVANCE`).
    `arrival` marks a long action's end (`continue: <who> in N s`): the
    model is called there even if `who` chose in between. Returns the alias.

    Components
    ----------
    - how: How is a character's next poll put on the schedule?
    - how_parent: story_sim_core_check_ins
    """
    rows: list[dict] = []
    if alias is None:
        indices = [
            int(m["index"])
            for a in _event_aliases(registrar) | set(_held_rows(registrar, "event"))
            if (m := _CHECK_IN_ALIAS.match(a)) and m["who"] == who
        ]
        n = max(indices, default=0) + 1
        alias = f"{who}_check_in_{n}"
        rows += [
            {"object": {"type": "event"}},
            {"description": {"value": f"{who}'s check-in {n}: {who} takes in the surroundings and may act."}},
            {"event_state": {"value": "planned"}},
            {"involved_entity": who},
        ]
    index = int(_CHECK_IN_ALIAS.match(alias)["index"])
    rows.insert(0, {
        "event": {
            "start_time": float(now if start_time is None else start_time),
            "duration": float(check_in_duration(registrar, who, index) if duration is None else duration),
        }
    })
    if wake:
        attention = {"wake": True}
        if woken_by_speech:
            attention["woken_by_speech"] = True
        if arrival:
            attention["arrival"] = True
        rows.append({"check_in_attention": attention})
    stamp_at = _next_time_stamp(registrar) if stamp is None else float(stamp)
    _update_and_export(registrar, yaml.safe_dump({alias: rows}, sort_keys=False), time=stamp_at)
    return alias


# A request to give characters another check-in: `continue: <who>[ in <N> s][, <who>...]`, case-insensitive,
# on a line of its own anywhere in the answer, or ending a line after a full sentence.
_CONTINUE_WHO = r"\w+(?:\s+in\s+\d+(?:\.\d+)?\s*s(?:ec(?:ond)?s?)?)?"
_CONTINUE_LINE = re.compile(
    rf"(?:^\s*|(?<=[.!?\"'”’)])[ \t]+(?=continue:[ \t]*{_CONTINUE_WHO}(?:,[ \t]*{_CONTINUE_WHO})*[ \t.]*$))"
    r"continue:\s*(?P<who>.+?)[\s.]*$", re.IGNORECASE | re.MULTILINE)
_CONTINUE_ITEM = re.compile(r"^(?P<who>.+?)(?:\s+in\s+(?P<delay>\d+(?:\.\d+)?)\s*s(?:ec(?:ond)?s?)?)?$", re.IGNORECASE)


def continue_requests(answer: str) -> dict[str, float | None]:
    """Who a continue line asks to check in again, and after how long (None: at once).

    `continue: owzek in 5 s` gives owzek a check-in ending 5 s from now
    (e.g. a walk's arrival); a bare `continue: owzek` one after a drawn
    reaction time. The first request per character wins. It may end a
    line, after a full sentence, as well as stand on its own.

    Components
    ----------
    - how: How does a plan answer ask to keep a character polling?
    - how_parent: story_sim_core_check_ins
    """
    requests: dict[str, float | None] = {}
    for m in _CONTINUE_LINE.finditer(answer or ""):
        for item in m["who"].split(","):
            if (parsed := _CONTINUE_ITEM.match(item.strip())) and parsed["who"].strip():
                delay = parsed["delay"]
                requests.setdefault(parsed["who"].strip(), float(delay) if delay else None)
    return requests


def continue_characters(answer: str) -> list[str]:
    """The characters a plan answer asks to keep polling, in order, deduplicated.

    Read from `continue: <who>[, <who>...]` lines (see `_CONTINUE_LINE`);
    `process_event` gives each one its next check-in through
    `schedule_next_check_in`, so the answer needn't write that event itself.

    Components
    ----------
    - how: How does a plan answer ask to keep a character polling?
    - how_parent: story_sim_core_check_ins
    """
    return list(continue_requests(answer))


def check_in_timing(registrar: Registrar, alias: str) -> dict:
    """What code scheduled for check-in `alias`: who, start_time, duration.

    Read back from `alias`'s fully timed event row, for
    `advance_simulation`'s `scheduled_check_ins` result field.

    Components
    ----------
    - how: How is the host told what times code drew?
    - how_parent: story_sim_core_check_ins
    """
    if held := _held_rows(registrar, "event").get(alias):
        return {"alias": alias, "who": _CHECK_IN_ALIAS.match(alias)["who"], **held}
    df = registrar.view_current(["event.start_time", "event.duration"], alias).to_pandas()
    row = df.dropna(subset=["event.start_time", "event.duration"]).iloc[-1]
    return {
        "alias": alias,
        "who": _CHECK_IN_ALIAS.match(alias)["who"],
        "start_time": float(row["event.start_time"]),
        "duration": float(row["event.duration"]),
    }


@timed("step")
def schedule_untimed_check_ins(registrar: Registrar, now: float) -> list[str]:
    """Fill in timing for every check-in event the plan step left untimed.

    A plan answer that keeps a character polling ("continue polling")
    creates `<who>_check_in_<n>` with its description and involved_entity
    but no `event` row (or one missing start_time and/or duration); this
    gives each such non-terminal check-in whatever it lacks through
    `schedule_next_check_in` -- start_time `now`, a drawn duration --
    keeping any time the answer did give. Check-ins already fully timed
    are left alone, so explicit plan timing always wins. Returns the
    aliases it scheduled, in alias order.

    Components
    ----------
    - how: How does a plan answer get its polls timed without saying when?
    - how_parent: story_sim_core_check_ins
    """
    events = registrar.safe_view_current(["event.start_time", "event.duration"]).to_pandas()
    timed = set(events.dropna(subset=["event.start_time", "event.duration"])["entity_id.display_alias"]) if not events.empty else set()
    states = registrar.safe_view_current("event_state.value").to_pandas()
    terminal = (
        set(states[states["event_state.value"].isin(_TERMINAL_EVENT_STATES)]["entity_id.display_alias"])
        if not states.empty else set()
    )
    scheduled = []
    for alias in sorted(_event_aliases(registrar) - timed - terminal):
        match = _CHECK_IN_ALIAS.match(alias)
        if match is None:
            continue
        given = events[events["entity_id.display_alias"] == alias] if not events.empty else events
        start = given["event.start_time"].dropna()
        dur = given["event.duration"].dropna()
        schedule_next_check_in(
            registrar, match["who"], now, alias=alias,
            start_time=float(start.iloc[0]) if len(start) else None,
            duration=float(dur.iloc[0]) if len(dur) else None,
        )
        scheduled.append(alias)
    return scheduled


def drop_sat_out_check_ins(registrar: Registrar, alias: str) -> bool:
    """If `alias` is a check-in of someone sitting out, interrupt it and every other such one; True if so.

    A character whom nobody plays (`played_by: nobody`) takes no turns, so
    their waiting check-ins are taken off the schedule, all at once and
    without moving the clock.

    Components
    ----------
    - how: How does someone sitting out stop holding up everybody else's turns?
    - how_parent: story_sim_core_check_ins
    """
    out = character.sitting_out(registrar)
    match = _CHECK_IN_ALIAS.match(alias)
    if match is None or match["who"] not in out:
        return False
    states = {r["alias"]: r for r in character._rows(registrar, "event_state")}
    now = _next_time_stamp(registrar)
    # No earlier than the state each one has: an older row would leave it waiting, and the loop popping it forever.
    waiting = {
        a: [{"event_state": {"value": "interrupted", "time": max(now, float(states.get(a, {}).get("time") or 0.0))}}]
        for a in sorted(_event_aliases(registrar))
        if (m := _CHECK_IN_ALIAS.match(a)) and m["who"] in out and states.get(a, {}).get("value") not in _TERMINAL_EVENT_STATES
    }
    _update_and_export(registrar, yaml.safe_dump(waiting, sort_keys=False), time=now)
    flush_writes(registrar)
    return True


@timed("step")
def schedule_news_check_ins(registrar: Registrar, session, now: float, current: str | None = None) -> list[str]:
    """Give each model-driven god something new has reached a check-in at `now`.

    Something new (`character.news`, `now` itself included: speech heard,
    a contact, someone coming into or leaving sight, an event involving it
    ending) since its last choice gets it a wake check-in starting `now`
    with a drawn reaction time -- so a god mid-walk can change course --
    unless it already has a pending check-in due by then (other than
    `current`, the event being processed; past-due ones don't count). Its
    rows are stamped `now`, the instant the input arrived, not the world
    clock (which can already be further on). A line recorded with
    a start a little later than `now` gives each god it will wake a check-in
    starting then, unless one is due just after.
    Players are left out: their check-ins
    always pause and come only from continue lines. A god with no
    check_in_attention row has never chosen: anything new since its last
    check-in reaches it.

    Components
    ----------
    - how: How does something new reach an idle or busy god?
    - how_parent: story_sim_core_check_ins
    """
    events = registrar.safe_view_current(["event.start_time", "event.duration"]).to_pandas()
    states = registrar.safe_view_current("event_state.value").to_pandas()
    terminal = (
        set(states[states["event_state.value"].isin(_TERMINAL_EVENT_STATES)]["entity_id.display_alias"])
        if not states.empty else set()
    )
    pending_ends: dict[str, list[float]] = {}
    if not events.empty:
        for row in events.dropna(subset=["event.start_time", "event.duration"]).to_dict("records"):
            alias = row["entity_id.display_alias"]
            if alias not in terminal and alias != current and (m := _CHECK_IN_ALIAS.match(alias)):
                pending_ends.setdefault(m["who"], []).append(row["event.start_time"] + row["event.duration"])
    for alias, row in _held_rows(registrar, "event").items():
        if m := _CHECK_IN_ALIAS.match(alias):
            pending_ends.setdefault(m["who"], []).append(row["start_time"] + row["duration"])
    created = []
    said = character._spoken_rows(registrar)
    for who in character.model_characters(session, registrar):
        if registrar.get_entity_id(who) is None or character._object_type(registrar, who) == "player":
            continue
        hi = registrar.safe_view_current("check_in_interval.max", who).to_scalar()
        due_by = now + (DEFAULT_CHECK_IN_INTERVAL[1] if hi is None else float(hi))
        reaction, pending = due_by - now, pending_ends.get(who, [])
        if not any(now - 1e-9 <= end <= due_by + 1e-9 for end in pending):
            found = character.news(registrar, who, now, inclusive=True, first=False, said=said)
            if found:
                created.append(schedule_next_check_in(
                    registrar, who, now, wake=True, stamp=now,
                    woken_by_speech=character._speech_only(registrar, "", found),
                ))
        heard = character.next_heard(registrar, who, now, said)
        if heard is not None and not any(heard < end <= heard + reaction + 1e-9 for end in pending):
            created.append(schedule_next_check_in(registrar, who, heard, stamp=now))
    return created


# Session state (which Registrar/save_dir a session is talking to) plus
# view_registry/view_entity/update_registry/consolidate_review and the write
# log's view_write_log/retract/rewind themselves.
# Each export of a save also rebuilds the world viewer page when
# STORY_SIM_VIEWER_OUT is set (see story_simulator/world_viewer_refresh.py).
registrar_sessions = ViewerRefreshingSessions(
    time_provider=_next_time_stamp,
    export_dirname=WORLD_DIRNAME,
    export_history_dirname=WORLD_HISTORY_DIRNAME,
    open_tool_name="start_world",
)


# Writes the event loop is holding back, by registrar: rows by alias, and their one time stamp.
_held: dict[int, tuple[dict[str, list[dict]], float | None]] = {}
_holding: set[int] = set()


@contextmanager
def held_writes(registrar: Registrar):
    """Gather the loop's own writes made inside into as few registry updates as possible.

    An update costs over a second however few rows it carries (emc2p
    loads and checks its whole schema each time). Each row keeps the time
    stamp it would have had alone; `flush_writes` sends what is held, and
    so does leaving, an error included. What the loop reads is kept meanwhile too,
    until the next write (`TimedRegistrar.row_cache`).

    Components
    ----------
    - how: How does one step need only one registry write?
    - how_parent: story_sim_core_saves
    """
    _holding.add(id(registrar))
    if isinstance(registrar, TimedRegistrar):
        registrar.row_cache = {}
    try:
        yield
    finally:
        _holding.discard(id(registrar))
        if isinstance(registrar, TimedRegistrar):
            registrar.row_cache = None
        flush_writes(registrar)


def flush_writes(registrar: Registrar) -> None:
    """Send the writes `held_writes` is holding for `registrar`, if any.

    Called before anything reads what they say.

    Components
    ----------
    - how: How does one step need only one registry write?
    - how_parent: story_simulator.core.held_writes
    """
    rows, stamp = _held.pop(id(registrar), ({}, None))
    if rows:
        registrar.update(yaml_strings={SOURCE_KEY: yaml.safe_dump(rows, sort_keys=False)}, time=stamp)
        registrar_sessions.export_registrar(registrar)


def _stamped(registrar: Registrar, component: str, fields: Any, time: float | None) -> Any:
    """`fields` of a `component` row with `time` in its time field, if that type has one and it isn't given.

    What an update's own time stamp does to a row, done beforehand, so
    rows of different moments can share an update.

    Components
    ----------
    - how: How does one step need only one registry write?
    - how_parent: story_simulator.core.held_writes
    """
    field = registrar.registry._time_dimension_field(component)
    if time is None or field is None:
        return fields
    given = fields if isinstance(fields, dict) else {"value": fields}
    return given if given.get(field) is not None else {**given, field: time}


def _held_rows(registrar: Registrar, component: str) -> dict[str, Any]:
    """The `component` rows now held back for `registrar`, by alias.

    Components
    ----------
    - how: How does the loop see a row of its own that isn't stored yet?
    - how_parent: story_simulator.core.held_writes
    """
    rows, _ = _held.get(id(registrar), ({}, None))
    return {alias: c[component] for alias, found in rows.items() for c in found if component in c}


def _update_and_export(registrar: Registrar, yaml_text: str, time: float | None = None) -> None:
    """Merge `yaml_text` (under SOURCE_KEY) and re-export the save, as update_registry does.

    Every registry write the event loop makes itself goes through here, so
    the save's world/ and world_history/ never lag Postgres (they did for
    plan-step check-ins, which a restore from the export then lost).
    Inside `held_writes` it waits there. If what is held already sets the
    same component of the same entity, that is sent first, so each row is
    stored just as it would be alone.

    Components
    ----------
    - how: How does a code-side registry write stay in the exported save?
    - how_parent: story_sim_core_saves
    """
    if id(registrar) not in _holding:
        registrar.update(yaml_strings={SOURCE_KEY: yaml_text}, time=time)
        registrar_sessions.export_registrar(registrar)
        return
    new = yaml.safe_load(yaml_text)
    rows, _ = _held.get(id(registrar), ({}, None))
    if any(set(a) & set(b) for alias, found in new.items() for a in found for b in rows.get(alias, [])):
        flush_writes(registrar)
        rows = {}
    for alias, found in new.items():
        rows.setdefault(alias, []).extend({c: _stamped(registrar, c, fields, time) for c, fields in row.items()} for row in found)
    _held[id(registrar)] = rows, time


def _yaml_files(directory: Path) -> list[Path]:
    """All *.yaml/*.yml files under `directory`, recursed into, sorted for determinism.

    Components
    ----------
    - how: How are a save's YAML sources found?
    - how_parent: story_sim_core_save_sources
    """
    return sorted(f for pattern in ("*.yaml", "*.yml") for f in directory.rglob(pattern))


def _seed_save_dir(save_dir: Path, scenario_dir: Path) -> None:
    """Copy a starting scenario's save data into a brand-new, still-empty save_dir.

    Components
    ----------
    - how: How does a new save get starting data?
    - how_parent: story_sim_core_saves
    """
    if save_dir.resolve() == scenario_dir.resolve():
        return
    if any(save_dir.iterdir()):
        return
    # The scenario's own timings are not this save's.
    shutil.copytree(scenario_dir, save_dir, dirs_exist_ok=True, ignore=shutil.ignore_patterns(debug_log.LOG_FILENAME))


# Postgres dev-convenience bootstrap -- the one Postgres-specific corner of
# this module; everything else stays backend-agnostic via `ibis.connect`.


def _is_local_dsn(dsn: str) -> bool:
    """True if `dsn` points at this machine, where auto-starting a server is safe.

    Components
    ----------
    - how: How is auto-starting Postgres judged safe or not?
    - how_parent: story_sim_core_local_postgres
    """
    return urllib.parse.urlparse(dsn).hostname in ("localhost", "127.0.0.1", "::1", None)


def _can_connect(dsn: str) -> str | None:
    """Try connecting to `dsn`; return None on success or the error text on failure.

    Components
    ----------
    - how: How is reachability checked?
    - how_parent: story_sim_core_database
    """
    try:
        with psycopg.connect(dsn, connect_timeout=3):
            return None
    except psycopg.OperationalError as exc:
        return str(exc)


def _start_local_postgres() -> None:
    """Best-effort start of a local `postgresql` service, for dev convenience.

    Only ever called on a localhost DSN that just failed with a
    connection-refused error (see `_ensure_postgres_running`) -- never
    manages a remote server. Tries whichever service-control command this
    install actually has; silently no-ops if neither is found; either way,
    the caller's own follow-up connection attempt is what determines success.

    Components
    ----------
    - how: How is a stopped local database brought up?
    - how_parent: story_sim_core_local_postgres
    """
    for cmd in (["service", "postgresql", "start"], ["pg_ctlcluster", "16", "main", "start"]):
        if shutil.which(cmd[0]) is None:
            continue
        try:
            subprocess.run(cmd, check=True, capture_output=True, timeout=30)
            return
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            continue


def _ensure_default_dev_password() -> None:
    """Set the local `postgres` role's password to match the documented default DSN.

    Only reached from `_ensure_postgres_running` after *this call* just
    started a previously-unreachable local server and it's rejecting the
    default DSN's password -- i.e. a brand-new cluster whose `postgres` role
    has no password set yet, not a pre-existing, deliberately configured
    server. Runs the ALTER as the `postgres` OS/DB user over the Unix
    socket (peer-authenticated, so no password needed for this step itself),
    the same way a human operator would from the shell.

    Components
    ----------
    - how: How does a fresh local install accept the default DSN?
    - how_parent: story_sim_core_local_postgres
    """
    alter_sql = "ALTER USER postgres WITH PASSWORD 'postgres';"
    for cmd in (
        ["sudo", "-u", "postgres", "psql", "-c", alter_sql],
        ["su", "postgres", "-c", f"psql -c \"{alter_sql}\""],
    ):
        if shutil.which(cmd[0]) is None:
            continue
        try:
            subprocess.run(cmd, check=True, capture_output=True, timeout=15)
            return
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            continue


def _ensure_postgres_running() -> None:
    """Make sure the registry database is reachable, starting a local one if not.

    Dev convenience only: intervenes solely for a localhost DSN whose server
    isn't listening at all (connection refused), which is the "nobody has
    started Postgres in this environment yet" case. Any other failure --
    including a *reachable* server rejecting these credentials, which could
    mean a deliberately different local password -- is left to surface via
    `_ensure_postgres_schema`'s own connection attempt rather than papered
    over here.

    Components
    ----------
    - how: How is a reachable database guaranteed?
    - how_parent: story_sim_core_database
    """
    __iacs__ = {"solution of": "story_simulator_mission.dev_db_bootstrap"}
    dsn = resolve_database_dsn()
    if not _is_local_dsn(dsn):
        return

    error = _can_connect(dsn)
    if error is None or "refused" not in error:
        return

    _start_local_postgres()
    for _ in range(10):
        time.sleep(1)
        error = _can_connect(dsn)
        if error is None:
            return
        if "password authentication failed" in error:
            _ensure_default_dev_password()
            if _can_connect(dsn) is None:
                return
            break
    # Give up quietly; _ensure_postgres_schema's own connect will raise a
    # clear error if the server still isn't usable.


def _ensure_postgres_schema(save_dir: Path) -> None:
    """Create `save_dir`'s registry schema if it doesn't exist yet.

    `CREATE SCHEMA` is a one-off admin statement against the database, not
    registry data, so it's a plain psycopg connection rather than something
    routed through `Registrar`/`ibis`. Has to run before `Registrar.load`
    ever connects with that schema name: an unknown schema in a
    connection's search_path fails silently rather than erroring (see
    `config.registry_url`).

    Components
    ----------
    - how: How does a brand-new save get a namespace?
    - how_parent: story_sim_core_database
    """
    schema = registry_schema_name(save_dir)
    with psycopg.connect(resolve_database_dsn(), autocommit=True) as con:
        con.execute(
            psycopg.sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(
                psycopg.sql.Identifier(schema)
            )
        )


# Turn resolution


@timed("step")
async def resolve_event(
    alias: str, replay: TurnReplay, end_time: float, session, choice: str | None = None
) -> str:
    """Resolve box: ask a responder to interpret `alias` now that its
    end_time has been reached, and hand back whatever it says, for narration.
    Plan events comes next.

    The responder is expected to record everything itself via
    update_registry -- this event's own `outcome`, this event's own
    `event_state` transition (complete or interrupted), and whatever it
    changes about the entities it involves (see involved_entity) -- the
    same direct tool-calling pattern it already uses for every other
    write. The prompt spells out that last part explicitly (write changes
    onto the affected entity itself, not just described in this event's
    own outcome text): a weak model otherwise narrates an involved
    entity's new state inside the event's outcome without a separate
    update_registry write for that entity, leaving nothing for a caller
    reading that entity directly to find. This function's only job is to
    ask and hand back the answer; persisting is entirely the responder's
    own, not a return value this code applies on its behalf (see
    `plan_events`, and `process_event`'s own docstring for why there's no
    separate mechanical "update" step).

    Doesn't tell the responder which component type to write: this prompt
    is generic across every scenario, and not every event's consequence is
    a change of position, so hardcoding one component here would bias every
    scenario toward it. Points at `view_entity` on the component type's own
    name instead (its field descriptions carry the conventions, e.g.
    `position`'s axes): a model resolving its first-ever write to an
    unfamiliar component type otherwise doesn't think to look up that
    component type's own schema, and improvises a reasonable-but-inconsistent
    phrasing instead. Speech is the one type it names: a line said is
    otherwise only quoted in outcome prose, where nothing can read it back
    reliably (who said it, when, what was heard), so each line is a
    `speech` row on its speaker, written when it starts.

    `end_time` (the same value `process_event` just fed to `advance_clock`
    -- `alias`'s own start_time + duration, plain arithmetic, not left for
    the responder to infer) is stated explicitly in the prompt: a weak
    model otherwise sometimes reads a due-style ("X is due") framing
    against start_time alone (i.e. when the trip *starts*) rather than
    start_time + duration (when it actually *arrives*), misjudging which
    other events have already resolved by that point -- part of why this
    uses "end_time" rather than "due" throughout, not just here.

    The prompt also states outright that nothing with an earlier end_time
    is still unresolved -- `pop_event`'s own sort guarantees this is the
    earliest-end_time event still pending, so nothing else has resolved
    yet either. Without this stated explicitly, a weak model sometimes
    assumes a *different*, not-yet-resolved entity's event has already
    happened -- reasoning from that other event's start_time or its row's
    position in a table instead of checking its actual `event_state` --
    and writes a wrong outcome for `alias` on top of that wrong
    assumption (e.g. deciding a shared resource a different car "already
    took" is unavailable, when that other car's own trip hasn't resolved
    at all). Deliberately points at checking `event_state` itself
    (already the one place this loop records whether an event is done)
    rather than adding a second, redundant field elsewhere for the same
    fact.

    Never responder="human": no player is ever behind an event here
    (there's no character concept to branch on -- that module is
    shelved). Between
    "host" and "subagent" -- see `story_simulator.resolve`'s module
    docstring for what "subagent" buys -- `config.event_responder()`
    decides, defaulting to "host" so nothing changes unless a deployment
    opts in via STORY_SIM_RESPONDER.

    `choice`, when given, is the check-in character's own choice (see
    `character.choose`), appended for the responder to carry out as given.

    Components
    ----------
    - how: How is an event's outcome decided?
    - how_parent: story_simulator.core.process_event
    """
    chosen = ""
    if choice is not None:
        who = _CHECK_IN_ALIAS.match(alias)["who"]
        chosen = (
            f" {who} decided their own choice for this check-in themselves; carry it out as "
            f"given (you decide only what comes of it in the world, not a different choice): "
            f"{choice}"
        )
    request = JudgmentRequest(
        prompt=(
            f"{alias}'s end_time (world time {end_time:g}) has been "
            f"reached. Nothing else with an earlier end_time is still "
            f"unresolved -- if another entity's own event hasn't reached "
            f"event_state: complete yet (check via view_entity/"
            f"view_registry, not assumed from its start_time or where it "
            f"appears in a table), treat it as not having happened yet. "
            f"Look up whatever you need (view_entity/"
            f"view_registry, including its involved_entity links) to "
            f"work out what happens, then record it: {alias}'s own "
            f"outcome, {alias}'s own event_state "
            f"(complete if this fully resolves it, interrupted if "
            f"something cuts it short), and anything it changes about the "
            f"entities it involves -- write those changes directly onto "
            f"each affected entity itself, using whichever component type "
            f"actually fits (view_entity on the component type's own name, "
            f"e.g. view_entity('position'), shows its field descriptions "
            f"if you're unsure which one or how to phrase it), not only "
            f"described in {alias}'s own outcome text -- all via "
            f"update_registry. If anyone speaks (or sends a text-chat "
            f"message), record each line as a `speech` row on its speaker "
            f"when it starts: start_time, text, heard_by, thread, type (its "
            f"duration, the time saying it takes, is filled in for you; hearers "
            f"get it at once, but nobody can start a "
            f"line while still saying another) -- see view_entity('speech'). A whisper (a "
            f"character's line 'whisper <alias>: \"...\"') is a speech row "
            f"with type whisper and heard_by its speaker plus the named "
            f"recipients within 20 m; no one else hears it. A shout (a "
            f"character's line 'shout: \"...\"') is a speech row with "
            f"type shout and heard_by everyone strictly within 100 m."
            f"{chosen}"
        ),
        origin="resolve_event",
    )
    return await replay.resolve(request, responder=event_responder(), session=session)


@timed("step")
async def plan_events(alias: str, replay: TurnReplay, session) -> str:
    """Plan box: ask a responder whether anything new needs to be
    scheduled as a result of `alias` resolving, creating new `event` entities if so.
    Create/time check-ins comes next.

    Always asked, even when nothing ends up being scheduled -- "nothing
    follows from this" is this step's own answer to reach, not a case the
    loop skips based on `alias`'s outcome alone (see `process_event`).

    The prompt tells the responder it can keep a character polling with
    a `continue: <who>` line instead of writing the check-in itself
    (see `continue_characters`), or leave a check-in's timing out:
    `process_event` creates/times those afterward, while explicit times
    still win.

    Components
    ----------
    - how: How do consequences get scheduled?
    - how_parent: story_simulator.core.process_event
    """
    request = JudgmentRequest(
        prompt=(
            f"Given how {alias} just resolved, does anything new need to "
            f"happen as a result? If so, create it now: one or more new "
            f"event entities (their own start_time/duration/event_state/"
            f"involved_entity) via update_registry. Check-ins are made "
            f"for you, and a character needn't be kept polling: code gives "
            f"a god a check-in whenever something new reaches them (speech "
            f"they hear, a contact, someone coming into or leaving sight, "
            f"an event involving them ending). When a character starts an "
            f"action that takes time (e.g. walking somewhere), put a line "
            f"'continue: <character> in <seconds> s' with how long it takes "
            f"-- code then creates its next check-in, "
            f"<character>_check_in_<n+1>, ending then (at the arrival), "
            f"and it is not polled meanwhile. A bare 'continue: <character>' "
            f"(or 'continue: <a>, <b>') gives a check-in after a drawn "
            f"reaction time (default U[0.15, 0.25] s, or the character's "
            f"own check_in_interval). If nothing follows from this, just "
            f"say so -- no new events needed."
        ),
        origin="plan_events",
    )
    return await replay.resolve(request, responder=event_responder(), session=session)


@timed("step")
async def process_event(
    registrar: Registrar, alias: str, replay: TurnReplay, session, scheduled: list[dict] | None = None
) -> tuple[str, str]:
    """Process event box: Advance clock -> Resolve event -> Plan events ->
    Create/time check-ins, then back to Pop event.

    Advance clock is the one exception to "resolve_event/plan_events
    persist everything themselves": `end_time` itself is written here,
    directly, as this world's new `world_clock` value (see
    `WORLD_CLOCK_ALIAS`/`_next_time_stamp`) -- there's no responder
    involved in computing it, so there's no judgment call for a responder
    to persist it through. Otherwise no update-data step: `resolve_event`
    and `plan_events` both write everything else they decide directly via
    update_registry (including `alias`'s own event_state transition), so
    there's nothing left for this function to persist mechanically
    afterward -- unlike the next_due_in mechanism this replaces, which
    needed a code-driven predict/push reschedule step because a plain
    float answer had nothing else able to act on it.

    A check-in first asks its character's own choice (`character.choose`:
    the player pauses for input, a model-driven god answers through one
    tool-less call, but only when something new has reached it or the
    check-in was asked for -- otherwise `character.CARRIES_ON` (or `character.CAPPED`, past the cap on god-speech wakes, noted in its outcome), and the
    check-in completes here with no resolve, no plan and no next check-in),
    handed to resolve; a `continue: <itself>[ in N s]` line in that choice
    asks for its next check-in like one in plan's answer.

    The other code-side writes: once plan has answered, each character
    its answer names on a `continue:` line gets its next check-in
    (`continue_requests` -> `schedule_next_check_in`, ending N s on for
    `in N s`, e.g. at a walk's arrival, and marked wake when asked for by
    the chooser itself or with a delay; names that match no entity are
    skipped), each god something new has reached gets one at once
    (`schedule_news_check_ins`), and any check-in it created without timing
    gets start_time `end_time` and a drawn duration
    (`schedule_untimed_check_ins`) -- a seeded uniform draw, not a
    judgment call, so it needs no responder either. Each check-in code
    scheduled is appended to `scheduled` (when given) as
    `check_in_timing`'s dict, for the host to see.

    Components
    ----------
    - how: How is one event handled end to end?
    - how_parent: story_simulator.core._run_event_loop
    """
    end_time = advance_clock(registrar, alias)
    Span.current().note(world_time=end_time)
    # A resumed turn already set the clock when it began.
    if _next_time_stamp(registrar) != end_time:
        _update_and_export(registrar, yaml.safe_dump({WORLD_CLOCK_ALIAS: [{"world_clock": {"value": end_time}}]}), time=end_time)
    choice = None
    if m := _CHECK_IN_ALIAS.match(alias):
        choice = await character.choose(
            registrar, session, m["who"], alias, end_time, replay,
            write=lambda text: _update_and_export(registrar, text, time=_next_time_stamp(registrar)),
        )
    if choice in (character.CARRIES_ON, character.CAPPED):
        # Nothing new reached this god (or only god speech past the cap): no resolve,
        # no plan, no next check-in on its account.
        why = (
            f"woken only by other gods' speech after {character.MAX_GOD_WAKES_PER_ADVANCE} such "
            "wakes since the last player check-in (the cap), so no model call"
            if choice == character.CAPPED else "nothing new reached them"
        )
        _update_and_export(registrar, yaml.safe_dump({alias: [
            {"event_state": {"value": "complete"}},
            {"outcome": {"value": f"{m['who']} carries on; {why}."}},
        ]}, sort_keys=False), time=_next_time_stamp(registrar))
        resolve_narration, plan_narration = choice, ""
        requests: dict[str, float | None] = {}
        own: dict[str, float | None] = {}
    else:
        if event_responder() == "keyed_subagent":
            flush_writes(registrar)  # its tools read the registry
        resolve_narration = await resolve_event(alias, replay, end_time, session, choice)
        plan_narration = await plan_events(alias, replay, session)
        requests = continue_requests(plan_narration)
        # A chooser may keep only itself polling, and plan's timing for it wins.
        own = {w: d for w, d in continue_requests(choice or "").items() if m and w == m["who"]}
        for who, delay in own.items():
            requests.setdefault(who, delay)
    flush_writes(registrar)
    # Asked for (the chooser's own line, or a long action's end): the model is called there.
    out = character.sitting_out(registrar)
    created = [
        schedule_next_check_in(
            registrar, who, end_time, duration=delay, wake=who in own or delay is not None, arrival=delay is not None,
        )
        for who, delay in requests.items()
        if registrar.get_entity_id(who) is not None and who not in out
    ]
    timed = schedule_untimed_check_ins(registrar, end_time)
    news = schedule_news_check_ins(registrar, session, end_time, current=alias)
    if scheduled is not None:
        scheduled.extend(check_in_timing(registrar, a) for a in [*created, *timed, *news])
    return resolve_narration, plan_narration


# Which pause a NeedsExternalInput is, from its request's origin.
_STEP_BY_ORIGIN = {"choose_action": "choose", "resolve_event": "resolve", "plan_events": "plan"}


async def _run_event_loop(
    registrar: Registrar,
    session,
    *,
    resume_alias: str | None = None,
    replay: TurnReplay | None = None,
    scheduled: list[dict] | None = None,
    stop_before=None,
) -> tuple[str | None, TurnReplay | None, str, str | None, bool, str | None]:
    """The Event-driven simulation subgraph itself: Pop event -> Valid? ->
    Process event, looping until it pauses or the queue empties.

    Process event itself advances the clock first, then asks two
    separate responder calls -- resolve, then plan. Loops until either a
    NeedsExternalInput pauses it (returned to the caller, not raised
    further) or the queue empties.

    One `process_event` call is one full event's worth of work, but not
    necessarily one pause: resolve's own judgment call and plan's own
    judgment call are two separate entries in the same `TurnReplay`
    (see that class's own docstring -- "a single turn can hit more than
    one judgment call before it's done"), so a fresh event typically
    pauses twice in a row (once to resolve, once to plan) before this
    loop ever reaches the bottom and pops the next one -- both under the
    same `resume_token` until the second answer lands, at which point
    `process_event` returns normally and the loop moves on.

    `resume_alias`/`replay` re-enter the loop for a specific turn already
    in progress (what `advance_simulation` is resuming, decoded from its
    `resume_token`) instead of popping fresh -- `replay`'s answers-so-far
    mean everything up to the newest still-unanswered judgment call
    replays from cache, and if that call now completes, execution falls
    straight through into the ordinary loop below for whatever's next,
    rather than returning immediately. There's a single `process_event`
    call site, not one per branch: `alias` starts as `resume_alias`
    (possibly None) and the loop only pops/validates a fresh one when
    `alias` is still None, so a resumed turn skips straight to processing
    while a fresh one falls through the same two checks first --
    deliberately, so `pop_event`/`is_event_valid` read as happening
    *before* `process_event` in this function's own source order too, not
    just at runtime for the common case.

    Returns (alias, replay, prompt, responder, is_checkpoint): `alias`/
    `replay`/`responder` are None only when the queue is empty (nothing
    left to stash); otherwise `alias`/`replay` are exactly what
    `advance_simulation` needs to encode into a `resume_token` for
    resuming this same pause point, and `responder` ("host" or "subagent",
    never "human" -- see `resolve_event`) says who it's asking.
    `is_checkpoint` passes through `NeedsExternalInput.is_checkpoint`
    (False when the queue emptied) -- see that attribute's docstring.
    `step` is "resolve" or "plan" -- which of `process_event`'s two calls
    paused (from `NeedsExternalInput.origin`) -- or None when the queue
    emptied. `scheduled` collects every check-in code scheduled across
    the whole call (see `process_event`).

    `stop_before` (`advance_until`'s condition), when given, is called
    with each freshly popped alias (None if the queue emptied) before it
    is processed; if it returns True the loop stops there, returning
    that alias, no replay, and step "reached". A resumed turn is never
    checked: an event already under way always finishes first.

    Components
    ----------
    - how: How does the loop keep going?
    - how_parent: story_sim_core_simulation
    - image:
        value: docs/how_graph/event_loop.svg
        alt: >-
          Flowchart. Pop event leads to Valid?; stale goes back to Pop event, valid goes on to Process event,
          which goes back to Pop event. Process event zooms into Advance clock, Resolve event, Plan events and
          Create/time check-ins, in that order.
        caption: Drawn from the diagram in docs/architecture.md by scripts/render_mermaid.sh.
    """
    if resume_alias is not None:
        assert replay is not None

    # Computed once per call (fresh or resumed), not per event/TurnReplay --
    # applies to the whole advance_simulation invocation, not any one event.
    deadline = time.monotonic() + keyed_subagent_time_budget_seconds()
    if replay is not None:
        replay.deadline = deadline

    alias = resume_alias
    while True:
        if alias is None:
            with Span("step", "pop_event") as span:
                alias = pop_event(registrar)
                if alias in _held_rows(registrar, "event"):
                    flush_writes(registrar)  # its own rows are read next
                span.note(event=alias)
            if alias is not None and drop_sat_out_check_ins(registrar, alias):
                alias = None
                continue
            if stop_before is not None and stop_before(alias):
                reached = f"Condition reached; next event {alias} not started." if alias else "Condition reached."
                return alias, None, reached, None, False, "reached"
            if alias is None:
                return None, None, "Nothing scheduled.", None, False, None
            if not is_event_valid(registrar, alias):
                alias = None
                continue
            replay = TurnReplay(answers=[], deadline=deadline)
        try:
            await process_event(registrar, alias, replay, session, scheduled)
        except NeedsExternalInput as e:
            return alias, replay, e.prompt, e.responder, e.is_checkpoint, _STEP_BY_ORIGIN.get(e.origin)
        # No exception: both resolve and plan answered fully -- reset alias
        # to force a fresh pop next iteration.
        alias = None


@timed("step")
def _save_pending(registrar: Registrar, alias: str, answers: list[str], is_checkpoint: bool = False) -> str:
    """Persist a paused turn's resumption state into the registry, keyed to `alias`.

    Stored in the registry (Postgres), not this process's own memory and
    not encoded into the token round-tripped through the client -- still
    matches this module's own `stateless_client` mandate (see the
    `__iacs__` marker at the top: whichever subprocess/session reopens
    this world can resume identically, the same way every other piece of
    world state already survives a restart), just via the durable store
    this architecture already has for exactly that, rather than a
    `_pending_turns`-style in-memory session dict.

    Avoids a real correctness bug the prior token-encodes-everything
    design had: `answers` accumulates this event's full judgment-call
    text and only grows across checkpoints, so by a later event in a run
    it could be several KB -- a large, opaque, ever-growing blob the
    connected model had to relay back byte-for-byte on every single
    round-trip. A weaker/cheaper driver model mangling one character of
    that on the way back is exactly the failure mode that produced a raw,
    unhandled decode crash (see the fix for that in `_load_pending`
    below, and issue #75). The `resume_token` returned here is now just
    `alias` itself -- a short, already-known-safe identifier the model
    already relays correctly everywhere else in this codebase.

    `is_checkpoint` (False by default) marks a keyed_subagent budget
    check-in pause -- see `NeedsExternalInput.is_checkpoint`.

    Components
    ----------
    - how: How is pause state stored without process memory?
    - how_parent: story_sim_core_host_round_trip
    """
    entity = {alias: [{"pending_resolution": {"answers": json.dumps(answers), "is_checkpoint": is_checkpoint}}]}
    _update_and_export(registrar, yaml.safe_dump(entity, sort_keys=False), time=_next_time_stamp(registrar))
    return alias


def _load_pending(registrar: Registrar, resume_token: str) -> tuple[str, list[str], bool]:
    """Inverse of `_save_pending`: look `resume_token` (a plain alias) up in the registry.

    Raises a clear `ValueError` if nothing was ever recorded for it (a
    tampered/invented resume_token, one from a different world/session, or
    simply a typo) instead of failing deep inside a decode step with
    nothing actionable to react to.

    Components
    ----------
    - how: How is pause state recovered?
    - how_parent: story_sim_core_host_round_trip
    """
    raw_answers = registrar.safe_view_current("pending_resolution.answers", resume_token).to_scalar()
    if raw_answers is None:
        raise ValueError(
            f"resume_token {resume_token!r} is invalid or doesn't match any paused turn in this world -- "
            "call advance_simulation with no arguments to get a fresh prompt for the current event."
        )
    is_checkpoint = bool(registrar.safe_view_current("pending_resolution.is_checkpoint", resume_token).to_scalar())
    return resume_token, json.loads(raw_answers), is_checkpoint


def _resolve_args(
    registrar: Registrar, resume_token: str | None, answer: str | None, then: list[str] | None = None
) -> tuple[str | None, TurnReplay | None]:
    """Shared resume_token/answer validation + decode for `advance_simulation`.

    Components
    ----------
    - how: How are bad resume calls rejected?
    - how_parent: story_sim_core_host_round_trip
    """
    if resume_token is None:
        if answer is not None:
            raise ValueError("answer given without resume_token -- nothing to answer yet.")
        return None, None
    if answer is None:
        raise ValueError("resume_token given without an answer.")
    debug_log.answered(resume_token)
    alias, prior_answers, is_checkpoint = _load_pending(registrar, resume_token)
    if is_checkpoint:
        # `answer` is the check-in's own reply, not game content -- discard
        # it so the interrupted call retries fresh instead of banking it.
        return alias, TurnReplay(answers=prior_answers)
    return alias, TurnReplay(answers=[*prior_answers, answer, *(then or [])])


def _wrap_loop_result(
    registrar: Registrar,
    alias: str | None,
    replay: TurnReplay | None,
    prompt: str,
    responder: str | None,
    is_checkpoint: bool = False,
    step: str | None = None,
    scheduled: list[dict] | None = None,
) -> dict:
    """Shared result shape for `advance_simulation`.

    An input_required result also carries `step` ("resolve" or "plan")
    and `event` (the paused event's alias), so the host needn't parse the
    prompt to tell them apart. Either result carries
    `scheduled_check_ins` -- [{alias, who, start_time, duration}, ...],
    each check-in code scheduled during this call -- only when there is one.

    A loop stopped by `advance_until`'s condition (step "reached") gives
    ``{"status": "reached", "narration": ..., "next_event": <alias or
    None>}`` instead, with nothing saved to resume.

    Components
    ----------
    - how: How does the host get a consistent result shape?
    - how_parent: story_sim_core_host_round_trip
    """
    if step == "reached":
        result = {"status": "reached", "narration": prompt, "next_event": alias}
    elif alias is None:
        result = {"status": "done", "narration": prompt}
    else:
        result = {
            "status": "input_required",
            "step": step,
            "event": alias,
            "prompt": prompt,
            "responder": responder,
            "resume_token": _save_pending(registrar, alias, replay.answers, is_checkpoint),
        }
        debug_log.waiting(f"{responder} (time-budget check-in)" if is_checkpoint else responder, alias, step)
    if scheduled:
        result["scheduled_check_ins"] = scheduled
    return result


# Tool implementations -- `mcp_server.py`'s `@server.tool()` functions unpack
# `Context` into `session` and call these directly.


@timed("call", save_dir=lambda session, save_dir, *_, **__: save_dir)
def start_world(
    session, save_dir: str, scenario_dir: str | None = None, client_trace_path: str | None = None
) -> str:
    """Open a world save for this session, seeding it from `scenario_dir` if it's empty.

    The loose seed *.yaml under scenario_dir is only ever merged into the
    registry the first time this save_dir is opened (a brand-new schema has
    no component types yet) — a resumed save's accumulated state already
    lives in the persisted registry, so reloading the seed YAML again on
    every start_world call would re-merge the same starting entities
    repeatedly. When that seed is the save's own full history, its write
    log (and so its retractions) is taken up with it.

    Args:
        save_dir: Directory holding (or to hold) this world's save data.
        scenario_dir: Starting scenario to seed a brand-new save_dir from
            (an EC directory, e.g. containing scenario.yaml). Defaults to
            story-simulator's plain default world (a player, a door, an
            empty expanse). Ignored if save_dir already has any save data.
        client_trace_path: The connected client's own trace_path (e.g. a
            HeadlessSession's), if it wants keyed_subagent's own judgment
            calls appended to that exact same file instead of a separate
            one of their own -- see unified_trace_interface's
            single_shared_trace_file. Recorded via
            `registrar_sessions.get_trace_path`; omitted or None means
            keyed_subagent gets no trace_path at all (unchanged, prior
            behavior).

    Components
    ----------
    - how: How is a save opened or created?
    - how_parent: story_sim_core_saves
    """
    save_dir_path = Path(save_dir)
    scenario_path = Path(scenario_dir) if scenario_dir else DEFAULT_WORLD_DIR
    save_dir_path.mkdir(parents=True, exist_ok=True)
    _seed_save_dir(save_dir_path, scenario_path)

    _ensure_postgres_running()
    _ensure_postgres_schema(save_dir_path)
    registrar = TimedRegistrar.load(registry_url(save_dir_path))
    if not registrar.registry.component_types:
        # WORLD_HISTORY_DIRNAME and WORLD_DIRNAME are both _export_world_yaml's
        # own output; load exactly one, in that preference order (fullest first).
        history_dir = save_dir_path / WORLD_HISTORY_DIRNAME
        world_dir = save_dir_path / WORLD_DIRNAME
        history = _yaml_files(history_dir) if history_dir.is_dir() else []
        found = (
            history
            or (_yaml_files(world_dir) if world_dir.is_dir() else [])
            or _yaml_files(save_dir_path)
        )
        if found:
            # Merged as one SOURCE_KEY-keyed string, not passed as input_dirs
            # -- see SOURCE_KEY's comment for why every write shares one key.
            seed_text = "\n".join(f.read_text() for f in found)
            registrar.update(
                input_dirs=[str(MANIFEST_DIR)], yaml_strings={SOURCE_KEY: seed_text}
            )
            write_log = save_dir_path / WRITE_LOG_FILENAME
            if history and write_log.is_file():
                registrar.registry.restore_write_log(write_log.read_text())

    # Declares the manifest's own component-type schemas (position, event,
    # ...) regardless of whether this save was fresh, resumed, or already declared.
    registrar.update(input_dirs=[str(MANIFEST_DIR)])

    registrar_sessions.set_registrar(
        session, registrar, export_dir=save_dir_path, client_trace_path=client_trace_path
    )
    return f"World opened at {save_dir_path}. Call view_registry or view_entity to see what's there."


@timed("call", save_dir=lambda session, *_, **__: registrar_sessions.export_dir(session))
async def advance_simulation(
    session, resume_token: str | None = None, answer: str | None = None, then: list[str] | None = None
) -> dict:
    """Fast-forward through any events whose end_time has been reached,
    and pause when a turn needs input story-simulator's own process can't supply.

    The event-driven simulation (see this module's own docstring): world
    state is `event` entities, each ready to resolve once world time
    reaches its own end_time -- start_time + duration
    (manifest/builtins.yaml's event_components) -- not the acting
    entities (a car, a door, ...) themselves, which carry no schedule of
    their own. Every such event goes through two separate
    responder calls in turn -- resolve (what happened) and plan (what, if
    anything, follows from that) -- each via responder="host" or
    "subagent" (see `config.event_responder`); a fresh event typically
    means two pauses in a row, one per call, before the loop reaches the
    next one. No character/NPC concept at all -- that behavior is
    currently shelved (see `docs/architecture.md`), pending a rewrite.

    Call with neither argument to start (or continue after a prior call
    finished with nothing left scheduled). That, and every later call,
    returns either ``{"status": "done", "narration": ...}`` or
    ``{"status": "input_required", "step": "resolve" or "plan", "event":
    <alias>, "prompt": ..., "responder": "host" or "subagent",
    "resume_token": ...}``, plus ``"scheduled_check_ins": [{"alias",
    "who", "start_time", "duration"}, ...]`` whenever code scheduled a
    check-in during the call (see `_wrap_loop_result`). A plan answer can
    keep a character polling with a ``continue: <who>`` line (see
    `continue_characters`). On the latter, decide what happens
    yourself if `responder` is "host", or follow `prompt`'s own instruction
    to delegate to an isolated subagent if it's "subagent" -- either way,
    record whatever you decide yourself via update_registry (there's no
    structured return value this tool applies on your behalf), then call
    again with that exact `resume_token` and your `answer` -- no separate
    tool. `resume_token` is just the paused event's own alias; its actual
    resumption state (the answers given so far) lives in the registry, not
    encoded into the token itself (see `_save_pending`/`_load_pending`) --
    so, same as before, there's no *process* state to lose: this survives
    an MCP disconnect/reconnect between calls, or even a fresh subprocess
    after a restart, the same way every other piece of world state already does.

    Args:
        resume_token: The `resume_token` from this session's last
            `input_required` result, or omitted to start/continue fresh.
        answer: Your answer to that result's `prompt` -- what an event's
            resolution was, or what (if anything) it schedules next,
            recorded via update_registry before you answer. Omit `answer`
            itself along with `resume_token` on a fresh call.
        then: Answers to the same event's following steps, in order, when
            already known (after a resolve answer, the plan one): they
            are taken without pausing for each.

    Components
    ----------
    - how: How does a host start or resume the event loop?
    - how_parent: story_sim_core_simulation
    """
    registrar = registrar_sessions.get_registrar(session)
    with registrar_sessions.one_export(), held_writes(registrar):
        resume_alias, replay = _resolve_args(registrar, resume_token, answer, then)
        scheduled: list[dict] = []
        alias, replay, prompt, responder, is_checkpoint, step = await _run_event_loop(
            registrar, session, resume_alias=resume_alias, replay=replay, scheduled=scheduled
        )
        return _wrap_loop_result(registrar, alias, replay, prompt, responder, is_checkpoint, step, scheduled)


def _involves(registrar: Registrar, alias: str, who: str) -> bool:
    """Does event `alias` have an involved_entity link to `who`?

    Components
    ----------
    - how: How does advance_until tell whose event is next?
    - how_parent: story_simulator.core.until_condition
    """
    df = registrar.safe_view_current("involved_entity.value", alias).to_pandas()
    if df.empty:
        return False
    return bool(df["involved_entity.value"].isin([who, registrar.get_entity_id(who)]).any())


def _is_terminal(registrar: Registrar, alias: str) -> bool:
    """Has event `alias` finished (event_state complete or interrupted)?

    Components
    ----------
    - how: How does advance_until tell a named event has happened?
    - how_parent: story_simulator.core.until_condition
    """
    return registrar.safe_view_current("event_state.value", alias).to_scalar() in _TERMINAL_EVENT_STATES


# Slack for comparing a float end_time (start_time + duration) to a
# boundary: 3.2 + 0.2 is 3.4000000000000004, which would otherwise count as
# after until_time=3.4 and leave an event ending exactly then unplayed.
TIME_TOLERANCE = 1e-9


def until_condition(
    registrar: Registrar,
    until_time: float | None = None,
    until_event: str | None = None,
    until_character: str | None = None,
):
    """`advance_until`'s stop check: a function of the next event's alias
    (None when nothing is scheduled) that says whether to stop before it.

    Exactly one condition must be given:
    - `until_time`: stop before an event whose end_time is after it (by
      more than TIME_TOLERANCE, so float rounding in start_time + duration
      doesn't skip an event ending exactly then), so the clock never
      passes that time;
    - `until_event`: stop once that event has finished (event_state
      complete or interrupted);
    - `until_character`: stop before the next event involving that
      character (involved_entity) -- its next check-in or decision.
    A named event or character must exist. Raises ValueError otherwise.

    Components
    ----------
    - how: How is advance_until's condition checked?
    - how_parent: story_simulator.core.advance_until
    """
    given = [c for c in (until_time, until_event, until_character) if c is not None]
    if len(given) != 1:
        raise ValueError("advance_until needs exactly one of until_time, until_event, until_character.")
    for name in (until_event, until_character):
        if name is not None and registrar.get_entity_id(name) is None:
            raise ValueError(f"advance_until: no entity {name!r} in this world.")
    if until_time is not None:
        return lambda alias: alias is not None and advance_clock(registrar, alias) > until_time + TIME_TOLERANCE
    if until_event is not None:
        return lambda alias: _is_terminal(registrar, until_event)
    return lambda alias: alias is not None and _involves(registrar, alias, until_character)


@timed("call", save_dir=lambda session, *_, **__: registrar_sessions.export_dir(session))
async def advance_until(
    session,
    until_time: float | None = None,
    until_event: str | None = None,
    until_character: str | None = None,
    resume_token: str | None = None,
    answer: str | None = None,
) -> dict:
    """`advance_simulation`, continuing until a condition holds.

    The condition (see `until_condition`) is checked between events, before
    each new one starts, so it never cuts an event short. Any resolve or
    plan step that needs an answer still pauses with the normal
    input_required result; answer it by calling advance_until again with
    the same condition plus `resume_token` and `answer`, exactly as with
    advance_simulation. Once the condition holds the result is
    ``{"status": "reached", "narration": ..., "next_event": <alias or
    None>}``, with the next event left unstarted and the clock unmoved;
    an empty schedule gives the usual "done". With an in-process responder
    (keyed_subagent) nothing pauses, so one call plays every event up to
    the condition.

    Components
    ----------
    - how: How does the host advance until something happens?
    - how_parent: story_sim_core_simulation
    """
    registrar = registrar_sessions.get_registrar(session)
    stop_before = until_condition(registrar, until_time, until_event, until_character)
    with registrar_sessions.one_export(), held_writes(registrar):
        resume_alias, replay = _resolve_args(registrar, resume_token, answer)
        scheduled: list[dict] = []
        alias, replay, prompt, responder, is_checkpoint, step = await _run_event_loop(
            registrar, session, resume_alias=resume_alias, replay=replay, scheduled=scheduled,
            stop_before=stop_before,
        )
        return _wrap_loop_result(registrar, alias, replay, prompt, responder, is_checkpoint, step, scheduled)


def check_collisions(session, alias: str, x: float | None = None, y: float | None = None, z: float | None = None) -> dict:
    """`physics.check_collisions` against this session's open world.

    Components
    ----------
    - how: How are overlaps found in the session's world?
    - how_parent: story_simulator.core.resolve_event
    """
    return physics.check_collisions(registrar_sessions.get_registrar(session), alias, x, y, z)
