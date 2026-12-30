"""Tests for what one can see of a turn: the live status, who answered, and what the turn record keeps from the player.

Components
----------
- how: How is it checked that a turn can be followed and audited without giving secrets away?
- how_parent: story_sim_project_tooling_tests
"""

import asyncio
import json
import re
import sys
import threading
import time
from pathlib import Path
from unittest.mock import patch

import pytest

from story_simulator import debug_log, keyed_subagent
from story_simulator.debug_log import LOG_FILENAME, Span, fingerprint, read_log, waiting
from story_simulator.live_status import Watcher

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "playthrough"))
import leak  # noqa: E402
import status  # noqa: E402
import turn_record  # noqa: E402


@pytest.fixture
def watcher(tmp_path):
    """A watcher of this thread, told of spans but writing only when asked."""
    w = Watcher(tmp_path / "status.json", save=str(tmp_path), gods="session")
    debug_log.watcher = w
    yield w
    debug_log.watcher = None


def test_the_status_names_stage_function_and_character_from_another_thread(watcher, tmp_path):
    """Read while the main thread is inside a call, the file says which one, for whom, and what it waits on."""
    async def ask_agent():
        """Stands in for the wait on an agent."""
        await asyncio.sleep(1)

    async def play():
        """One event up to its character being asked."""
        with Span("call", "advance_simulation", save_dir=tmp_path):
            with Span("step", "pop_event") as span:
                span.note(event="anhes_check_in_3")
            with Span("step", "choose", event="anhes_check_in_3"), Span("agent", "character:anhes"):
                await ask_agent()

    watcher.loop, seen = asyncio.new_event_loop(), []
    reader = threading.Thread(target=lambda: (time.sleep(0.4), watcher.write(), seen.append(json.loads(watcher.path.read_text()))))
    reader.start()
    with watcher.during("advance"):
        watcher.loop.run_until_complete(play())
    reader.join()
    s = seen[0]
    assert (s["busy"], s["event"], s["who"], s["waiting_on"]) == (True, "anhes_check_in_3", "anhes", "agent")
    assert s["function"].endswith("ask_agent") and s["visited"] == ["pop", "perceive", "ask"]
    after = watcher.snapshot()
    assert not after["busy"] and "answer" in after["visited"]


def test_a_pause_survives_a_restart_and_a_failure_shows(watcher, tmp_path):
    """A new watcher picks up the wait in the log; an error stays until the next advance succeeds."""
    with Span("call", "advance_simulation", save_dir=tmp_path):
        waiting("human", "player_check_in_2", "choose")
    fresh = Watcher(tmp_path / "s.json", save=str(tmp_path))
    with patch.object(threading.Thread, "start"):
        fresh.start()
    s = fresh.snapshot()
    assert (s["stage"], s["waiting_on"], s["who"]) == ("ask", "human", "player")
    with pytest.raises(TimeoutError), Span("call", "advance_simulation", save_dir=tmp_path):
        raise TimeoutError
    assert fresh.snapshot()["error"]["type"] == "TimeoutError"
    with Span("call", "advance_simulation", save_dir=tmp_path):
        pass
    assert fresh.snapshot()["error"] is None


def test_a_characters_answer_is_logged_with_who_was_meant_to_give_it_and_hashes_only(tmp_path):
    """No word of the prompt or answer is in the log, but their hashes and lengths are."""
    async def answer(*args):
        """A stand-in model."""
        return "SECRET plan"

    with patch.object(keyed_subagent, "_answer_as_character", answer), Span("call", "advance_simulation", save_dir=tmp_path):
        asyncio.run(keyed_subagent.call_keyed_subagent("SECRET prompt", None, character="anhes"))
    r = next(r for r in read_log(tmp_path) if r["kind"] == "agent")
    assert (r["prompt_sha"], r["answer_sha"], r["answer_chars"]) == (fingerprint("SECRET prompt"), fingerprint("SECRET plan"), 11)
    assert r["expected"] and "SECRET" not in (tmp_path / LOG_FILENAME).read_text()


@pytest.mark.parametrize(("now", "before", "warns"), [
    ({"expected": "session", "answerer": "session agent"}, None, False),
    ({"expected": "session", "model": "deepseek-flash"}, None, True),  # the restart nobody noticed
    ({"expected": "deepseek/deepseek-chat", "model": "deepseek-flash"}, None, False),
    ({"expected": "anthropic/claude-opus-5-6", "model": "claude-haiku-5-5"}, None, True),
    ({"model": "deepseek-flash"}, {}, True),  # older records: only a change shows
    ({"answerer": "session agent"}, {}, False),
])
def test_a_wrong_or_changed_answerer_is_noticed(now, before, warns):
    """Compared with who was set to answer, and with who did the time before."""
    ok = {"status": "ok"}
    assert bool(status.mismatch(ok | now, before if before is None else ok | before)) == warns


def span(id, kind, name, second, ms, parent=None, **more):
    """One log line."""
    return {"id": id, "kind": kind, "name": name, "start": f"2026-01-01T00:00:{second:06.3f}+00:00", "ms": ms, "status": "ok",
            **({"parent": parent} if parent else {}), **more}


@pytest.fixture
def save(tmp_path):
    """A save with a god's turn settled by the host, one by rule, a skipped one and a hidden event."""
    a, b, c, d = "anhes_check_in_1", "anhes_check_in_2", "anhes_check_in_3", "secret_ambush"
    lines = [
        span("p1", "step", "process_event", 1, 900, "v1", event=a, world_time=1.0, status="paused"),
        span("g1", "agent", "character:anhes", 1.1, 800, "p1", event=a, answerer="session agent", answer_sha=fingerprint("I hide the key under a stone.")),
        span("v1", "call", "advance_simulation", 1, 1000),
        span("w1", "agent", "host", 2, 5000, event=a, step="resolve"),
        span("p2", "step", "process_event", 7, 100, "v2", event=a, world_time=1.0),
        span("l2", "step", "plan_events", 7, 10, "p2", event=a),
        span("p3", "step", "process_event", 7.2, 100, "v2", event=b, world_time=2.0, status="paused"),
        span("g3", "agent", "character:anhes", 7.2, 50, "p3", event=b, model="deepseek-flash", expected="session", replies=2),
        span("v2", "call", "advance_simulation", 7, 400),
        span("w3", "agent", "host", 8, 20, event=b, step="resolve"),
        span("r3", "step", "settled_by_rule", 8.001, 10, event=b, entries=[4]),
        span("p4", "step", "process_event", 9, 10, "v4", event=c, world_time=3.0),
        span("p5", "step", "process_event", 9.1, 10, "v4", event=d, world_time=3.5, status="paused"),
        span("v4", "call", "advance_simulation", 9, 200),
        span("rw", "call", "rewind", 9.5, 10, entries=[5]),
        span("w5", "agent", "host", 10, None, event=d, step="resolve", status="waiting"),
    ]
    (tmp_path / LOG_FILENAME).write_text("".join(json.dumps(line) + "\n" for line in lines))
    (tmp_path / "world_history").mkdir()
    (tmp_path / "world_history" / "session.yaml").write_text(
        f"{a}:\n- pending_resolution: {{time: 1.0, answers: '[\"I hide the key under a stone.\"]'}}\n"
        f"- outcome: {{value: 'Anhes hides the key under a stone.'}}\n{d}:\n- pending_resolution: {{time: 3.5, answers: '[]'}}\n"
        "anhes:\n- speech: {start_time: 1.0, text: 'Nobody must learn of the key.', type: whisper, heard_by: 'anhes owzek'}\n")
    return tmp_path


def test_each_turn_tells_who_made_each_decision(save):
    """Host, rule, model and agent are told apart; retries, skips and the wrong answerer show."""
    ambush, third, second, first = turn_record.turns(read_log(save))
    assert [(x["what"], x["by"]) for x in first["answers"]] == [("choice", "session agent"), ("outcome", "host"), ("plan", "host")]
    assert second["answers"][0]["replies"] == 2 and second["answers"][1]["by"] == "quiet rule" and second["warnings"]
    assert third["skipped"] and not first["skipped"] and ambush["answers"][0]["status"] == "waiting"
    assert [u["entries"] for u in turn_record.taken_back(read_log(save))] == [[5]]


def test_the_players_page_holds_no_secret_and_the_hosts_does(save, tmp_path, monkeypatch):
    """The player's data has neither the choice, the whisper nor the event's name; the leak check catches them in the host's."""
    monkeypatch.setattr(status.which, "SAVE", str(save))
    monkeypatch.setenv("SP", str(tmp_path))
    page = lambda host: "const D=" + json.dumps(turn_record.page_data(save, host, "")) + ";\nconst $"
    assert not re.search("key|stone|ambush", page(False)) and leak.turns(page(False), save) == []
    told = json.loads(page(True)[8:-9])["turns"][-1]
    assert told["choice"] == "I hide the key under a stone." and told["matches"] is True
    assert any("stone" in found for found in leak.turns(page(True), save))
