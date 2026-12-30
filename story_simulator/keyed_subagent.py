"""The "keyed_subagent" event responder: a nested specialist call on
story-simulator's own API key.

Its own registry tool access is dispatched in-process rather than over
MCP (see `story_simulator.resolve`'s module docstring for the full
responder picture -- including the one case, its own time-budget
check-in, where it does still round-trip to the host over MCP -- and
`story_simulator.config.event_responder`/`keyed_subagent_model` for how
it's selected/configured).

The actual tool-calling loop (model completion, tool dispatch, iteration
cap, usage logging), the tool list, and the dispatch-by-name routing
itself all live in emc2p now (`emc2p.agents.tool_calling_loop.
run_tool_calling_loop`/`REGISTRAR_TOOL_SPECS`, `RegistrarSessions.
dispatch`) -- nothing story-simulator-specific about any of it, so none
of it stays duplicated here. This module supplies only what's actually
story-simulator's own: which model answers (`keyed_subagent_model()`),
and this world's already-open `story_simulator.core.registrar_sessions`
instance plus `session` identity, so `dispatch()`'s calls land in-process
(no MCP round-trip, no second subprocess) on this exact world's registrar
rather than a fresh one -- `call_keyed_subagent` already runs inside
story-simulator-mcp's own process.

`mcp_server.py`'s own tools -- start_world/advance_simulation, and
update_registry's preview/confirm_token flow -- are deliberately not
exposed here: keyed_subagent only ever answers one judgment call, it has
no business driving the simulation loop itself, and it has no reviewer of
its own to make a two-round-trip preview/confirm flow meaningful.

A character's own choice (`character` given) gets no tools at all: with
registry access a god could read others' secrets or write its own outcomes.

Components
----------
- how: How can AI answer without a host round trip?
- how_parent: story_sim_ai_judgment
"""

from __future__ import annotations

import json
import re
import time as _time
from pathlib import Path
from typing import Any

import litellm
from emc2p.agents.tool_calling_loop import REGISTRAR_TOOL_SPECS, run_tool_calling_loop

from story_simulator import core, debug_log
from story_simulator.config import character_model, keyed_subagent_model

REPO_ROOT = Path(__file__).parent.parent

# Append-only usage log, not per-session like HeadlessSession's own
# usage.json -- multiple concurrent MCP subprocesses may write here. Gitignored.
CHECK_COLLISIONS_SPEC: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "check_collisions",
        "description": (
            "Report which solid bodies `alias` collides with and which regions it's inside, "
            "at its current position or at a hypothetical x/y/z (e.g. a parking spot's center)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "alias": {"type": "string"},
                "x": {"type": "number"},
                "y": {"type": "number"},
                "z": {"type": "number"},
            },
            "required": ["alias"],
            "additionalProperties": False,
        },
    },
}

USAGE_LOG_PATH = REPO_ROOT / ".keyed_subagent_usage.jsonl"

# TEMPORARY diagnostic instrumentation (#70): logs each update_registry
# call (prompt, prior state, args, result) for post-hoc misfire debugging.
WRITE_TRACE_LOG_PATH = REPO_ROOT / ".write_call_trace.jsonl"

# Words that would give a character a mouth (none has one).
_MOUTH_WORDS = re.compile(r"\b(mouth|mouths|lips?|teeth|tongue|smil\w*|grin\w*|frown\w*|voice|aloud)\b", re.I)


def _log_write_call(record: dict[str, Any]) -> None:
    """Append one record to the write-call trace; never raises.

    Components
    ----------
    - how: How are misfired writes debugged?
    - how_parent: story_sim_keyed_subagent_logs
    """
    try:
        with WRITE_TRACE_LOG_PATH.open("a") as f:
            f.write(json.dumps(record, default=str) + "\n")
    except Exception:  # noqa: BLE001 -- diagnostic-only, never break the actual call
        pass


def _log_character_usage(response: Any, actor: str, latency_s: float) -> None:
    """Append a character's call's tokens/cost/latency to USAGE_LOG_PATH; never raises.

    The loop's own usage log can't say who a call was for.

    Components
    ----------
    - how: How is a god's call's cost recorded?
    - how_parent: story_sim_keyed_subagent_logs
    """
    try:
        usage = getattr(response, "usage", None)
        try:
            cost = litellm.completion_cost(completion_response=response)
        except Exception:  # noqa: BLE001 -- unknown pricing is fine
            cost = None
        record = {
            "timestamp": _time.time(),
            "actor": actor,
            "model": getattr(response, "model", None),
            "prompt_tokens": getattr(usage, "prompt_tokens", None),
            "completion_tokens": getattr(usage, "completion_tokens", None),
            "cost_usd": cost,
            "latency_s": round(latency_s, 3),
        }
        with USAGE_LOG_PATH.open("a") as f:
            f.write(json.dumps(record) + "\n")
    except Exception:  # noqa: BLE001 -- diagnostic only
        pass


def _note_reply(response: Any) -> None:
    """Add one model reply's model name and token counts to the answer's debug-log span; never raises.

    Components
    ----------
    - how: How is the size of an AI answer kept beside the time taken?
    - how_parent: _log_character_usage
    """
    try:
        usage, span = getattr(response, "usage", None), debug_log.Span.current()
        span.note(model=getattr(response, "model", None))
        span.note(add=True, replies=1, tokens_in=getattr(usage, "prompt_tokens", None), tokens_out=getattr(usage, "completion_tokens", None))
    except Exception:  # noqa: BLE001 -- diagnostic only
        pass


def _refuse_tools(name: str, arguments: dict[str, Any]) -> str:
    """Dispatch for a character: every tool call is refused.

    Components
    ----------
    - how: How is a god kept from reading or writing the registry?
    """
    raise PermissionError(f"a character has no tools (asked for {name})")


async def _answer_as_character(prompt: str, session: Any, origin: str, who: str) -> str:
    """`who`'s own answer to `prompt`: one tool-less completion from `character_model()`.

    An answer that gives them a mouth is asked for once more.

    Components
    ----------
    - how: How is a god asked for a choice?
    """
    actor = f"character:{who}"
    answer = ""

    def on_response(response: Any) -> None:
        """Log the reply's cost and size."""
        _log_character_usage(response, actor, _time.monotonic() - started)
        _note_reply(response)

    for _ in range(2):
        started = _time.monotonic()
        answer = await run_tool_calling_loop(
            prompt,
            model=character_model(),
            dispatch=_refuse_tools,
            tools=None,  # omitted from the request; providers reject an empty list
            max_iterations=0,  # one completion: a made-up tool call is never even dispatched
            on_response=on_response,
            trace_path=core.registrar_sessions.get_trace_path(session),
            trace_actor=actor,
            trace_origin=origin or None,
        )
        answer = answer.strip()
        if not _MOUTH_WORDS.search(answer):
            break
        # Ask once more, without naming the word back to the model in the instruction.
        prompt = (
            f"{prompt}\n\nYou answered:\n{answer}\n\n"
            "Rewrite that, describing only your eyes, hands, body and what you hold."
        )
    return answer


async def call_keyed_subagent(prompt: str, session: Any, origin: str = "", character: str = "") -> str:
    """Answer one already-framed judgment prompt via `keyed_subagent_model()`,
    with real registry access so it can actually persist what it decides.

    Access to view_registry/view_entity/update_registry/consolidate_review,
    not just narrating it.

    `session` is the same MCP session id `core.registrar_sessions` already
    keys its `_registrars`/`_export_dirs` off of -- passed through from
    `TurnReplay.resolve` (see that module) so `dispatch()`'s calls below
    land on this exact world's already-open registrar, not a fresh one.

    `origin` is the request's own `JudgmentRequest.origin` (which function
    -- e.g. `core.resolve_event` vs. `core.plan_events` -- constructed
    `prompt`), recorded in the trace alongside it rather than folded into
    `prompt` itself: distinguishing the two matters for understanding
    what actually happened, but a responder has no need to see it to
    answer the prompt.

    `character`, if given, is who answers: on their own model, with no
    tools (`_answer_as_character`).

    Components
    ----------
    - how: How does the keyed subagent answer and persist a decision?
    """
    if character:
        with debug_log.Span("agent", f"character:{character}") as span:
            span.note(expected=character_model(), prompt_sha=debug_log.fingerprint(prompt), prompt_chars=len(prompt))
            answer = await _answer_as_character(prompt, session, origin, character)
            span.note(answer_sha=debug_log.fingerprint(answer), answer_chars=len(answer))
            return answer

    def _dispatch(name: str, arguments: dict[str, Any]) -> str:
        """Route a tool call to this world's registrar, tracing update_registry calls."""
        if name == "check_collisions":
            return json.dumps(core.check_collisions(session, **arguments))
        if name != "update_registry":
            return core.registrar_sessions.dispatch(session, name, arguments)

        registrar = core.registrar_sessions.get_registrar(session)
        registry_before = registrar.summarize_components()
        record: dict[str, Any] = {
            "timestamp": _time.time(),
            "prompt": prompt,
            "arguments": arguments,
            "registry_before": registry_before,
        }
        try:
            result = core.registrar_sessions.dispatch(session, name, arguments)
        except Exception as exc:  # noqa: BLE001 -- log then let the caller's own handling see it
            record["error"] = str(exc)
            _log_write_call(record)
            raise
        record["result"] = result
        _log_write_call(record)
        return result

    with debug_log.Span("agent", "keyed_subagent"):
        return await run_tool_calling_loop(
            prompt,
            model=keyed_subagent_model(),
            dispatch=_dispatch,
            tools=[*REGISTRAR_TOOL_SPECS, CHECK_COLLISIONS_SPEC],
            usage_log_path=USAGE_LOG_PATH,
            on_response=_note_reply,
            trace_path=core.registrar_sessions.get_trace_path(session),
            trace_actor="keyed_subagent",
            trace_origin=origin or None,
        )
