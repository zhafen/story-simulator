"""Tests for how long lines take to say and what cuts them off.

Components
----------
- how: How is the timing of talk checked?
- how_parent: story_sim_judgment_tests
"""

import pytest
import yaml

from story_simulator.speech import speaking_time, spoken, syllables, time_speech


def test_syllables_are_close_to_a_count_by_ear():
    """Vowel groups, a silent e and digits come out as said."""
    assert [syllables(w) for w in ("shield", "make", "table", "energy", "I'll", "7", "")] == [1, 1, 2, 3, 1, 1, 0]
    assert speaking_time("Name it ended, or come round.") == pytest.approx(7 / 4.5, abs=1e-3)


def test_a_new_line_gets_its_duration_and_given_ones_are_kept():
    """Only a missing duration is filled in; text without a new line comes back as it was."""
    text = "anhes:\n- speech:\n    start_time: 1.0\n    text: Hold still.\nplayer:\n- speech:\n    start_time: 1.0\n    text: No.\n    duration: 3.0\n"
    out = yaml.safe_load(time_speech(text, []))
    assert out["anhes"][0]["speech"]["duration"] == speaking_time("Hold still.")
    assert out["player"][0]["speech"]["duration"] == 3.0
    other = "anhes:\n- description:\n    value: No speech here.  # kept\n"
    assert time_speech(other, []) == other


def test_nobody_starts_a_line_while_saying_another():
    """Refused mid-line, in the registry or the same text; fine for somebody else, once done, or once cut off."""
    said = [{"alias": "anhes", "start_time": 1.0, "text": "A long line.", "duration": 4.0}]
    line = lambda who, t: f"{who}:\n- speech:\n    start_time: {t}\n    text: Next.\n"
    with pytest.raises(ValueError, match="anhes is still speaking until world time 5 s"):
        time_speech(line("anhes", 2.0), said)
    time_speech(line("owzek", 2.0), said)
    time_speech(line("anhes", 5.0), said)
    time_speech(line("anhes", 2.0), said, [{"alias": "anhes", "time": 1.5, "damage": 10.0}])
    with pytest.raises(ValueError, match="their recorded one starts at 1 s"):
        time_speech(line("anhes", 0.95), said)
    twice = "anhes:\n- speech: {start_time: 9.0, text: First of two.}\n- speech: {start_time: 9.1, text: Second.}\n"
    with pytest.raises(ValueError):
        time_speech(twice, [])


def test_a_line_sent_again_keeps_its_duration_and_a_list_of_lines_is_timed():
    """A retried write repeats the recorded row exactly; lines given as one list each get a duration."""
    said = [{"alias": "anhes", "start_time": 1.0, "text": "Hold still.", "duration": 2.5}]
    again = "anhes:\n- speech:\n    start_time: 1.0\n    text: Hold still.\n"
    assert yaml.safe_load(time_speech(again, said))["anhes"][0]["speech"]["duration"] == 2.5
    both = "anhes:\n- speech:\n  - {start_time: 5.0, text: One.}\n  - {start_time: 9.0, text: Two.}\n"
    assert all(row["duration"] > 0 for row in yaml.safe_load(time_speech(both, said))["anhes"][0]["speech"])


def test_only_damage_to_the_speaker_mid_line_cuts_it_off():
    """A blocked blow, somebody else's hit or a later one changes nothing, nor one just as the line starts; a recorded `heard` wins."""
    row = {"alias": "anhes", "start_time": 10.0, "text": "one two three four", "duration": 2.0}
    hit = lambda who, t, damage: {"alias": who, "time": t, "damage": damage}
    assert spoken(row, [hit("anhes", 11.0, 0.0), hit("owzek", 11.0, 5.0), hit("anhes", 12.0, 5.0)]) == (12.0, row["text"], False)
    assert not spoken(row, [hit("anhes", 10.0, 5.0)]).cut  # a cry at a blow
    assert spoken(row, [hit("anhes", 11.0, 5.0)]) == (11.0, "one two", True)
    assert spoken({**row, "heard": "one"}).text == "one"
    assert spoken({"alias": "a", "start_time": 3.0, "text": "old chat"}) == (3.0, "old chat", False)
