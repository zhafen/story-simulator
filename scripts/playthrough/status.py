"""status.py [--watch [SECONDS] | --line | --json]: where the simulation is right now, also while a turn is running.

Reads the file the server's watcher keeps (story_simulator/live_status.py), the agents listening on god.sh, what
after.sh is doing and the save's last export. It asks the server nothing, so it can't slow or block a turn. For the
host: it names events the player may not know of. The player's own view is on the page turn_record.py builds.

Components
----------
- how: How can a host check on a turn without interrupting?
- how_parent: story_simulator.live_status
"""
import json, os, re, sys, time
from pathlib import Path
import yaml
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent.parent)]
import which  # noqa: E402
from story_simulator.debug_log import read_log  # noqa: E402
from story_simulator.live_status import STAGES  # noqa: E402

ROOT = HERE.parent.parent
REPORTED_AS = {"deepseek-chat": "deepseek-flash"}  # a model asked for under one name that replies under another
PATIENCE_S = 5  # an agent that is listening picks a question up within half a second


def ago(seconds: float) -> str:
    """A length of time in words short enough to read aloud.

    Components
    ----------
    - how: How is a wait told at a glance?
    """
    s = max(int(seconds), 0)
    return f"{s} s" if s < 90 else f"{s // 60} min" if s < 5400 else f"{s // 3600} h {s % 3600 // 60} min"


def answered_by(record: dict) -> str:
    """Who really gave a character's answer, from its log record.

    A session agent has no model name to report; older records say neither,
    and only an API reply ever carried one, so those are marked as inferred.

    Components
    ----------
    - how: How is the true source of an answer told from the configured one?
    """
    if record["status"] == "error":
        return "nobody (" + ("no answer in time" if "Timeout" in record.get("error", "") else record.get("error", "error")) + ")"
    return record.get("answerer") or record.get("model") or ("session agent (inferred)" if record["status"] == "ok" else "nobody yet")


def mismatch(record: dict, before: dict | None = None) -> str | None:
    """Why a character's answer looks like it came from the wrong place, or None.

    Either it isn't who was set to answer, or, as when a restarted server
    fell back to its default unseen, not who answered `before`.

    Components
    ----------
    - how: How does a silent change of the source of answers get noticed?
    """
    if record["status"] != "ok":
        return None
    by, expected = answered_by(record), record.get("expected")
    if expected:
        tail = lambda name: REPORTED_AS.get(short := name.lower().rsplit("/", 1)[-1], short)
        fits = by.startswith("session agent") if expected == "session" else tail(expected) in tail(by) or tail(by) in tail(expected)
        if not fits:
            return f"{by} answered, but {'a session agent' if expected == 'session' else expected} was set to"
    if before and answered_by(before).removesuffix(" (inferred)") != by.removesuffix(" (inferred)"):
        return f"answered by {by}; the time before, it was {answered_by(before)}"
    return None


def alive(pid) -> bool:
    """Whether a process still runs.

    Components
    ----------
    - how: How is a stale status told from a slow turn?
    """
    return Path(f"/proc/{pid}").exists()


def listeners(sp: str) -> set[str]:
    """The characters an agent is waiting for right now: god.sh leaves its process number in ask/WHO.listening.

    Components
    ----------
    - how: How does one know somebody is there to answer?
    """
    return {f.stem for f in Path(sp, "ask").glob("*.listening") if alive(f.read_text().strip() or "none")}


_world: tuple = (None, None)


def queue() -> dict:
    """What the save's last export has planned, by when it ends, and which characters a model plays.

    Components
    ----------
    - how: How is what comes next known while the server is busy?
    """
    global _world
    file = ROOT / which.SAVE / "world" / "session.yaml"
    if not file.is_file():
        return {"planned": [], "model": []}
    if _world[0] != file.stat().st_mtime:
        value = lambda v: v.get("value") if isinstance(v, dict) else v
        planned, model = [], []
        for alias, rows in (yaml.load(file.read_text(), Loader=yaml.CSafeLoader) or {}).items():
            row = {k: v for r in rows if isinstance(r, dict) for k, v in r.items()} if isinstance(rows, list) else {}
            event = row.get("event")
            if isinstance(event, dict) and event.get("start_time") is not None and value(row.get("event_state")) == "planned":
                planned.append([round(float(event["start_time"]) + float(event.get("duration") or 0), 4), alias])
            if value(row.get("played_by")) == "model":
                model.append(alias)
        _world = (file.stat().st_mtime, {"planned": sorted(planned), "model": sorted(model)})
    return _world[1]


def look() -> dict:
    """Everything known about this moment: the watcher's file with what the server itself can't see, and warnings.

    Components
    ----------
    - how: Which places must be looked at to tell what a turn is waiting for?
    """
    sp, now, records = os.environ.get("SP", ""), time.time(), read_log(ROOT / which.SAVE)
    asked = [r for r in records if r["kind"] == "agent"]
    file = Path(which.files(which.SAVE) + "status.json")
    s = json.loads(file.read_text()) if file.is_file() else {}
    s |= {"now": now, "running": bool(s) and alive(s["pid"]), "warnings": [], **queue()}
    warn = s["warnings"].append
    if not s["running"]:
        warn("The server isn't running." if file.is_file() else "No status yet: the server isn't running, or was started before it kept one.")
        s |= {"busy": False, "stage": None}
    elif s["busy"] and now - s["sampled"] > 5:
        warn(f"The status hasn't been renewed for {ago(now - s['sampled'])}: the server may be stuck.")
    try:
        meant = Path(sp, "gods").read_text().strip()
    except OSError:
        meant = ""
    if s["running"] and meant and (meant == "session") != (s["gods"] == "session"):
        warn(f"WRONG ANSWERER: characters are set to be played by {'session agents' if meant == 'session' else 'the API'}, "
             f"but this server asks {'session agents' if s['gods'] == 'session' else s['gods']}.")
    s["by_agents"] = (s["gods"] if s["running"] else meant) == "session"
    s["listening"] = sorted(listeners(sp)) if s["by_agents"] else []
    if s["busy"] and s.get("waiting_on") == "agent":
        who, held = s["who"], now - s["since"]
        s["picked_up"] = not Path(sp, "ask", f"{who}.prompt").exists()
        if not s["picked_up"] and held > PATIENCE_S:
            warn(f"NOBODY IS LISTENING for {who}: the question has waited {ago(held)}, and the turn fails after about 200 s.")
    if s["running"] and s.get("error"):
        warn(f"The last call failed: {s['error']['type']}, {ago(now - s['error']['at'])} ago, at {s['error']['event']}.")
    last: dict[str, tuple] = {}
    for r in asked:
        if r["name"].startswith("character:") and r["status"] == "ok":
            last[r["name"][10:]] = (r, last.get(r["name"][10:], (None,))[0])
    s["answered"] = {}
    for who, (r, before) in sorted(last.items()):
        if who in s["model"]:
            s["answered"][who] = {"by": answered_by(r), "ms": r["ms"], "start": r["start"]}
            if why := mismatch(r, before):
                warn(f"{who.capitalize()}: {why}.")
    stage = Path(which.files(which.SAVE) + "after.stage")
    if stage.is_file():
        pid, since, what = stage.read_text().strip().split(" ", 2)
        s["after"] = {"what": what if what == "done" or alive(pid) else "stopped before it was done", "since": float(since)}
    return s


def headline(s: dict) -> str:
    """One sentence saying where things are, fit to be read aloud.

    Components
    ----------
    - how: What is the shortest true answer to 'what is happening'?
    """
    held = ago(s["now"] - s["since"]) if s.get("since") else "an unknown time"
    who = (s.get("who") or "").capitalize()
    if not s["running"]:
        return "The simulation server is not running, or keeps no status."
    if not s["busy"]:
        on = s.get("waiting_on")
        if on is None:
            return f"Nothing is running; the server has been idle for {held}."
        if on == "human":
            return f"Waiting for the player's move for {held}."
        return f"Waiting for the host to {'plan what follows from' if s.get('stage') == 'plan' else 'settle'} {who + chr(39) + 's turn' if who else 'an event'} for {held}."
    if s["waiting_on"] == "agent":
        return f"Waiting for {who}'s agent to answer for {held}" + (" (it has the question)." if s.get("picked_up") else " (not picked up yet).")
    if s["waiting_on"] == "API":
        return f"Waiting for {s['gods'] if who else 'the model'} to answer{' as ' + who if who else ''} for {held}."
    stage = dict(STAGES).get(s["stage"]) or (s.get("request") or {}).get("what", "working").capitalize()
    begun = s.get("request") or s.get("span") or {"since": s["since"]}
    return f"{stage}{', for ' + who if who else ''}; this call has run for {ago(s['now'] - begun['since'])}" + (
        {"database": ", now in the database.", "git": ", held up while the last step is saved to git."}.get(s["waiting_on"], "."))


def progress(s: dict) -> list[tuple[str, str, str]]:
    """Each stage as (id, label, state): now, done, skipped (not needed for this event) or ahead.

    Components
    ----------
    - how: How is one's place in the workflow shown?
    """
    order, current = [i for i, _ in STAGES], s.get("stage")
    saving = (s.get("after") or {}).get("what") not in (None, "done", "stopped before it was done")
    at = order.index(current) if current else -1
    out = []
    for i, (stage, label) in enumerate(STAGES):
        if stage == current or (stage == "save" and saving):
            state = "now"
        else:
            state = "ahead" if i > at else "done" if stage in s.get("visited", []) else "skipped"
        out.append((stage, label, state))
    return out


def text(s: dict) -> str:
    """The whole status for a terminal.

    Components
    ----------
    - how: What does a host need to see first?
    """
    out = [f"!! {w}" for w in s["warnings"]] + [headline(s), ""]
    if s.get("event"):
        out.append(f"event     {s['event']}" + (f"  (world time {s['world_time']:g} s)" if s.get("world_time") is not None else ""))
    if s["busy"]:
        out += [f"request   {s['request']['what']}, {ago(s['now'] - s['request']['since'])}"] if s.get("request") else []
        out += [f"function  {s['function']}  for {ago(s['now'] - s['since'])}"] + ([f"          {s['how']}"] if s.get("how") else [])
        out += [f"          inside {s['inside']}"] if s.get("inside") else []
        out += ["called by " + " > ".join(n.rsplit(".", 1)[-1] for n in s["chain"][:-1])] if len(s.get("chain", [])) > 1 else []
    mark = {"now": ">>", "done": "ok", "skipped": " -", "ahead": "  "}
    out += ["", *(f"  {mark[state]} {label}" for _, label, state in progress(s)), ""]
    if s.get("after"):
        out.append(f"after.sh  {s['after']['what']}, {ago(s['now'] - s['after']['since'])} ago")
    if s["by_agents"]:
        gone = [w for w in s["model"] if w not in s["listening"]]
        out.append(f"listening {', '.join(s['listening']) or 'nobody'}" + (f"   NOT listening: {', '.join(gone)}" if gone else ""))
    out += [f"answered  {who}: {a['by']}, in {a['ms'] / 1000:.1f} s" for who, a in s["answered"].items()]
    coming = [f"{alias} at {t:g}" for t, alias in s["planned"] if alias != s.get("event")]
    out.append(f"queued    {', '.join(coming[:6]) or 'nothing'}{f' and {len(coming) - 6} more' if len(coming) > 6 else ''} (as of the last export)")
    return "\n".join(out)


def main() -> None:
    """Print the status once, or again every few seconds with --watch.

    Components
    ----------
    - how: How is the state of a turn asked for from the command line?
    """
    args = sys.argv[1:]
    show = headline if "--line" in args else json.dumps if "--json" in args else text
    if "--watch" not in args:
        print(show(look()))
        return
    every = next((float(a) for a in args if re.fullmatch(r"[\d.]+", a)), 1)
    while True:
        print(("\033[H\033[2J" if sys.stdout.isatty() else "\n") + show(look()), flush=True)
        time.sleep(every)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
