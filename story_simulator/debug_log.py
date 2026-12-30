"""A debug log of the simulation: how long each step, answer and function call took.

Every finished span is one JSON line in ``<save_dir>/debug_log.jsonl``:

- ``id``, ``parent`` (the span it ran inside), ``kind`` and ``name``:
  ``step`` (a stage of the event loop, by function name), ``agent`` (who
  answered: ``character:<who>``, ``keyed_subagent``, ``host``, ``human``, ...)
  or ``call`` (a function worth timing, by name);
- ``event`` (alias) and ``world_time``, taken from the span around it if
  it has none of its own;
- ``start`` (wall clock, UTC), ``ms``, and ``status``: ``ok``, ``paused``
  (the turn stopped for an outside answer), ``error`` (with the exception's
  type as ``error``) or ``waiting`` (see `waiting`);
- ``entries``: the write-log entries written during it, which tie it to
  the state of the data then;
- ``n``: for registry reads, how many the line adds up (one line per
  function and enclosing span; the time a lazy query takes to run later
  counts as the enclosing span's own).

The player sees this log in the world viewer, so it never holds prompts,
answers, argument values or error messages: `Span.note` drops every field
not in FIELDS. Nothing here ever raises into the simulation.

To time something new, for a later question:

- a function: put ``@timed("call")`` (or ``"step"``) on it. It is recorded
  whenever it runs inside another span; one that is called from outside
  needs ``save_dir=``, a function of its arguments giving the save.
- a few lines: ``with Span("call", "a_name"):``.
- one more fact about a span: ``Span.current().note(field=...)`` from
  inside it, with the field added to FIELDS if no text of the story can end up in it.

The viewer's Debug tab lists any new span with no change there.

Who answered is recorded with each character's answer, for the turn record
(scripts/playthrough/turn_record.py): ``expected`` (who is set to answer),
``answerer`` or the reply's own ``model`` (who did), ``replies`` (more than one
is a retry), and a `fingerprint` and length of the prompt and the answer.

Components
----------
- how: How can one tell where a turn's minutes went?
- how_parent: story_sim_core_simulation
"""

from __future__ import annotations

import functools
import hashlib
import inspect
import json
import time
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path

from emc2p.registrar import Registrar

from story_simulator.resolve import NeedsExternalInput

# The log's file name, inside the save directory.
LOG_FILENAME = "debug_log.jsonl"

# Past this size the older half is dropped, since the log is committed with its save.
MAX_BYTES = 1_000_000

# The only facts a span may record beyond its name and times; none can hold text of the story.
# (`why`: the reasons a character was called, as `character._call_reasons` words them.)
FIELDS = {"event", "world_time", "model", "tokens_in", "tokens_out", "step", "n", "expected", "answerer", "replies", "why",
          "prompt_sha", "prompt_chars", "answer_sha", "answer_chars"}

# Told of every span that opens or closes and every pause, when set (story_simulator.live_status.Watcher).
watcher = None

# The innermost span now running.
_current: ContextVar[Span | None] = ContextVar("debug_log_span", default=None)


def fingerprint(text: str) -> str:
    """A short hash of `text`, to check a copy kept elsewhere against.

    Components
    ----------
    - how: How can a prompt be checked later without the log holding any of the words?
    """
    return hashlib.sha256(text.encode()).hexdigest()[:16]


class Span:
    """Times the block it wraps and logs it once finished; an exception passes through untouched.

    `save_dir` (a path, or a function returning one) is only needed by a
    span with none around it; with neither, nothing is logged.

    Components
    ----------
    - how: How is one stretch of work timed, inside whatever else is being timed?
    """

    def __init__(self, kind: str, name: str, save_dir=None, **fields):
        """Describe what is about to run."""
        self.kind, self.name, self.save_dir = kind, name, save_dir
        self.fields, self.entries, self.reads = {}, [], {}
        self.id, self.parent, self.token = uuid.uuid4().hex[:10], None, None
        self.note(**fields)

    def note(self, add: bool = False, **fields) -> None:
        """Set facts of the record, or with `add` add to number ones, dropping None and any not in FIELDS."""
        for k, v in fields.items():
            if k in FIELDS and v is not None:
                self.fields[k] = self.fields.get(k, 0) + v if add else v[:120] if isinstance(v, str) else v

    @staticmethod
    def current() -> Span:
        """The innermost span now running, for code deep inside to note facts on; one that is never logged if none is."""
        return _current.get() or Span("call", "none")

    def __enter__(self) -> Span:
        """Start the clock."""
        try:
            self.parent = _current.get()
            if self.parent:
                self.save_dir = self.parent.save_dir
                self.fields = {k: v for k, v in self.parent.fields.items() if k in ("event", "world_time")} | self.fields
            elif callable(self.save_dir):
                self.save_dir = self.save_dir()
            self.token = _current.set(self)
            if watcher:
                watcher.entered(self)
        except Exception:  # noqa: BLE001 -- timing must never break a turn
            self.save_dir = None
        self.start, self.began = datetime.now(timezone.utc), time.perf_counter()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        """Stop the clock and log the record, and one more per registry read function used directly inside."""
        try:
            ms = (time.perf_counter() - self.began) * 1000
            if self.token:
                _current.reset(self.token)
            if watcher:
                watcher.left(self, exc_type)
            if not self.save_dir:
                return
            status = "ok" if exc_type is None else "paused" if issubclass(exc_type, NeedsExternalInput) else "error"
            record = {
                "id": self.id, "parent": self.parent and self.parent.id, "kind": self.kind, "name": self.name, **self.fields,
                "start": self.start.isoformat(timespec="milliseconds"), "ms": round(ms, 2), "status": status,
                "error": exc_type.__name__ if status == "error" else None, "entries": self.entries,
            }
            where = {k: v for k, v in record.items() if k in ("event", "world_time", "start")}
            reads = [{"id": f"{self.id}.{name}", "parent": self.id, "kind": "call", "name": name, **where,
                      "ms": round(total, 2), "status": "ok", "n": n} for name, (n, total) in self.reads.items()]
            _append(self.save_dir, [*reads, record])
            if self.parent:
                self.parent.entries += self.entries
        except Exception:  # noqa: BLE001 -- timing must never break a turn
            pass


def timed(kind: str, save_dir=None):
    """Decorator: every call of a plain or async function is a Span named after it.

    An argument called `alias` is taken as the event. `save_dir`, for a
    function also called with no span around it, gets the call's own
    arguments and returns the save directory.

    Components
    ----------
    - how: How does a whole function get measured with the body left alone?
    """

    def wrap(fn):
        """Return `fn`, timed."""
        names = list(inspect.signature(fn).parameters)

        def span(args, kwargs) -> Span:
            """The span for one call."""
            alias = {**dict(zip(names, args)), **kwargs}.get("alias")
            return Span(kind, fn.__name__, save_dir and (lambda: save_dir(*args, **kwargs)), event=alias)

        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def call(*args, **kwargs):
                """Await `fn` inside a span."""
                with span(args, kwargs):
                    return await fn(*args, **kwargs)
        else:
            @functools.wraps(fn)
            def call(*args, **kwargs):
                """Run `fn` inside a span."""
                with span(args, kwargs):
                    return fn(*args, **kwargs)
        return call

    return wrap


def _write(fn):
    """A registry write, timed, with the write-log entry it returns kept on its span.

    Components
    ----------
    - how: How is a step tied to the rows recorded during the step?
    - how_parent: story_simulator.debug_log.TimedRegistrar
    """

    @functools.wraps(fn)
    def call(*args, **kwargs):
        """Run the write inside a span."""
        with Span("call", fn.__name__) as span:
            entry = fn(*args, **kwargs)
            if args[0].row_cache:
                args[0].row_cache.clear()
            if isinstance(entry, int):
                span.entries.append(entry)
            return entry

    return call


def _read(name: str) -> property:
    """A registry read, counted and added up on the span around it rather than logged call by call.

    Components
    ----------
    - how: How are the many small lookups of a step measured without flooding the file?
    - how_parent: story_simulator.debug_log.TimedRegistrar
    """

    def get(self):
        """The registry's own method, timed when called."""
        method, span = getattr(self._registry, name), _current.get()
        if span is None:
            return method

        @functools.wraps(method)
        def call(*args, **kwargs):
            """Run the read and add its time."""
            began = time.perf_counter()
            try:
                return method(*args, **kwargs)
            finally:
                n, total = span.reads.get(name, (0, 0.0))
                span.reads[name] = (n + 1, total + (time.perf_counter() - began) * 1000)

        return call

    return property(get)


class TimedRegistrar(Registrar):
    """emc2p's Registrar, with its writes and the reads the event loop uses timed.

    Components
    ----------
    - how: How is database time told apart from the rest of a step?
    """

    # Rows already read since the last write, by component (story_simulator.character._rows);
    # None, no keeping, except while the event loop runs (core.held_writes).
    row_cache: dict | None = None

    update, retract, rewind = _write(Registrar.update), _write(Registrar.retract), _write(Registrar.rewind)
    view_current, safe_view_current = _read("view_current"), _read("safe_view_current")
    safe_view_live, get_entity_id = _read("safe_view_live"), _read("get_entity_id")


def waiting(who: str, event: str, step: str | None) -> None:
    """Log that the turn is now paused for `who` ("host", "human", ...) to answer.

    The record stays ``waiting``, with no ``ms``, until `answered` logs
    the same id again with the time it took. Keeping it in the file rather
    than in memory is what lets another process pick it up.

    Components
    ----------
    - how: How is the length of a pause measured, even across a restart?
    """
    try:
        if span := _current.get():
            _append(span.save_dir, [{
                "id": uuid.uuid4().hex[:10], "kind": "agent", "name": who, "event": event, "step": step,
                "start": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), "status": "waiting",
            }])
            if watcher:
                watcher.pause(who, event, step, time.time())
    except Exception:  # noqa: BLE001 -- timing must never break a turn
        pass


def answered(event: str) -> None:
    """Close `event`'s open wait: the answer came when the span now running (the resuming call) started.

    Components
    ----------
    - how: How is a pause matched with the call that resumes the turn?
    - how_parent: story_simulator.debug_log.waiting
    """
    try:
        span = _current.get()
        if span is None or not span.save_dir:
            return
        last = next((r for r in reversed(read_log(span.save_dir)) if r["status"] == "waiting" and r["event"] == event), None)
        if watcher:
            watcher.paused = None
        if last:
            ms = (span.start - datetime.fromisoformat(last["start"])).total_seconds() * 1000
            _append(span.save_dir, [last | {"ms": round(max(ms, 0), 2), "status": "ok"}])
    except Exception:  # noqa: BLE001 -- timing must never break a turn
        pass


def read_log(save_dir: str | Path) -> list[dict]:
    """Return the save's records, oldest finished first, each id once (as last logged); [] with no log.

    Components
    ----------
    - how: How is the record of times kept with a save?
    """
    path = Path(save_dir) / LOG_FILENAME
    if not path.is_file():
        return []
    records: dict[str, dict] = {}
    for line in path.read_text().splitlines():
        try:
            record = json.loads(line)
            records.pop(record["id"], None)
            records[record["id"]] = record
        except (ValueError, KeyError, TypeError):  # a line cut short by a killed process
            continue
    return list(records.values())


def _append(save_dir: str | Path, records: list[dict]) -> None:
    """Add records to the save's log, leaving out empty fields; drop the older half once past MAX_BYTES.

    Components
    ----------
    - how: How does the record of times stay small enough to commit?
    - how_parent: story_simulator.debug_log.read_log
    """
    path = Path(save_dir) / LOG_FILENAME
    text = "".join(json.dumps({k: v for k, v in r.items() if v not in (None, [])}) + "\n" for r in records)
    with path.open("a") as f:
        f.write(text)
    if path.stat().st_size > MAX_BYTES:
        lines = path.read_text().splitlines(keepends=True)
        tmp = path.with_name(f".{LOG_FILENAME}.tmp")
        tmp.write_text("".join(lines[len(lines) // 2:]))
        tmp.replace(path)
