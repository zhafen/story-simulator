"""Tests for story_simulator/debug_log.py and the viewer's Debug tab: what is timed, what is never logged, and what the page is given.

Components
----------
- how: How is the timing of a turn's parts checked?
- how_parent: story_sim_project_tooling_tests
"""

import asyncio
import json
import re
import subprocess
import sys
import time
from fnmatch import fnmatchcase
from pathlib import Path

import pytest

from conftest import _make_ctx, update_registry
from story_simulator import debug_log
from story_simulator.debug_log import LOG_FILENAME, Span, answered, read_log, timed, waiting
from story_simulator.mcp_server import advance_simulation, start_world
from story_simulator.resolve import NeedsExternalInput
from story_simulator.workflow_graph import graph

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from build_world_viewer import write_viewer  # noqa: E402
from world_viewer_debug import debug_view, event_path, events, hide_whispers, nest  # noqa: E402


def by_name(save: Path) -> dict[str, dict]:
    """The save's records by name (the last of each)."""
    return {r["name"]: r for r in read_log(save)}


class TestLog:
    """What is written to the log, and what never is.

    Components
    ----------
    - how: How are nesting, pauses, failures and secrecy checked?
    """

    def test_spans_nest_through_async_code_and_inherit_the_event(self, tmp_path):
        """A child names its parent, takes its event and world time, and hands its write entries up; reads add up."""

        @timed("step")
        async def resolve(alias):
            """An awaited step with a call inside."""
            Span.current().note(world_time=2.5)
            await asyncio.sleep(0.01)
            with Span("call", "update") as span:
                span.entries.append(7)
            Span.current().note(add=True, tokens_in=3)
            Span.current().note(add=True, tokens_in=4, tokens_out=None)

        async def turn():
            """The outer call."""
            with Span("call", "advance", save_dir=tmp_path):
                await resolve("bell_event")

        asyncio.run(turn())
        records = by_name(tmp_path)
        advance, step, update = records["advance"], records["resolve"], records["update"]
        assert step["parent"] == advance["id"] and update["parent"] == step["id"] and "parent" not in advance
        assert (update["event"], update["world_time"]) == ("bell_event", 2.5)
        assert advance["entries"] == step["entries"] == [7]
        assert step["ms"] >= 10 and step["status"] == "ok" and step["tokens_in"] == 7
        assert "event" not in advance

    def test_an_error_is_logged_by_type_and_a_pause_is_not_an_error(self, tmp_path):
        """Both pass through; neither leaves its message, nor any field outside FIELDS, in the log."""
        with pytest.raises(ValueError):
            with Span("call", "a", save_dir=tmp_path, prompt="SECRET", args="SECRET"):
                raise ValueError("SECRET")
        with pytest.raises(NeedsExternalInput):
            with Span("step", "b", save_dir=tmp_path):
                Span.current().note(answer="SECRET")
                raise NeedsExternalInput("SECRET", "host")
        records = by_name(tmp_path)
        assert (records["a"]["status"], records["a"]["error"], records["b"]["status"]) == ("error", "ValueError", "paused")
        assert "SECRET" not in (tmp_path / LOG_FILENAME).read_text()

    def test_the_log_never_raises_and_a_span_without_a_save_logs_nothing(self, tmp_path):
        """A missing directory, a failing save_dir and unserializable facts all leave the timed code alone."""

        @timed("call", save_dir=lambda: 1 / 0)
        def broken():
            """Timed with a save_dir that raises."""
            return "fine"

        assert broken() == "fine"
        with Span("call", "gone", save_dir=tmp_path / "missing"):
            waiting("host", "e", "plan")
            answered("e")
        with Span("call", "odd", save_dir=tmp_path, model=object()):
            pass
        with Span("call", "alone"):
            pass
        waiting("host", "e", "plan")
        answered("e")
        assert list(tmp_path.iterdir()) == []

    def test_a_wait_is_closed_by_another_process(self, tmp_path):
        """The pause is logged here and answered in a new process: one record, with the time in between."""
        with Span("call", "advance", save_dir=tmp_path):
            waiting("human", "player_check_in_1", "choose")
        open_wait = by_name(tmp_path)["human"]
        assert open_wait["status"] == "waiting" and "ms" not in open_wait
        time.sleep(0.05)
        code = (
            "import sys; from story_simulator.debug_log import Span, answered\n"
            "with Span('call', 'advance', save_dir=sys.argv[1]): answered('player_check_in_1'); answered('player_check_in_1')"
        )
        subprocess.run([sys.executable, "-c", code, str(tmp_path)], check=True, cwd=Path(__file__).parent.parent)
        waits = [r for r in read_log(tmp_path) if r["kind"] == "agent"]
        assert len(waits) == 1 and waits[0]["id"] == open_wait["id"]
        assert waits[0]["status"] == "ok" and waits[0]["ms"] >= 50 and waits[0]["step"] == "choose"

    def test_the_log_stays_bounded_and_skips_a_line_cut_short(self, tmp_path, monkeypatch):
        """Past MAX_BYTES the older half goes; a half-written line is ignored."""
        monkeypatch.setattr(debug_log, "MAX_BYTES", 3000)
        for i in range(60):
            with Span("call", f"f{i}", save_dir=tmp_path):
                pass
        path = tmp_path / LOG_FILENAME
        assert path.stat().st_size <= 3000
        assert read_log(tmp_path)[-1]["name"] == "f59"
        with path.open("a") as f:
            f.write('{"id": "x", "na')
        assert read_log(tmp_path)[-1]["name"] == "f59"


def record(id, kind, name, start, ms, parent=None, **more):
    """One log line, `start` seconds into a minute.

    Components
    ----------
    - how_parent: TestDebugTab
    """
    return {"id": id, "kind": kind, "name": name, "start": f"2026-01-01T00:00:{start:06.3f}+00:00", "ms": ms, "status": "ok",
            **({"parent": parent} if parent else {}), **more}


@pytest.fixture
def world(tmp_path):
    """An open, empty world with one event due.

    Components
    ----------
    - how_parent: TestDebugTab
    """
    ctx = _make_ctx()
    (tmp_path / "empty").mkdir()
    start_world(str(tmp_path / "save"), ctx, scenario_dir=str(tmp_path / "empty"))
    update_registry(
        "bell_event:\n    - event:\n        start_time: 1.0\n        duration: 2.0\n    - event_state:\n        value: planned\n"
        "bell:\n    - object:\n        type: bell\n    - position:\n        x: 0.0\n        y: 0.0\n        z: 0.0\n        time: 0.5\n"
        "    - dimensions:\n        x: 1.0\n        y: 1.0\n        z: 1.0\n", ctx=ctx)
    return ctx, tmp_path / "save"


class TestDebugTab:
    """What the viewer's page is given.

    Components
    ----------
    - how: How is what the viewer shows of a turn's timing checked?
    """

    def test_the_tab_is_one_row_per_event_with_its_waits_and_the_hosts_own_calls(self, tmp_path):
        """An event's runs, waits and the host's writes meanwhile make one row; own time leaves out what is inside; newest first."""
        lines = [
            record("p", "step", "pop_event", 1, 10, "adv1", event="e1"),
            record("u", "call", "update", 1.1, 300, "r1", event="e1", entries=[1]),
            record("r1", "step", "resolve_event", 1.05, 400, "pe1", event="e1", status="paused", world_time=4.0, entries=[1]),
            record("pe1", "step", "process_event", 1.02, 500, "adv1", event="e1", status="paused", world_time=4.0, entries=[1]),
            record("adv1", "call", "advance_simulation", 1, 600),
            record("w", "agent", "host", 2, 5000, event="e1", step="resolve"),
            record("h", "call", "update_registry", 3, 700, entries=[2]),
            record("pe2", "step", "process_event", 7.1, 100, "adv2", event="e1", world_time=4.0),
            record("p2", "step", "pop_event", 7.3, 10, "adv2", event="e2"),
            record("w2", "agent", "human", 8, None, event="e2", step="choose", status="waiting"),
        ]
        (tmp_path / LOG_FILENAME).write_text("".join(json.dumps(line) + "\n" for line in lines))
        view = debug_view(tmp_path, {}, {})
        assert [p["node"] for p in view["steps"][0]["path"]] == ["pop", "player"]  # nothing logged between them here
        assert [s["event"] for s in view["steps"]] == ["e2", "e1"]
        e2, e1 = view["steps"]
        assert e2["status"] == "waiting" and e1["status"] == "ok" and e1["t"] == 4.0
        assert (e1["ms"], e1["wait"]) == (610, 5000)
        assert [k["name"] for k in e1["kids"]] == ["pop_event", "process_event", "host", "process_event"]
        assert [k["name"] for k in e1["kids"][1]["kids"]] == ["resolve_event"]
        assert [k["name"] for k in e1["kids"][2]["kids"]] == ["update_registry"]
        own = {s["name"]: s["own"] for s in view["summary"]}
        assert own["resolve_event"] == 100 and own["host"] == 4300 and own["advance_simulation"] == 90
        assert view["total"] == 2 and debug_view(tmp_path, {}, {}, limit=1)["steps"] == [e2]

    @pytest.mark.slow
    def test_a_host_played_event_is_timed_tied_to_its_rows_and_leaks_nothing(self, world, tmp_path):
        """Both waits are measured, the host's rows are listed under the event, and no prompt or answer is in the log; the tab holds the stored answer apart from the rows the player sees."""
        ctx, save = world
        paused = asyncio.run(advance_simulation(ctx))
        update_registry("bell_event:\n    - outcome:\n        value: it rang.\n    - event_state:\n        value: complete\n", ctx=ctx)
        paused = asyncio.run(advance_simulation(ctx, paused["resume_token"], "SECRET answer one"))
        assert paused["step"] == "plan"
        log = (save / LOG_FILENAME).read_text()
        assert "SECRET" not in log and "end_time" not in log and "rang" not in log
        waits = [r for r in read_log(save) if r["kind"] == "agent"]
        assert [(w["name"], w["step"], w["status"]) for w in waits] == [("host", "resolve", "ok"), ("host", "plan", "waiting")]
        names = {r["name"] for r in read_log(save)}
        assert {"start_world", "advance_simulation", "pop_event", "process_event", "resolve_event", "plan_events", "_save_pending",
                "update", "_export_registry", "update_registry", "view_current"} <= names
        out = tmp_path / "viewer.html"
        write_viewer(save, out)
        data = json.loads(re.search(r"const D=(.*?);\nconst \$", out.read_text(), re.S).group(1))
        step = data["debug"]["steps"][0]
        assert step["event"] == "bell_event" and step["t"] == 3.0 and step["status"] == "waiting"
        import base64
        import gzip
        log_rows = json.loads(gzip.decompress(base64.b64decode(data["log"])))
        wrote = [log_rows[i][:2] for i in step["rows"]]
        assert ["bell_event", "outcome"] in wrote and ["simulation_clock", "world_clock"] in [row[:2] for row in log_rows]
        assert not any(component == "pending_resolution" for _, component in wrote)  # holds choices not yet played
        assert ["bell", "position"] not in wrote and "SECRET" not in json.dumps(log_rows)
        assert any(row[1] == "pending_resolution" for row in step["kept"])
        assert data["workflow"] == graph() and "/*WORKFLOW_TAB*/" not in out.read_text()
        assert [p["node"] for p in step["path"]] == ["pop", "valid", "clock", "resolve", "plan"]
        assert step["path"][3]["wait"][0][0] == "host" and step["path"][3]["wait"][0][1] > 0 and step["path"][4]["wait"] == [["host", None]]
        assert unmapped(read_log(save)) == set()

    def test_a_save_without_a_log_builds_a_page_that_says_so(self, tmp_path):
        """debug is null, and the page has the words for it."""
        save = tmp_path / "save"
        for sub in ("world", "world_history"):
            (save / sub).mkdir(parents=True)
            (save / sub / "session.yaml").write_text("rock:\n    - object:\n        type: rock\n    - position:\n        x: 0.0\n        y: 0.0\n"
                                                     "        z: 0.0\n        time: 1.0\n    - dimensions:\n        x: 1.0\n        y: 1.0\n        z: 1.0\n")
        write_viewer(save, tmp_path / "v.html")
        page = (tmp_path / "v.html").read_text()
        assert '"debug":null' in page and "This save has no debug log" in page


def unmapped(records: list[dict]) -> set[str]:
    """The names of the steps and answers logged for an event that no node of the workflow claims.

    Components
    ----------
    - how_parent: TestWorkflowTab
    """
    names = [pattern for node in graph()["nodes"] for pattern in node["spans"]]
    return {r["name"] for r in records if r.get("event") and r["kind"] in ("step", "agent") and not any(fnmatchcase(r["name"], p) for p in names)}


class TestWorkflowTab:
    """The workflow's graph, and an event's path through it.

    Components
    ----------
    - how: How is the drawing of the event loop checked against what the loop logs?
    """

    def test_edges_name_real_nodes_and_every_node_is_reachable(self):
        """From the first node, by its edges; ids are unique and every node has a label and a question."""
        nodes, edges = graph()["nodes"], graph()["edges"]
        ids = [n["id"] for n in nodes]
        assert len(ids) == len(set(ids)) and all(n["label"] and n["how"].endswith("?") for n in nodes)
        assert {e[k] for e in edges for k in ("from", "to")} <= set(ids)
        reached = [ids[0]]
        for node in reached:
            reached += [e["to"] for e in edges if e["from"] == node and e["to"] not in reached]
        assert set(reached) == set(ids)

    def test_every_step_and_answer_the_loop_logs_for_an_event_has_a_node(self):
        """The functions timed as steps in the loop's own modules, and every name in the committed saves' logs."""
        root = Path(__file__).parent.parent
        source = "".join((root / "story_simulator" / f"{m}.py").read_text() for m in ("core", "character", "quiet"))
        steps = re.findall(r'@timed\("step"\)\n(?:async )?def (\w+)', source) + re.findall(r'Span\("step", "(\w+)"', source)
        assert {"process_event", "choose", "pop_event", "settled_by_rule"} <= set(steps)
        assert unmapped([{"event": "e", "kind": "step", "name": name} for name in steps]) == set()
        agents = ("character:owzek", "keyed_subagent", "host", "subagent", "human", "host (time-budget check-in)")
        assert unmapped([{"event": "e", "kind": "agent", "name": name} for name in agents]) == set()
        for save in (root / "data").glob("*/debug_log.jsonl"):
            assert unmapped(read_log(save.parent)) == set()

    def path(self, *lines):
        """The path of the one event `lines` are about."""
        return events(nest(list(lines)))[0]["path"]

    def test_a_resumed_turn_is_one_path_and_its_waits_belong_to_the_step_that_stopped(self):
        """What a resumed call runs again adds to the steps already passed; own time leaves out other steps' time."""
        e = {"event": "owzek_check_in_1"}
        path = self.path(
            record("p", "step", "pop_event", 1, 10, "a1", **e),
            record("pe1", "step", "process_event", 1.02, 900, "a1", status="paused", **e),
            record("c1", "step", "choose", 1.1, 500, "pe1", why="player said something", **e),
            record("g", "agent", "character:owzek", 1.2, 400, "c1", **e),
            record("r1", "step", "resolve_event", 1.7, 20, "pe1", status="paused", **e),
            record("s", "step", "_save_pending", 1.95, 5, "a1", **e),
            record("a1", "call", "advance_simulation", 1, 1000),
            record("w", "agent", "host", 2, 5000, step="resolve", **e),
            record("pe2", "step", "process_event", 7.1, 300, "a2", **e),
            record("c2", "step", "choose", 7.1, 30, "pe2", why="replay", **e),
            record("r2", "step", "resolve_event", 7.14, 1, "pe2", **e),
            record("pl", "step", "plan_events", 7.14, 2, "pe2", **e),  # in the same millisecond, and longer
            record("u", "step", "schedule_untimed_check_ins", 7.2, 50, "pe2", **e),
            record("n", "step", "schedule_news_check_ins", 7.3, 60, "pe2", **e),
            record("nc", "step", "schedule_next_check_in", 7.31, 40, "n", **e),
            record("a2", "call", "advance_simulation", 7, 500))
        assert [p["node"] for p in path] == ["pop", "valid", "clock", "choose", "character", "resolve", "plan", "asked", "news"]
        steps = {p["node"]: p for p in path}
        assert steps["valid"] == {"node": "valid"} and steps["choose"]["why"] == "player said something"
        assert steps["choose"]["ms"] == 130 and steps["character"]["ms"] == 400 and steps["news"]["ms"] == 60
        assert steps["clock"]["ms"] == (900 - 520) + (300 - 30 - 1 - 2 - 50 - 60)
        assert steps["resolve"]["wait"] == [["host", 5000]] and sum("wait" in p for p in path) == 1

    def test_nobody_asked_a_rule_and_an_error_each_show(self):
        """No answer logged after a check-in opened: they carried on. A step run inside a wait answered it. An error ends the path."""
        e = {"event": "owzek_check_in_1"}
        top = record("p", "step", "pop_event", 1, 10, "a1", **e), record("a1", "call", "advance_simulation", 1, 900)
        quiet = self.path(*top, record("pe", "step", "process_event", 1.1, 500, "a1", **e), record("c", "step", "choose", 1.2, 100, "pe", **e),
                          record("u", "step", "schedule_untimed_check_ins", 1.4, 50, "pe", **e))
        assert [p["node"] for p in quiet][3:] == ["choose", "carries_on", "asked"]
        ruled = self.path(*top, record("pe", "step", "process_event", 1.1, 500, "a1", status="paused", **e),
                          record("r", "step", "resolve_event", 1.2, 5, "pe", status="paused", **e), record("w", "agent", "host", 2, 900, **e),
                          record("q", "step", "settled_by_rule", 2.1, 700, **e), record("pe2", "step", "process_event", 3, 100, "a2", **e),
                          record("r2", "step", "resolve_event", 3.01, 5, "pe2", **e), record("pl", "step", "plan_events", 3.02, 5, "pe2", **e),
                          record("a2", "call", "advance_simulation", 2.9, 300))
        assert [p["node"] for p in ruled][2:] == ["clock", "resolve", "rule", "plan"] and not any("wait" in p for p in ruled)
        broken = self.path(*top, record("pe", "step", "process_event", 1.1, 500, "a1", **e | {"status": "error", "error": "ValueError"}),
                           record("c", "step", "choose", 1.2, 100, "pe", **e | {"status": "error", "error": "ValueError"}))
        assert broken[-1]["error"] == "ValueError" and not any("error" in p for p in broken[:-1])

    def test_another_graph_is_followed_too(self):
        """Nothing in the path depends on this graph's own ids."""
        other = {"nodes": [{"id": "x", "label": "X", "how": "X?", "spans": ["pop_event"]}, {"id": "y", "label": "Y", "how": "Y?", "spans": []},
                           {"id": "z", "label": "Z", "how": "Z?", "spans": ["process_event"]}], "edges": [{"from": "x", "to": "y"}, {"from": "y", "to": "z"}]}
        nodes = nest([record("p", "step", "pop_event", 1, 10, event="e"), record("q", "step", "process_event", 2, 10, event="e")])
        assert [p["node"] for p in event_path(nodes, other)] == ["x", "y", "z"]

    def test_the_check_ins_an_event_scheduled_are_named_only_if_the_page_shows_their_timing(self, tmp_path):
        """They are the ones planned at its world time; one whose rows are left out of the page stays out here."""
        (tmp_path / LOG_FILENAME).write_text("".join(json.dumps(r) + "\n" for r in (
            record("p", "step", "pop_event", 1, 10, event="bell"), record("q", "step", "process_event", 2, 10, event="bell", world_time=4.0))))
        made = {f"{who}_check_in_2": [{"event": {"start_time": 4.0, "duration": 0.2}}, {"event_state": {"value": "planned", "time": 4.0}}] for who in ("anhes", "owzek")}
        index = {id(made["anhes_check_in_2"][0]): 0}
        assert debug_view(tmp_path, made, index)["steps"][0]["next"] == [["anhes_check_in_2", 4.2]]
        assert "next" not in debug_view(tmp_path, made, {})["steps"][0]

    def test_a_whisper_the_player_missed_is_not_hinted_at(self):
        """The reason somebody was asked doesn't name a speaker with a private whisper; what the player could hear stays."""
        steps = [{"path": [{"why": "wake; owzek said something; dolris said something"}]}, {"path": []}]
        hide_whispers(steps, {
            "owzek": [{"speech": {"type": "whisper", "heard_by": "anhes", "text": "hush"}}],
            "dolris": [{"speech": {"type": "whisper", "heard_by": "player", "text": "psst"}}],
        })
        assert steps[0]["path"][0]["why"] == "wake; something new; dolris said something"
