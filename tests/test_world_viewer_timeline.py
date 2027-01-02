"""Tests for scripts/world_viewer_timeline.py: spoken lines and history rows read for the world viewer.

Components
----------
- how: How is the world viewer's reading of spoken lines and history rows checked?
- how_parent: story_sim_project_tooling_tests
"""

import pytest
import subprocess
import shutil
import base64
import gzip
import json
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from build_world_viewer import split_retracted, timeline  # noqa: E402
from world_viewer_timeline import chat_lines, current_value_types, event_spans, owning_event, player_view, registry_log, speech_lines  # noqa: E402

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


def test_speech_rows_are_read_directly_and_the_prose_is_not_scraped():
    """A save with `speech` rows gives its chat from them: speaker, start, words, duration, what was heard, thread."""
    history = {
        "player": [{"speech": {"start_time": 39.3116, "text": "Hello. I'm the player.", "duration": 1.333}}],
        "owzek": [{"speech": {"start_time": 80.2219, "text": "We should", "duration": 0.444, "heard": "We"}},
                  {"speech": {"start_time": 120.5, "text": "7", "duration": None, "thread": "numbers"}}],
        "dolris_check_in_1": checkin(10.0, 'Dolris says "Not this one." (3 syllables).'),
    }
    lines = chat_lines(history, WORLD, NAMES)
    assert [(r["who"], r["t"], r["words"], r["dur"], r["heard"], r.get("topic")) for r in lines] == [
        ("player", 39.3116, "Hello. I'm the player.", 1.333, None, None),
        ("owzek", 80.2219, "We should", 0.444, "We", None),
        ("owzek", 120.5, "7", 0.0, None, "numbers"),
    ]
    assert lines[2]["chat"] and "chat" not in lines[0]


def test_whispers_are_marked_and_only_the_player_s_own_are_shown():
    """A type whisper row is a whisper to its heard_by: the player sees those to or from them, labelled; others' are hidden."""
    w = lambda t, text, heard_by: {"speech": {"start_time": t, "text": text, "duration": None, "type": "whisper", "heard_by": heard_by}}
    history = {
        "player": [w(1.0, "Psst, Owzek.", "player owzek")],
        "owzek": [w(2.0, "Yes?", "owzek player"),
                  {"speech": {"start_time": 3.0, "text": "Hello all.", "duration": None, "type": "chat", "heard_by": "dolris player"}}],
        "dolris": [w(4.0, "Secret.", "dolris owzek")],
    }
    lines = chat_lines(history, WORLD, NAMES)
    assert [r.get("to") for r in lines] == [["owzek"], ["player"], None, ["owzek"]]
    shown = player_view(lines, NAMES)
    assert [(r["words"], r.get("whisper")) for r in shown] == [
        ("Psst, Owzek.", "whisper to Owzek"), ("Yes?", "whisper from Owzek"), ("Hello all.", None)]


def test_the_page_carries_no_others_whispers_and_no_unplayed_choices(tmp_path):
    """The rows behind the Events and Data tabs leave out whispers the player is no party to, retracted ones too, and stored answers."""
    whisper = lambda text, heard_by: {"speech": {"start_time": 1.0, "text": text, "type": "whisper", "heard_by": heard_by}}
    rows = {"dolris": [whisper("HIDDEN one", "dolris owzek"), whisper("HIDDEN two", "dolris owzek"), whisper("for you", "dolris player")],
            "dolris_check_in_1": [{"event": {"start_time": 1.0, "duration": 0.2}}, {"pending_resolution": {"answers": '["HIDDEN choice"]'}}]}
    for name in ("world", "world_history"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "session.yaml").write_text(yaml.safe_dump(rows))
    (tmp_path / "retracted.json").write_text(json.dumps(
        [{"alias": "dolris", "component": "speech", "fields": rows["dolris"][1]["speech"], "n": 0}]))
    page = timeline(tmp_path, WORLD, [], None)
    log = gzip.decompress(base64.b64decode(page.pop("log"))).decode()
    assert "for you" in log and "dolris_check_in_1" in log
    assert "HIDDEN" not in log and "HIDDEN" not in json.dumps(page) and "pending_resolution" not in json.dumps(page) + log


def test_the_template_styles_whispers_and_gives_them_no_scene_bubble():
    """Chat marks a whisper with its label and own style; the scene's speech bubbles skip whispers."""
    page = (Path(__file__).parent.parent / "apps" / "world_viewer" / "template.html").read_text()
    assert ".bub.whisper{" in page and "(c.whisper?' whisper':'')" in page and "esc(c.whisper)" in page
    assert "if(c.whisper)continue;" in page


def test_a_shout_is_marked_and_gets_a_bolder_bubble():
    """A type shout row is marked shout; Chat and the scene's bubbles give it a bolder style."""
    history = {"player": [{"speech": {"start_time": 1.0, "text": "Come watch!", "duration": None, "type": "shout",
                                      "heard_by": "dolris instes"}}]}
    (line,) = chat_lines(history, WORLD, NAMES)
    assert line["shout"] is True and "to" not in line
    assert player_view([line], NAMES) == [line]
    page = (Path(__file__).parent.parent / "apps" / "world_viewer" / "template.html").read_text()
    assert ".bub.shout{" in page and "(c.shout?' shout':'')" in page
    assert ".sb.shout{" in page and "b.classList.toggle('shout',!!c.shout)" in page


def test_a_long_line_is_still_read_from_the_prose():
    """A line of hundreds of characters (the player's 184-syllable opening) is not dropped by the fallback scraper."""
    words = "Hello. " + "We need a space to keep track of it all, and a place for it. " * 12
    history = {"dolris_check_in_1": checkin(10.0, f'Dolris speaks, starting at t = 9.2 s (world 10.2 s): "{words.strip()}" (184 syllables).')}
    assert [len(r["words"]) for r in speech_lines(history, WORLD, NAMES, 1.0)] == [len(words.strip())]


def test_a_save_without_speech_rows_falls_back_to_the_prose():
    """With no `speech` rows at all, chat_lines is speech_lines' reading of the outcomes."""
    history = {"dolris_check_in_1": checkin(10.0, 'Dolris says it, from t = 9.2 s (world 10.2 s): "Is it paid?" (4 syllables).')}
    assert [r["words"] for r in chat_lines(history, WORLD, NAMES, 1.0)] == ["Is it paid?"]


def test_registry_log_times_a_speech_row_by_its_start():
    """A speech row has no `time`; its start_time places it on the slider and in its event."""
    rows = json.loads(gzip.decompress(base64.b64decode(registry_log({"player": [{"speech": {"start_time": 3.5, "text": "Hi"}}]}))))
    assert rows[0][:3] == ["player", "speech", 3.5]


def test_registry_log_round_trips_rows_with_and_without_time():
    """Every row comes back as [entity, component, time or None, fields, event or None], sprite pixels summed up."""
    history = {"owzek": [{"position": {"time": 2.5, "x": 1, "y": 2}}, {"object": {"type": "god"}},
                         {"sprite": {"time": 0.0, "palette": "a=#fff", "pixels": "aa\naa"}}]}
    rows = json.loads(gzip.decompress(base64.b64decode(registry_log(history))))
    assert rows == [["owzek", "position", 2.5, {"x": 1, "y": 2}, None], ["owzek", "object", None, {"type": "god"}, None],
                    ["owzek", "sprite", 0.0, {"palette": "a=#fff", "pixels": "2 rows of pixels"}, None]]


def event(start: float, dur: float, *involved: str) -> list[dict]:
    """An event's rows: its span and the entities it involves."""
    return [{"object": {"type": "event"}}, {"event": {"start_time": start, "duration": dur}},
            *({"involved_entity": a} for a in involved)]


BOUT = {"bout": event(1.0, 100.0, "owzek", "dolris", "ground"),
        "owzek_check_in_1": [*event(1.0, 4.0, "bout"), {"outcome": {"progress": "complete", "value": "x"}}],
        "owzek_check_in_2": event(5.0, 3.0, "owzek", "bout"),
        "dolris_check_in_1": event(1.0, 2.0, "dolris", "bout")}


def test_event_spans_read_start_end_and_involved_including_a_check_ins_owner():
    """Each event's span is its start to start + duration; a check-in involves its owner even when no row names them."""
    spans = event_spans(BOUT)
    assert spans["owzek_check_in_1"][:3] == (1.0, 5.0, {"bout", "owzek"})
    assert spans["bout"][:3] == (1.0, 101.0, {"owzek", "dolris", "ground"})


def test_an_event_s_own_rows_belong_to_it_even_with_no_time():
    """The explicit link: a row on the event entity itself (its outcome, state, involved entities) is that event's."""
    spans = event_spans(BOUT)
    assert owning_event("owzek_check_in_1", None, spans) == "owzek_check_in_1"
    assert owning_event("owzek_check_in_1", 90.0, spans) == "owzek_check_in_1"


def test_other_rows_go_to_the_event_that_involves_their_entity_and_spans_their_time():
    """Among events spanning the row's time that involve its entity, the one ending then wins, then the shortest."""
    spans = event_spans(BOUT)
    assert owning_event("owzek", 3.0, spans) == "owzek_check_in_1"  # the bout spans it too, but is longer
    assert owning_event("owzek", 5.0, spans) == "owzek_check_in_1"  # check-in 1 resolves at 5.0; check-in 2 only begins
    assert owning_event("owzek", 5.00001, spans) == "owzek_check_in_1"  # float noise at the boundary
    assert owning_event("dolris", 50.0, spans) == "bout"
    assert owning_event("ground", 200.0, spans) is None  # after every span
    assert owning_event("anhes", 3.0, spans) is None  # involved in nothing
    assert owning_event("owzek", None, spans) is None  # no time to place it by


def test_a_thing_an_event_names_but_does_not_involve_goes_to_it():
    """A tree a check-in plants is named in its outcome, not involved: it goes to that check-in at its time."""
    history = {"dolris_check_in_3": [*event(10.0, 5.0, "dolris"), {"outcome": {"value": "Dolris plants how_tree."}}],
               "how_tree": [{"position": {"time": 15.0, "x": 0}}], "bout": event(0.0, 100.0, "dolris")}
    spans = event_spans(history)
    assert spans["dolris_check_in_3"][3] == {"how_tree"}
    assert owning_event("how_tree", 15.0, spans) == "dolris_check_in_3"
    assert owning_event("how_tree", 30.0, spans) is None


def test_a_row_between_an_entity_s_events_goes_to_the_last_one_ended():
    """Positions laid out between two polls belong to the earlier poll's resolution; none after the entity's last event."""
    history = {"p_check_in_1": event(1.0, 0.2), "p_check_in_2": event(2.6, 0.2)}
    spans = event_spans(history)
    assert owning_event("p", 1.9, spans) == "p_check_in_1"
    assert owning_event("p", 9.0, spans) is None


def test_registry_log_carries_each_row_s_event():
    """registry_log puts the owning event (or None) fifth in each row."""
    history = {**BOUT, "owzek": [{"character_energy": {"time": 6.0, "store": 300}}, {"object": {"type": "god"}}]}
    rows = json.loads(gzip.decompress(base64.b64decode(registry_log(history))))
    assert [r[4] for r in rows if r[0] == "owzek"] == ["owzek_check_in_2", None]
    assert {r[4] for r in rows if r[0] == "bout"} == {"bout"}


def test_the_page_has_scene_chat_events_and_data_tabs_and_no_log_search_or_jump():
    """The template's tabs are Scene (open first), Story, Chat, Events, Data and Debug; the Log tab, search box and Jump list are gone."""
    page = (Path(__file__).parent.parent / "apps" / "world_viewer" / "template.html").read_text()
    tabs = re.findall(r'role="tab" id="t-(\w+)"[^>]*aria-selected="(\w+)">([^<]+)<', page)
    assert tabs == [("map", "true", "Scene"), ("story", "false", "Story"), ("chat", "false", "Chat"), ("events", "false", "Events"), ("data", "false", "Data"),
                    ("workflow", "false", "Workflow"), ("debug", "false", "Debug")]
    assert 'id="recenter"' in page and 'id="p-log"' not in page and 'id="jump"' not in page and 'id="q"' not in page


def test_the_time_controls_restart_step_between_event_boundaries_and_play_at_a_chosen_speed():
    """⟲ restarts, ⏮ ⏭ step between event starts and ends (the ticks), and play runs world time at 1×, 4× or 16× real time."""
    page = (Path(__file__).parent.parent / "apps" / "world_viewer" / "template.html").read_text()
    assert 'id="tlrestart" aria-label="Restart from the first moment"' in page
    assert 'id="tlprev" aria-label="Previous event start or end"' in page and 'id="tlnext" aria-label="Next event start or end"' in page
    assert "const BOUNDS=TICKS.length?TICKS.map(([t])=>t):KEYS;" in page
    assert "setT(T+dt*speed)" in page and "const S=[1,4,16]" in page and "u+=(now-last)/1000/UMAX" not in page


def test_the_data_tab_uses_emc2p_s_shared_registry_data_viewer():
    """The Data tab mounts emc2p's data_viewer.js (inlined at build) on the history rows, following the slider."""
    page = (Path(__file__).parent.parent / "apps" / "world_viewer" / "template.html").read_text()
    assert "<script>/*DATA_VIEWER*/</script>" in page
    assert "DataViewer.mount($('dv'),DataViewer.treeFromRows(ROWS," in page and "DV.setTime(T)" in page


def test_current_value_types_are_those_the_collapsed_export_cut():
    """A type is a current value when some entity has more of its rows in world_history/ than in world/."""
    history = {"rock": [{"position": {"time": 1, "x": 0}}, {"position": {"time": 2, "x": 1}}, {"hit": {"time": 1}}, {"hit": {"time": 2}}],
               "tree": [{"position": {"time": 3, "x": 5}}, {"object": {"type": "tree"}}]}
    world = {"rock": [{"position": {"time": 2, "x": 1}}, {"hit": {"time": 1}}, {"hit": {"time": 2}}],
             "tree": [{"position": {"time": 3, "x": 5}}, {"object": {"type": "tree"}}]}
    assert current_value_types(world, history) == ["position"]
    assert current_value_types(history, history) == []


def test_energy_rows_read_store_binding_and_capacity_in_time_order():
    """Each entity's character_energy rows become [time, store, binding, capacity]; a missing field is None, untimed rows first."""
    from build_world_viewer import energy_rows
    history = {"player": [{"character_energy": {"time": 2.0, "store": 100, "binding": 1490}},
                          {"character_energy": {"time": 1.0, "store": 300, "binding": 1500, "capacity": 600}}],
               "door": [{"character_energy": {"time": None, "binding": 800}}], "tree": [{"object": {"type": "tree"}}]}
    assert energy_rows(history) == {"player": [[1.0, 300.0, 1500.0, 600.0], [2.0, 100.0, 1490.0, None]],
                                    "door": [[None, None, 800.0, None]]}


def test_equipment_rows_read_distance_and_holder_in_time_order():
    """Each entity's equipment rows become [time, distance, equipped_to]; a shield has no distance, a dropped weapon no holder."""
    from build_world_viewer import equipment_rows
    history = {"cane": [{"equipment": {"time": 5.0, "distance": 1.035, "equipped_to": None}},
                        {"equipment": {"time": 2.0, "distance": 1.035, "equipped_to": "player"}}],
               "shield": [{"equipment": {"time": 2.0, "equipped_to": "player"}}], "tree": [{"object": {"type": "tree"}}]}
    assert equipment_rows(history) == {"cane": [[2.0, 1.035, "player"], [5.0, 1.035, None]], "shield": [[2.0, None, "player"]]}


def test_component_definitions_are_read_by_name_with_nested_and_inherited_fields(tmp_path):
    """A nested type is found by its alias, and a type with no fields of its own takes its parent's."""
    from build_world_viewer import component_definitions
    f = tmp_path / "c.yaml"
    f.write_text("rel:\n  data:\n    - alias: relation\n    - description: A link.\n    - field: {value: {type: entity_ref}}\n"
                 "kinds:\n  data:\n    - description: A group.\n  made_of:\n    - description: Its material.\n    - parent: relation\n    - component_type\n")
    defs = component_definitions([f])
    assert defs["made_of"] == {"description": "Its material.", "fields": {"value": {"type": "entity_ref"}}} and "relation" in defs


def test_the_scene_draws_one_attack_distance_ring_from_the_equipment_data():
    """No fixed kick and punch rings: the ring and the closing time both use the equipped weapon's distance."""
    page = (Path(__file__).parent.parent / "apps" / "world_viewer" / "template.html").read_text()
    assert "weaponAt(" in page and "KICK" not in page and "PUNCH" not in page


@pytest.mark.skipif(not shutil.which("node"), reason="needs node to run the page's own function")
def test_closing_time_is_relative_to_the_moving_target():
    """The same 100 J plan is slower against a target moving away, never arrives when outrun, and charges first if the store is short."""
    page = (Path(__file__).parent.parent / "apps" / "world_viewer" / "template.html").read_text()
    code = page[page.index(" const TAIR="):page.index(" // What the reader set, or null")]
    cases = [{}, {"u": [0, 1]}, {"u": [0, -1]}, {"u": [1, 0]}, {"u": [0, 5]}, {"store": 10}, {"cruise": 1}, {"E": 10}]
    script = ("const g=9.81;" + code + "const b={r:[0,3],u:[0,0],v0:0,reach:1,E:100,cruise:9,store:600,cap:600,m:75};"
              f"console.log(JSON.stringify({json.dumps(cases)}.map(c=>closePlan({{...b,...c}}))))")
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    still, away, toward, across, outrun, charge, slow, weak = out
    v = still["v"]
    assert v == pytest.approx((2 * (100 - still["c"]) / 75) ** 0.5) and still["used"] == pytest.approx(100)
    assert still["t"] == pytest.approx(2 / v)
    assert away["t"] == pytest.approx(2 / (v - 1)) and toward["t"] == pytest.approx(2 / (v + 1))
    assert (across["t"] ** 2 + 9) ** 0.5 == pytest.approx(1 + v * across["t"])
    assert outrun["t"] is None and outrun["need"] == pytest.approx(still["c"] + 75 * 25 / 2)
    assert charge["wait"] == pytest.approx(0.1) and charge["t"] == pytest.approx(0.1 + 2 / v)
    assert slow["v"] == pytest.approx(1) and slow["used"] == pytest.approx(still["c"] + 37.5)
    assert weak["used"] == 0 and weak["t"] is None


def test_the_scene_shows_the_player_s_energy_bottom_left_and_the_target_s_bottom_right():
    """The energy panels sit inside the scene, the player's on the left and the selected target's on the right."""
    page = (Path(__file__).parent.parent / "apps" / "world_viewer" / "template.html").read_text()
    wrap = page[page.index('<div id="wrap">'):page.index('id="recenter"')]
    assert 'class="en l" id="enme"' in wrap and 'class="en r" id="ensel"' in wrap


def test_retracted_rows_are_split_off_by_content_and_order(tmp_path):
    """Of two rows reading the same, only the listed one is taken back; numbers match whether stored as 2 or 2.0."""
    history = {"a": [{"position": {"time": 2.0, "x": 1}}, {"position": {"time": 2.0, "x": 1}}, {"description": "Old."}]}
    assert split_retracted(history, tmp_path) == (history, {})
    (tmp_path / "retracted.json").write_text(json.dumps([
        {"alias": "a", "component": "position", "fields": {"time": 2, "x": 1.0}, "n": 0},
        {"alias": "a", "component": "description", "fields": {"value": "Old."}, "n": 0}]))
    live, gone = split_retracted(history, tmp_path)
    assert live == {"a": [history["a"][1]]} and gone == {"a": [history["a"][0], history["a"][2]]}


def test_registry_log_marks_retracted_rows_and_places_them_in_their_retracted_event():
    """A rewound check-in keeps its rows, marked; rows still in force never go to it."""
    gone = {"owzek_check_in_1": event(1.0, 4.0, "owzek"), "owzek": [{"position": {"time": 5.0, "x": 1}}]}
    rows = json.loads(gzip.decompress(base64.b64decode(registry_log({"owzek": [{"position": {"time": 5.0, "x": 0}}]}, gone))))
    assert rows[0] == ["owzek", "position", 5.0, {"x": 0}, None]
    assert ["owzek", "position", 5.0, {"x": 1}, "owzek_check_in_1", 1] in rows and all(r[5] == 1 for r in rows[1:])


def test_the_timeline_shows_a_retracted_line_and_event_but_takes_no_time_from_them(tmp_path):
    """Both are carried marked; the slider ends at the last row still in force."""
    history = {"player": [{"speech": {"start_time": 1.0, "text": "Hi"}}, {"speech": {"start_time": 9.0, "text": "Never"}}],
               "player_check_in_1": event(8.0, 1.0, "player")}
    for sub in ("world", "world_history"):
        (tmp_path / sub).mkdir()
        (tmp_path / sub / "session.yaml").write_text(yaml.safe_dump(history))
    (tmp_path / "retracted.json").write_text(json.dumps(
        [{"alias": "player", "component": "speech", "fields": {"start_time": 9.0, "text": "Never"}, "n": 0}]
        + [{"alias": "player_check_in_1", "component": c, "fields": f if isinstance(f, dict) else {"value": f}, "n": 0}
           for r in history["player_check_in_1"] for c, f in r.items()]))
    page = timeline(tmp_path, {"player": {"object": {"type": "player"}}}, [{"id": "player", "name": "You"}], None)
    assert [(c["words"], c.get("retracted", False)) for c in page["chat"]] == [("Hi", False), ("Never", True)]
    assert [(e["id"], e["retracted"]) for e in page["events"]] == [("player_check_in_1", True)]
    assert page["keys"] == [1.0]


def test_the_narration_is_told_in_order_up_to_the_world_s_time(tmp_path):
    """What is not yet so, or was taken back, is not told; an edited passage is told in its last wording."""
    say = lambda t, text, **more: {"narration": {"time": t, "text": text, **more}}
    history = {"world_soul": [say(2.0, "Then.", revision=2), say(2.0, "Later.", revision=1), say(2.0, "Next."), say(1.0, "First."), say(3.0, "Undone."), say(9.0, "Ahead.")],
               "player_check_in_1": [*event(4.0, 1.0, "player"), {"pending_resolution": {"time": 5.0}}]}
    for sub in ("world", "world_history"):
        (tmp_path / sub).mkdir()
        (tmp_path / sub / "session.yaml").write_text(yaml.safe_dump(history))
    (tmp_path / "retracted.json").write_text(json.dumps(
        [{"alias": "world_soul", "component": "narration", "fields": {"time": 3.0, "text": "Undone."}, "n": 0}]))
    page = timeline(tmp_path, {}, [], None)
    assert page["story"] == [{"t": 1.0, "text": "First."}, {"t": 2.0, "text": "Then."}]


def test_the_page_greys_out_retracted_lines_events_and_rows():
    """The template styles and tags what is retracted, in Chat, Events and Data."""
    page = (Path(__file__).parent.parent / "apps" / "world_viewer" / "template.html").read_text()
    assert ".msg.retracted,details.ev.retracted,details.ev .row.retracted,.cbox.retracted{filter:grayscale(1)" in page
    assert "c.retracted?GONE" in page and "e.retracted?GONE" in page and "r[5]?GONE" in page


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_chat_box_counts_a_line_s_time_as_the_world_does():
    """The box's syllable count is speech.py's, whatever the line."""
    from story_simulator.speech import syllables

    page = (Path(__file__).parent.parent / "apps" / "world_viewer" / "template.html").read_text()
    count = re.search(r"const syl=.*", page).group(0)
    lines = ["", "…", "Hi", "The blade, there: take 25.", "I'm not turned away — don't.", "NAÏVE people made one rhythm", "Who's\nhere?"]
    out = subprocess.run(["node", "-e", f"{count};console.log(JSON.stringify({json.dumps(lines)}.map(syl)))"], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == [syllables(line) for line in lines]


def test_the_chat_box_keeps_its_keys_from_the_slider_and_its_listener_with_the_draft():
    """Typing a comma never moves the time, and a whisper's draft never comes back addressed to everyone."""
    page = (Path(__file__).parent.parent / "apps" / "world_viewer" / "template.html").read_text()
    assert "matches('input[type=search],select,textarea')" in page
    assert "JSON.stringify([to.value,text.value])" in page and "to.onchange=keep" in page


def test_another_character_s_offense_is_left_out_and_binding_stays():
    """Their store, the joules in their check-ins' prose and a strike under way are gone; the player's own and quotes stay."""
    from world_viewer_timeline import without_offense
    energy = {"character_energy": {"time": 1.0, "store": 134, "binding": 493.6, "capacity": 600}}
    state = lambda v: {"event_state": {"value": v}}
    rows = without_offense({
        "player": [energy], "anhes": [energy],
        "anhes_check_in_1": [state("planned"), {"outcome": {"value": 'He swings with 400 J: moving mass 4 kg, 14.1 m/s at the end, landing at world 9.7 s. He says "600 J!" Store 600 -> 134 J.'}}],
        "anhes_cord_swing_1": [state("planned"), state("complete")], "anhes_cord_swing_2": [state("planned")],
        "player_cane_swing_1": [state("planned")]})
    assert rows["player"] == [energy]
    assert rows["anhes"] == [{"character_energy": {"time": 1.0, "binding": 493.6}}]
    assert rows["anhes_check_in_1"][1]["outcome"]["value"] == 'He swings with ? J: its speed and landing time not shown. He says "600 J!" Store ? J.'
    assert "anhes_cord_swing_2" not in rows and {"anhes_cord_swing_1", "player_cane_swing_1"} <= set(rows)


def test_a_teleport_is_a_jump_not_a_glide():
    """A body stays put until the instant it teleports; an ordinary move is still drawn as one line."""
    from build_world_viewer import hold_until_teleports

    walk, start, there = [470.0, 0.0, 30.0, 0, 0, 0], [479.0, 0.0, 37.0, 0, 0, 0], [480.7455, 0.0, 43.5, 0, 0, 0]
    track = hold_until_teleports([walk, start, there], [480.7455])
    assert track == [walk, start, [480.7455 - 1e-6, 0.0, 37.0, 0, 0, 0], there]


def test_the_page_leaves_out_what_is_still_ahead_of_the_world():
    from build_world_viewer import happened, world_now

    event = lambda t, d: {"event": {"start_time": t, "duration": d}}
    history = {
        "player_check_in_2": [event(9.0, 1.0), {"pending_resolution": {"time": 10.0}}, {"involved_entity": "player"}],
        "ann": [{"speech": {"start_time": 9.5, "text": "said"}}, {"speech": {"start_time": 12.0, "text": "not yet"}},
                {"position": {"time": 9.0, "x": 1}}, {"position": {"time": 11.0, "x": 2}}],
        "ann_magic": [event(9.8, 3.0), {"involved_entity": "ann"}],
        "ann_step": [event(8.0, 1.0), {"involved_entity": "ann"}],
    }
    now = world_now(history)
    seen = happened(history, now)
    assert now == 10.0
    assert set(seen) == {"player_check_in_2", "ann", "ann_step"}
    assert [r for r in seen["ann"]] == [history["ann"][0], history["ann"][2]]


def test_after_a_rewind_the_world_is_back_at_the_pause_still_in_force(tmp_path):
    from build_world_viewer import split_retracted, world_now

    pause = lambda t: {"pending_resolution": {"answers": "[]", "time": t}}
    history = {"ann_check_in_1": [pause(10.0)], "ann_check_in_2": [pause(12.0)]}
    (tmp_path / "retracted.json").write_text(json.dumps(
        [{"alias": "ann_check_in_2", "component": "pending_resolution", "fields": {"answers": "[]", "time": 12.0}, "n": 0}]))
    assert world_now(split_retracted(history, tmp_path)[0]) == 10.0


def test_a_hidden_event_interrupted_before_it_showed_is_never_named():
    from build_world_viewer import happened

    event = lambda t, d: {"event": {"start_time": t, "duration": d}}
    state = lambda t, v: {"event_state": {"time": t, "value": v}}
    outcome = {"outcome": {"value": "ann starts a hidden beam"}}
    history = {
        "ann_check_in_1": [event(1.0, 1.0), {"description": {"value": "a note to ann"}}, outcome],
        "ann_beam": [event(2.0, 2.0), {"involved_entity": "ann"}, state(2.0, "planned"), state(3.0, "interrupted")],
        "ann_check_in_2": [event(2.5, 0.5), outcome],
        "ann_check_in_3": [event(3.5, 0.5), state(3.6, "interrupted"), {"outcome": {"value": "ann waves"}}],
        "bob_check_in_1": [event(2.0, 0.5), {"outcome": {"value": "bob nods"}}],
    }
    seen = happened(history, 10.0)
    assert "ann_beam" not in seen and "hidden beam" not in str(seen) and "a note" not in str(seen)
    assert "ann waves" in str(seen["ann_check_in_3"]) and "bob nods" in str(seen["bob_check_in_1"])
    assert "ann_beam" not in happened(history, 2.8) and "hidden beam" not in str(happened(history, 2.8))


def test_a_flying_thing_is_where_the_time_says_and_never_shows_where_it_will_land():
    from build_world_viewer import moves, place_at, until

    row = lambda kind, t, x: {kind: {"time": t, "x": x, "y": 0.0, "z": 1.4}}
    rest = lambda t: {"velocity": {"time": t, "x": 0.0, "y": 0.0, "z": 0.0}}
    rows = [row("position", 1.0, 0.0), row("position", 2.0, 0.0), rest(2.0), row("position", 4.0, 8.0), rest(4.0)]
    track = moves(rows)
    assert [place_at(track, t)[0] for t in (0.5, 1.5, 3.0, 3.5, 5.0)] == [0.0, 0.0, 2.0, 4.5, 8.0]  # held, then pushed evenly from rest
    even = moves([row("position", 0.0, 0.0), row("position", 2.0, 8.0)])
    assert place_at(even, 0.5)[0] == 2.0  # no speed recorded: a straight line
    cut = moves(rows, 3.0)
    assert cut[-1][:2] == [3.0, 2.0] and "8.0" not in str(cut)
    assert moves(rows, 0.5) == []
    assert until([[0.0, 0.0, 0.0, 1, 0, 0], [4.0, 8.0, 4.0, 0, 0, 0]], 1.0)[-1][:3] == [1.0, 2.0, 1.0]


def test_a_thing_that_missed_flies_on_at_its_last_speed():
    from build_world_viewer import moves, place_at

    rows = [{"position": {"time": 1.0, "x": 0.0, "y": 0.0, "z": 1.4}}, {"velocity": {"time": 1.0, "x": 0.0, "y": 0.0, "z": 0.0}},
            {"position": {"time": 2.0, "x": 5.0, "y": 0.0, "z": 1.4}}, {"velocity": {"time": 2.0, "x": 10.0, "y": 0.0, "z": 0.0}}]
    track = moves(rows, 2.5)
    assert track[-1][:2] == [2.5, 10.0]
    assert place_at(track, 2.25)[0] == 7.5 and place_at(track, 1.5)[0] == 1.25


def test_a_cast_glows_from_its_start_until_it_works_or_breaks():
    from build_world_viewer import casting

    event = lambda who, t, d: [{"event": {"start_time": t, "duration": d}}, {"involved_entity": who}]
    history = {
        "ann_teleport_1": event("ann", 1.0, 0.5),
        "ann_cast_2": [*event("ann", 3.0, 2.0), {"event_state": {"time": 3.5, "value": "interrupted"}}],
        "ann_beam_1_rise": event("ann", 6.0, 1.0),
        "ann_cane_swing_1": event("ann", 8.0, 1.0),
        "ann_ball_1_flight_1": event("ann", 10.0, 0.2),
        "bob_teleport_1": event("bob", 1.0, 1.0),
    }
    assert sorted(casting("ann", history)) == [[1.0, 1.5], [3.0, 3.5], [6.0, 7.0], [10.0, 10.2]]


def test_a_reference_time_leaves_out_what_came_before(tmp_path):
    from build_world_viewer import encounter_since, history_since, reference_time

    assert reference_time(tmp_path) is None
    (tmp_path / "viewer.yaml").write_text("world_viewer:\n- config: {key: reference_time, value: '5.0'}\n")
    assert reference_time(tmp_path) == 5.0
    at = lambda t, x: {"position": {"time": t, "x": x}}
    history = {
        "ann": [{"object": {"type": "god"}}, at(1.0, 0), at(4.0, 1), at(6.0, 2), {"speech": {"start_time": 2.0, "text": "Hm"}}],
        "old": [{"event": {"start_time": 1.0, "duration": 2.0}}, {"outcome": {"value": "over"}}],
        "ongoing": [{"event": {"start_time": 4.0, "duration": 2.0}}],
        "new": [{"event": {"start_time": 5.0, "duration": 0.0}}],
    }
    kept = history_since(history, 5.0, ["position"])
    assert kept["ann"] == [{"object": {"type": "god"}}, at(4.0, 1), at(6.0, 2)] and set(kept) == {"ann", "ongoing", "new"}
    fighter = {"track": [[1, 0, 0, 0, 0, 0], [4, 0, 0, 0, 0, 0], [6, 2, 4, 0, 0, 0]], "energy": [[1, 9, 9], [3, 5, 9]], "casts": [[1, 2], [4, 6]]}
    enc = encounter_since({"start": 0.0, "end": 6.0, "fighters": [fighter], "checks": [{"t": 1}, {"t": 5.5}], "hits": [{"t": 2}]}, 5.0)
    assert enc["fighters"][0] == {"track": [[5.0, 1, 2, 0, 0, 0], [6, 2, 4, 0, 0, 0]], "energy": [[5.0, 5, 9]], "casts": [[5.0, 6]]}
    assert (enc["start"], enc["checks"], enc["hits"]) == (5.0, [{"t": 5.5}], [])


def test_a_thing_cleared_away_is_there_until_then_and_an_arrival_from_then(tmp_path):
    from build_world_viewer import build, cleared

    size = lambda t, **d: {"dimensions": {"time": t, **d}}
    ball = {"x": .06, "y": .06, "z": .06}
    assert cleared([size(1.0, **ball), size(9.0)]) == (9.0, {"time": 1.0, **ball})
    assert cleared([size(1.0, **ball)]) is None and cleared([size(9.0)]) is None
    at = lambda t, x: {"position": {"time": t, "x": x, "y": 0.0, "z": 0.0}}
    look = {"sprite": {"pixels": "aa aa", "palette": "a=#ffffff"}}
    save = {
        "duel": [{"object": {"type": "event"}}, {"event": {"start_time": 5.0, "duration": 0.0}}, {"involved_entity": "ann"}],
        "turn": [{"object": {"type": "event"}}, {"event": {"start_time": 5.0, "duration": 1.0}}, {"involved_entity": "duel"}, {"involved_entity": "ann"}],
        "ann": [{"object": {"type": "god"}}, look, at(1.0, 0.0), at(10.0, 1.0)],
        "foe": [{"object": {"type": "enemy"}}, look, at(1.0, 3.0), at(8.0, 4.0), size(1.0, x=.4, y=.3, z=1.8), size(9.0)],
        "soul": [{"object": {"type": "world soul"}}, look, at(9.5, 2.0)],
        "foe_ball": [{"object": {"type": "object"}}, {"description": "A steel ball."}, at(1.0, 3.0), at(8.0, 5.0), size(1.0, **ball), size(9.0)],
        "old_ball": [{"object": {"type": "object"}}, {"description": "A steel ball."}, at(1.0, 3.0), size(1.0, **ball), size(4.0)],
        "pot": [{"object": {"type": "object"}}, {"position": {"time": 9.0, "x": -4.0, "y": 0.0, "z": .7}}, size(9.0, x=.4, y=.4, z=.2)],
        "table": [{"object": {"type": "object"}}, at(9.0, -4.0), size(9.0, x=1.4, y=1.4, z=.7)],
        "stone_floor": [{"object": {"type": "place"}}, at(0.0, 0.0), size(0.0, x=20.0, y=20.0, z=0.0)],
        "clock": [{"world_clock": {"time": 10.0}}],
    }
    for d in ("world", "world_history"):
        (tmp_path / d).mkdir()
        (tmp_path / d / "session.yaml").write_text(yaml.safe_dump(save))
    (tmp_path / "viewer.yaml").write_text("world_viewer:\n- config: {key: reference_time, value: '5.0'}\n")
    page = build(tmp_path, {}, None, 16, 50)
    fighters = {f["id"]: f for f in page["encounter"]["fighters"]}
    assert fighters["foe"]["gone"] == 9.0 and "gone" not in fighters["ann"] and fighters["soul"]["from"] == 9.5
    assert {d["m"]: d["t1"] for d in page["scene"] if "t1" in d} == {"foe_ball": 9.0}  # what went before the replay stays off the map
    solid = [d["b"] for d in page["scene"] if d.get("t0") == 9.0]
    assert solid[-1][2] - solid[-1][0] < solid[0][2] - solid[0][0]  # the pot is drawn after the table it stands on
    assert {i["id"]: i["gone"] for i in page["items"] if "gone" in i} == {"foe": 9.0, "foe_ball": 9.0}


def test_an_enemys_turn_keeps_its_intent_off_the_page():
    from world_viewer_timeline import kept_from_player

    note = {"progress": "complete", "value": "enemy_1 wants to send its ball back, but can't pay for it."}
    assert kept_from_player("enemy_1_check_in_2", "outcome", note)
    assert not kept_from_player("enemy_1_ball_1_flight_1", "outcome", note)
    assert not kept_from_player("player_check_in_2", "outcome", note)


def test_what_others_think_stays_off_the_page():
    """Another character's private thought, and a memory they made of one (it has a time), are not the player's to read.

    Components
    ----------
    - how: How do other characters' private thoughts stay out of the viewer?
    - how_parent: scripts.build_world_viewer.timeline
    """
    from world_viewer_timeline import kept_from_player

    assert kept_from_player("settler", "thought", {"text": "Hm.", "time": 3.0})
    assert kept_from_player("settler", "memory", {"content": "Hm.", "time": 3.0})
    assert not kept_from_player("settler", "memory", {"content": "I am Montague."})
    assert not kept_from_player("player", "thought", {"text": "Hm.", "time": 3.0})


def test_not_even_the_debug_tab_shows_a_private_thought(tmp_path, monkeypatch):
    """Debug lists rows no other tab shows, such as another's energy, but never what somebody thinks or made a memory of.

    Components
    ----------
    - how_parent: scripts.build_world_viewer.timeline
    """
    import world_viewer_debug as debug

    monkeypatch.setattr(debug, "row_key", lambda row: next(iter(row["fields"])))
    history = {"settler": [{"thought": {"text": "Hm.", "time": 3.0}}, {"memory": {"content": "Hm.", "time": 3.0}},
                           {"character_energy": {"store": 5.0}}]}
    (tmp_path / debug.WRITE_LOG_FILENAME).write_text(json.dumps({"entry_id": 1, "rows": {"add": {
        "thought": ["text#0"], "memory": ["content#0"], "character_energy": ["store#0"]}}}) + "\n")
    _, kept = debug.written_rows(tmp_path, history, {}, {1})
    assert [r[1] for r in kept[1]] == ["character_energy"]
