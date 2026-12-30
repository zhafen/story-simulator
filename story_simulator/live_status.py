"""Where the simulation is right now, written to a small file others can read while a turn runs.

A playthrough's server handles one request at a time and answers nothing
meanwhile, so nobody can ask it what it is doing. A `Watcher` in it does
the telling: a second thread that looks, a few times a second, at which
function the main thread is in (or, while it awaits an answer, which
coroutine), and replaces the file with what it sees. The debug log's spans
wake it as they open and close and tell it the event and the stage. It
reads nothing from the registry and never touches the simulation.

The file holds names, times and stages, never a prompt, answer or argument.
`scripts/playthrough/status.py` reads it.

Components
----------
- how: How can one see what a busy server is doing at this moment?
- how_parent: story_simulator.debug_log
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from story_simulator import debug_log

ROOT = Path(__file__).resolve().parent.parent

# The workflow's stages in order: (id, what a reader sees).
STAGES = [
    ("pop", "Next event picked"),
    ("perceive", "What they perceive gathered, prompt built"),
    ("ask", "Character asked"),
    ("answer", "Answer received"),
    ("settle", "Outcome settled (by rule or the host)"),
    ("plan", "Consequences planned"),
    ("schedule", "Next check-ins scheduled"),
    ("write", "Rows written and exported"),
    ("save", "World saved to git, viewer rebuilt"),
]
_ORDER = [stage for stage, _ in STAGES]

# Which stage a function or span belongs to; the innermost one found decides.
_STAGE_OF = {
    "pop_event": "pop", "is_event_valid": "pop", "drop_sat_out_check_ins": "pop", "advance_clock": "pop",
    "choose": "perceive", "call_keyed_subagent": "ask", "_load_pending": "answer", "_resolve_args": "answer",
    "resolve_event": "settle", "quiet_rows": "settle", "settled_by_rule": "settle", "plan_events": "plan",
    "schedule_next_check_in": "schedule", "schedule_untimed_check_ins": "schedule", "schedule_news_check_ins": "schedule",
    "update": "write", "update_registry": "write", "retract": "write", "rewind": "write", "flush_writes": "write",
    "_export_registry": "write", "_export_now": "write", "refresh_viewer": "write",
}
# A pause for an outside answer, by the step it is for.
STEP_STAGE = {"choose": "ask", "resolve": "settle", "plan": "plan"}

_CHECK_IN = re.compile(r"(?P<who>.+)_check_in_\d+$")
_HOW = re.compile(r"^\s*- how: (.+)$", re.M)
_DATABASE = re.compile(r"/site-packages/(psycopg|adbc_\w+|duckdb)/")
_PACKAGE = re.compile(r"/site-packages/(emc2p|litellm|ibis)/(.+)\.py$")
_OWN_PLUMBING = {"debug_log.py", "live_status.py"}


def _frames(thread_id: int, loop) -> list:
    """The frames `thread_id` is in, outermost first, with the coroutines that wait for the innermost.

    The workflow's graph runs each step as a task of its own, so the
    stack alone doesn't show the coroutines around it. They go where the
    event loop took over, oldest task first: a task is always made by
    the one that waits for it.

    Components
    ----------
    - how: How is the function now running found from outside the thread?
    """
    frame, out = sys._current_frames().get(thread_id), []
    while frame:
        out.append(frame)
        frame = frame.f_back
    out.reverse()
    at = next((i for i, f in enumerate(out, 1) if f.f_code.co_name == "_run_once"), None)
    if at is None or loop is None:
        return out
    waiting = []
    for task in sorted(asyncio.all_tasks(loop), key=_made):
        step = task.get_coro()
        while (inner := getattr(step, "cr_frame", None)) is not None:
            if inner not in out:
                waiting.append(inner)
            step = step.cr_await
    return out[:at] + waiting + out[at:]


def _made(task: asyncio.Task) -> int:
    """When `task` was made, as asyncio numbers them in their names.

    Components
    ----------
    - how: How is the outer of two waiting tasks told?
    - how_parent: story_simulator.live_status._frames
    """
    number = task.get_name().rpartition("-")[2]
    return int(number) if number.isdigit() else 0


def _named(frame) -> dict | None:
    """A frame of this project as {name, function, how}: its dotted name, bare name and docstring question; None for any other.

    Components
    ----------
    - how: How does a line of a stack trace become a name with a purpose?
    """
    code = frame.f_code
    path = Path(code.co_filename)
    if path.name in _OWN_PLUMBING or code.co_name.startswith("<") or ".venv" in path.parts or not path.is_relative_to(ROOT):
        return None
    doc = code.co_consts[0] if code.co_consts and isinstance(code.co_consts[0], str) else ""
    how = _HOW.search(doc)
    module = ".".join(path.relative_to(ROOT).with_suffix("").parts)
    return {"name": f"{module}.{code.co_qualname.replace('.<locals>', '')}", "function": code.co_name, "how": how and how[1].strip()}


class Watcher:
    """Follows the main thread and keeps the status file current; one per server.

    Set as `debug_log.watcher` by `start`. Everything the main thread calls
    here only sets attributes; the watcher's own thread does the looking
    and the writing, at most every `least` seconds.

    Components
    ----------
    - how: How is the state of a turn kept readable at no cost to the turn?
    """

    def __init__(self, path: str | Path, save: str = "", loop=None, gods: str = "", least: float = 0.1, every: float = 0.25):
        """Describe what is watched: `save`, the event `loop` it runs on, and who answers for the `gods` here."""
        self.path, self.save, self.loop, self.gods = Path(path), save, loop, gods
        self.least, self.every = least, every
        self.thread_id, self.wake = threading.get_ident(), threading.Event()
        self.span = self.request = self.paused = self.error = self.event = self.world_time = None
        self.visited: set[str] = set()
        self.idle_since = time.time()
        self._function: tuple = (None, 0.0)
        self._stage: str | None = None

    def start(self) -> Watcher:
        """Begin watching the calling thread. Picks up a pause an earlier server left open.

        Components
        ----------
        - how: How does a restarted server know what the world was waiting for?
        """
        try:
            last = next((r for r in reversed(debug_log.read_log(self.save)) if r["kind"] == "agent"), None)
            if last and last["status"] == "waiting":
                since = debug_log.datetime.fromisoformat(last["start"]).timestamp()
                self.event = last["event"]
                self.pause(last["name"], last["event"], last.get("step"), since)
        except Exception:  # noqa: BLE001 -- only ever informative
            pass
        debug_log.watcher = self
        threading.Thread(target=self._run, daemon=True, name="live_status").start()
        return self

    def entered(self, span) -> None:
        """A span opened: note its event and stage."""
        if span.name == "pop_event":
            self.event, self.world_time, self.visited, self.paused = None, None, set(), None
        event = span.fields.get("event")
        if event and event != self.event:
            self.visited = self.visited if self.event is None else set()
            self.event = event
        stage = "ask" if span.kind == "agent" else _STAGE_OF.get(span.name)
        if stage == "settle" and "ask" in self.visited:
            self.visited.add("answer")
        if stage:
            self.visited.add(stage)
        self.span = span
        self.wake.set()

    def pause(self, on: str, event: str, step: str | None, since: float) -> None:
        """The turn stopped for `on` (host, human) to answer `event`'s `step`; it got at least as far as that.

        Components
        ----------
        - how: How is a turn that stopped for somebody told from one that is over?
        """
        self.paused = {"on": on, "event": event, "step": step, "since": since}
        self.visited |= {"pop", STEP_STAGE.get(step, "pop")} | ({"perceive"} if step == "choose" else set())

    def left(self, span, exc_type) -> None:
        """A span closed: note an answer that came, or what went wrong."""
        if span.name == "pop_event":
            self.event = span.fields.get("event") or self.event
        if span.kind == "agent" and exc_type is None:
            self.visited.add("answer")
        if span.parent is None:
            failed = exc_type is not None
            if failed or span.name.startswith("advance_"):
                self.error = {"type": exc_type.__name__, "at": time.time(), "in": span.name, "event": self.event} if failed else None
        self.world_time = span.fields.get("world_time", self.world_time)
        self.span = span.parent
        self.wake.set()

    @contextmanager
    def during(self, what: str):
        """Mark a request to the server as under way, described as `what`.

        Components
        ----------
        - how: How is a busy server told from one with nothing to do?
        """
        self.request, self._stage = {"what": what, "since": time.time()}, None
        self.wake.set()
        try:
            yield
        finally:
            self.request, self.idle_since = None, time.time()
            self.wake.set()

    def snapshot(self) -> dict:
        """What the file says: the event, its stage, the function running and what it waits on.

        Components
        ----------
        - how: Which facts say where a turn is?
        """
        now, span, paused = time.time(), self.span, self.paused
        busy = bool(self.request or span)
        out = {"pid": os.getpid(), "save": self.save, "gods": self.gods, "sampled": now, "busy": busy, "request": self.request,
               "event": self.event, "world_time": self.world_time, "visited": [s for s in _ORDER if s in self.visited],
               "paused": paused, "error": self.error}
        if not busy:
            if paused:
                out |= {"event": paused["event"], "stage": STEP_STAGE.get(paused["step"]), "waiting_on": paused["on"], "since": paused["since"]}
            else:
                out |= {"since": self.idle_since}
            return out | self._who(out["event"])
        frames = _frames(self.thread_id, self.loop)
        own = [n for n in map(_named, frames) if n]
        here = own[-1] if own else {"name": None, "function": None, "how": None}
        if here["name"] != self._function[0]:
            self._function = (here["name"], now)
        # Between two stages (the loop's own few lines) it is still the last one seen.
        self._stage = stage = next((s for n in reversed(own) if (s := _STAGE_OF.get(n["function"]))), self._stage)
        package = next((f"{m[1]}.{m[2].replace('/', '.')}.{f.f_code.co_qualname}" for f in reversed(frames) if (m := _PACKAGE.search(f.f_code.co_filename))), None)
        on = None
        if span is not None and span.kind == "agent":
            on = "agent" if self.gods == "session" and span.name.startswith("character:") else "API"
        elif frames and any(_DATABASE.search(f.f_code.co_filename) for f in frames):
            on = "database"
        elif here["function"] == "files" and frames[-1].f_code.co_name == "files":
            on = "git"
        since = span.start.timestamp() if span is not None and span.kind == "agent" else self._function[1]
        return out | self._who(self.event) | {
            "stage": stage, "function": here["name"], "how": here["how"], "chain": [n["name"] for n in own], "inside": package,
            "since": since, "waiting_on": on, "span": span and {"name": span.name, "since": span.start.timestamp()},
        }

    @staticmethod
    def _who(event: str | None) -> dict:
        """The character whose check-in `event` is, if it is one.

        Components
        ----------
        - how: How is the person behind a happening named?
        """
        m = _CHECK_IN.match(event or "")
        return {"who": m["who"] if m else None}

    def write(self) -> None:
        """Replace the file with a new snapshot, in one step.

        Components
        ----------
        - how: How does a reader never see half a status?
        """
        tmp = self.path.with_name(f".{self.path.name}.tmp")
        tmp.write_text(json.dumps(self.snapshot()))
        tmp.replace(self.path)

    def _run(self) -> None:
        """The watcher's thread: write when woken, every `every` seconds while busy, and rarely while idle."""
        while True:
            self.wake.clear()
            try:
                self.write()
            except Exception:  # noqa: BLE001 -- a status must never cost a turn; the reader sees it go stale
                pass
            time.sleep(self.least)
            self.wake.wait(self.every if self.request or self.span else 5)
