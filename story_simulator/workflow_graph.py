"""The simulation's workflow as two LangGraph graphs, which are what runs and what is drawn.

`EVENT_LOOP` pops one event after another; its `process_event` node plays
each through `TURN`, the steps of one event. A node only connects a step to
the graph: the step itself is a function of `story_simulator.core` or
`story_simulator.character`. A node with more than one way on writes the
label of the edge to take into the state's `next`.

State is only what one turn needs, and it lives as long as one
`advance_simulation` call: neither graph has a checkpointer. The registry
stays the one durable store. A pause is a `NeedsExternalInput` leaving the
graph, and its answers so far are a `pending_resolution` row
(`core._save_pending`); a resume enters the loop at `process_event`, where
`TurnReplay` gives each answered step its answer again. LangGraph's own
`interrupt()` would need its checkpoints kept somewhere that outlives the
server, and a rewind, which takes rows of the registry back, would leave
those behind. It re-runs the interrupted node from its start as well, so it
would not save the replay either.

Nodes and edge routes are all async: LangGraph runs plain functions in
another thread, where neither the database connection nor the live status
could follow.

Components
----------
- how: How are the steps of a turn joined into something that both runs and can be looked at?
- how_parent: story_sim_core_simulation
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, TypedDict

import yaml
from emc2p.registrar import Registrar
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from story_simulator import character, core
from story_simulator.config import event_responder
from story_simulator.debug_log import Span
from story_simulator.resolve import NeedsExternalInput, TurnReplay

_HOW = re.compile(r"^\s*- how: (.+)$", re.M)


@dataclass
class Run:
    """What the nodes work with that is not state: the open world, and what the caller asked of this call.

    Components
    ----------
    - how: How do the steps reach the open world?
    """

    registrar: Registrar
    session: Any
    # Every check-in code scheduled is added here (None: nobody asks), as `core.check_in_timing` words it.
    scheduled: list[dict] | None = None
    # `advance_until`'s condition, asked of each freshly popped event (None if the queue emptied).
    stop_before: Callable[[str | None], bool] | None = None
    # When an in-process responder must stop answering (`TurnReplay.deadline`).
    deadline: float | None = None


class LoopState(TypedDict, total=False):
    """The event loop's state: the event in hand, its answers so far, and how the loop ended.

    Components
    ----------
    - how: What is remembered from one event to the next?
    """

    alias: str | None
    replay: TurnReplay | None
    next: str
    prompt: str
    step: str | None


class TurnState(TypedDict, total=False):
    """One event's state, from the clock to its last check-in.

    Components
    ----------
    - how: What does one step of an event leave for the next?
    """

    alias: str
    replay: TurnReplay
    next: str
    end_time: float
    who: str | None  # whose check-in it is, if it is one
    choice: str | None
    resolve_narration: str
    plan_narration: str
    requests: dict[str, float | None]  # who a continue line keeps polling, and after how long
    own: dict[str, float | None]  # the chooser's own request, for itself
    created: list[str]  # check-ins scheduled


def _node(graph: StateGraph, label: str, *spans: str):
    """Decorator: add a function to `graph` as the node of its own name.

    Its `label`, the question its docstring answers and the debug-log
    `spans` that belong to it go along as the node's metadata.

    Components
    ----------
    - how: How does a step say once what it is called and what it answers?
    """

    def add(fn):
        """Return `fn`, now a node."""
        graph.add_node(fn.__name__, fn, metadata={"label": label, "how": _HOW.search(fn.__doc__)[1].strip(), "spans": list(spans)})
        return fn

    return add


async def _route(state: dict) -> str:
    """The label of the edge to take.

    Components
    ----------
    - how: How is the way on chosen where there is more than one?
    """
    return state["next"]


_loop = StateGraph(LoopState, context_schema=Run)
_turn = StateGraph(TurnState, context_schema=Run)


@_node(_loop, "Pop event", "pop_event")
async def pop_event(state: LoopState, runtime: Runtime[Run]) -> dict:
    """Take the event that ends soonest; with none left, the loop is over.

    Components
    ----------
    - how: How is the next event found, and an empty schedule noticed?
    - how_parent: story_simulator.core._run_event_loop
    """
    registrar, stop_before = runtime.context.registrar, runtime.context.stop_before
    with Span("step", "pop_event") as span:
        alias = core.pop_event(registrar)
        if alias in core._held_rows(registrar, "event"):
            core.flush_writes(registrar)  # its own rows are read next
        span.note(event=alias)
    if alias is not None:
        return {"alias": alias, "next": "popped"}
    reached = stop_before is not None and stop_before(None)
    return {"alias": None, "next": "queue empty", "step": "reached" if reached else None,
            "prompt": "Condition reached." if reached else "Nothing scheduled."}


@_node(_loop, "Check valid")
async def check_valid(state: LoopState, runtime: Runtime[Run]) -> dict:
    """Pass over an event that can't happen (or a check-in of someone sitting out), and stop before one the caller asked to stop at.

    Components
    ----------
    - how: How is it decided whether a popped event is played?
    - how_parent: story_simulator.core._run_event_loop
    """
    run, alias = runtime.context, state["alias"]
    if core.drop_sat_out_check_ins(run.registrar, alias):
        return {"next": "stale"}
    if run.stop_before is not None and run.stop_before(alias):
        return {"next": "stop here", "step": "reached", "prompt": f"Condition reached; next event {alias} not started."}
    if not core.is_event_valid(run.registrar, alias):
        return {"next": "stale"}
    return {"next": "valid", "replay": TurnReplay(answers=[], deadline=run.deadline)}


@_node(_loop, "Process event", "process_event")
async def process_event(state: LoopState, runtime: Runtime[Run]) -> dict:
    """Play the event through `TURN`. A pause leaves the loop from here, carrying the turn to resume.

    Components
    ----------
    - how: How does the loop hand over one event, and learn that a pause is needed?
    - how_parent: story_simulator.core._run_event_loop
    """
    run = runtime.context
    try:
        await core.process_event(run.registrar, state["alias"], state["replay"], run.session, run.scheduled)
    except NeedsExternalInput as pause:
        pause.turn = state["alias"], state["replay"]
        raise
    return {}


@_node(_turn, "Advance clock", "process_event")
async def advance_clock(state: TurnState, runtime: Runtime[Run]) -> dict:
    """The event's end becomes "now". A resumed turn already set the clock when it began.

    Components
    ----------
    - how: How does the world's time reach the event being played?
    - how_parent: story_simulator.core.process_event
    """
    registrar, alias = runtime.context.registrar, state["alias"]
    end_time = core.advance_clock(registrar, alias)
    Span.current().note(world_time=end_time)
    if core._next_time_stamp(registrar) != end_time:
        core._update_and_export(
            registrar, yaml.safe_dump({core.WORLD_CLOCK_ALIAS: [{"world_clock": {"value": end_time}}]}), time=end_time)
    check_in = core._CHECK_IN_ALIAS.match(alias)
    return {"end_time": end_time, "who": check_in and check_in["who"], "choice": None, "next": "check-in" if check_in else "other"}


@_node(_turn, "Choose", "choose")
async def choose(state: TurnState, runtime: Runtime[Run]) -> dict:
    """Ask the character whose check-in it is, unless nothing new has reached them (`character.choose`).

    Components
    ----------
    - how: How does the character whose check-in it is get to decide?
    - how_parent: story_simulator.core.process_event
    """
    run = runtime.context
    choice = await character.choose(
        run.registrar, run.session, state["who"], state["alias"], state["end_time"], state["replay"],
        write=lambda text: core._update_and_export(run.registrar, text, time=core._next_time_stamp(run.registrar)),
    )
    return {"choice": choice, "next": "nothing new" if choice in (character.CARRIES_ON, character.CAPPED) else "chosen"}


@_node(_turn, "Carry on")
async def carry_on(state: TurnState, runtime: Runtime[Run]) -> dict:
    """Complete a check-in at which nothing new (or only god speech past the cap) reached its god: no resolve, no plan, no next check-in on its account.

    Components
    ----------
    - how: What happens at a check-in when nothing new has reached the character?
    - how_parent: story_simulator.core.process_event
    """
    registrar, choice = runtime.context.registrar, state["choice"]
    why = (
        f"woken only by other gods' speech after {character.MAX_GOD_WAKES_PER_ADVANCE} such "
        "wakes since the last player check-in (the cap), so no model call"
        if choice == character.CAPPED else "nothing new reached them"
    )
    core._update_and_export(registrar, yaml.safe_dump({state["alias"]: [
        {"event_state": {"value": "complete"}},
        {"outcome": {"value": f"{state['who']} carries on; {why}."}},
    ]}, sort_keys=False), time=core._next_time_stamp(registrar))
    return {"resolve_narration": choice, "plan_narration": "", "requests": {}, "own": {}}


@_node(_turn, "Resolve", "resolve_event")
async def resolve_event(state: TurnState, runtime: Runtime[Run]) -> dict:
    """Ask what happened (`core.resolve_event`).

    Components
    ----------
    - how: How does it get settled what came of the event?
    - how_parent: story_simulator.core.process_event
    """
    run = runtime.context
    if event_responder() == "keyed_subagent":
        core.flush_writes(run.registrar)  # its tools read the registry
    return {"resolve_narration": await core.resolve_event(
        state["alias"], state["replay"], state["end_time"], run.session, state["choice"])}


@_node(_turn, "Plan", "plan_events")
async def plan_events(state: TurnState, runtime: Runtime[Run]) -> dict:
    """Ask what follows (`core.plan_events`), and read who is to check in again from the answer and the choice.

    Components
    ----------
    - how: How does it get settled what follows, and who checks in again?
    - how_parent: story_simulator.core.process_event
    """
    narration = await core.plan_events(state["alias"], state["replay"], runtime.context.session)
    requests = core.continue_requests(narration)
    # A chooser may keep only itself polling, and plan's timing for it wins.
    own = {w: d for w, d in core.continue_requests(state["choice"] or "").items() if w == state["who"]}
    for who, delay in own.items():
        requests.setdefault(who, delay)
    return {"plan_narration": narration, "requests": requests, "own": own}


@_node(_turn, "Write", "update", "_export_registry")
async def write_rows(state: TurnState, runtime: Runtime[Run]) -> dict:
    """Send the rows held back so far, before scheduling reads what they say.

    What scheduling writes is held in turn, and goes out with the next
    event's rows or when the call ends (`core.held_writes`).

    Components
    ----------
    - how: When do the rows of a turn reach the registry?
    - how_parent: story_simulator.core.process_event
    """
    core.flush_writes(runtime.context.registrar)
    return {}


@_node(_turn, "Schedule check-ins asked for", "schedule_next_check_in")
async def schedule_asked(state: TurnState, runtime: Runtime[Run]) -> dict:
    """Give everyone a continue line names a next check-in; names of no entity, or of someone sitting out, are skipped.

    One the chooser asked for itself, or with a delay (a long action's
    end), is marked wake: the model is called there.

    Components
    ----------
    - how: How does a character that asked for another turn get one?
    - how_parent: story_simulator.core.process_event
    """
    registrar, own = runtime.context.registrar, state["own"]
    out = character.sitting_out(registrar)
    return {"created": [
        core.schedule_next_check_in(
            registrar, who, state["end_time"], duration=delay, wake=who in own or delay is not None, arrival=delay is not None,
        )
        for who, delay in state["requests"].items()
        if registrar.get_entity_id(who) is not None and who not in out
    ]}


@_node(_turn, "Schedule untimed check-ins", "schedule_untimed_check_ins")
async def schedule_untimed(state: TurnState, runtime: Runtime[Run]) -> dict:
    """Time the check-ins an answer wrote without saying when (`core.schedule_untimed_check_ins`).

    Components
    ----------
    - how: How does a check-in written by hand without a time get one?
    - how_parent: story_simulator.core.process_event
    """
    return {"created": state["created"] + core.schedule_untimed_check_ins(runtime.context.registrar, state["end_time"])}


@_node(_turn, "Schedule those woken by news", "schedule_news_check_ins")
async def schedule_news(state: TurnState, runtime: Runtime[Run]) -> dict:
    """Give each god something new has reached a check-in (`core.schedule_news_check_ins`).

    Components
    ----------
    - how: How do the gods hear of what just happened?
    - how_parent: story_simulator.core.process_event
    """
    run = runtime.context
    return {"created": state["created"] + core.schedule_news_check_ins(
        run.registrar, run.session, state["end_time"], current=state["alias"])}


_loop.add_conditional_edges(START, _route, {"fresh": "pop_event", "resumed": "process_event"})
_loop.add_conditional_edges("pop_event", _route, {"popped": "check_valid", "queue empty": END})
_loop.add_conditional_edges("check_valid", _route, {"valid": "process_event", "stale": "pop_event", "stop here": END})
_loop.add_edge("process_event", "pop_event")
EVENT_LOOP = _loop.compile(name="event_loop")

_turn.add_edge(START, "advance_clock")
_turn.add_conditional_edges("advance_clock", _route, {"check-in": "choose", "other": "resolve_event"})
_turn.add_conditional_edges("choose", _route, {"nothing new": "carry_on", "chosen": "resolve_event"})
_turn.add_edge("carry_on", "write_rows")
_turn.add_edge("resolve_event", "plan_events")
_turn.add_edge("plan_events", "write_rows")
_turn.add_edge("write_rows", "schedule_asked")
_turn.add_edge("schedule_asked", "schedule_untimed")
_turn.add_edge("schedule_untimed", "schedule_news")
_turn.add_edge("schedule_news", END)
TURN = _turn.compile(name="process_event")


def graph() -> dict:
    """The compiled workflow as plain data, `TURN` put in the place of the loop's `process_event` node.

    ``{"nodes": [{"id", "label", "how", "spans", "group"?}], "edges":
    [{"from", "to", "label"?, "back"?}]}``: `spans` are the debug-log span
    names that belong to a node, `group` is the label of the node its graph
    stands in for, and `back` marks an edge to a step that came before.

    Components
    ----------
    - how: How can the workflow be drawn without listing the steps a second time?
    """
    loop, turn = EVENT_LOOP.get_graph(), TURN.get_graph()
    whole = "process_event"
    first = next(e.target for e in turn.edges if e.source == START)
    last = next(e.source for e in turn.edges if e.target == END)
    group = loop.nodes[whole].metadata["label"]
    ends = {START: "Start", END: "End"}

    def as_dict(node, **more) -> dict:
        """One node, from the metadata it was added with."""
        if node.id in ends:
            return {"id": node.id, "label": ends[node.id], "how": "", "spans": []}
        return {"id": node.id, **{k: node.metadata[k] for k in ("label", "how", "spans")}, **more}

    # The steps in the order they were added, so that an edge to an earlier one leads back.
    nodes = [as_dict(loop.nodes[START])]
    nodes += [as_dict(loop.nodes[n]) for n in _loop.nodes if n != whole]
    nodes += [as_dict(turn.nodes[n], group=group) for n in _turn.nodes]
    nodes.append(as_dict(loop.nodes[END]))
    order = {n["id"]: i for i, n in enumerate(nodes)}

    edges = [(last if e.source == whole else e.source, first if e.target == whole else e.target, e.data) for e in loop.edges]
    edges += [(e.source, e.target, e.data) for e in turn.edges if e.source != START and e.target != END]
    edges.sort(key=lambda e: (order[e[0]], order[e[1]]))
    return {"nodes": nodes, "edges": [
        {"from": a, "to": b} | ({"label": label} if label else {}) | ({"back": True} if order[b] < order[a] else {})
        for a, b, label in edges
    ]}
