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
from pathlib import Path

import pytest

from conftest import _make_ctx, update_registry
from story_simulator import debug_log
from story_simulator.debug_log import LOG_FILENAME, Span, answered, read_log, timed, waiting
from story_simulator.mcp_server import advance_simulation, start_world
from story_simulator.resolve import NeedsExternalInput

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from build_world_viewer import write_viewer  # noqa: E402
from world_viewer_debug import debug_view  # noqa: E402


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
