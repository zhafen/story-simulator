"""Playing a turn that needs no judgement: a character who only waits, and maybe says something.

Most check-ins change nothing in the world: somebody watches, waits, or
says a line. `play_on` resolves and plans those by rule, one after the
other, and stops at the first that needs the host: anything moving, using
energy or magic, touching or aimed at somebody, whispered or shouted, or
said to the player, and any choice the rule can't read for certain.

Components
----------
- how: How does a turn in which nothing happens get by without the host?
- how_parent: story_sim_ai_judgment
"""

from __future__ import annotations

import math
import re
from typing import NamedTuple

import yaml

from story_simulator import character, core
from story_simulator.debug_log import Span
from story_simulator.speech import spoken

# What only stands by: at least one of these has to be there...
_STILL = re.compile(
    r"\b(wait|waits|waiting|watch|watching|stay|stand|keep|hold|listen|remain|rest|say nothing|look|silent|quiet|still)\b", re.I
)
# ...and none of these: moving, handling, fighting, magic. A word too many only costs a look by the host.
_ACTS = re.compile(
    r"\b(step\w*|walk\w*|mov(?:e|es|ing)|run|runs|running|jump\w*|leap\w*|dash\w*|turn\w*|fac(?:e|ing)|rais\w+|lift\w*|lower\w*"
    r"|swing\w*|strik\w+|hit|hits|punch\w*|kick\w*|throw\w*|toss\w*|push\w*|pull\w*|grab\w*|catch\w*|reach\w*|touch\w*|giv(?:e|es|ing)"
    r"|draw|drawing|cast|casting|charg(?:e|es|ing)|summon\w*|spend\w*|spent|build\w*|freez\w+|teleport\w*|float\w*|magic\w*|energy|joules?"
    r"|aim\w*|guard\w*|block\w*|parr(?:y|ies|ying)|dodg\w+|brac(?:e|es|ing)|crouch\w*|sit|sits|kneel\w*|lie|lying|advanc\w+|approach\w*"
    r"|retreat\w*|back (?:away|up|off)|follow\w*|circl(?:e|es|ing)|shift\w*|tak(?:e|es|ing)|leav(?:e|es|ing)|go|goes|going|come|comes"
    r"|coming|clos(?:e|es|ing) (?:in|on|the)|manifest\w*|appear\w*|vanish\w*|send\w*|pick\w*|drop\w*|plac(?:e|es|ing)|bring\w*"
    r"|attack\w*|fight\w*|ready to|begin\w*|start\w*|rush\w*|slid(?:e|es|ing)|bow|bows|bowing|nod\w*|point (?:at|to)|wave|waves|waving"
    r"|unwind\w*|wind|winding|loosen\w*|snap\w*|whip\w*|pour\w*|hand (?:it|him|her|them|over)|hold (?:him|her|them|onto)"
    r"|fir(?:e|es|ing)|shoot\w*|launch\w*|releas\w+|stab\w*|slash\w*|cut|cuts|cutting|thrust\w*|lung(?:e|es|ing)|press\w*|squeez\w+"
    r"|grip\w*|grasp\w*|beams?|balls?|weapons?|sword|blade|shield\w*|swap\w*|resist\w*|us(?:e|es|ing)|mak(?:e|es|ing)"
    r"|kill\w*|wound\w*|burn\w*|break\w*|put|puts|putting|keep (?:on )?(?!watch|wait|look|listen|still|quiet|silent|my eyes)\w+ing|[1-9][\d.,]*\s*k?J)\b", re.I
)
_QUOTE = re.compile(r'"([^"]+)"|“([^”]+)”')


class Quiet(NamedTuple):
    """A choice that changes nothing: what the character does meanwhile, and the line they send ("" for none).

    Components
    ----------
    - how: How is a choice that needs no judgement told from one that does?
    """

    act: str
    line: str


def read_quiet(choice: str) -> Quiet | None:
    """`choice` as a wait and at most one message; None if it is, or may be, anything more.

    A message is a quote starting a paragraph or following a finished
    sentence. A quote inside a sentence may only mention a word, so it is
    left to the host, as are whispers and shouts.

    Components
    ----------
    - how: How is a choice that needs no judgement told from one that does?
    """
    text = core._CONTINUE_LINE.sub("", choice or "").strip()
    if re.search(r"^\s*(whisper|shout)\b", text, re.I | re.M):
        return None
    quotes = list(_QUOTE.finditer(text))
    if len(quotes) > 1 or (quotes and not re.search(r"(^|[.!?:]\s+|\n\s*)$", text[: quotes[0].start()])):
        return None
    line = next((a or b for a, b in (q.groups() for q in quotes)), "").strip()
    act = " ".join(_QUOTE.sub(" ", text).split())
    if '"' in act or "“" in act or _ACTS.search(act) or (act and not _STILL.search(act)) or not (act or line):
        return None
    return Quiet(act, line)


def quiet_rows(registrar, alias: str, choice: str) -> tuple[dict, str] | None:
    """The rows that settle check-in `alias` when `choice` changes nothing, with a line telling of it; else None.

    The outcome, the state, and the message if there is one: sent when the
    check-in ends, or as soon as its speaker is free. A message meant for
    the player, or for everyone, is left to the host. Waiting check-ins of
    the same character that this choice replaces are interrupted: all of
    them if it asks for its own next one, else all but the newest; none
    while an action of theirs is still running.

    Components
    ----------
    - how: What does the record of a turn in which nothing happens hold?
    """
    if (quiet := read_quiet(choice)) is None:
        return None
    who = core._CHECK_IN_ALIAS.match(alias)["who"]
    ends, types = character._event_ends(registrar), {r["alias"]: r.get("type") for r in character._rows(registrar, "object")}
    now = round(ends[alias][1], 4)
    value, line = f"World {now} s: {who} only waits, in their own words: {quiet.act or '(nothing)'}", quiet.line
    rows: dict[str, list[dict]] = {}
    if line:
        said = character._spoken_rows(registrar)
        free = max([s.end for r, s in said if r["alias"] == who], default=0.0)
        at = now if free <= now else round(free + 1e-3, 4)
        positions = character._positions(registrar)
        near = sorted(
            (a for a, kind in types.items() if kind in character._CHARACTER_TYPES and kind != "enemy" and a in positions
             and who in positions and math.dist(positions[a], positions[who]) <= character.EARSHOT_M),
            key=lambda a: (types[a] != "player", a),
        )
        row = {"start_time": at, "text": line, "heard_by": " ".join(near), "thread": "main", "type": "chat"}
        lines = sorted([(float(r["start_time"]), r) for r, _ in said] + [(at, {"alias": who, **row})], key=lambda x: x[0])
        mine = next(i for i, (_, r) in enumerate(lines) if r["alias"] == who and r["start_time"] == at and r["text"] == line)
        meant_for = character._addressed(registrar, lines, types, positions)[mine]
        if types.get(who) == "enemy" or meant_for is None or any(types.get(a) == "player" for a in meant_for):
            return None
        rows[who] = [{"speech": row}]
        value += (
            f' Says in the main thread (proximity text chat, 20 m): "{line}" Everyone nearby gets it at once.' if at == now
            else f' Still busy with the last message until {free:g} s, so the next goes out then: "{line}"'
        )
    settled = {alias: [{"outcome": {"progress": "complete", "value": value}}, {"event_state": {"value": "complete"}}], **rows}
    for old in _replaced(registrar, who, alias, choice, ends, now):
        settled[old] = [{"event_state": {"value": "interrupted"}}]
    return settled, f"{now} {who}: {quiet.act}" + (f' "{line}"' if line else "")


def _replaced(registrar, who: str, alias: str, choice: str, ends: dict, now: float) -> list[str]:
    """`who`'s other waiting check-ins that `choice`, made at `alias`, makes redundant.

    Components
    ----------
    - how: What does the record of a turn in which nothing happens hold?
    """
    states = {r["alias"]: r.get("value") for r in character._rows(registrar, "event_state")}
    open_ = [a for a in ends if a != alias and states.get(a) not in character._TERMINAL_STATES]
    if any(a.startswith(f"{who}_") and "_check_in_" not in a and ends[a][1] > now for a in open_):
        return []
    waiting = sorted(
        (int(m["index"]), a) for a in open_ if (m := core._CHECK_IN_ALIAS.match(a)) and m["who"] == who
    )
    keep = 0 if who in core.continue_requests(choice) else 1
    return [a for _, a in waiting[: len(waiting) - keep]]


async def play_on(session, result: dict, most: int = 6) -> tuple[dict, list[str]]:
    """Settle quiet turns from `result` (an `advance_simulation` result) on; the result that needs the host, and what was settled.

    At most `most` in a row, so a talk among characters comes back to the
    host now and then. What was settled is told for the host alone.

    Components
    ----------
    - how: How are several turns in which nothing happens played in one go?
    """
    registrar, told = core.registrar_sessions.get_registrar(session), []
    while len(told) < most and result.get("step") == "resolve" and result.get("responder") == "host":
        alias = result["event"]
        match = core._CHECK_IN_ALIAS.match(alias)
        answers = core._load_pending(registrar, alias)[1]
        if match is None or len(answers) != 1 or character._object_type(registrar, match["who"]) == "player":
            break
        if (settled := quiet_rows(registrar, alias, answers[0])) is None:
            break
        with Span("step", "settled_by_rule", save_dir=core.registrar_sessions.export_dir(session), event=alias):  # so the log tells it from the host's
            core.registrar_sessions.update_registry(session, yaml.safe_dump(settled[0], sort_keys=False, allow_unicode=True))
        told.append(settled[1])
        result = await core.advance_simulation(session, alias, "resolved; rows written.", ["Nothing else follows."])
    return result, told
