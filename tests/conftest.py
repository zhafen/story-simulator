"""Shared fixtures/helpers for story-simulator's own top-level test suite.

Components
----------
- how: How do the top-level tests share fixtures?
- how_parent: story_sim_test_infrastructure
"""

import json
import math
from unittest.mock import MagicMock

from emc2p.mcp_server import SOURCE_KEY

from story_simulator import character, core


def _make_ctx():
    """Return a minimal mock Context whose session supports weak references."""
    ctx = MagicMock()
    ctx.request_context.session = MagicMock()
    return ctx


def update_registry(yaml_string: str, *, ctx) -> str:
    """Stand-in for the `update_registry` tool -- now `core.registrar_sessions`'s own method.

    Mounted directly onto the real server (see `story_simulator.mcp_server`),
    so tests call it the same way a mounted tool's wrapper would.
    """
    return core.registrar_sessions.update_registry(ctx.request_context.session, yaml_string)


def loaded(registrar, session=None):
    """A run (story_simulator.turns.Game) that has read `registrar`, with no engine behind it.

    Components
    ----------
    - how: How is what the simulation would do next looked at without running it?
    """
    from story_simulator import turns

    game = turns.Game(registrar, session or MagicMock(), [], math.inf)
    game.load()
    game.close(None)
    return game


def next_event(registrar) -> str | None:
    """The event or check-in that comes next, None if nothing is scheduled."""
    turn = loaded(registrar).scheduler.get_next_timer()
    return turn and turn.alias


def noticed(registrar, rows: str, session=None) -> dict[str, list[str]]:
    """Whom each thing in `rows`, written now, reaches: {tag: characters}."""
    game = loaded(registrar, session)
    before = game.scheduler.peek_event_queue()
    registrar.update(yaml_strings={SOURCE_KEY: rows})
    game.sync()
    game.take_in()
    return {e.tag: json.loads(e.description)["reaches"] for e in game.scheduler.peek_event_queue() if e not in before}


async def play(registrar, session, alias: str | None = None, replay=None) -> tuple:
    """Run the simulation up to its next pause, or only through the turn `alias` with the answers of `replay`."""
    from story_simulator import turns

    stop = (lambda turn: turn is not None) if alias else None
    if alias:  # the clock was moved to its end when it paused
        end = character._event_ends(registrar)[alias][1]
        registrar.update(yaml_strings={SOURCE_KEY: f"simulation_clock:\n    - world_clock: {{value: {end}}}\n"})
    return await turns.Game(registrar, session, [], math.inf, stop_before=stop, resume_alias=alias, replay=replay).play()
