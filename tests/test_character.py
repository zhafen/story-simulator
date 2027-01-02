"""Tests for story_simulator.character: a model-driven god's own check-in
choice (LiteLLM mocked, no live call), its prompt built from the
registry, and the player's check-in always pausing for input.

Components
----------
- how: How are characters' own choices checked?
- how_parent: story_sim_judgment_tests
"""

import asyncio
import json
import time
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from concordia.components.game_master.interrupt_scheduling import Event
from emc2p.mcp_server import SOURCE_KEY
from emc2p.registrar import Registrar

from conftest import loaded, noticed, play
from story_simulator import character, config, core, keyed_subagent
from story_simulator.config import MANIFEST_DIR
from story_simulator.resolve import NeedsExternalInput, TurnReplay

pytestmark = pytest.mark.slow

WORLD = """
owzek:
    - object:
        type: god
    - description:
        value: Owzek, a god who keeps the debt shelf.
    - memory:
        content: I keep what is owed written down.
    - position:
        x: 0.0
        y: 0.0
        z: 0.0
anhes:
    - object:
        type: god
    - position:
        x: 5.0
        y: 0.0
        z: 0.0
    - speech:
        start_time: 9.0
        text: Well paused.
    - speech:
        start_time: 10.0
        text: Simultaneous line.
dolris:
    - object:
        type: god
    - position:
        x: 30.0
        y: 0.0
        z: 0.0
    - speech:
        start_time: 9.5
        text: Too far to hear.
instes:
    - object:
        type: god
    - position:
        x: 3.0
        y: 0.0
        z: 0.0
    - speech:
        start_time: 9.2
        text: Only for Anhes.
        heard_by: anhes
player:
    - object:
        type: player
    - position:
        x: 0.0
        y: 4.0
        z: 0.0
owzek_check_in_1:
    - object:
        type: event
    - description:
        value: Owzek's check-in after Anhes spoke.
    - event:
        start_time: 9.8
        duration: 0.2
    - event_state:
        value: planned
    - involved_entity: owzek
player_check_in_1:
    - object:
        type: event
    - event:
        start_time: 9.8
        duration: 0.3
    - event_state:
        value: planned
    - involved_entity: player
"""


@pytest.fixture
def registrar():
    """An in-memory registrar holding the world schema plus WORLD.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    registrar = Registrar()
    registrar.update(input_dirs=[str(MANIFEST_DIR)], yaml_strings={SOURCE_KEY: WORLD})
    return registrar


@pytest.fixture
def fake_llm(monkeypatch):
    """Mock litellm.acompletion; records every prompt it was sent.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    calls = []

    async def acompletion(*, model, messages, **kwargs):
        """Stand-in completion: always 'I wait.' plus a continue line, no tools offered."""
        calls.append({"model": model, "prompt": messages[-1]["content"], "kwargs": kwargs})
        message = SimpleNamespace(content="I wait and watch.\ncontinue: owzek", tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=None, model=model)

    monkeypatch.setattr("litellm.acompletion", acompletion)
    monkeypatch.setattr(keyed_subagent, "USAGE_LOG_PATH", MagicMock())
    return calls


def test_prompt_has_persona_perception_and_only_speech_heard_before_now(registrar):
    """Persona and position come from the registry; speech counts only within
    20 m (or by heard_by) and strictly before now; the note stays private.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["owzek"], {"owzek": "Your secret number is 7."})
    prompt = character.build_prompt(registrar, session, "owzek", "owzek_check_in_1", 10.0)
    assert "Owzek, a god who keeps the debt shelf." in prompt
    assert "I keep what is owed written down." in prompt
    assert "Owzek's check-in after Anhes spoke." in prompt
    assert "anhes: 5.0 m away" in prompt and "player: 4.0 m away" in prompt
    assert '"Well paused."' in prompt
    assert "Simultaneous line" not in prompt  # same instant: not yet seen
    assert "Too far to hear" not in prompt  # 30 m > 20 m earshot
    assert "Only for Anhes" not in prompt  # heard_by excludes owzek
    assert "Your secret number is 7." in prompt
    assert "secret number" not in str(registrar.view_entities("owzek").to_pandas().to_dict())


def test_prompt_shows_a_moving_character_where_they_are_now(registrar):
    """Only a move's start is recorded, so its position is carried forward to now.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    registrar.update(yaml_strings={SOURCE_KEY: """
anhes:
    - position: {time: 9.0, x: 6.0, y: 0.0, z: 0.0}
    - velocity: {time: 9.0, x: -1.5, y: 0.0, z: 0.7}
"""})
    seen = character.perception(registrar, "owzek", "owzek_check_in_1", 10.0)
    assert "anhes: 4.5 m away, at x 4.50, y 0.00, moving at 1.5 m/s, toward you" in seen
    assert "player: 4.0 m away" in seen and seen.count("moving at") == 1


def test_model_driven_god_answers_with_one_tool_less_call_and_replays(registrar, fake_llm, monkeypatch):
    """A configured god's choice comes from the character model, with its own
    prompt unframed and no tools, and a replay of the same turn reuses it without re-asking.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    monkeypatch.setenv("STORY_SIM_CHARACTER_MODEL", "some/character-model")
    session = MagicMock()
    character.configure(session, ["owzek"])
    replay = TurnReplay()
    choice = asyncio.run(character.choose(registrar, session, "owzek", "owzek_check_in_1", 10.0, replay))
    assert choice.startswith("I wait and watch.")
    assert fake_llm[0]["model"] == "some/character-model"
    assert fake_llm[0]["kwargs"].get("tools") is None
    assert fake_llm[0]["prompt"] == character.build_prompt(registrar, session, "owzek", "owzek_check_in_1", 10.0)
    # A banked answer replays even once the time budget has run out.
    again = TurnReplay(answers=list(replay.answers), deadline=time.monotonic() - 1)
    assert asyncio.run(character.choose(registrar, session, "owzek", "owzek_check_in_1", 10.0, again)) == choice
    assert len(fake_llm) == 1


def test_unconfigured_character_gets_no_separate_step(registrar, fake_llm, monkeypatch):
    """A character not listed is left to the world soul (None), as before.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    monkeypatch.delenv("STORY_SIM_MODEL_CHARACTERS", raising=False)
    session = MagicMock()
    assert asyncio.run(character.choose(registrar, session, "owzek", "owzek_check_in_1", 10.0, TurnReplay())) is None
    assert fake_llm == []


@pytest.mark.parametrize("responder", ["host", "keyed_subagent"])
def test_player_check_in_always_pauses_for_the_human(registrar, fake_llm, monkeypatch, responder):
    """The player's check-in pauses with responder "human", even when the
    player is listed as model-driven and the world soul is keyed_subagent.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    monkeypatch.setenv("STORY_SIM_RESPONDER", responder)
    session = MagicMock()
    character.configure(session, ["owzek", "player"])
    with pytest.raises(NeedsExternalInput) as raised:
        asyncio.run(character.choose(registrar, session, "player", "player_check_in_1", 10.1, TurnReplay()))
    assert raised.value.responder == "human"
    assert raised.value.origin == "choose_action"
    assert fake_llm == []


def test_a_turn_hands_the_gods_choice_to_resolve_and_keeps_it_polling(registrar, fake_llm):
    """The god's choice is quoted in the resolve prompt; its own continue:
    line schedules its next check-in once plan has answered.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["owzek"])
    replay = TurnReplay()
    _, _, prompt, _, _, step = asyncio.run(play(registrar, session, "owzek_check_in_1", replay))
    assert step == "resolve" and "I wait and watch." in prompt
    resumed = TurnReplay(answers=[*replay.answers, "Owzek waits.", "Nothing new."])
    asyncio.run(play(registrar, session, "owzek_check_in_1", resumed))
    assert "owzek_check_in_2" in core._event_aliases(registrar)
    assert len(fake_llm) == 1


def test_model_characters_default_comes_from_config(monkeypatch):
    """STORY_SIM_MODEL_CHARACTERS is the default; a session's own list wins.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    monkeypatch.setenv("STORY_SIM_MODEL_CHARACTERS", "owzek, anhes,dolris,instes")
    assert config.model_driven_characters() == ["owzek", "anhes", "dolris", "instes"]
    session = MagicMock()
    assert character.model_characters(session) == ["owzek", "anhes", "dolris", "instes"]
    character.configure(session, [])
    assert character.model_characters(session) == []


def test_time_budget_check_in_then_asks_the_god_once(registrar, fake_llm, monkeypatch):
    """Past the time budget a god's choice pauses for the host's check-in;
    resuming asks the god exactly once, though the check-in was already marked chose.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["owzek"])

    def play(token=None, answer=None):
        """One advance_simulation call, on the in-memory registrar."""
        return asyncio.run(core._play(registrar, session, token, answer))

    registrar.update(yaml_strings={SOURCE_KEY: "simulation_clock:\n    - world_clock: {value: 10.05}\n"})
    monkeypatch.setenv("STORY_SIM_SUBAGENT_TIME_BUDGET_SECONDS", "0")
    paused = play()
    assert (paused["event"], paused["step"], paused["responder"]) == ("owzek_check_in_1", "choose", "host")
    assert "time budget" in paused["prompt"] and fake_llm == []
    marked = character._attention(registrar)["owzek_check_in_1"]
    assert marked["chose"]

    monkeypatch.setenv("STORY_SIM_SUBAGENT_TIME_BUDGET_SECONDS", "300")
    resumed = play(paused["resume_token"], "keep going")
    assert resumed["step"] == "resolve" and "I wait and watch." in resumed["prompt"]
    assert "keep going" not in resumed["prompt"]
    assert play(resumed["resume_token"], "Owzek waits.")["step"] == "plan"
    assert len(fake_llm) == 1
    assert character._attention(registrar)["owzek_check_in_1"] == marked


@pytest.mark.parametrize("second", ["I keep my eyes on the slate and wait.", "I smile and wait."])
def test_an_answer_that_gives_the_god_a_mouth_is_asked_again_once(monkeypatch, tmp_path, second):
    """A reply mentioning a mouth is re-asked once, with the first exchange
    as context, and the second answer returned either way; both calls are logged as the god's.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    first = "I keep my mouth shut and watch."
    replies = iter([first, second])
    sent = []

    async def acompletion(*, model, messages, **kwargs):
        """Stand-in completion giving the next reply."""
        sent.append(messages)
        message = SimpleNamespace(content=next(replies), tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=None, model=model)

    monkeypatch.setattr("litellm.acompletion", acompletion)
    monkeypatch.setattr(keyed_subagent, "USAGE_LOG_PATH", tmp_path / "usage.jsonl")
    answer = asyncio.run(keyed_subagent.call_keyed_subagent("prompt", MagicMock(), character="dolris"))
    assert answer == second
    assert len(sent) == 2
    asked, _, instruction = sent[1][-1]["content"].partition(first)
    assert asked.startswith("prompt") and "Rewrite" in instruction and "mouth" not in instruction
    logged = [json.loads(line) for line in (tmp_path / "usage.jsonl").read_text().splitlines()]
    assert [r["actor"] for r in logged] == ["character:dolris"] * 2
    assert all(r["latency_s"] >= 0 for r in logged)


def test_prompt_never_names_a_mouth(registrar):
    """The prompt itself never says "mouth", so the model has nothing to echo.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    prompt = character.build_prompt(registrar, MagicMock(), "owzek", "owzek_check_in_1", 1.0)
    assert "mouth" not in prompt.lower()


def test_how_a_character_is_drawn_never_reaches_its_prompt():
    """Clauses about drawing, sprites or a mouth are dropped; the rest is kept.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    text = "Pale waxy cream skin, two tall dark eyes and no mouth drawn. Carries a trowel."
    assert character._undrawn(text) == "Pale waxy cream skin, Carries a trowel."
    assert character._undrawn("particle body, drawn as a flat chibi sprite") == "particle body,"


def test_latest_message_is_singled_out_and_the_story_so_far_leads(registrar):
    """The newest line heard gets its own section; scene-level events open the prompt.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    prompt = character.build_prompt(registrar, MagicMock(), "owzek", "owzek_check_in_1", 10.0)
    assert "The story so far:" in prompt
    assert "answer it, plainly and once" in prompt


def _check_in(registrar, alias, who, start, duration, wake=False, arrival=False):
    """A planned check-in of `who`, optionally a wake (asked-for) one, or a long action's end.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    extra = "\n    - check_in_attention:\n        wake: true" if wake or arrival else ""
    extra += "\n        arrival: true" if arrival else ""
    registrar.update(yaml_strings={SOURCE_KEY: f"""
{alias}:
    - object:
        type: event
    - event:
        start_time: {start}
        duration: {duration}
    - event_state:
        value: planned
    - involved_entity: {who}{extra}
"""})


def test_a_resumed_choice_is_not_asked_again(registrar, fake_llm):
    """What was said is in the prompt; a replay of the turn reuses the answer.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["owzek"])
    _check_in(registrar, "owzek_check_in_3", "owzek", 10.1, 0.2)
    registrar.update(yaml_strings={SOURCE_KEY: "anhes:\n    - speech:\n        start_time: 10.2\n        text: Owzek, the ledger?\n"})
    replay = TurnReplay()
    choice = asyncio.run(character.choose(registrar, session, "owzek", "owzek_check_in_3", 10.3, replay))
    assert choice.startswith("I wait and watch.")
    assert len(fake_llm) == 1 and "Owzek, the ledger?" in fake_llm[0]["prompt"]
    again = TurnReplay(answers=list(replay.answers))
    assert asyncio.run(character.choose(registrar, session, "owzek", "owzek_check_in_3", 10.3, again)) == choice
    assert len(fake_llm) == 1


def test_what_was_cleared_away_is_not_seen(registrar):
    """A character whose dimensions were emptied is gone, though its last position stays on record.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    assert "dolris" in character._in_sight(registrar, "owzek", character._positions(registrar))
    registrar.update(yaml_strings={SOURCE_KEY: """
dolris:
    - dimensions:
        time: 10.0
"""}, time=10.0)
    assert "dolris" not in character._in_sight(registrar, "owzek", character._positions(registrar))
    assert "- dolris:" not in character.perception(registrar, "owzek", "owzek_check_in_1", 10.3)


def test_a_blow_on_a_shield_and_own_lines_are_told_apart_from_news(registrar):
    """A character sees that its own blow did nothing, and its own past line is
    kept apart from what it heard, so it can change its mind.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    registrar.update(yaml_strings={SOURCE_KEY: """
owzek:
    - speech:
        start_time: 10.05
        text: The loop flies for the wrist.
anhes:
    - speech:
        start_time: 10.1
        text: Is that all?
player:
    - collision:
        time: 10.5
        other: owzek
        body_part: shield
        damage: 0.0
"""})
    seen = character.perception(registrar, "owzek", "owzek_check_in_1", 10.6)
    assert "t 10.5 s: contact with player on their shield, 0 J lost by them" in seen
    own, heard = seen.split("What you have said lately")[1].split("Speech you heard recently:")
    assert "loop flies" in own and "loop flies" not in heard
    assert "The latest message" in heard and "Is that all?" in heard


WHISPER_WORLD = """
anhes:
    - object:
        type: god
    - position: {x: 0.0, y: 0.0, z: 0.0}
    - speech:
        start_time: 9.0
        text: Meet me by the rack.
        type: whisper
        heard_by: anhes owzek
    - speech:
        start_time: 9.1
        text: You too, Dolris.
        type: whisper
        heard_by: anhes dolris
    - speech:
        start_time: 9.2
        text: Hello, everyone.
owzek:
    - object:
        type: god
    - position: {x: 10.0, y: 0.0, z: 0.0}
instes:
    - object:
        type: god
    - position: {x: 2.0, y: 0.0, z: 0.0}
dolris:
    - object:
        type: god
    - position: {x: 25.0, y: 0.0, z: 0.0}
"""


@pytest.fixture
def whisper_registrar():
    """An in-memory registrar holding the world schema plus WHISPER_WORLD.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    registrar = Registrar()
    registrar.update(input_dirs=[str(MANIFEST_DIR)], yaml_strings={SOURCE_KEY: WHISPER_WORLD})
    return registrar


@pytest.mark.parametrize(
    ("row", "who", "expected"),
    [
        ({"alias": "anhes", "type": "whisper", "heard_by": "anhes owzek"}, "owzek", True),  # named, 10 m
        ({"alias": "anhes", "type": "whisper", "heard_by": "anhes owzek"}, "instes", False),  # 2 m, not named
        ({"alias": "anhes", "type": "whisper", "heard_by": "anhes dolris"}, "dolris", False),  # named, 25 m
        ({"alias": "anhes", "type": "whisper", "heard_by": ""}, "instes", False),  # no recipients
        ({"alias": "anhes", "type": "chat"}, "instes", True),  # chat: earshot
        ({"alias": "anhes"}, "dolris", False),  # chat (default type): 25 m is out of earshot
    ],
)
def test_a_whisper_reaches_only_its_named_recipients_within_earshot(row, who, expected):
    """A whisper reaches who its heard_by names, within 20 m; never a bystander, however close.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    positions = {"anhes": (0.0, 0.0, 0.0), "owzek": (10.0, 0.0, 0.0), "instes": (2.0, 0.0, 0.0), "dolris": (25.0, 0.0, 0.0)}
    assert character._hears(row, who, positions) is expected


def test_god_prompt_shows_a_whisper_only_to_its_recipient(whisper_registrar):
    """The recipient sees 'X whispered to you' in its own section; a bystander at 2 m and a
    recipient at 25 m never see it; the sender sees its own; every god is told how to whisper.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    prompt = lambda who: character.build_prompt(whisper_registrar, session, who, f"{who}_check_in_1", 10.0)
    owzek, instes, dolris, anhes = prompt("owzek"), prompt("instes"), prompt("dolris"), prompt("anhes")
    assert "Whispers (private messages):" in owzek
    assert 'anhes whispered to you: "Meet me by the rack."' in owzek
    assert '"Hello, everyone."' in owzek and '"Hello, everyone."' in instes
    assert "Meet me by the rack" not in instes and "You too, Dolris" not in instes
    assert "You too, Dolris" not in dolris and "Meet me by the rack" not in dolris
    assert 'you whispered to owzek: "Meet me by the rack."' in anhes
    assert "whisper <alias>:" in owzek


def _pending_check_ins(registrar, who, after=10.0):
    """{alias: (start, end)} of `who`'s check-ins starting from `after`, not yet complete or interrupted.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    states = {r["alias"]: r.get("value") for r in character._rows(registrar, "event_state")}
    return {
        alias: span for alias, span in character._event_ends(registrar).items()
        if alias.startswith(f"{who}_check_in_") and states.get(alias) not in ("complete", "interrupted")
        and span[0] >= after
    }


def test_a_walk_gives_one_check_in_at_arrival(registrar, fake_llm):
    """Plan's 'continue: owzek in 28 s' gives a single wake check-in at the
    arrival (the god's own bare continue is overridden), and nothing before.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["owzek"])
    _check_in(registrar, "owzek_check_in_5", "owzek", 20.0, 0.2)
    replay = TurnReplay(answers=[
        "I walk off.\ncontinue: owzek", "Owzek sets off for the sparring ground.", "continue: owzek in 28 s"])
    asyncio.run(play(registrar, session, "owzek_check_in_5", replay))
    pending = _pending_check_ins(registrar, "owzek", after=20.1)
    assert list(pending.values()) == [pytest.approx((20.2, 48.2))]
    (arrival,) = pending
    assert character._attention(registrar)[arrival]["arrival"]
    assert loaded(registrar, session).scheduler.get_timer("owzek").expiry == pytest.approx(48.2)


def test_continue_in_n_seconds_wakes_the_god_then(registrar, fake_llm):
    """The god's own 'continue: owzek in 5 s' gives a wake check-in ending 5 s on.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    assert core.continue_requests("continue: owzek in 5 s, anhes\ncontinue: dolris in 2.5 seconds") == {
        "owzek": 5.0, "anhes": None, "dolris": 2.5,
    }
    session = MagicMock()
    character.configure(session, ["owzek"])
    _check_in(registrar, "owzek_check_in_5", "owzek", 20.0, 0.2)
    replay = TurnReplay(answers=["I sit on the bench.\ncontinue: owzek in 5 s", "Owzek sits.", "Nothing new."])
    asyncio.run(play(registrar, session, "owzek_check_in_5", replay))
    (alias, span), = _pending_check_ins(registrar, "owzek", after=20.1).items()
    assert span == pytest.approx((20.2, 25.2))


def test_a_line_is_heard_word_by_word_while_its_speaker_stays_busy(registrar):
    """A hearer has only the words said so far until the line is over; the speaker is told to send nothing until then.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["owzek"])
    registrar.update(yaml_strings={SOURCE_KEY: """
anhes:
    - speech:
        start_time: 12.0
        text: One two three four.
        duration: 2.0
"""})
    during = character.perception(registrar, "owzek", "owzek_check_in_1", 13.0)
    assert 'Still speaking, with what you have heard of it so far:\n- anhes: "One two..."' in during
    assert "three" not in during
    after = character.perception(registrar, "owzek", "owzek_check_in_1", 14.1)
    assert 'anhes: "One two three four."' in after and "Still speaking" not in after
    assert "for 1.0 s more: send no message now" in character.build_prompt(registrar, session, "anhes", "x", 13.0)
    assert "still saying your last line" not in character.build_prompt(registrar, session, "owzek", "x", 13.0)


@pytest.mark.parametrize(("x", "expected"), [(34.0, True), (120.0, False)])
def test_a_shout_reaches_everyone_within_100_m(x, expected):
    """A shout (type shout) reaches anyone strictly within SHOUT_RANGE_M, far past chat's earshot.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    positions = {"player": (0.0, 0.0, 0.0), "dolris": (x, 0.0, 0.0)}
    assert character._hears({"alias": "player", "type": "shout"}, "dolris", positions) is expected
    assert character._hears({"alias": "player", "type": "chat"}, "dolris", positions) is False


def test_a_shout_is_news_and_marked_as_shouted_in_the_prompt(registrar):
    """A god 34 m off gets a check-in for a shout, sees it marked shouted, and is told how to shout.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["dolris"])
    registrar.update(yaml_strings={SOURCE_KEY: "simulation_clock:\n    - world_clock: {value: 25.0}\n"})
    found = noticed(registrar, """
player:
    - position: {x: 0.0, y: 0.0, z: 0.0}
    - speech:
        start_time: 25.0
        text: Dolris, Instes, please come watch the bout.
        type: shout
dolris:
    - position: {x: 34.0, y: 0.0, z: 0.0}
""", session)
    assert "dolris" in found["speech.shout.player"]
    prompt = character.build_prompt(registrar, session, "dolris", "dolris_check_in_1", 25.2)
    assert 'player shouted: "Dolris, Instes, please come watch the bout."' in prompt
    assert "shout:" in prompt


def _say(registrar, who, t, text, thread="main"):
    """Record a chat line of `who` at `t` in `thread`.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    registrar.update(yaml_strings={SOURCE_KEY: f"{who}:\n    - speech:\n        start_time: {t}\n        text: '{text}'\n        thread: {thread}\n"})


def test_a_message_is_the_latest_unanswered_one_only_until_its_hearer_speaks(registrar):
    """A line heard is put to a god as not yet answered until the god speaks,
    then only as something it heard; a new line is unanswered again.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    see = lambda t: character.perception(registrar, "anhes", "anhes_check_in_1", t)
    _say(registrar, "owzek", 30.0, "I walk with the shelf.")
    assert "not yet answered by you:\n- t 30 s, owzek" in see(30.5)
    _say(registrar, "anhes", 31.0, "Go well.")
    seen = see(40.0)
    assert "not yet answered" not in seen and "No message is waiting" in seen and "I walk with the shelf." in seen
    _say(registrar, "owzek", 41.0, "And you.")
    assert "not yet answered by you:\n- t 41 s, owzek" in see(42.0)


def test_turns_for_gods_talk_alone_are_capped_between_player_check_ins(registrar, monkeypatch):
    """Past MAX_GOD_WAKES_PER_ADVANCE turns given by other gods' speech alone,
    more of it leaves a god as it is; a contact or the player's line never
    does, and the player's next check-in starts a new count.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    monkeypatch.setattr(character, "MAX_GOD_WAKES_PER_ADVANCE", 2)
    session = MagicMock()
    character.configure(session, ["owzek", "anhes"])
    game = loaded(registrar, session)

    def turn(tag, source, at):
        """The turn that owzek gets for something at `at`, after one it had asked for."""
        game.scheduler.set_timer("owzek", None)
        return game.react("owzek", Event(at, tag, source, json.dumps({"why": tag, "reaches": ["owzek"]})))

    def took(n, at):
        """Record that owzek chose at a turn given by talk alone."""
        _check_in(registrar, f"owzek_check_in_{n}", "owzek", at, 0.2)
        registrar.update(yaml_strings={SOURCE_KEY: f"owzek_check_in_{n}:\n    - check_in_attention: {{chose: true, speech_only: true}}\n"})

    for n, at in ((3, 11.0), (4, 12.0)):
        assert turn("speech.chat.anhes", "anhes", at).speech_only
        took(n, at)
    assert turn("speech.chat.anhes", "anhes", 13.0) is None
    assert turn("contact.anhes", "anhes", 13.0).reasons == ("contact.anhes",)
    assert not turn("speech.chat.player", "player", 13.0).speech_only
    _check_in(registrar, "player_check_in_2", "player", 16.5, 0.1)
    registrar.update(yaml_strings={SOURCE_KEY: "player_check_in_2:\n    - event_state: {value: complete}\nsimulation_clock:\n    - world_clock: {value: 17.0}\n"})
    game = loaded(registrar, session)
    assert turn("speech.chat.anhes", "anhes", 17.0).speech_only


def test_persona_card_shows_every_quirk(registrar):
    """Quirk rows are an accumulating log: each one appears on the card.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    registrar.update(
        input_dirs=[str(MANIFEST_DIR)],
        yaml_strings={
            SOURCE_KEY: WORLD.replace(
                "player:\n",
                "player:\n"
                "    - quirk:\n"
                "        kind: grudge\n"
                "        target_type: phrase\n"
                "        target: don't worry about it\n"
                "        text: Owzek distrusts anyone who says it.\n",
                1,
            )
        },
    )
    card = character.persona_card(registrar, "player")
    quirk = next(line for line in card.splitlines() if line.startswith("- quirk: "))
    for field in ("kind: grudge", "target_type: phrase", "target: don't worry about it",
                  "text: Owzek distrusts anyone who says it."):
        assert field in quirk


def test_persona_card_shows_sexual_orientation(registrar):
    """A character's current sexual orientation is on its card, so whoever plays it knows.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    registrar.update(
        input_dirs=[str(MANIFEST_DIR)],
        yaml_strings={
            SOURCE_KEY: WORLD.replace(
                "player:\n",
                "player:\n"
                "    - sexual_orientation: {value: straight, time: 0.0}\n"
                "    - sexual_orientation: {value: bisexual, time: 1.0}\n",
                1,
            )
        },
    )
    assert "- sexual_orientation: value: bisexual" in character.persona_card(registrar, "player").splitlines()


def test_a_line_reaches_everyone_who_hears_it_and_a_whisper_only_its_recipient(registrar):
    """Whoever a line names, each hearer may react; nobody out of earshot or outside a whisper does.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    found = noticed(registrar, """
player:
    - speech: {start_time: 300.0, text: "Instes, I will start here."}
    - speech: {start_time: 302.0, text: "Instes, a word.", heard_by: instes, type: whisper}
""")
    assert found["speech.chat.player"] == ["anhes", "instes", "owzek"]  # dolris is 30 m off
    assert found["speech.whisper.player"] == ["instes"]


def test_a_private_thought_is_kept_for_its_thinker_alone(registrar, monkeypatch):
    """The think: and remember: lines of an answer are saved as rows and shown again to who thought them only;
    the choice that goes on to the host, and is banked, holds neither.

    Components
    ----------
    - how: How is a private thought checked to stay private?
    - how_parent: story_sim_judgment_tests
    """
    answer = 'I nod.\n"Well."\nthink: I don\'t trust: the "lamp".\nRemember: Anhes paused well.\ncontinue: owzek in 2 s'

    async def acompletion(*, model, messages, **kwargs):
        """Stand-in completion with a private thought and a memory."""
        message = SimpleNamespace(content=answer, tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=None, model=model)

    monkeypatch.setattr("litellm.acompletion", acompletion)
    monkeypatch.setattr(keyed_subagent, "USAGE_LOG_PATH", MagicMock())
    session, replay = MagicMock(), TurnReplay()
    character.configure(session, ["owzek", "anhes"])
    choice = asyncio.run(character.choose(registrar, session, "owzek", "owzek_check_in_1", 10.0, replay))
    assert choice == 'I nod.\n"Well."\ncontinue: owzek in 2 s' and replay.answers == [choice]
    assert character._rows(registrar, "thought", "owzek", current=False) == [
        {"alias": "owzek", "text": 'I don\'t trust: the "lamp".', "time": 10.0}]
    mine = character.build_prompt(registrar, session, "owzek", "owzek_check_in_1", 10.0)
    assert "don't trust" in mine and "Anhes paused well." in mine
    others = character.build_prompt(registrar, session, "anhes", "owzek_check_in_1", 10.0)
    assert "don't trust" not in others and "Anhes paused well." not in others


def test_only_the_latest_thoughts_are_shown(registrar):
    """Older thoughts stay on record but leave the prompt.

    Components
    ----------
    - how: How is a private thought checked to stay private?
    - how_parent: story_sim_judgment_tests
    """
    n = character.THOUGHTS_SHOWN + 1
    registrar.update(yaml_strings={SOURCE_KEY: "owzek:\n" + "".join(
        f"    - thought: {{text: 'idea {i}.', time: {i}.0}}\n" for i in range(n))})
    prompt = character.build_prompt(registrar, MagicMock(), "owzek", "owzek_check_in_1", 10.0)
    assert "idea 0." not in prompt and "idea 1." in prompt and f"idea {n - 1}." in prompt


@pytest.mark.parametrize("answer, act", [("think: hm.", "I wait."), ("I think: no.", "I think: no.")])
def test_an_answer_of_thought_alone_is_a_wait(answer, act):
    """A thought line opens its own line, and leaves a wait behind if it is all there is.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    assert character.split_private(answer)[0] == act
