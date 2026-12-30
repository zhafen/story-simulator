"""Concordia running the simulation: its engine picks what happens next and who acts, and this module fits it to the registry.

Everyone who can act is a Concordia entity with one timer, their next turn;
the world itself is one more, whose timer is the next event's end. What
is written to the registry (speech, a contact, somebody coming into or
leaving sight, an event ending) becomes a Concordia event. Whoever notices
one gets a turn after their own drawn reaction time, in place of any turn
they had: one rule for players, gods and enemies alike.

An engine run lasts until an answer from outside is needed. Then it is
dropped, and the next call builds it anew from the registry and replays the
answers so far (`story_simulator.resolve.TurnReplay`). docs/concordia.md
tells what maps to what.

Components
----------
- how: How does Concordia decide what happens next and who acts?
- how_parent: story_sim_core_simulation
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import contextvars
import dataclasses
import inspect
import json
import sys
from typing import Any

import yaml
from concordia.agents.entity_agent import EntityAgent
from concordia.components.game_master import (
    event_resolution,
    interrupt_make_observation,
    interrupt_next_acting,
    interrupt_resolution,
    interrupt_scheduling,
    interrupt_terminate,
    make_observation,
    next_acting,
    switch_act,
    terminate,
)
from concordia.contrib.components.game_master.numeric_time import NumericTimeModel
from concordia.environment import engine
from concordia.environment.engines.simultaneous import Simultaneous
from concordia.language_model.no_language_model import NoLanguageModel
from concordia.typing import entity as entity_lib
from concordia.typing import entity_component

from story_simulator import character, core, enemy, speech
from story_simulator.config import event_responder
from story_simulator.debug_log import Span, timed
from story_simulator.resolve import NeedsExternalInput, TurnReplay

# The entity whose timer is the end of the next event that is nobody's check-in.
WORLD = "(the world)"

# Rows of these component types can be something to notice.
_NOTICEABLE = ("speech", "collision", "event", "event_state", "position", "velocity")


@dataclasses.dataclass(frozen=True)
class Turn(interrupt_scheduling.Timer):
    """An entity's timer, with the event row it stands for.

    `alias` is None until that row is written. `reasons` say what was
    noticed, none if the turn was asked for or planned; `instead_of` is
    when a turn asked for would have come that this one replaced.

    Components
    ----------
    - how: What is known of a turn that is still to come?
    """

    start: float = 0.0
    alias: str | None = None
    reasons: tuple[str, ...] = ()
    speech_only: bool = False
    arrival: bool = False
    instead_of: float | None = None


class Stopped(engine.SimulationPaused):
    """Leaves an engine run: the condition is reached, or an answer or error is waiting.

    Components
    ----------
    - how: How is an engine run left in the middle?
    """

    def __init__(self, step: str, turn: Turn | None = None):
        """`step` is "reached" (before `turn`) or "failed" (see `Game.error`)."""
        super().__init__(step)
        self.step, self.turn = step, turn


class Scheduler(interrupt_scheduling.EntityScheduler):
    """Concordia's scheduler over the registry: whom an event reaches and how fast they react come from the world.

    Components
    ----------
    - how: How does noticing something become a turn a moment later?
    """

    def __init__(self, game: Game, now: float):
        """Start at `now` with nobody in yet; `Game.sync` lets them in."""
        super().__init__(
            [], NumericTimeModel(now, units={"s": 1.0}, default_unit="s", formatter=lambda t: f"{t:g} s"),
            audience_fn=lambda who, event: who in game.takers and who in json.loads(event.description)["reaches"],
            reaction_fn=lambda who, event: game.on_loop(game.react, who, event),
        )
        self.game = game

    def enter(self, who: str) -> None:
        """Let `who` take part, with no turn yet."""
        self._player_names.append(who)
        self._masks[who], self._timers[who], self._pending[who] = interrupt_scheduling.MATCH_ALL, None, []

    def get_next_timer(self) -> Turn | None:
        """The earliest turn: at the same moment a resumed one goes first, then what began earlier, then by name."""
        turns = [t for t in self._timers.values() if t is not None]
        return min(turns, default=None, key=lambda t: (t.expiry, t.alias is None or t.alias != self.game.resuming,
                                                       t.start, t.alias or t.entity_name))

    def poll_entity(self, entity_name: str) -> None:
        """Begin `entity_name`'s turn, unless the run is to stop before it."""
        self.game.on_loop(self.game.begin, self.get_timer(entity_name))
        super().poll_entity(entity_name)

    def add_pending(self, entity_name: str, event: interrupt_scheduling.Event) -> None:
        """Keep nothing: a timer's reason is private, and what a character perceives comes from the registry."""


class Choice(entity_component.ActingComponent):
    """An entity's act: its own choice, by `character.choose`; the world makes none.

    Components
    ----------
    - how: How does Concordia get a character's own choice?
    """

    def __init__(self, game: Game):
        """Ask through `game`."""
        super().__init__()
        self.game = game

    def get_action_attempt(self, context, action_spec) -> str:
        """The choice, "" if the host decides; a question left open or an error ends the run."""
        return self.game.attempt(self.game.choose)

    def get_state(self) -> dict:
        """Nothing: the registry holds it all."""
        return {}

    def set_state(self, state) -> None:
        """Nothing to restore."""


class Settling(interrupt_resolution.InterruptResolution):
    """The game master's resolution: a choice is only attempted until the host has settled it.

    Concordia hands over each reply whole; unlike its own resolution, this
    one queues no event for it. What the host writes makes the events.

    Components
    ----------
    - how: How does Concordia have a turn settled by the host?
    """

    def __init__(self, game: Game):
        """Settle through `game`."""
        super().__init__(player_names=[])
        self.game = game

    def pre_act(self, action_spec: entity_lib.ActionSpec) -> str:
        """Settle the reply of whoever has the turn, whoever takes part by now."""
        self._player_names = self.game.scheduler.player_names
        return super().pre_act(action_spec)

    def resolve_reply(self, entity_name: str, reply: str) -> str:
        """What came of the attempt; a question left open or an error ends the run."""
        return self.game.attempt(self.game.settle, reply)


class Game:
    """One engine run over an open world, from the registry's state to the next pause.

    Everything here runs on the event loop's thread, wherever Concordia
    calls from (`on_loop`): the registry, the debug log and the status
    watcher all expect one thread.

    Components
    ----------
    - how: How is the state of the world handed to Concordia and back?
    """

    def __init__(self, registrar, session, scheduled: list[dict], deadline: float, stop_before=None,
                 resume_alias: str | None = None, replay: TurnReplay | None = None):
        """Describe the run; `play` starts it."""
        self.registrar, self.session, self.scheduled = registrar, session, scheduled
        self.deadline, self.stop_before = deadline, stop_before
        self.resuming, self.replay = resume_alias, replay
        self.error: Exception | None = None
        self.turn: Turn | None = None
        self.scheduler = Scheduler(self, core._next_time_stamp(registrar))
        self.entities: list[EntityAgent] = []
        self.takers: list[str] = []
        self.last_index: dict[str, int] = {}
        self.stale: set[str] = set()  # check-ins that were replaced, still to be marked so
        self.span: Span | None = None
        self.sight: dict[str, list[str]] | None = None
        self.through, self.saved = None, None

    def on_loop(self, fn, *args) -> Any:
        """Run `fn` (plain or async) on the event loop's thread, in the run's own context, and wait for it.

        Components
        ----------
        - how: How do Concordia's threads leave the registry to one thread?
        """
        done: concurrent.futures.Future = concurrent.futures.Future()

        async def go():
            """Call it, and await it if need be."""
            out = fn(*args)
            return await out if inspect.isawaitable(out) else out

        def finish(task: asyncio.Task) -> None:
            """Pass on what came of it."""
            if task.cancelled():
                done.cancel()
            elif exc := task.exception():
                done.set_exception(exc)
            else:
                done.set_result(task.result())

        self.loop.call_soon_threadsafe(
            lambda: self.loop.create_task(go(), context=self.context).add_done_callback(finish))
        return done.result()

    def attempt(self, fn, *args) -> str:
        """Do `fn` for Concordia; if it can't be finished, keep why in `error` and leave the run.

        Components
        ----------
        - how: How does a question to the player or host stop Concordia?
        """
        try:
            return self.on_loop(fn, *args) or ""
        except Exception as exc:  # noqa: BLE001 -- raised again by play
            self.error = exc
            raise Stopped("failed") from exc

    async def play(self) -> tuple[str | None, TurnReplay | None, str, str | None, bool, str | None]:
        """Run Concordia's engine until it stops: (alias, replay, prompt, responder, is_checkpoint, step).

        `alias` is None when nothing is left; `step` is "reached" when
        `stop_before` held, and else which question is open.

        Components
        ----------
        - how: How is Concordia's engine run up to the next pause?
        """
        self.loop, self.context = asyncio.get_running_loop(), contextvars.copy_context()
        master = EntityAgent(
            "game master",
            switch_act.SwitchAct(NoLanguageModel(), self.takers),
            {
                interrupt_scheduling.DEFAULT_SCHEDULER_COMPONENT_KEY: self.scheduler,
                make_observation.DEFAULT_MAKE_OBSERVATION_COMPONENT_KEY: interrupt_make_observation.InterruptMakeObservation(),
                next_acting.DEFAULT_NEXT_ACTING_COMPONENT_KEY: interrupt_next_acting.InterruptNextActing(),
                next_acting.DEFAULT_NEXT_ACTION_SPEC_COMPONENT_KEY: next_acting.FixedActionSpec(
                    entity_lib.free_action_spec(call_to_action="What does {name} do?")),
                event_resolution.DEFAULT_RESOLUTION_COMPONENT_KEY: Settling(self),
                terminate.DEFAULT_TERMINATE_COMPONENT_KEY: interrupt_terminate.InterruptTerminate(),
            },
        )
        try:
            self.context.run(self.load)
            await asyncio.to_thread(Simultaneous().run_loop, [master], self.entities, max_steps=sys.maxsize)
            stopped = None  # nothing is left to happen
        except Stopped as stop:
            stopped = stop
        finally:
            self.context.run(self.close, self.error)
        self.context.run(self.save)
        if stopped and stopped.step == "failed":
            if not isinstance(self.error, NeedsExternalInput):
                raise self.error
            e = self.error
            return self.turn.alias, self.replay, e.prompt, e.responder, e.is_checkpoint, core._STEP_BY_ORIGIN.get(e.origin)
        if stopped or (self.stop_before is not None and self.stop_before(None)):
            alias = stopped and self.scheduler.get_timer(stopped.turn.entity_name).alias
            reached = f"Condition reached; next event {alias} not started." if alias else "Condition reached."
            return alias, None, reached, None, False, "reached"
        return None, None, "Nothing scheduled.", None, False, None

    def close(self, exc: BaseException | None) -> None:
        """End the span now open, if any, as `exc` says."""
        if self.span:
            self.span.__exit__(type(exc) if exc else None, exc, None)
            self.span = None

    def open(self, name: str, **fields) -> None:
        """End the span now open and begin the next: picking a turn, or playing it."""
        self.close(None)
        self.span = Span("step", name, **fields).__enter__()

    # From the registry to Concordia.

    def load(self) -> None:
        """Take up the run from the registry: whose turns wait, what is still to be noticed, what is new since.

        Components
        ----------
        - how: How is a run taken up again after a pause, a restart or a rewind?
        """
        # A resumed turn is no new one in the debug log.
        self.open("load", event=self.resuming) if self.resuming else self.open("pop_event")
        now = self.scheduler.get_current_time()
        self.saved = self.registrar.safe_view_current("turn_state.value", core.WORLD_CLOCK_ALIAS).to_scalar()
        state = json.loads(self.saved) if self.saved else {}
        self.through, self.sight = state.get("through"), state.get("sight")
        for e in state.get("queue", []):
            self.scheduler.inject_event(interrupt_scheduling.Event(max(float(e["timestamp"]), now), e["tag"], e["source"], e["description"]))
        self.sync()
        if self.resuming:
            who = m["who"] if (m := core._CHECK_IN_ALIAS.match(self.resuming)) else WORLD
            if who not in self.scheduler.player_names:  # sitting out since: their turn still ends
                self.enter(who)
            self.scheduler.set_timer(who, self.turn_of(who, self.resuming))
        else:
            self.take_in()

    def enter(self, who: str) -> None:
        """Let `who` take part."""
        self.scheduler.enter(who)
        self.entities.append(EntityAgent(who, Choice(self)))

    def turn_of(self, who: str, alias: str) -> Turn:
        """The turn that the event row `alias` stands for.

        Components
        ----------
        - how: How is a planned event read as a timer?
        """
        start, end = character._event_ends(self.registrar)[alias]
        marks = character._attention(self.registrar).get(alias, {})
        why = str(marks.get("why") or "")
        return Turn(
            expiry=max(end, self.scheduler.get_current_time()), entity_name=who, description=alias, start=start, alias=alias,
            reasons=tuple(why.split("; ")) if why else (), speech_only=bool(marks.get("woken_by_speech")),
            arrival=bool(marks.get("arrival")), instead_of=marks.get("instead_of"),
        )

    @timed("step")
    def sync(self) -> None:
        """Read who takes part, their masks and their planned turns, as the host or a responder may have changed them.

        A planned check-in without a time gets one: now, for a drawn
        duration. Of several waiting for one character the newest holds,
        unless an earlier one is a reaction that comes sooner.

        Components
        ----------
        - how: How do rows written by the host become timers?
        """
        registrar, now = self.registrar, self.scheduler.get_current_time()
        states = {r["alias"]: r.get("value") for r in character._rows(registrar, "event_state")}
        ends = character._event_ends(registrar)
        given = {r["alias"]: r for r in character._rows(registrar, "event")}
        out = character.sitting_out(registrar)
        check_ins: dict[str, list[tuple[int, str]]] = {}
        self.last_index = {}
        for alias in core._event_aliases(registrar):
            if m := core._CHECK_IN_ALIAS.match(alias):
                who, index = m["who"], int(m["index"])
                self.last_index[who] = max(index, self.last_index.get(who, 0))
                if states.get(alias) not in core._TERMINAL_EVENT_STATES and alias != self.resuming and alias not in self.stale:
                    check_ins.setdefault(who, []).append((index, alias))
        types = {r["alias"]: r.get("type") for r in character._rows(registrar, "object")}
        modelled = {w for w in character.model_characters(self.session, registrar) if registrar.get_entity_id(w) is not None}
        self.takers = sorted((
            {w for w, kind in types.items() if kind in character._CHARACTER_TYPES} | modelled | set(check_ins)) - out)
        self.types, self.modelled = types, modelled
        for who in [WORLD, *self.takers]:
            if who not in self.scheduler.player_names:
                self.enter(who)
        masks = {r["alias"]: str(r.get("value") or "").split() for r in character._rows(registrar, "attention_mask")}
        for who in self.takers:
            tags = masks.get(who) or [""]
            self.scheduler.set_mask(who, interrupt_scheduling.mask_from_prefixes([] if tags == ["none"] else tags))
        untimed = {}
        for who, waiting in check_ins.items():
            if who in out:
                self.stale |= {alias for _, alias in waiting}
                continue
            kept = self.scheduler.get_timer(who)
            if kept and kept.alias and kept.alias not in {alias for _, alias in waiting}:
                kept = None  # settled meanwhile
            for index, alias in sorted(waiting):
                if alias not in ends:
                    row = given.get(alias, {})
                    row = {"start_time": float(row.get("start_time") or 0.0 if "start_time" in row else now),
                           "duration": float(row["duration"] if "duration" in row else core.check_in_duration(registrar, who, index))}
                    untimed[alias] = [{"event": row}]
                    ends[alias] = (row["start_time"], row["start_time"] + row["duration"])
                    self.scheduled.append({"alias": alias, "who": who, **row})
                    turn = Turn(max(ends[alias][1], now), who, alias, start=row["start_time"], alias=alias)
                else:
                    turn = self.turn_of(who, alias)
                kept = turn if kept is None or kept.alias == alias else self.newer(kept, turn)
            self.scheduler.set_timer(who, kept)
        for who in self.scheduler.player_names:
            timer = self.scheduler.get_timer(who)
            if who != WORLD and timer and timer.alias and who not in check_ins:
                self.scheduler.clear_timer(who)
            if who != WORLD and who not in self.takers:
                self.scheduler.clear_timer(who)
        if untimed:
            self.write(untimed)
        events = [
            (max(end, now), start, alias) for alias, (start, end) in ends.items()
            if not core._CHECK_IN_ALIAS.match(alias) and states.get(alias) not in core._TERMINAL_EVENT_STATES and alias != self.resuming
        ]
        if events:
            end, start, alias = min(events)
            self.scheduler.set_timer(WORLD, Turn(end, WORLD, alias, start=start, alias=alias))
        else:
            self.scheduler.clear_timer(WORLD)

    # Turns: given by what is noticed, or asked for.

    def newer(self, kept: Turn, turn: Turn) -> Turn:
        """Of `kept` and a `turn` planned since, the one that holds: the new one, unless `kept` is a reaction that comes sooner.

        Components
        ----------
        - how: Which of two turns of one character holds?
        """
        if kept.reasons and kept.expiry <= turn.expiry:
            self.drop(turn)
            return dataclasses.replace(kept, instead_of=turn.expiry)
        self.drop(kept)
        return turn

    def drop(self, turn: Turn | None) -> None:
        """Forget `turn`; if it has a row, that is marked interrupted at the next write."""
        if turn and turn.alias:
            self.stale.add(turn.alias)

    def react(self, who: str, event: interrupt_scheduling.Event) -> Turn | None:
        """The turn that noticing `event` gives `who`, after their reaction time, in place of the one they had.

        If they were already reacting to something, the sooner time holds:
        otherwise one thing after another would put their turn off for ever.
        None, leaving theirs as it is, for a model's character past the cap
        on turns woken by others' talk alone (`character.MAX_GOD_WAKES_PER_ADVANCE`).

        Components
        ----------
        - how: Who gets a turn for something that happened, and when?
        """
        had = self.scheduler.get_timer(who)
        why = json.loads(event.description)["why"]
        reasons = tuple(dict.fromkeys([*(had.reasons if had else ()), why]))
        talk = event.tag.startswith("speech.") and self.types.get(event.source) != "player"
        speech_only = talk and (had is None or not had.reasons or had.speech_only)
        if speech_only and who in self.modelled and self.types.get(who) != "player" and self.talked_out(who):
            return None
        asked = None if had is None else had.instead_of if had.reasons else had.expiry
        self.drop(had)
        turn = self.planned(who, event.timestamp, reasons=reasons, speech_only=speech_only, instead_of=asked)
        if had and had.reasons and had.expiry <= turn.expiry:
            turn = dataclasses.replace(turn, start=had.start, expiry=had.expiry)
        return turn

    def talked_out(self, who: str) -> bool:
        """Whether the turns others' talk alone may give are used up, counting those already waiting.

        Components
        ----------
        - how: What keeps characters from talking on for ever while the player waits?
        """
        waiting = sum(1 for w in self.takers if w != who and (t := self.scheduler.get_timer(w)) and t.speech_only)
        return character.god_speech_wakes(self.registrar, self.scheduler.get_current_time()) + waiting >= character.MAX_GOD_WAKES_PER_ADVANCE

    def planned(self, who: str, start: float, delay: float | None = None, **known) -> Turn:
        """A turn for `who`, `delay` after `start`, by default a drawn reaction time; its row is written later."""
        after = core.check_in_duration(self.registrar, who, self.last_index.get(who, 0) + 1) if delay is None else delay
        return Turn(expiry=start + after, entity_name=who, description="", start=start, **known)

    # A turn, from its timer to its consequences.

    def begin(self, turn: Turn) -> None:
        """Start `turn`: move the world's clock and write its row, unless the run stops before it.

        Components
        ----------
        - how: What happens when somebody's timer runs out?
        """
        resumed = self.resuming is not None and turn.alias == self.resuming
        if not resumed and self.stop_before is not None and self.stop_before(turn):
            raise Stopped("reached", turn)
        new = turn.alias is None
        if new:
            turn = self.record(turn)
        self.turn = turn
        self.replay = self.replay if resumed else TurnReplay(answers=[])
        self.replay.deadline = self.deadline
        if core._next_time_stamp(self.registrar) != turn.expiry:
            self.write({core.WORLD_CLOCK_ALIAS: [{"world_clock": {"value": turn.expiry}}]}, turn.expiry)
        if new:
            core.flush_writes(self.registrar)  # its own rows are read next
        self.span.note(event=turn.alias)
        self.open("process_event", event=turn.alias, world_time=turn.expiry)

    async def choose(self) -> str | None:
        """The choice of whoever has the turn now; None for the world, or if the host decides."""
        if self.turn.entity_name == WORLD:
            return None
        return await character.choose(
            self.registrar, self.session, self.turn.entity_name, self.turn.alias, self.turn.expiry, self.replay,
            write=lambda text: core._update_and_export(self.registrar, text, time=core._next_time_stamp(self.registrar)),
            turn=self.turn,
        )

    async def settle(self, choice: str) -> str:
        """Have the host resolve the turn, given what was chosen ("" if nothing was), and plan what follows; then give the turns asked for and take in what is new.

        Components
        ----------
        - how: What happens once a choice is made?
        """
        turn, registrar = self.turn, self.registrar
        now = self.scheduler.get_current_time()
        if event_responder() == "keyed_subagent":
            core.flush_writes(registrar)  # its tools read the registry
        start, end = character._event_ends(registrar).get(turn.alias, (now, now))
        told = await core.resolve_event(turn.alias, self.replay, end, self.session, choice or None)
        plan = await core.plan_events(turn.alias, self.replay, self.session, turn.instead_of)
        core.flush_writes(registrar)
        self.resuming = None
        # Planned rows first, then what was asked for: a chooser may ask for itself only, and plan's timing wins.
        self.sync()
        requests = core.continue_requests(plan)
        for who, delay in core.continue_requests(choice).items():
            if who == turn.entity_name:
                requests.setdefault(who, delay)
        for who, delay in requests.items():
            if who in self.takers or (registrar.get_entity_id(who) is not None and who not in character.sitting_out(registrar)):
                if who not in self.takers:
                    self.takers.append(who)
                    self.enter(who)
                asked, had = self.planned(who, now, delay, arrival=delay is not None), self.scheduler.get_timer(who)
                self.scheduler.set_timer(who, self.newer(had, asked) if had else asked)
        self.take_in()
        self.open("pop_event")
        return told

    # What is new in the registry, as Concordia events.

    @timed("step")
    def take_in(self) -> None:
        """Turn what was written since the last time into Concordia events, each with whom it reaches.

        Components
        ----------
        - how: How does something written become something to notice?
        """
        registrar, now = self.registrar, self.scheduler.get_current_time()
        first = self.through is None
        new = self.new_rows()
        positions = character._positions(registrar)
        foes = {w for w in self.takers if self.types.get(w) == enemy.ENEMY_TYPE}
        involved: dict[str, set[str]] = {}
        for r in character._rows(registrar, "involved_entity", current=False):
            involved.setdefault(r["alias"], set()).add(r.get("value"))

        def happens(tag: str, why: str, reaches, at: float = now, source: str = WORLD) -> None:
            """Queue it, if anybody could notice."""
            if reached := sorted(set(reaches) & set(self.takers)):
                self.scheduler.inject_event(interrupt_scheduling.Event(
                    max(at, now), tag, source, json.dumps({"why": why, "reaches": reached})))

        for r in new["speech"]:
            who, at = r["alias"], r.get("start_time")
            end = speech.spoken(r).end if at is not None else None  # a line is noticed once it is said
            if at is not None and not (first and end < now):
                happens(f"speech.{character._speech_type(r)}.{who}", f"{who} said something",
                        [w for w in self.takers if w != who and w not in foes and character._hears(r, w, positions)], end, who)
        for r in new["collision"]:
            at, other = r.get("time"), str(r.get("other", "?"))
            if at is not None and not (first and float(at) < now):
                happens(f"contact.{other}", f"contact with {other}", [r["alias"]], float(at), other)
        sight = {w: character._in_sight(registrar, w, positions) for w in self.takers}
        for who, seen in sight.items() if self.sight is not None else ():
            before = set(self.sight.get(who, []))
            for other in sorted(set(seen) - before):
                happens(f"sight.entered.{other}", f"{other} came into sight", [who], source=other)
            for other in sorted(before - set(seen)):
                happens(f"sight.left.{other}", f"{other} left sight", [who], source=other)
        self.sight = sight
        if not first:
            ends = character._event_ends(registrar)
            states = {r["alias"]: r.get("value") for r in character._rows(registrar, "event_state")}
            for e in sorted({r["alias"] for r in new["event_state"] if states.get(r["alias"]) == "complete"}):
                if not core._CHECK_IN_ALIAS.match(e):
                    happens(f"ended.{e}", f"{e} ended", involved.get(e, ()))
            for e in sorted({r["alias"] for r in new["event"]} & set(ends)):
                if not core._CHECK_IN_ALIAS.match(e) and states.get(e) != "interrupted":
                    happens(f"began.{e}", f"{e} began", {w for w in involved.get(e, set()) & foes if not e.startswith(f"{w}_")}, ends[e][0])
            for who in sorted({r["alias"] for r in new["position"] + new["velocity"]} - foes) if foes else ():
                times = {float(r["time"]) for r in new["position"] + new["velocity"] if r["alias"] == who and r.get("time") is not None}
                if enemy._changed_course(registrar, who, times.__contains__):
                    happens(f"moved.{who}", f"{who} moved", [w for w in foes if who in sight.get(w, [])], source=who)

    def new_rows(self) -> dict[str, list[dict]]:
        """The rows that writes after `through` added and nobody took back, by component type; `through` moves up.

        Components
        ----------
        - how: How is it known what has already been noticed?
        """
        registry, first = self.registrar.registry, self.through is None
        log = registry.write_log_rows()
        found: dict[str, list[dict]] = {c: [] for c in _NOTICEABLE}
        if not log.empty:
            fresh = log[(log["action"] == "add") & (log["entry_id"] > (-1 if first else self.through))]
            self.through = int(log["entry_id"].max())
            spine = registry.get("entity_id").to_pandas()
            named = dict(zip(spine["value"], spine["display_key" if "display_key" in spine.columns else "value"]))
            for component in set(fresh["component_type"]) & set(_NOTICEABLE):
                rows = registry.rows(component)
                rows = rows[rows["_row"].isin(set(fresh[fresh["component_type"] == component]["row_key"])) & ~rows["_retracted"]]
                found[component] = [
                    {"alias": named.get(r["entity_id"], r["entity_id"]), **{k: v for k, v in r.items() if v is not None and v == v}}
                    for r in rows.to_dict("records")
                ]
        return found

    # From Concordia to the registry.

    def write(self, rows: dict, time: float | None = None) -> None:
        """Write `rows` at the world's time, or at `time`."""
        core._update_and_export(self.registrar, yaml.safe_dump(rows, sort_keys=False, allow_unicode=True),
                                time=core._next_time_stamp(self.registrar) if time is None else time)

    def record(self, turn: Turn) -> Turn:
        """Write `turn`'s row as its character's next check-in.

        Components
        ----------
        - how: How does a turn become a row the host can read and add to?
        """
        who = turn.entity_name
        index = self.last_index[who] = self.last_index.get(who, 0) + 1
        alias, duration = f"{who}_check_in_{index}", round(turn.expiry - turn.start, 9)
        marks = {
            "wake": True, "why": "; ".join(turn.reasons) or None, "woken_by_speech": turn.speech_only or None,
            "arrival": turn.arrival or None, "instead_of": turn.instead_of,
        }
        self.write({alias: [
            {"event": {"start_time": turn.start, "duration": duration}},
            {"object": {"type": "event"}},
            {"description": {"value": f"{who}'s check-in {index}: {who} takes in the surroundings and may act."}},
            {"event_state": {"value": "planned"}},
            {"involved_entity": who},
            {"check_in_attention": {k: v for k, v in marks.items() if v is not None}},
        ]})
        self.scheduled.append({"alias": alias, "who": who, "start_time": turn.start, "duration": duration})
        return dataclasses.replace(turn, alias=alias, description=alias)

    @timed("step")
    def save(self) -> None:
        """Write what the next run needs: the turns still to come, those replaced, and what is still to be noticed.

        Components
        ----------
        - how: How does Concordia's state outlive a pause or a restart?
        """
        Span.current().note(event=self.turn.alias if self.turn else None)
        for who in self.takers:
            if (turn := self.scheduler.get_timer(who)) and turn.alias is None:
                self.scheduler.set_timer(who, self.record(turn))
        states = {r["alias"]: r for r in character._rows(self.registrar, "event_state")}
        now = core._next_time_stamp(self.registrar)
        if self.stale:  # no earlier than the state each one has, or that would stay the current one
            self.write({a: [{"event_state": {"value": "interrupted", "time": max(now, float(states.get(a, {}).get("time") or 0.0))}}]
                        for a in sorted(self.stale)})
        state = json.dumps({"through": self.through, "queue": self.scheduler.get_state()["event_queue"], "sight": self.sight})
        if self.through is not None and state != self.saved:
            self.write({core.WORLD_CLOCK_ALIAS: [{"turn_state": {"value": state}}]})
