"""Shared fixtures/helpers for story-simulator's own top-level test suite.

Components
----------
- how: How do the top-level tests share fixtures?
- how_parent: story_sim_test_infrastructure
"""

from unittest.mock import MagicMock

from story_simulator import core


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
