"""Tests for story_simulator.quiet: turns settled by rule, and what is left to the host. No live model call.

Components
----------
- how: How is settling quiet turns checked?
- how_parent: story_sim_judgment_tests
"""

import asyncio
from unittest.mock import patch

import pytest

from emc2p.mcp_server import SOURCE_KEY

from story_simulator import character, core, quiet
from story_simulator.debug_log import TimedRegistrar
from tests.test_character import MANIFEST_DIR, WORLD


@pytest.mark.parametrize(("choice", "expected"), [
    ("I stay where I am and watch the sand.\n\ncontinue: owzek in 3 s", ("I stay where I am and watch the sand.", "")),
    ('I wait.\n\n"The ledger is open, Anhes."', ("I wait.", "The ledger is open, Anhes.")),
    ('"I only watch."', ("", "I only watch.")),
    ("I wait, spending 0 J.", None),  # spending is a word for the host to look at
    ("I step back and watch.", None),
    ("I keep still and push the ball at the player, 100 J.", None),
    ("I wait for the word \"confirmed\" and watch.", None),
    ('I wait.\nwhisper anhes: "Now."', None),
    ("The page lies open.", None),
    ("I keep firing at the player.", None),
    ("I hold him down and watch.", None),
    ("I wait and let ball 1 hang there.", None),
    ("I keep watching the player.", ("I keep watching the player.", "")),
    ("", None),
])
def test_only_a_plain_wait_is_quiet(choice, expected):
    """A wait and one message are read; motion, energy, a mention in quotes, a whisper or anything unclear is not.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    assert quiet.read_quiet(choice) == expected


@pytest.mark.slow
def test_quiet_turns_are_settled_in_one_go_until_the_host_is_needed(tmp_path):
    """Two turns by rule (a wait whose line goes out once its speaker is free, an older check-in interrupted), then a line to the player stops it.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    class Session:
        """Stand-in for an MCP session."""

    session = Session()
    registrar = TimedRegistrar()
    event = "    - object: {{type: event}}\n    - event: {{start_time: {}, duration: 0.1}}\n    - event_state: planned\n    - involved_entity: {}\n"
    registrar.update(input_dirs=[str(MANIFEST_DIR)], yaml_strings={SOURCE_KEY: WORLD.split("owzek_check_in_1:")[0] + "".join(
        f"{who}_check_in_{n}:\n" + event.format(start, who)
        for who, n, start in (("owzek", 1, 50.0), ("owzek", 2, 10.5), ("anhes", 1, 10.8), ("instes", 1, 70.0))
    ) + "anhes_note:\n    - speech: {start_time: 1.0, text: none}\n"
        "simulation_clock:\n    - world_clock: {value: 10.45}\n"})
    registrar.update(yaml_strings={SOURCE_KEY: "owzek:\n    - speech: {start_time: 10.4, duration: 2.0, text: Instes and I count.}\n"
                                    "player:\n    - attention_mask: {value: none}\n"})  # or every line would give the player a turn
    core.registrar_sessions.set_registrar(session, registrar, export_dir=tmp_path)
    character.configure(session, ["owzek", "anhes", "instes"])
    said = {"owzek": 'I wait.\n"The ledger is open, Instes."', "anhes": 'I watch.\n"Player, are you well?"', "instes": "I wait."}
    exports = []

    async def answer(prompt, session, origin="", character=""):
        """Stand-in model: a fixed choice per character."""
        return said[character]

    async def play():
        """Up to the first host step, then on by rule."""
        return await quiet.play_on(session, await core.advance_simulation(session))

    with patch("story_simulator.keyed_subagent.call_keyed_subagent", answer), \
            patch.object(core.registrar_sessions, "_export_now", lambda *a: exports.append(a)):
        with core.registrar_sessions.one_export():
            result, told = asyncio.run(play())
    assert result["step"] == "resolve" and result["event"].startswith("anhes_check_in_")
    assert told and told[0].startswith("10.6 owzek: I wait.") and len(exports) == 1
    states = {r["alias"]: r["value"] for r in character._rows(registrar, "event_state")}
    assert (states["owzek_check_in_1"], states["owzek_check_in_2"]) == ("interrupted", "complete")  # the newest holds
    # Rows come back in no set order, so the line is found by when it starts.
    line = max(character._rows(registrar, "speech", "owzek", current=False), key=lambda r: r["start_time"])
    assert line["start_time"] == pytest.approx(12.401) and line["text"] == "The ledger is open, Instes."
    assert line["heard_by"] == "player anhes instes owzek" and line["duration"] > 0
