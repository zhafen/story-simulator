"""Shared configuration: file paths, source identifiers, and credential lookup.

Every other story_simulator module imports from here rather than
hardcoding these paths/constants itself.

Components
----------
- how: How does each save find a database?
- how_parent:
      value: story_sim_world_state
      note: Also holds the responder settings ai_judgment uses.
"""

import hashlib
import os
import urllib.parse
from pathlib import Path

# The story-simulator's own component/field schema (position, event,
# ...). Every base_etl call needs this in `input_dirs`, or types go unvalidated.
MANIFEST_DIR = Path(__file__).parent.parent / "manifest"

# The tracked, ever-growing "living world" save data -- a `scenario_dir`
# a caller can pass to `start_world` instead of the plain default.
LIVING_WORLD_DIR = Path(__file__).parent.parent / "data" / "living_world"

# A plain, hand-authored starting scenario (the player, a door, an empty
# expanse), with none of the living world's teleport/history mechanic.
DEFAULT_WORLD_DIR = Path(__file__).parent.parent / "data" / "default"


# Registry backend: any ibis.connect-resolvable URL works; Postgres is the
# default and verified one, matching GitHub Actions' `postgres:` service container.
DEFAULT_DATABASE_DSN = "postgresql://postgres:postgres@localhost:5432/postgres"


def resolve_database_dsn() -> str:
    """Read the registry database's connection string, minus any save's own schema.

    Components
    ----------
    - how: How is the database connection string chosen?
    - how_parent: story_sim_config_database
    """
    return os.environ.get("STORY_SIM_DATABASE_DSN") or DEFAULT_DATABASE_DSN


def registry_schema_name(save_dir: Path) -> str:
    """Derive a stable schema name for `save_dir`'s registry data.

    "Schema" here means a database namespace, not a table's column
    structure -- every save's registry has the same table names, so each
    save needs its own schema to avoid colliding with another save's.

    A hash of the resolved absolute path, not the path itself: a SQL
    identifier can't safely hold arbitrary path characters (dashes, dots,
    case), so hashing sidesteps sanitizing while still mapping the same
    save_dir to the same schema on every reopen.

    Components
    ----------
    - how: How do saves avoid colliding in one database?
    - how_parent: story_sim_config_database
    """
    digest = hashlib.sha256(str(Path(save_dir).resolve()).encode()).hexdigest()
    return f"save_{digest[:24]}"


def registry_url(save_dir: Path) -> str:
    """Return the `ibis.connect`-able URL for `save_dir`'s registry schema.

    Scoped to that save's own schema via the `schema` query param.
    Connecting doesn't create the schema -- an unknown schema is silently
    skipped rather than erroring, so callers must create it first (see
    core._ensure_postgres_schema).

    Postgres specifically: a live MCP session needs its connection to stay
    open for the whole session while other processes read/write
    concurrently.

    Components
    ----------
    - how: How does the registrar connect to a save's schema?
    - how_parent: story_sim_config_database
    """
    __iacs__ = {"solution of": "story_simulator_mission.concurrent_readable_registry"}
    dsn = resolve_database_dsn()
    schema = registry_schema_name(save_dir)
    separator = "&" if urllib.parse.urlparse(dsn).query else "?"
    return f"{dsn}{separator}schema={schema}"


def resolve_anthropic_api_key() -> str | None:
    """Read the Anthropic API key from its app-specific env var.

    Some hosting environments reserve ANTHROPIC_API_KEY for their own
    credential plumbing and strip user-supplied values, so the key is read
    from STORY_SIM_ANTHROPIC_API_KEY instead. Returning None falls back to
    each SDK/LiteLLM's own ANTHROPIC_API_KEY auto-discovery.

    Only covers Anthropic-flavored `model:` strings; other providers rely
    on LiteLLM's own env-var discovery instead (e.g. OPENAI_API_KEY).

    Components
    ----------
    - how: How is story-simulator's own Anthropic key found?
    - how_parent: story_sim_config_judgment
    """
    return os.environ.get("STORY_SIM_ANTHROPIC_API_KEY") or None

_EVENT_RESPONDERS = ("host", "subagent", "keyed_subagent")

# LiteLLM model string `keyed_subagent_model()` falls back to -- any
# provider LiteLLM supports; DeepSeek is the current pick.
DEFAULT_KEYED_SUBAGENT_MODEL = "deepseek/deepseek-chat"

# Wall-clock seconds `keyed_subagent_time_budget_seconds()` falls back to.
#
# NOT bounded by a ~60s Claude Code per-MCP-tool-call timeout -- that
# figure (an earlier version of this comment's own assumption) turns out
# to only be a per-request "time to first byte" timer for HTTP/SSE/
# connector MCP servers; per
# https://code.claude.com/docs/en/mcp.md#mcp-tool-call-timeouts, "Stdio
# and WebSocket servers have no per-request timer" -- story-simulator-mcp
# is stdio (spawned once, long-lived, via .mcp.json). The real applicable
# ceiling for a stdio server is the *idle* timeout (default 30 minutes:
# no response and no progress notification at all), not a wall-clock cap
# on one call (MCP_TOOL_TIMEOUT's own default, when unset, is ~28 hours).
# 300s (five minutes) is comfortably under that 30-minute idle window even
# accounting for a slow driver model, while still keeping some periodic
# check-in cadence rather than letting one call run unbounded -- see
# issue #76 for actually closing that gap properly (MCP progress
# notifications during keyed_subagent's own loop, so it never needs to
# check in via the client at all).
DEFAULT_KEYED_SUBAGENT_TIME_BUDGET_SECONDS = 300.0


def event_responder() -> str:
    """Which responder `core.resolve_event` should ask each time a base
    event's end_time is reached.

    "host" (default -- the connected agent decides inline, from its own
    accumulated context), "subagent" (ask it to delegate to its own
    isolated subagent mechanism instead, e.g. Claude Code's Agent/Task
    tool), or "keyed_subagent" (answered directly, in-process, via
    `keyed_subagent_model()` and story-simulator's own API key, with its
    own registry tool access dispatched in-process rather than over MCP
    -- though it still checks in with the host over MCP once its own
    time budget runs out) -- see `story_simulator.resolve`'s module
    docstring for what each buys and "subagent"'s one known gap.

    Read from STORY_SIM_RESPONDER rather than a `start_world`
    argument -- a deployment-wide choice about how its connected agent
    should be used, not something that varies save to save. Defaults to
    "host" (today's only behavior) so nothing changes for a deployment
    that hasn't opted in. An unrecognized value raises rather than
    silently falling back to "host", so a typo'd env var fails loud
    instead of quietly never delegating.

    Components
    ----------
    - how: How is the responder chosen?
    - how_parent: story_sim_config_judgment
    """
    value = os.environ.get("STORY_SIM_RESPONDER", "host")
    if value not in _EVENT_RESPONDERS:
        raise ValueError(f"STORY_SIM_RESPONDER must be one of {_EVENT_RESPONDERS}, got {value!r}")
    return value


def keyed_subagent_model() -> str:
    """Which LiteLLM model string the "keyed_subagent" responder calls
    directly (see `story_simulator.resolve`/`story_simulator.keyed_subagent`).

    Read from STORY_SIM_SUBAGENT_MODEL so swapping models (DeepSeek, a
    Groq-hosted Llama, ...) is a config change, not a code change; the
    corresponding API key is resolved by LiteLLM itself from whichever
    env var that provider's LiteLLM integration expects (e.g.
    DEEPSEEK_API_KEY), not from anything in this module.

    Components
    ----------
    - how: How is the in-process responder's LLM chosen?
    - how_parent: story_sim_config_keyed_subagent
    """
    return os.environ.get("STORY_SIM_SUBAGENT_MODEL", DEFAULT_KEYED_SUBAGENT_MODEL)


def keyed_subagent_time_budget_seconds() -> float:
    """How many wall-clock seconds the "keyed_subagent" responder may
    keep answering judgment calls inline before checking in with the host.

    Checked within one `advance_simulation` call, instead of continuing
    unattended -- see `story_simulator.resolve.TurnReplay.resolve`. Read
    from STORY_SIM_SUBAGENT_TIME_BUDGET_SECONDS.

    Components
    ----------
    - how: How is unattended running bounded?
    - how_parent: story_sim_config_keyed_subagent
    """
    return float(
        os.environ.get(
            "STORY_SIM_SUBAGENT_TIME_BUDGET_SECONDS", DEFAULT_KEYED_SUBAGENT_TIME_BUDGET_SECONDS
        )
    )


def model_driven_characters() -> list[str]:
    """Which characters' own check-in choices come from `character_model()`
    by default (see `story_simulator.character`).

    Read from STORY_SIM_MODEL_CHARACTERS (comma-separated aliases, e.g.
    "owzek,anhes,dolris,instes"); empty by default, so nothing changes
    unless a deployment opts in. A session can override it through
    advance_simulation's `model_characters`. The player is never
    model-driven, whatever is listed.

    Components
    ----------
    - how: How does the host choose which characters a model plays?
    - how_parent: story_sim_config_keyed_subagent
    """
    return [c.strip() for c in os.environ.get("STORY_SIM_MODEL_CHARACTERS", "").split(",") if c.strip()]


def character_model() -> str:
    """Which LiteLLM model string answers a model-driven character's choice.

    Read from STORY_SIM_CHARACTER_MODEL, else `keyed_subagent_model()`
    (DeepSeek by default).

    Components
    ----------
    - how: How is a god's LLM chosen?
    - how_parent: story_sim_config_keyed_subagent
    """
    return os.environ.get("STORY_SIM_CHARACTER_MODEL") or keyed_subagent_model()


def instant_speech() -> bool:
    """Whether hearers get a line whole the moment it starts, like a chat message, instead of hearing it as it is said.

    Read from STORY_SIM_INSTANT_SPEECH: "yes" or "no" (the default). Either
    way saying a line keeps its speaker busy for as long as it takes.

    Components
    ----------
    - how: How is it chosen whether lines are delivered at once?
    - how_parent: story_sim_talk_takes_time
    """
    value = os.environ.get("STORY_SIM_INSTANT_SPEECH", "no").strip().lower()
    if value not in ("yes", "no"):
        raise ValueError(f"STORY_SIM_INSTANT_SPEECH must be yes or no, got {value!r}")
    return value == "yes"
