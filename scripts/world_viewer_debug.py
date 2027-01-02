"""Read a save's debug log into what the world viewer's Debug and Workflow tabs show.

The log (story_simulator/debug_log.py) is a flat list of timed spans. The
tab wants one row per event the loop processed: all the calls that worked
on it, the waits for an outside answer between them, and what the host
called meanwhile. Times come from the log, the rows an event wrote from the
save's write log, matched to the exported history the page already carries.

Components
----------
- how: How does the world viewer turn a flat list of times into one row per happening?
- how_parent: scripts.build_world_viewer.build
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime
from fnmatch import fnmatchcase
from pathlib import Path
from statistics import median

from emc2p.mcp_server import SOURCE_KEY, WRITE_LOG_FILENAME
from emc2p.registry import row_key
from emc2p.utils import dhash
from story_simulator.debug_log import read_log
from story_simulator.workflow_graph import graph

from world_viewer_timeline import page_row, private_thought

# How many events, newest first, the page carries.
LIMIT = 40


def debug_view(save_dir: Path, history: dict[str, list[dict]], index: dict[int, int], limit: int = LIMIT, since: float | None = None) -> dict | None:
    """Return the Debug tab's data, or None if the save has no debug log.

    `history` is every history row by entity, in file order, and `index`
    the place in the page of each that the player may see, by the row's
    id(). This tab alone also holds the others, in full, as each step's
    ``kept``, for looking into what went wrong, save for private thoughts. ``steps`` holds the
    newest `limit` events, newest first, ``total`` how many the log has,
    and ``summary`` the times of every span in the log by kind and name.
    `since` leaves out what ran before the world first reached that time.

    Components
    ----------
    - how: How are the times and the rows written put together for the page?
    """
    records = read_log(save_dir)
    if since is not None:
        first = min((r["start"] for r in records if (r.get("world_time") or 0) >= since), default="~")
        records = [r for r in records if r["start"] >= first]
    if not records:
        return None
    nodes = nest(records)
    steps = events(nodes)
    shown = steps[:limit]
    for s in shown:  # reopening a save loads all of it: not rows this step came up with, and far too many to carry
        if s["name"] == "start_world":
            s["entries"] = []
    wrote, kept = written_rows(save_dir, history, index, {e for s in shown for e in s["entries"]})
    for s in shown:
        entries = s.pop("entries")
        s["rows"] = sorted(i for e in entries for i in wrote.get(e, []))
        if unseen := [r for e in entries for r in kept.get(e, [])]:
            s["kept"] = unseen
    # Who was given a check-in at an event's time, only where this tab already lists its timing.
    listed = {r[0] for s in shown for r in s.get("kept", []) if r[1] == "event"}
    planned = scheduled(history, listed, index)
    hide_whispers(shown, history)
    for s in shown:
        if s["t"] is not None and s["path"] and (coming := planned.get(round(s["t"], 4))):
            s["next"] = coming
    return {"steps": shown, "total": len(steps), "since": min(r["start"] for r in records), "summary": summary(nodes)}


def hide_whispers(steps: list[dict], history: dict[str, list[dict]]) -> None:
    """Leave out of every ``why`` that somebody spoke, if they ever whispered where the player couldn't hear.

    The log doesn't say which line woke a character, so all of such a speaker's count.

    Components
    ----------
    - how: How does the page not give away that a private word was said?
    - how_parent: scripts.world_viewer_debug.debug_view
    """
    speech = ((who, row["speech"]) for who, rows in history.items() for row in rows if isinstance(row.get("speech"), dict))
    secret = {f"{who} said something" for who, line in speech
              if line.get("type") == "whisper" and who != "player" and "player" not in str(line.get("heard_by")).split()}
    for step in (p for s in steps for p in s["path"] or []):
        if "why" in step:
            step["why"] = "; ".join(dict.fromkeys("something new" if w in secret else w for w in step["why"].split("; ")))


def seconds(node: dict) -> float:
    """The wall-clock second a span started.

    Components
    ----------
    - how: How are spans put in the order in which each began?
    - how_parent: scripts.world_viewer_debug.nest
    """
    return datetime.fromisoformat(node["start"]).timestamp()


def nest(records: list[dict]) -> list[dict]:
    """Return every record with its ``kids`` (oldest first), and its ``own`` ms: what its kids don't account for.

    A tool the host calls while the turn waits has nothing around it in the
    log; it goes under the wait it fell in.

    Components
    ----------
    - how: How is the time of one span shared between the span and what ran inside?
    """
    by_id = {r["id"]: {**r, "kids": [], "nth": i} for i, r in enumerate(records)}

    def depth(n: dict) -> int:
        """How many spans are around `n`."""
        return 1 + depth(by_id[n["parent"]]) if n.get("parent") in by_id else 0

    # Within one millisecond the log can't tell which began first: a span before what ran inside it, else in the order they ended.
    nodes = sorted(by_id.values(), key=lambda n: (seconds(n), depth(n), n["nth"]))
    wait = None
    for n in nodes:
        parent = by_id.get(n.get("parent"))
        if "parent" not in n and n["kind"] == "agent":
            wait = n
        elif "parent" not in n and "event" not in n and n["name"] not in ("start_world", "advance_simulation", "advance_until"):
            if wait and ("ms" not in wait or wait["ms"] is None or seconds(n) <= seconds(wait) + wait["ms"] / 1000):
                parent = wait
        n["root"] = parent is None
        if parent:
            parent["kids"].append(n)
    for n in nodes:
        n["own"] = None if n.get("ms") is None else round(max(n["ms"] - sum(k.get("ms") or 0 for k in n["kids"]), 0), 2)
    return nodes


def gather(nodes: list[dict]) -> list[dict]:
    """Return one row per event processed, oldest first, each with the spans that worked on it.

    The host's calls into the loop (advance_simulation) are opened up, since
    one can cover several events and one event several of them. An event
    popped again after it was processed (a rewind, a pause given up) starts
    a row of its own. Anything timed outside an event (start_world) is a row too.

    Components
    ----------
    - how: How are the parts of one happening that ran in separate calls gathered?
    """
    top = []
    for n in nodes:
        if n["root"]:
            parts = [k for k in n["kids"] if k.get("event")] if n["name"].startswith("advance_") else [n]
            if parts and parts != [n]:  # what the call held back and wrote at its end goes to its last event
                own = {e for k in parts for m in (k, *k["kids"]) for e in m.get("entries", [])}
                parts[-1]["entries"] = [*parts[-1].get("entries", []), *(e for e in n.get("entries", []) if e not in own)]
            top += parts
    rows, latest = [], {}
    for n in sorted(top, key=lambda n: (seconds(n), n["nth"])):
        event = n.get("event")
        row = latest.get(event)
        if row is None or event is None or (n["name"] == "pop_event" and any(k["name"] == "process_event" for k in row["spans"])):
            row = latest[event] = {"event": event, "spans": []}
            rows.append(row)
        row["spans"].append(n)
    return rows


def events(nodes: list[dict]) -> list[dict]:
    """Return `gather`'s rows, newest first, as the Debug tab shows them.

    Components
    ----------
    - how: How does the page list what was processed?
    """
    out, workflow = [], graph()
    for row in reversed(gather(nodes)):
        spans = row["spans"]
        waits = [n for n in spans if n["kind"] == "agent"]
        # A pause is over once a later call took the event up again.
        status = "error" if any(n["status"] == "error" for n in spans) else spans[-1]["status"]
        out.append({
            "event": row["event"], "name": spans[0]["name"], "start": spans[0]["start"], "status": status,
            "t": next((round(n["world_time"], 6) for n in spans if n["name"] == "process_event" and "world_time" in n), None),
            "ms": round(sum(n.get("ms") or 0 for n in spans if n not in waits), 2), "wait": round(sum(n.get("ms") or 0 for n in waits), 2),
            "entries": sorted({e for n in spans for e in [*n.get("entries", []), *(e for k in n["kids"] for e in k.get("entries", []))]}),
            "kids": [_shown(n) for n in spans], "path": event_path(spans, workflow) if row["event"] else [],
        })
    return out


def event_path(spans: list[dict], workflow: dict) -> list[dict]:
    """Return the steps of `workflow` (story_simulator/workflow_graph.py) an event went through, in order.

    `spans` are the event's top-level spans, as `gather` gives them. Each
    step has its ``node``; ``ms``, the time spent there and in no other
    step; ``wait``, a [who, ms] for each stop (ms None while unanswered);
    ``why`` the character was asked; ``error`` if the turn broke off there;
    and ``at``, where its spans are in the event's ``kids``. A step only passed through on the
    way, which logs nothing, has its ``node`` alone.

    A resumed turn runs from the top again up to where it stopped: what it
    passes again is added to the steps already there. A span inside another
    stays part of that step unless the workflow leads on to a step of its own.

    Components
    ----------
    - how: How is a workflow's drawing matched with what really ran?
    """
    nodes = {n["id"]: n.get("spans") or [] for n in workflow["nodes"]}
    after = defaultdict(list)
    for e in workflow["edges"]:
        after[e["from"]].append(e["to"])

    def between(a: str, b: str) -> list[str] | None:
        """The steps that log nothing on the shortest way from `a` to `b`; None if there is no such way."""
        ways, seen = [[n] for n in after[a]], set()
        for way in ways:
            if way[-1] == b:
                return way[:-1]
            if way[-1] not in seen and not nodes[way[-1]]:
                seen.add(way[-1])
                ways += [[*way, n] for n in after[way[-1]]]
        return None

    steps, here, again = [], None, False

    def visit(span: dict, at: list[int], inside: dict | None) -> None:
        """Add `span`, at index path `at` and inside step `inside`, then what ran in it."""
        nonlocal here, again
        been = [s["node"] for s in reversed(steps)]
        claims = [n for n, names in nodes.items() if any(fnmatchcase(span["name"], name) for name in names)]
        node = here["node"] if here and here["node"] in claims else next((n for n in been if n in claims), claims[0] if claims else None)
        known = here if here and here["node"] == node else next((s for s in reversed(steps) if again and s["node"] == node), None)
        if node and inside and not known and between(here["node"], node) is None:
            node = None
        if node is None and here is None:
            return
        step = known or (inside or here if node is None else None)
        if step is None:
            step = {"node": node, "ms": 0, "wait": [], "at": []}
            steps.append(step)
            again = False
        if node:
            here = step
            step["at"].append(at)
            if span["kind"] == "agent" and not inside:
                step["wait"].append([span["name"], span.get("ms")])
            else:
                step["ms"] += span.get("ms") or 0
                step["error"] = span.get("error")
                if inside and inside is not step:
                    inside["ms"] -= span.get("ms") or 0
                elif inside:
                    step["ms"] -= span.get("ms") or 0  # already counted with the span around it
            if span.get("why") and (span["why"] != "replay" or "why" not in step):
                step["why"] = span["why"]
        for i, k in enumerate(span["kids"]):
            visit(k, [*at, i], step)

    waited = None
    for i, span in enumerate(spans):
        if waited and waited.get("ms") and seconds(span) < seconds(waited) + waited["ms"] / 1000 and here["wait"]:
            here["wait"].pop()  # it was answered by this very step
        again = waited is not None
        visit(span, [i], None)
        if span["kind"] == "agent":
            waited = span
    path = []
    for step in steps:
        if path and path[-1]["node"] != step["node"]:
            path += [{"node": n} for n in between(path[-1]["node"], step["node"]) or []]
        if step is not steps[-1]:  # an error passes out through the steps around it
            step.pop("error", None)
        path.append({k: v for k, v in step.items() if v not in (None, [])} | {"ms": round(max(step["ms"], 0), 2)})
    return path


def scheduled(history: dict[str, list[dict]], listed: set[str], index: dict[int, int]) -> dict[float, list[list]]:
    """Return the check-ins made at each world time, as [check-in, when it ends], soonest first.

    Only those whose timing the page shows anyway: in `listed`, or a row in
    `index`. A check-in is made as ``planned`` at the very time of the event
    that scheduled it, which is what ties the two together.

    Components
    ----------
    - how: How does the page know whom an event gave another turn?
    """
    out = defaultdict(list)
    for alias, rows in history.items():
        timing = [r for r in rows if isinstance(r.get("event"), dict) and r["event"].get("start_time") is not None and r["event"].get("duration") is not None]
        made = [r["event_state"].get("time") for r in rows if isinstance(r.get("event_state"), dict) and r["event_state"].get("value") == "planned"]
        if "_check_in_" in alias and timing and made and made[0] is not None and (alias in listed or any(id(r) in index for r in timing)):
            event = timing[-1]["event"]
            out[round(float(made[0]), 4)].append([alias, round(float(event["start_time"]) + float(event["duration"]), 4)])
    return {t: sorted(found, key=lambda f: f[1]) for t, found in out.items()}


def _shown(node: dict) -> dict:
    """The facts of a span the page shows, and its kids'.

    Components
    ----------
    - how: How much of each span does the page carry?
    - how_parent: scripts.world_viewer_debug.events
    """
    keep = ("kind", "name", "ms", "status", "error", "n", "step", "model", "tokens_in", "tokens_out")
    return {k: node[k] for k in keep if node.get(k) is not None} | ({"kids": [_shown(k) for k in node["kids"]]} if node["kids"] else {})


def summary(nodes: list[dict]) -> list[dict]:
    """Return, per kind and name, how often it ran, its median and total ms and its total own ms; most own time first.

    Components
    ----------
    - how: How does the page say what takes the most time overall?
    """
    groups = defaultdict(list)
    for n in nodes:
        if n.get("ms") is not None:
            groups[n["kind"], n["name"]].append(n)
    return sorted(({
        "kind": kind, "name": name, "n": sum(n.get("n", 1) for n in ns), "median": round(median(n["ms"] / n.get("n", 1) for n in ns), 2),
        "total": round(sum(n["ms"] for n in ns), 2), "own": round(sum(n["own"] for n in ns), 2),
    } for (kind, name), ns in groups.items()), key=lambda s: -s["own"])


def written_rows(save_dir: Path, history: dict[str, list[dict]], index: dict[int, int], entries: set[int]) -> tuple[dict[int, list[int]], dict[int, list[list]]]:
    """Return, for each of the write-log `entries`, the page's indices of the history rows it wrote, and the rows it wrote that no other tab shows.

    The write log names a row by what the full-history export shows of it
    (emc2p's Registry.dump_write_log): a hash of entity, modifier and
    fields, and which of the entity's rows that read the same it is, in
    file order. What no other tab shows: other characters' energy and
    intents, stored answers, whispers, and what is still ahead.

    Components
    ----------
    - how: How is a step tied to the history rows the page already carries?
    """
    log = Path(save_dir) / WRITE_LOG_FILENAME
    if not entries or not log.is_file():
        return {}, {}
    written = {}
    for line in log.read_text().splitlines():
        entry = json.loads(line)
        if entry["entry_id"] in entries:
            for table, names in entry["rows"].get("add", {}).items():
                written |= {(table, name): entry["entry_id"] for name in names}
    tables = {table for table, _ in written}
    out, kept, seen = defaultdict(list), defaultdict(list), Counter()
    for alias, row in ((alias, row) for alias, rows in history.items() for row in rows):
        (component, value), *_ = row.items()
        table, _, modifier = component.partition(" ")
        fields = value if isinstance(value, dict) else {"value": value}
        if table not in tables:
            continue
        content = row_key({"entity": dhash(f"{SOURCE_KEY}:{alias}"), "modifier": modifier or None, "fields": fields})
        if entry := written.get((table, f"{content}#{seen[table, content]}")):
            if id(row) in index:
                out[entry].append(index[id(row)])
            elif not private_thought(alias, component, value):
                kept[entry].append(page_row(alias, component, value))
        seen[table, content] += 1
    return out, kept
