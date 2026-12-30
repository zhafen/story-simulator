"""turn_record.py OUT.html [--host]: who was asked, who really answered and what was written, for every turn in the debug log.

One self-contained page: where the simulation is now (as status.py sees it), totals per answerer, and the turns, latest
first. It holds only what the player may know: which turns ran, when, how long and who answered, the player's own words
and the lines the player heard. Everything else is marked hidden, and is not in the file. With --host it holds it all:
choices, prompts and the rows written; never show or publish that one to the player.

Nothing is stored for it but what the save has: the debug log (with a hash of each prompt and answer), the write log and
the exported history, where choices are kept. Prompts, 20 KB each, are only kept in $SP, so they last as long as the
session; a hash still proves a copy right or wrong later.

Components
----------
- how: How can anyone check afterwards who played each turn?
- how_parent: story_simulator.debug_log
"""
import gzip, json, os, re, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent.parent)]
import status, which  # noqa: E402,E401
from build_world_viewer import raw_rows, split_retracted, world_now  # noqa: E402
from story_simulator.debug_log import fingerprint, read_log  # noqa: E402
from world_viewer_debug import gather, nest, written_rows  # noqa: E402

CHECK_IN = re.compile(r"(.+)_check_in_\d+$")
WAITERS = {"human": "player", "host": "host", "subagent": "host's subagent"}


def flat(nodes: list[dict]) -> list[dict]:
    """The spans and everything inside them, oldest first.

    Components
    ----------
    - how: How is a tree of calls read as a list?
    """
    return [x for n in nodes for x in (n, *flat(n["kids"]))]


def answers_of(spans: list[dict]) -> list[dict]:
    """Each answer one turn needed: {what: choice, outcome or plan, by, start, ms, status, ...}, in order.

    A turn settled by rule shows as a very short pause for the host in the
    log, so the rule's own write tells the two apart. A plan given along
    with the outcome never paused, so it has no time of its own.

    Components
    ----------
    - how: How is each decision of a turn traced to whoever made it?
    """
    ruled = any(n["name"] == "settled_by_rule" and n.get("entries") for n in spans)
    out = []
    for n in spans:
        if n["kind"] != "agent":
            continue
        row = {"start": n["start"], "ms": n.get("ms"), "status": n["status"]}
        if n["name"].startswith("character:"):
            out.append(row | {"what": "choice", "by": status.answered_by(n), "raw": n, "replies": n.get("replies")})
        elif n["name"] == "keyed_subagent":
            out.append(row | {"what": "outcome or plan", "by": status.answered_by(n)})
        else:
            step = {"choose": "choice", "resolve": "outcome"}.get(n.get("step"), n.get("step") or "answer")
            out.append(row | {"what": step, "by": "quiet rule" if ruled and step != "choice" else WAITERS.get(n["name"], n["name"])})
    if not any(a["what"] == "plan" for a in out) and any(a["what"] == "outcome" and a["status"] == "ok" for a in out):
        if any(n["name"] == "plan_events" and n["status"] == "ok" for n in spans):
            out.append({"what": "plan", "by": "quiet rule" if ruled else "host", "status": "ok", "ms": None, "start": None})
    return out


def turns(records: list[dict]) -> list[dict]:
    """One entry per turn in the log, newest first: whose, when, who answered what, what it wrote and what went wrong.

    Components
    ----------
    - how: How does a list of timed calls become a list of turns?
    """
    out, last, seen = [], {}, {}
    for row in gather(nest(records)):
        event, spans = row["event"], flat(row["spans"])
        if event is None:
            continue
        m = CHECK_IN.match(event)
        answers = answers_of(spans)
        turn = {
            "event": event, "who": m[1] if m else None, "start": row["spans"][0]["start"], "answers": answers, "warnings": [],
            "t": next((round(n["world_time"], 4) for n in spans if n.get("world_time") is not None), None),
            "ms": round(sum(n.get("ms") or 0 for n in row["spans"] if n["kind"] != "agent")),
            "entries": sorted({e for n in spans for e in n.get("entries", [])}),
            "errors": sorted({"no answer in time" if "Timeout" in n["error"] else n["error"] for n in spans if n.get("error")}),
            "why": next((n["why"] for n in spans if n.get("why")), None),
        }
        turn["skipped"] = bool(m) and not answers and any(n["name"] == "process_event" and n["status"] == "ok" for n in spans)
        for a in answers:
            if record := a.pop("raw", None):
                turn |= {k: record[k] for k in ("prompt_sha", "prompt_chars", "answer_sha", "answer_chars") if k in record}
                if why := status.mismatch(record, last.get(m and m[1])):
                    turn["warnings"].append(why)
                if record["status"] == "ok":
                    last[m and m[1]] = record
        if event in seen:
            seen[event]["again"] = True
        seen[event] = turn
        out.append(turn)
    for t in out:
        for a in t["answers"]:
            if a["status"] == "waiting" and t is not out[-1]:
                a["status"] = "given up"
    return out[::-1]


def taken_back(records: list[dict]) -> list[dict]:
    """Each time the host rewound the world or took rows back.

    Components
    ----------
    - how: How does the record own up to what was undone?
    """
    return [{"what": "rewound the world" if r["name"] == "rewind" else "took rows back", "start": r["start"], "entries": r.get("entries", [])}
            for r in reversed(records) if r["name"] in ("rewind", "retract") and "parent" not in r]


def choices(rows: list[dict]) -> list[str]:
    """Every choice kept for a check-in, oldest first.

    Components
    ----------
    - how: Where does a save keep the words an answer was given in?
    """
    kept = (json.loads(r["pending_resolution"].get("answers") or "[]") for r in rows if isinstance(r.get("pending_resolution"), dict))
    return list(dict.fromkeys(a[0] for a in kept if a))


def heard(alias: str, line: dict, now: float | None) -> bool:
    """Whether the player heard (or said) a speech row by `now`.

    Components
    ----------
    - how: Which spoken lines are no secret to the player?
    """
    if alias == "player":
        return True
    return "player" in str(line.get("heard_by") or "").split() and (now is None or float(line.get("start_time") or 0) <= now + 1e-3)


def chosen(turn: dict, history: dict) -> tuple[str | None, bool | None]:
    """A turn's choice as the save keeps it, and whether it matches the hash taken when it was given (None: no hash).

    Components
    ----------
    - how: How is a stored answer proved to be the one given?
    """
    kept = choices(history.get(turn["event"], []))
    if not kept or not any(a["what"] == "choice" and a["status"] == "ok" for a in turn["answers"]):
        return None, None
    if sha := turn.get("answer_sha"):
        same = next((c for c in kept if fingerprint(c) == sha), None)
        return same or kept[-1], same is not None
    return kept[-1], None


def why_called(rows: list[dict]) -> str:
    """Why a character was asked, as far as its check-in's rows tell (the log's `why` says it exactly, once recorded).

    Components
    ----------
    - how: How is the reason for a turn told after the fact?
    """
    marks = {k for r in rows if isinstance(r.get("check_in_attention"), dict) for k, v in r["check_in_attention"].items() if v is True}
    if "arrival" in marks:
        return "a long action of theirs ended"
    if "speech_only" in marks:
        return "only other characters' speech reached them"
    return "something new reached them, or the check-in was asked for" if "wake" in marks else "something new reached them"


def page_data(save: Path, host: bool, sp: str) -> dict:
    """All the page shows; without `host`, only what the player may know is ever put in.

    Components
    ----------
    - how: How is a secret kept out of the page rather than merely out of sight?
    """
    records = read_log(save)
    listed = turns(records)
    history = raw_rows(save / "world_history", offense=True)
    now = world_now(split_retracted(history, save)[0])
    every = [r for rs in history.values() for r in rs]
    places = {id(r): i for i, r in enumerate(every)}
    owner = [alias for alias, rs in history.items() for _ in rs]
    wrote, _ = written_rows(save, history, places, {e for t in listed for e in t["entries"]})
    for t in listed:
        rows = [(owner[i], every[i]) for e in t["entries"] for i in wrote.get(e, [])]
        t["rows"] = len(rows)
        t["lines"] = [{"who": alias, "text": r["speech"].get("text"), **({"whisper": True} if r["speech"].get("type") == "whisper" else {})}
                      for alias, r in rows if isinstance(r.get("speech"), dict) and (host or heard(alias, r["speech"], now))]
        text, matches = chosen(t, history)
        capped = any("the cap)" in str((r.get("outcome") or {}).get("value")) for r in history.get(t["event"], []) if isinstance(r.get("outcome"), dict))
        exact = t.pop("why")
        if host:
            t |= {"why": exact or why_called(history.get(t["event"], [])), "choice": text, "matches": matches,
                  "skip": "only other gods' speech, past the cap" if capped else "nothing new reached them",
                  "wrote": [[alias, *next(iter(r.items()))] for alias, r in rows if "speech" not in r and "pending_resolution" not in r]}
            kept = Path(sp, *[which.files(which.SAVE).rsplit("/", 1)[-1] + "prompts"], f"{t.get('prompt_sha')}.txt.gz")
            if sp and kept.is_file():
                t["prompt"] = gzip.decompress(kept.read_bytes()).decode()
        else:
            if t["who"] == "player":
                t["choice"] = text
            elif t["who"] is None:
                t["event"] = None  # an event's name can tell of something not yet found out
            t["hidden"] = t["who"] != "player"
            for k in ("prompt_sha", "answer_sha", "answer_chars"):  # a short answer could be guessed from its hash
                t.pop(k, None)
    live = status.look()
    names = {t["who"] for t in listed if t["who"]}
    now_ = {"headline": status.headline(live), "stages": status.progress(live), "function": live.get("function") if live["busy"] else None,
            "how": live.get("how") if live["busy"] else None, "waiting_on": live.get("waiting_on"), "warnings": live["warnings"],
            "event": live.get("event") if host or live.get("who") else "an event" if live.get("event") else None,
            "since": live.get("since"), "world_time": live.get("world_time"), "listening": live["listening"], "by_agents": live["by_agents"],
            "model": live["model"],
            "queued": [[t, a] for t, a in live["planned"] if a != live.get("event") and (host or CHECK_IN.match(a))][:8]}
    if not host:  # a warning may name the event that failed
        now_["warnings"] = [re.sub(r", at (\S+)\.$", lambda m: f", at {m[1]}." if CHECK_IN.match(m[1]) else ".", w) for w in now_["warnings"]]
    return {"host": host, "made": time.time(), "now": now_, "turns": listed, "undone": taken_back(records), "who": sorted(names),
            "from": min((r["start"] for r in records), default=None)}


def main() -> None:
    """Write the page to OUT.html.

    Components
    ----------
    - how: How is the record of turns built from the command line?
    """
    args = [a for a in sys.argv[1:] if a != "--host"]
    out, host = Path(args[0]), "--host" in sys.argv
    data = page_data(HERE.parent.parent / which.SAVE, host, os.environ.get("SP", ""))
    page = (HERE / "turn_record.html").read_text().replace("/*DATA*/null", json.dumps(data, separators=(",", ":"), default=str).replace("</", "<\\/"))
    tmp = out.with_name(f".{out.name}.tmp")
    tmp.write_text(page)
    tmp.replace(out)
    print(f"wrote {out} ({out.stat().st_size // 1024} KB, {len(data['turns'])} turns{', HOST ONLY' if host else ''})")


if __name__ == "__main__":
    main()
