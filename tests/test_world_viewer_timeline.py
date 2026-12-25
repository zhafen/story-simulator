"""Tests for scripts/world_viewer_timeline.py: spoken lines and history rows read for the world viewer.

Components
----------
- how: How is the world viewer's reading of spoken lines and history rows checked?
- how_parent: story_sim_project_tooling_tests
"""

import base64
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from world_viewer_timeline import registry_log, speech_lines  # noqa: E402

WORLD = {"owzek": {"gender": {"pronouns": "they/them"}}, "dolris": {"gender": {"pronouns": "she/her"}}, "player": {}}
NAMES = {"owzek": "Owzek", "dolris": "Dolris", "player": "Player"}


def checkin(start: float, *outcomes: str) -> list[dict]:
    """A check-in event's rows, as a save's history holds them."""
    return [{"object": {"type": "event"}}, {"event": {"start_time": start, "duration": 0.2}},
            *({"outcome": {"progress": "complete", "value": o}} for o in outcomes)]


def test_speaker_time_and_cut_off():
    """A named speaker's line gets its stated world time; a later "only ... heard" fragment marks it cut off."""
    history = {
        "dolris_check_in_1": checkin(10.0, 'Dolris\'s choice, in her own words: "I ask: "Is it paid?" Then I wait." '
                                     'She says it at once, from t = 9.2 s (world 10.2 s), to Owzek: "Is it paid?" (4 syllables, about 0.9 s).'),
        "owzek_check_in_1": checkin(10.4, 'Owzek began to say "Not yet, but soon." (5 syllables), but Dolris spoke again: only "Not—" was heard.'),
    }
    lines = speech_lines(history, WORLD, NAMES, bout_start=1.0)
    assert [(r["who"], r["t"], r["words"], r["heard"]) for r in lines] == [
        ("dolris", 10.2, "Is it paid?", None),
        ("owzek", 10.6, "Not yet, but soon.", "Not"),
    ]


def test_a_correction_supersedes_the_outcome_it_corrects():
    """Only the outcome row that says it supersedes the others is read, wherever it sits."""
    history = {"owzek_check_in_2": checkin(
        5.0, 'Corrected outcome (supersedes the earlier outcome row): Owzek began to say "Still owed." (2 syllables).',
        'Owzek began to say "Paid in full." (3 syllables).')}
    assert [r["words"] for r in speech_lines(history, WORLD, NAMES)] == ["Still owed."]


def test_text_chat_messages_are_read_with_sender_thread_and_no_duration():
    """Text-chat messages carry their named sender, world time and thread; equal words from two senders stay apart."""
    msg = lambda who, w: (f'Text-chat message from {who} (thread "numbers"; instant proximity text chat, not speech: no '
                          f'syllables, no duration) sent at t = 5.1 s (world 6.1 s): "{w}"')
    history = {"owzek_check_in_3": checkin(6.0, f'Owzek\'s choice, in their own words: "I send "7"." {msg("Owzek", "7")} '
                                                f'The others: {msg("Dolris", "7")} {msg("the player", "Go ahead.")}')}
    lines = speech_lines(history, WORLD, NAMES, bout_start=1.0)
    assert sorted((r["who"], r["t"], r["words"], r["dur"], r["topic"]) for r in lines) == [
        ("dolris", 6.1, "7", 0.0, "numbers"), ("owzek", 6.1, "7", 0.0, "numbers"), ("player", 6.1, "Go ahead.", 0.0, "numbers")]


def test_registry_log_round_trips_rows_with_and_without_time():
    """Every row comes back as [entity, component, time or None, fields], sprite pixels summed up."""
    history = {"owzek": [{"position": {"time": 2.5, "x": 1, "y": 2}}, {"object": {"type": "god"}},
                         {"sprite": {"time": 0.0, "palette": "a=#fff", "pixels": "aa\naa"}}]}
    rows = json.loads(gzip.decompress(base64.b64decode(registry_log(history))))
    assert rows == [["owzek", "position", 2.5, {"x": 1, "y": 2}], ["owzek", "object", None, {"type": "god"}],
                    ["owzek", "sprite", 0.0, {"palette": "a=#fff", "pixels": "2 rows of pixels"}]]
