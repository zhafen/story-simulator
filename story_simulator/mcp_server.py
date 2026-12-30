"""MCP server exposing story-simulator's world-state and event-loop tools.

story-simulator is *just* this server today -- no in-process agent loop
lives here. `advance_simulation` runs ONE event-driven simulation loop (one
engine run per call -- see `story_simulator.turns`): Concordia decides what
happens next and who acts, `story_simulator.core`'s
`resolve_event`/`plan_events` have it settled -- see docs/concordia.md. World state is `event`
entities (manifest/builtins.yaml's event_components), each ready to
resolve once world time reaches its own end_time (start_time +
duration) -- not the acting entities (a car, a door, ...) themselves,
which carry no schedule of their own. The
loop fast-forwards through anything it can resolve on its own, and pauses
whenever a turn needs input only the connected host can supply -- an
event's own resolution, or what (if anything) follows from it -- handing
control back to whatever MCP-aware host is connected (a human's chat
agent, an automated harness, ...). That host decides what happens itself
(`responder="host"`, the default) or is asked to delegate to its own
isolated subagent mechanism instead (`responder="subagent"`, opt in via
STORY_SIM_RESPONDER -- see `story_simulator.config.event_responder`) -- see
`advance_simulation`'s own `responder` field -- then calls
`advance_simulation` again with its decision (recorded via
`update_registry`) and the `resume_token` it was given, to resume the loop
-- Multi Round-Trip Requests (MRTR, MCP spec 2026-07-28), not a second
dedicated tool. `view_registry`/`view_entity`/`update_registry` remain
directly callable too, for anything outside that loop.

`view_registry`/`view_entity`/`update_registry`/`consolidate_review` and
the write log's `view_write_log`/`retract`/`rewind` are
`core.registrar_sessions`'s own tools (a `RegistrarSessions` instance from
`emc2p.mcp_server` -- see that class's own docstring), mounted directly
onto this server (see the `.mount()` call near the bottom of this file)
rather than reimplemented or manually delegated to here -- registry
read/write is emc2p's job, generalized, not story-simulator's own to
duplicate. `open_registry` (emc2p's own tool for opening a registrar by
database_url) is excluded from the mount: this server already has
`start_world` for that (Postgres bootstrap, save_dir seeding/export
wiring included), and mounting `open_registry` too would let a client
silently swap out the world's own registrar for an unrelated one
mid-session.

This file is deliberately thin: every `@server.tool()` function below just
unpacks `ctx.request_context.session` into a plain session id and calls
straight into `story_simulator.core`, which owns the actual implementation
(including session state, Postgres bootstrap, world save I/O, and the event
loop itself). The docstrings here are what a connected host actually reads
(the MCP tool contract); `core.py`'s docstrings on the equivalently-named
functions describe the behavior itself.

Character/NPC/terrain/physics/spatial-perception behavior (`perceive`,
`advance_npc_turn`, `generate_terrain`, `resolve_physics`, and a
character-aware branch of this file's event loop) is currently shelved
(see `docs/architecture.md`) pending a rewrite -- not deleted, and easy
to pull back in piece by piece.

The judgment resolver behind all of this (`story_simulator.resolve`) is
what lets `core.resolve_event` reach a real decision from any nesting depth
without every intervening function having to be a generator -- see that
module's docstring.

Structurally mirrors `iacs/iacs/mcp_server.py`: plain `@server.tool()`
functions, `server.run(transport="stdio")`.

Components
----------
- how: How does the AI host call in?
- how_parent: story_sim_ai_game_master_interface
"""

from __future__ import annotations

from mcp.server.fastmcp import Context, FastMCP

from story_simulator.config import instant_speech
from story_simulator import combat_tools, core

server = FastMCP(
    "story-simulator",
    instructions=(
        "You are the game master for a story-simulator world: a text simulation whose "
        "state lives in a structured entity/component registry, not just your own context, "
        "run as an event-driven simulation. World state is `event` entities -- each ready "
        "to resolve once world time reaches its own end_time (start_time + duration) -- "
        "not the acting entities (a car, a door, ...) they concern, which carry no "
        "schedule of their own. An event usually also carries involved_entity links "
        "naming who/what it concerns.\n\n"
        "Call start_world once, at the beginning, to open or seed a save. Then call "
        "advance_simulation with no arguments: it pauses on every such event, in two separate "
        "steps -- resolve, then plan -- each returning "
        "{\"status\": \"input_required\", \"step\": \"resolve\" or \"plan\", \"event\": "
        "<alias>, \"prompt\": ..., \"responder\": \"host\" or \"subagent\", \"resume_token\": "
        "...}. If responder is \"host\", decide what happens "
        "yourself, from your own context. If it's \"subagent\", the prompt itself asks you to "
        "delegate to your own isolated subagent mechanism (e.g. an Agent/Task tool) instead of "
        "answering inline -- follow that instruction rather than answering directly. Either "
        "way:\n"
        "- On a resolve prompt: look up whatever you need (view_entity/view_registry, "
        "including the event's own involved_entity links) to work out what happened, then "
        "record it yourself via update_registry -- that event's own `outcome` (a "
        "natural-language description, plus whether this leaves it \"complete\" or "
        "\"interrupted\"), that event's own `event_state` transition, and anything it changes "
        "about the entities it involves. Each line anyone says "
        "is a `speech` row on its speaker, written when it starts (start_time, text, "
        "heard_by, thread, type), not only quoted in the outcome. Hearers " + ("get it at once" if instant_speech() else "have heard it once it is over") + ", and "
        "saying it keeps the speaker busy: the row's duration is filled in for you, and a line started while its speaker is still saying another is refused. "
        "A whisper (a direct message) is a speech row with type whisper and heard_by naming "
        "its recipients (only those within 20 m) plus the speaker: no one else hears it. "
        "A shout (a character's line 'shout: \"...\"') is a speech row with type shout, "
        "heard by everyone strictly within 100 m (heard_by lists them, as for chat).\n"
        "- On a plan prompt: decide whether anything new needs to be scheduled as a result, "
        "and if so create it yourself via update_registry -- one or more new `event` entities, "
        "each with its own start_time/duration/event_state/involved_entity. A god needn't be "
        "kept polling: code gives it a check-in whenever something new reaches it. When a "
        "character starts an action that takes time (e.g. a walk), put a line "
        "`continue: <character> in <seconds> s` in your answer: code creates its next "
        "check-in ending then (the arrival). A bare `continue: <character>` (or "
        "`continue: <a>, <b>`) times it from now with a drawn duration. The next result's `scheduled_check_ins` lists the alias, start_time "
        "and duration it chose. If nothing "
        "follows from this event, just say so; \"nothing new\" is a normal answer, not a case "
        "to avoid.\n\n"
        "A character's check-in (`<who>_check_in_<n>`) first asks that character's own "
        "choice: the player's always pauses with step \"choose\" and responder \"human\" -- "
        "relay the prompt to the player and answer with their reply. Characters named in "
        "advance_simulation's `model_characters` (e.g. the gods) answer that step themselves "
        "through the character model, with no tools, pausing only for the time-budget "
        "check-in its prompt describes; the resolve prompt that follows quotes "
        "their choice for you to record.\n\n"
        "Either way, call advance_simulation again with that exact resume_token and a short "
        "answer describing what you just recorded. It will keep asking (a new resume_token "
        "each time -- always use the one from the latest result) until either it needs you "
        "once more or the schedule empties (\"status\": \"done\").\n\n"
        "update_registry's entity-first YAML needs each component as a list item (a leading "
        "`- `) to attach to an existing aliased entity -- `car_a:\\n    - event_state:\\n        "
        "value: complete` merges into the same car_a already in the registry. The same content "
        "as a bare mapping (no `- `) is silently accepted with no error, yet records nothing "
        "at all -- always use the list form.\n\n"
        "`description` is a current-value component: a new write becomes the entity's "
        "current one, both for view_entity and for the save's exported YAML (older writes "
        "stay recorded as history — view_entity still shows all of them). Write the whole "
        "updated description each time, not a diff.\n\n"
        "Every write is logged and no row is ever deleted. To take a wrong write back, find it "
        "with view_write_log, then retract its rows or the whole entry; rewind(to_entry) takes "
        "back every write after that entry, the world clock included. Either is undone by "
        "retracting the entry it returns. After a rewind, call advance_simulation with no "
        "resume_token. Retract or rewind only to correct the record, never to narrate something "
        "being undone in the world.\n\n"
        "For anything physical, use check_collisions (position/dimensions/mass) rather than "
        "eyeballing coordinates -- e.g. to test whether a spot is free before moving into it.\n\n"
        "In a fight, don't work the rules out by hand: plan_action gives an action's time, speed and least "
        "energy, spend_energy pays for it, walk moves somebody on foot and pays for that, settle_contest says "
        "whether a guard, grab or other contest succeeds, resolve_collision what a blow that lands does to "
        "both sides, and judge_by_eye what somebody makes of another's action. Every energy is in joules.\n\n"
        "Use view_registry/view_entity to look up what's already known before deciding — "
        "don't invent entities or details nothing has established."
    ),
)


@server.tool()
def start_world(
    save_dir: str, ctx: Context, scenario_dir: str | None = None, client_trace_path: str | None = None
) -> str:
    """Open a world save for this session, seeding it from `scenario_dir` if it's empty.

    The loose seed *.yaml under scenario_dir is only ever merged into the
    registry the first time this save_dir is opened (a brand-new schema has
    no component types yet) — a resumed save's accumulated state already
    lives in the persisted registry, so reloading the seed YAML again on
    every start_world call would re-merge the same starting entities
    repeatedly.

    Args:
        save_dir: Directory holding (or to hold) this world's save data.
        scenario_dir: Starting scenario to seed a brand-new save_dir from
            (an EC directory, e.g. containing scenario.yaml). Defaults to
            story-simulator's plain default world (a player, a door, an
            empty expanse). Ignored if save_dir already has any save data.
        client_trace_path: This connected session's own trace_path (e.g.
            a live test's HeadlessSession.trace_path), if keyed_subagent's
            own judgment calls should append to that same file instead of
            going untraced. Optional -- omit for the prior, untraced
            behavior.
    """
    __iacs__ = {
        "solution of": "story_simulator_mission.tool_catalog.start_world",
        "how": "How does a player open or resume a world?",
    }
    return core.start_world(ctx.request_context.session, save_dir, scenario_dir, client_trace_path)


@server.tool()
async def advance_simulation(
    ctx: Context,
    resume_token: str | None = None,
    answer: str | None = None,
    model_characters: list[str] | None = None,
    private_notes: dict[str, str] | None = None,
) -> dict:
    """Fast-forward through any events whose end_time has been reached,
    and pause when a turn needs input story-simulator's own process can't supply.

    The event-driven simulation (see `core.py`) -- world state is `event`
    entities, each ready to resolve once world time reaches its own
    end_time (start_time + duration), not the acting entities they
    concern. Every such event asks two separate responder calls in turn
    -- resolve (what happened), then
    plan (what, if anything, follows) -- each via responder="host" or
    "subagent" (see `config.event_responder`); expect two pauses per
    event, not one. No character/NPC concept at all -- that behavior is
    currently shelved (see `docs/architecture.md`), pending a rewrite.

    Call with neither argument to start (or continue after a prior call
    finished with nothing left scheduled). That, and every later call,
    returns either ``{"status": "done", "narration": ...}`` or
    ``{"status": "input_required", "step": "resolve" or "plan", "event":
    <alias>, "prompt": ..., "responder": "host" or "subagent",
    "resume_token": ...}``, plus ``"scheduled_check_ins": [{"alias", "who",
    "start_time", "duration"}, ...]`` whenever code scheduled a check-in
    during the call. A plan answer keeps a character polling with a
    ``continue: <who>`` line. On the latter, decide what happens
    yourself if `responder` is "host", or follow `prompt`'s own instruction
    to delegate to an isolated subagent if it's "subagent" -- either way,
    record it yourself via update_registry (there's no structured return
    value this tool applies on your behalf), then call again with that
    exact `resume_token` and your `answer` -- no separate tool. There's no
    *process* state to lose either: `resume_token` is just the paused
    event's own alias, and its actual resumption state lives in the
    registry, so this survives an MCP disconnect/reconnect between calls,
    or even a fresh subprocess after a restart.

    Args:
        resume_token: The `resume_token` from this session's last
            `input_required` result, or omitted to start/continue fresh.
        answer: Your answer to that result's `prompt` -- what an event's
            resolution was, or what (if anything) it schedules next,
            recorded via update_registry before you answer. Omit `answer`
            itself along with `resume_token` on a fresh call.
        model_characters: Aliases whose own check-in choices come from
            the character model (DeepSeek by default), one tool-less call
            each, e.g. ["owzek", "anhes", "dolris", "instes"]. Kept for
            the session once given; [] turns it off. The player is never
            model-driven: their check-ins always pause (step "choose",
            responder "human") for their own reply.
        private_notes: {alias: text} given only to that character's own
            prompt (e.g. a secret number), held in memory, never written
            to the registry. Kept for the session once given.
    """
    __iacs__ = {
        "solution of": "story_simulator_mission.tool_catalog.advance_simulation",
        "how": "How does the host move the story forward in time?",
    }
    session = ctx.request_context.session
    core.character.configure(session, model_characters, private_notes)
    return await core.advance_simulation(session, resume_token, answer)


@server.tool()
async def advance_until(
    ctx: Context,
    until_time: float | None = None,
    until_event: str | None = None,
    until_character: str | None = None,
    resume_token: str | None = None,
    answer: str | None = None,
    model_characters: list[str] | None = None,
    private_notes: dict[str, str] | None = None,
) -> dict:
    """advance_simulation, continuing until a condition holds -- give exactly one:

    - until_time: stop before any event that would end after this world time;
    - until_event: stop once this event has finished (complete or interrupted);
    - until_character: stop before the next event involving this character
      (its next check-in or decision).

    The condition is checked between events, so it never cuts one short.
    Every resolve or plan step that needs your answer still pauses with
    advance_simulation's normal input_required result: record your decision
    via update_registry, then call advance_until again with the same
    condition plus that `resume_token` and your `answer`. Once the
    condition holds the result is ``{"status": "reached", "narration": ...,
    "next_event": <alias or None>}`` (the next event not started, the clock
    not moved); an empty schedule gives ``{"status": "done", ...}``.
    `model_characters`/`private_notes` are as in advance_simulation.
    """
    __iacs__ = {
        "solution of": "story_simulator_mission.tool_catalog.advance_simulation",
        "how": "How does the host advance until something happens?",
    }
    session = ctx.request_context.session
    core.character.configure(session, model_characters, private_notes)
    return await core.advance_until(session, until_time, until_event, until_character, resume_token, answer)


@server.tool()
def check_collisions(
    alias: str, ctx: Context, x: float | None = None, y: float | None = None, z: float | None = None
) -> dict:
    """Report what `alias` collides with and which regions it's inside.

    Uses each entity's current position/dimensions (and mass: entities with
    mass are solid bodies, those without are regions like a parking spot).
    Pass x/y/z to test a hypothetical position instead -- e.g. a spot's
    center, to check it's free before moving a car there via
    update_registry. Returns {"alias", "position", "collides_with",
    "inside"}.
    """
    __iacs__ = {
        "how": "How does the host check whether a move fits?",
    }
    return core.check_collisions(ctx.request_context.session, alias, x, y, z)


@server.tool()
def plan_action(
    kind: str, ctx: Context, energy: float | None = None, deadline: float | None = None, who: str | None = None,
    item: str | None = None, distance: float | None = None, mass: float | None = None, reach: float | None = None,
    speed: float = 0.0, on_other: bool = False, rise: float = 0.0, time: float | None = None,
) -> dict:
    """What an action in a fight takes and gives. Works it out only: nothing is written or paid (see spend_energy).

    Give `energy` (J) to learn how long the action takes, or `deadline`
    (seconds from its start) to learn the least energy that is in time.
    Masses and reaches come from the world where recorded.

    Kinds:
        strike: a swing with `item`, or bare ("kick", the default, or
            "punch"). With `distance`, says whether the target is in reach
            when it lands.
        throw: `item` swung and let go, to a target `distance` m away.
        limb: a limb, or a held `item` and the arm, moved `distance` m to a
            spot: a block, parry, grab or shin check (give the limb's
            `mass`; 1.25 kg is an arm meeting a blow). `holds_for` is how
            long the energy then backs a guard held still.
        step: the whole body moved `distance` m, as in a dodge.
        push: a mover sends `item` (or, without one, `who`) `distance` m.
        stop: a mover halts `item`, going at `speed`; the energy it takes.
        teleport: `who` with all they hold, or `item`, appears `distance` m
            away, `rise` m of it upwards.
        freeze: a preserver keeps `item` (or `who`) as it is; `deadline` is
            how long it should last.
        beam: a constructor's beam rises `distance` m from `who`. It appears
            after `appears` and is fully grown, 2 m, at `time`; x m long it
            delivers x/2 of `delivered`.

    Args:
        who: Who acts. Adds what their store holds and whether it is enough.
        speed: For a strike or throw, how fast the two near each other,
            besides the swing (m/s); for a step, the speed already had that
            way; for a stop, that of the thing.
        on_other: The magic is on another's body or on something another
            holds: half as strong, and settle_contest comes first.
        mass, reach: Used in place of the recorded ones.
        time: World time `who`'s store is read at; now if left out.

    Returns the `energy`, the moving `mass`, the `time` in seconds and, for
    what hits, the `contact_speed` resolve_collision wants.
    """
    __iacs__ = {
        "how": "How does the host learn what an action would take?",
        "how_parent": "story_simulator.combat_tools.plan_action",
    }
    return combat_tools.plan_action(
        ctx.request_context.session, kind, energy, deadline, who, item, distance, mass, reach, speed, on_other, rise, time)


@server.tool()
def spend_energy(who: str, energy: float, ctx: Context, time: float | None = None) -> dict:
    """Pay `energy` joules for an action out of `who`'s store, at world `time` (now if left out), and record it.

    Do this once per action, at its start, whether or not it succeeds. If
    the store can't pay, this fails, says how much could be spent, and
    writes nothing. The store refills by itself. Costs already recorded for
    later, such as the stop at the end of a walk, are kept and have to stay
    payable. Don't write `character_energy` rows by hand as well.
    """
    __iacs__ = {
        "how": "How does the host have an action paid for?",
        "how_parent": "story_simulator.combat_tools.spend_energy",
    }
    return combat_tools.spend_energy(ctx.request_context.session, who, energy, time)


@server.tool()
def walk(who: str, points: list[list[float]], speed: float, ctx: Context, time: float | None = None) -> dict:
    """Send `who` on foot through `points` ([[x, y], ...], the last one the goal), from where they are at world `time`.

    Writes their position, velocity and energy up to the arrival, so don't
    write those yourself. The pace is `speed` m/s, or less if the store
    can't pay for it: see `speed` in the result. A walk still under way is
    replaced from `time` on, and turning or stopping is paid for. Obstacles
    aren't checked. Use `takes` for the character's next check-in, `continue:
    <who> in <takes> s`.
    """
    __iacs__ = {
        "how": "How does the host send a character somewhere on foot?",
        "how_parent": "story_simulator.combat_tools.walk",
    }
    return combat_tools.walk(ctx.request_context.session, who, points, speed, time)


@server.tool()
def settle_contest(
    event: str, energy: float, ctx: Context, opposing: float = 0.0, takes: float = 0.0, deadline: float | None = None,
    material: str | None = None, opposing_material: str | None = None, weight: float = 1.0, opposing_weight: float = 1.0,
) -> dict:
    """Settle whether an uncertain action succeeds: a block, a parry, a grab, a push, magic on another, or anything else.

    One that `takes` longer than `deadline` (seconds) fails. Otherwise the
    chance is w E / (w E + w' E'), with `energy` E behind it and `opposing`
    E' against it, both as spent (magic isn't counted tenfold here). Nothing
    opposing, it succeeds; a dodge is only that check of time.

    For a guard against a strike, give the `material` of the guard and the
    `opposing_material` of the strike, each a material, an item or a
    character: their stiffness is the weight. For events without a rule, set
    the weights yourself, beforehand. The draw is fixed by the world's seed
    and `event` (the alias of the action's event), so asking again doesn't
    change it. Writes nothing.
    """
    __iacs__ = {
        "how": "How does the host find out whether a contested action succeeds?",
        "how_parent": "story_simulator.combat_tools.settle_contest",
    }
    return combat_tools.settle_contest(
        ctx.request_context.session, event, energy, opposing, takes, deadline, material, opposing_material, weight, opposing_weight)


@server.tool()
def resolve_collision(
    target: str, speed: float, ctx: Context, striker: str | None = None, weapon: str | None = None,
    guard: str | None = None, struck_mass: float | None = None, moving_mass: float | None = None,
    time: float | None = None, body_part: str = "chest", contact: list[float] | None = None, record: bool = True,
) -> dict:
    """What a blow that lands does to both sides, recorded: binding energy lost, and a `collision` row on each.

    Settle a guard first (settle_contest), and name it here only if it held.

    Args:
        target: Who is hit.
        speed: How fast the two meet, in m/s (plan_action's `contact_speed`).
        striker: Who strikes, with `weapon` in hand or bare. Leave it out
            for something flying by itself, such as a thrown weapon or a
            pushed ball, and give that as `weapon`.
        guard: The item that stops the blow, which then absorbs the
            target's share; or "bare" for a bare-limb parry.
        struck_mass: The mass that takes the blow, if it isn't the whole
            body: 4 kg for a lifted leg. A bare parry counts 1.25 kg unless
            the limb is braced against the body: then give the body's mass.
        moving_mass: Used in place of the recorded one, 4 kg if bare.
        contact: The [x, y, z] of the blow; the target's place if left out.
        record: False only works it out, writing nothing.

    `damage` is the binding energy each body loses, `binding_left` what it
    has then (at 0 it is beaten). `target_knockback` is the change in the
    target's speed, in m/s, away from the blow: it isn't written, so record
    the new velocity yourself.
    """
    __iacs__ = {
        "how": "How does the host find out what a blow does?",
        "how_parent": "story_simulator.combat_tools.resolve_collision",
    }
    return combat_tools.resolve_collision(
        ctx.request_context.session, target, speed, striker, weapon, guard, struck_mass, moving_mass, time, body_part, contact, record)


@server.tool()
def judge_by_eye(event: str, observer: str, energy: float, time_left: float, ctx: Context, sensor: bool = False) -> dict:
    """What `observer` makes of another's action `event`: its energy and the time left, each with a give-or-take.

    Give the true `energy` (J) and `time_left` (s); tell the observer only
    the result. Asking again gives the same misjudgement. A `sensor` is far
    more exact. Writes nothing.
    """
    __iacs__ = {
        "how": "How does the host learn what a fighter makes of an incoming blow?",
        "how_parent": "story_simulator.combat_tools.judge_by_eye",
    }
    return combat_tools.judge_by_eye(ctx.request_context.session, event, observer, energy, time_left, sensor)


# Mounts view_registry/view_entity/update_registry/consolidate_review and
# view_write_log/retract/rewind --
# see this module's own docstring for why open_registry is excluded.
core.registrar_sessions.mount(server, exclude={"open_registry"})


def main() -> None:
    """Run the server over stdio (the story-simulator-mcp entry point).

    Components
    ----------
    - how: How does the server get started?
    """
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
