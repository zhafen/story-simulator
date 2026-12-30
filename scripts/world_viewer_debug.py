"""Read a save's debug log into what the world viewer's Debug tab shows.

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
from pathlib import Path
from statistics import median

from emc2p.mcp_server import SOURCE_KEY, WRITE_LOG_FILENAME
from emc2p.registry import row_key
from emc2p.utils import dhash
from story_simulator.debug_log import read_log

from world_viewer_timeline import page_row

# How many events, newest first, the page carries.
LIMIT = 40


def debug_view(save_dir: Path, history: dict[str, list[dict]], index: dict[int, int], limit: int = LIMIT, since: float | None = None) -> dict | None:
    """Return the Debug tab's data, or None if the save has no debug log.

    `history` is every history row by entity, in file order, and `index`
    the place in the page of each that the player may see, by the row's
    id(). This tab alone also holds the others, in full, as each step's
    ``kept``, for looking into what went wrong. ``steps`` holds the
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
    return {"steps": shown, "total": len(steps), "since": min(r["start"] for r in records), "summary": summary(nodes)}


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
    nodes = sorted(({**r, "kids": []} for r in records), key=lambda n: (seconds(n), -(n.get("ms") or 0)))
    by_id = {n["id"]: n for n in nodes}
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
    for n in sorted(top, key=seconds):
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
    out = []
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
            "kids": [_shown(n) for n in spans],
        })
    return out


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
            else:
                kept[entry].append(page_row(alias, component, value))
        seen[table, content] += 1
    return out, kept
