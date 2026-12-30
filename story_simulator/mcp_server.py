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
from story_simulator import core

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
