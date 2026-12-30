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

from emc2p.mcp_server import SOURCE_KEY
from emc2p.registrar import Registrar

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


def test_process_event_hands_the_gods_choice_to_resolve_and_keeps_it_polling(registrar, fake_llm):
    """The god's choice is quoted in the resolve prompt; its own continue:
    line schedules its next check-in once plan has answered.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["owzek"])
    replay = TurnReplay()
    with pytest.raises(NeedsExternalInput) as raised:
        asyncio.run(core.process_event(registrar, "owzek_check_in_1", replay, session))
    assert raised.value.origin == "resolve_event"
    assert "I wait and watch." in raised.value.prompt
    resumed = TurnReplay(answers=[*replay.answers, "Owzek waits.", "Nothing new."])
    asyncio.run(core.process_event(registrar, "owzek_check_in_1", resumed, session))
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
        alias, replay = core._resolve_args(registrar, token, answer)
        return core._wrap_loop_result(registrar, *asyncio.run(
            core._run_event_loop(registrar, session, resume_alias=alias, replay=replay, scheduled=[])))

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


# -- When a god's model is called: only when something new reaches them --------

_ALL_IN_SIGHT = "anhes dolris instes player"


def _chose(registrar, alias, start, duration, sight=_ALL_IN_SIGHT):
    """Record `alias` as a past check-in of its character at which the model was called.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    registrar.update(yaml_strings={SOURCE_KEY: f"""
{alias}:
    - object:
        type: event
    - event:
        start_time: {start}
        duration: {duration}
    - event_state:
        value: complete
    - check_in_attention:
        chose: true
        in_sight: '{sight}'
"""})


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


def test_no_call_when_nothing_is_new(registrar, fake_llm):
    """Nothing heard, felt or newly seen since the last choice: no model call,
    the god carries on.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["owzek"])
    _chose(registrar, "owzek_check_in_2", 10.0, 0.1)
    _check_in(registrar, "owzek_check_in_3", "owzek", 10.1, 0.2)
    assert character.news(registrar, "owzek", 10.3, exclude="owzek_check_in_3") == []
    choice = asyncio.run(character.choose(registrar, session, "owzek", "owzek_check_in_3", 10.3, TurnReplay()))
    assert choice == character.CARRIES_ON
    assert fake_llm == []


def test_a_call_when_speech_arrives(registrar, fake_llm):
    """A line heard since the last choice calls the model once; the check-in is
    marked chosen, so a replay of the turn reuses the answer.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["owzek"])
    _chose(registrar, "owzek_check_in_2", 10.0, 0.1)
    _check_in(registrar, "owzek_check_in_3", "owzek", 10.1, 0.2)
    registrar.update(yaml_strings={SOURCE_KEY: "anhes:\n    - speech:\n        start_time: 10.2\n        text: Owzek, the ledger?\n"})
    replay = TurnReplay()
    choice = asyncio.run(character.choose(registrar, session, "owzek", "owzek_check_in_3", 10.3, replay))
    assert choice.startswith("I wait and watch.")
    assert len(fake_llm) == 1 and "Owzek, the ledger?" in fake_llm[0]["prompt"]
    assert character.last_choice(registrar, "owzek")[0] == pytest.approx(10.3)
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


def test_sight_contact_and_a_finished_action_are_news(registrar):
    """Someone leaving sight, a contact, or the god's own action ending all count.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    _chose(registrar, "owzek_check_in_2", 10.0, 0.1, sight="anhes instes player")
    assert character.news(registrar, "owzek", 10.3) == ["dolris came into sight"]
    _chose(registrar, "owzek_check_in_3", 10.3, 0.1)
    registrar.update(yaml_strings={SOURCE_KEY: """
owzek:
    - collision:
        time: 10.5
        other: anhes
owzek_walk:
    - object:
        type: event
    - event:
        start_time: 10.0
        duration: 0.8
    - event_state:
        value: complete
    - involved_entity: owzek
"""})
    assert character.news(registrar, "owzek", 10.6) == ["contact with anhes"]
    assert character.news(registrar, "owzek", 10.8, inclusive=True) == ["contact with anhes", "owzek_walk ended"]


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


def test_a_wake_check_in_calls_with_nothing_new_unless_superseded(registrar, fake_llm):
    """An asked-for check-in (continue) calls the model with nothing new, but not
    once the god has chosen again since it was scheduled.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    _chose(registrar, "owzek_check_in_2", 10.0, 0.1)
    _check_in(registrar, "owzek_check_in_3", "owzek", 10.1, 28.0, wake=True)
    assert character.wants_call(registrar, "owzek", "owzek_check_in_3", 38.1)
    _chose(registrar, "owzek_check_in_4", 15.0, 0.2)
    assert not character.wants_call(registrar, "owzek", "owzek_check_in_3", 38.1)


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


def test_process_event_skips_resolve_and_plan_when_nothing_is_new(registrar, fake_llm):
    """A check-in with nothing new: no model, no resolve or plan pause, the
    check-in completes, and no next check-in is scheduled on its account.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["owzek"])
    _chose(registrar, "owzek_check_in_2", 10.0, 0.1)
    _check_in(registrar, "owzek_check_in_3", "owzek", 10.1, 0.2)
    resolved, planned = asyncio.run(core.process_event(registrar, "owzek_check_in_3", TurnReplay(), session))
    assert resolved == character.CARRIES_ON and planned == ""
    assert fake_llm == []
    assert _pending_check_ins(registrar, "owzek") == {}
    assert registrar.safe_view_current("event_state.value", "owzek_check_in_3").to_scalar() == "complete"


def test_a_walk_gives_one_check_in_at_arrival(registrar, fake_llm):
    """Plan's 'continue: owzek in 28 s' gives a single wake check-in at the
    arrival (the god's own bare continue is overridden); intermediate polls
    with nothing new cost no call; the arrival calls the model once.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["owzek"])
    _check_in(registrar, "owzek_check_in_5", "owzek", 20.0, 0.2)
    replay = TurnReplay(answers=[
        "I walk off.\ncontinue: owzek", "Owzek sets off for the sparring ground.", "continue: owzek in 28 s"])
    asyncio.run(core.process_event(registrar, "owzek_check_in_5", replay, session))
    pending = _pending_check_ins(registrar, "owzek", after=20.1)
    assert list(pending.values()) == [pytest.approx((20.2, 48.2))]
    (arrival,) = pending
    assert core.schedule_news_check_ins(registrar, session, 30.0) == []
    _check_in(registrar, "owzek_check_in_7", "owzek", 30.0, 0.2)  # a poll someone else asked for
    assert not character.wants_call(registrar, "owzek", "owzek_check_in_7", 30.2)
    calls_before = len(fake_llm)
    assert character.wants_call(registrar, "owzek", arrival, 48.2)
    with pytest.raises(NeedsExternalInput):
        asyncio.run(core.process_event(registrar, arrival, TurnReplay(), session))
    assert len(fake_llm) == calls_before + 1


def test_speech_mid_walk_interrupts_it(registrar, fake_llm):
    """A line heard mid-walk gives the god a check-in at once, which calls the model.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["owzek"])
    _chose(registrar, "owzek_check_in_5", 20.0, 0.2)
    _check_in(registrar, "owzek_check_in_6", "owzek", 20.2, 28.0, wake=True)
    registrar.update(yaml_strings={SOURCE_KEY: "anhes:\n    - speech:\n        start_time: 25.0\n        text: Wait, Owzek.\n"})
    (interrupt,) = core.schedule_news_check_ins(registrar, session, 25.0)
    start, end = character._event_ends(registrar)[interrupt]
    assert start == 25.0 and end <= 25.25
    assert core.schedule_news_check_ins(registrar, session, 25.0) == []  # already due
    with pytest.raises(NeedsExternalInput):
        asyncio.run(core.process_event(registrar, interrupt, TurnReplay(), session))
    assert len(fake_llm) == 1 and "Wait, Owzek." in fake_llm[0]["prompt"]
    # Having chosen again, a plain wake check-in is no longer forced.
    assert not character.wants_call(registrar, "owzek", "owzek_check_in_6", 48.2)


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
    asyncio.run(core.process_event(registrar, "owzek_check_in_5", replay, session))
    (alias, span), = _pending_check_ins(registrar, "owzek", after=20.1).items()
    assert span == pytest.approx((20.2, 25.2))
    assert character.wants_call(registrar, "owzek", alias, 25.2)


def test_speech_stamped_just_after_a_check_in_reaches_its_hearers(registrar, fake_llm):
    """A line the resolve records gives each god who hears it a check-in when the
    line ends, stamped at the resolve's own instant even when the world clock
    is already further on; once the god has chosen there, the line is not news again.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["owzek"])
    _chose(registrar, "owzek_check_in_2", 9.95, 0.1)  # past the instant line at 10.0
    registrar.update(yaml_strings={SOURCE_KEY: """
simulation_clock:
    - world_clock:
        value: 11.0
player:
    - speech:
        start_time: 10.1001
        text: Choose the cord yourself.
        duration: 1.5
        heard_by: owzek
"""})
    replay = TurnReplay(answers=["I tell Owzek to choose.", "The player speaks.", "Nothing more."])
    scheduled: list[dict] = []
    asyncio.run(core.process_event(registrar, "player_check_in_1", replay, session, scheduled))
    (alias, span), = _pending_check_ins(registrar, "owzek", after=10.0).items()
    assert span[0] == pytest.approx(10.1001)
    assert [s["alias"] for s in scheduled] == [alias]
    assert core.schedule_news_check_ins(registrar, session, 10.2) == []  # already due
    stamps = registrar.safe_view("event_state.time", alias).to_pandas()["event_state.time"]
    assert list(stamps) == [pytest.approx(10.1)]
    assert character.wants_call(registrar, "owzek", alias, span[1])
    with pytest.raises(NeedsExternalInput):
        asyncio.run(core.process_event(registrar, alias, TurnReplay(), session))
    assert "Choose the cord yourself." in fake_llm[-1]["prompt"]
    assert character.news(registrar, "owzek", 12.5, inclusive=True) == []
    assert core.schedule_news_check_ins(registrar, session, 12.5) == []


def test_a_line_is_heard_at_once_while_its_speaker_stays_busy(registrar):
    """A hearer has the whole line as soon as it is sent, and sees who can't
    send another yet; the speaker is told to send nothing until then.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["owzek"])
    _chose(registrar, "owzek_check_in_2", 11.5, 0.1)
    registrar.update(yaml_strings={SOURCE_KEY: """
anhes:
    - speech:
        start_time: 12.0
        text: One two three four.
        duration: 2.0
"""})
    assert character.news(registrar, "owzek", 12.0, inclusive=True) == ["anhes said something"]
    during = character.perception(registrar, "owzek", "owzek_check_in_1", 12.1)
    assert 'anhes: "One two three four."' in during
    assert "can't send another yet: anhes" in during
    assert "can't send another yet" not in character.perception(registrar, "owzek", "owzek_check_in_1", 14.1)
    assert "for 1.0 s more: send no message now" in character.build_prompt(registrar, session, "anhes", "x", 13.0)
    assert "still saying your last line" not in character.build_prompt(registrar, session, "owzek", "x", 13.0)


def test_a_line_sent_while_its_hearer_is_busy_talking_still_wakes_it(registrar):
    """The reply to a line that arrived mid-line isn't given by the line
    already under way, so it is news; two sent at one instant answer neither.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    registrar.update(yaml_strings={SOURCE_KEY: """
owzek:
    - speech: {start_time: 20.0, text: I keep the shelf., duration: 2.0, thread: x}
anhes:
    - speech: {start_time: 20.0, text: I hold the cord., duration: 2.0, thread: x}
"""})
    texts = lambda who: [r["text"] for r in character._waking_speech(registrar, who, character._positions(registrar)) if r["at"] >= 20]
    assert texts("owzek") == ["I hold the cord."] and texts("anhes") == ["I keep the shelf."]


def test_a_god_that_never_chose_still_gets_news_check_ins(registrar):
    """No check_in_attention row means never chose: new input since its last
    check-in reaches it, and nothing new gives it no check-in.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["dolris"])
    registrar.update(yaml_strings={SOURCE_KEY: """
dolris_check_in_1:
    - object:
        type: event
    - event:
        start_time: 20.0
        duration: 0.2
    - event_state:
        value: complete
    - involved_entity: dolris
"""})
    assert core.schedule_news_check_ins(registrar, session, 24.0) == []
    registrar.update(yaml_strings={SOURCE_KEY: "anhes:\n    - speech:\n        start_time: 25.0\n        text: Dolris!\n        heard_by: dolris\n"})
    (alias,) = core.schedule_news_check_ins(registrar, session, 25.0)
    assert character._event_ends(registrar)[alias][0] == 25.0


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
    _chose(registrar, "dolris_check_in_1", 20.0, 0.2)
    registrar.update(yaml_strings={SOURCE_KEY: """
player:
    - position: {x: 0.0, y: 0.0, z: 0.0}
    - speech:
        start_time: 25.0
        text: Dolris, Instes, please come watch the bout.
        type: shout
dolris:
    - position: {x: 34.0, y: 0.0, z: 0.0}
"""})
    assert "player said something" in character.news(registrar, "dolris", 25.0, inclusive=True)
    (alias,) = core.schedule_news_check_ins(registrar, session, 25.0)
    prompt = character.build_prompt(registrar, session, "dolris", alias, 25.2)
    assert 'player shouted: "Dolris, Instes, please come watch the bout."' in prompt
    assert "shout:" in prompt


def _say(registrar, who, t, text, thread="main"):
    """Record a chat line of `who` at `t` in `thread`.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    registrar.update(yaml_strings={SOURCE_KEY: f"{who}:\n    - speech:\n        start_time: {t}\n        text: '{text}'\n        thread: {thread}\n"})


def test_two_gods_chatting_stop_after_one_reply_each(registrar):
    """A god that has already answered an exchange is not woken by the next
    plain line in it, even one that names it; a question or request,
    everyone, the player or a shout still wake it.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    _chose(registrar, "owzek_check_in_2", 10.0, 0.1)
    _chose(registrar, "anhes_check_in_2", 10.0, 0.1, sight="dolris instes owzek player")
    _say(registrar, "owzek", 10.2, "Say when.")
    assert character.news(registrar, "anhes", 10.3) == ["owzek said something"]
    _chose(registrar, "anhes_check_in_3", 10.3, 0.1, sight="dolris instes owzek player")
    _say(registrar, "anhes", 10.4, "When the player is ready.")
    assert character.news(registrar, "owzek", 10.5) == []  # owzek already answered
    _chose(registrar, "owzek_check_in_3", 10.5, 0.1)
    _say(registrar, "owzek", 10.6, "Fair enough.")
    assert character.news(registrar, "anhes", 10.7) == []  # one reply each, then quiet
    _say(registrar, "anhes", 10.8, "Are you ready?")
    assert character.news(registrar, "owzek", 10.9) == ["anhes said something"]
    _chose(registrar, "owzek_check_in_4", 10.9, 0.1)
    _say(registrar, "owzek", 11.0, "Nearly.")
    _say(registrar, "anhes", 11.1, "Good.")
    assert character.news(registrar, "owzek", 11.2) == []
    _say(registrar, "anhes", 11.25, "Well said, Owzek.")
    assert character.news(registrar, "owzek", 11.28) == []  # named, but asked nothing
    _say(registrar, "anhes", 11.3, "Owzek, please hold the cord.")
    assert character.news(registrar, "owzek", 11.4) == ["anhes said something"]
    _chose(registrar, "owzek_check_in_5", 11.4, 0.1)
    _say(registrar, "owzek", 11.5, "Held.")
    _say(registrar, "anhes", 11.6, "Fine, everyone.")
    assert character.news(registrar, "owzek", 11.7) == ["anhes said something"]
    _chose(registrar, "owzek_check_in_6", 11.7, 0.1)
    _say(registrar, "owzek", 11.8, "Yes.")
    _say(registrar, "player", 11.9, "Begin when you like.")
    assert character.news(registrar, "owzek", 12.0) == ["player said something"]
    _chose(registrar, "owzek_check_in_7", 12.0, 0.1)
    _say(registrar, "owzek", 12.1, "We begin.")
    registrar.update(yaml_strings={SOURCE_KEY: "anhes:\n    - speech:\n        start_time: 12.2\n        text: Now.\n        thread: main\n        type: shout\n"})
    assert character.news(registrar, "owzek", 12.3) == ["anhes said something"]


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


def test_calling_a_god_by_name_wakes_it_once_per_conversation(registrar):
    """A speaker's first line to a god wakes it if it names it, though the god
    already spoke in the thread; naming it again soon after doesn't, long after does.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    woke = lambda: [r["text"] for r in character._waking_speech(registrar, "instes", character._positions(registrar))]
    _say(registrar, "instes", 20.0, "A fine day.", "aside")
    _say(registrar, "owzek", 20.5, "It is.", "aside")
    assert "It is." not in woke()
    _say(registrar, "owzek", 21.0, "Instes!", "aside")
    assert woke()[-1] == "Instes!"
    _say(registrar, "instes", 21.5, "Yes, Owzek.", "aside")
    _say(registrar, "owzek", 22.0, "Good, Instes.", "aside")
    assert woke()[-1] == "Instes!"
    _say(registrar, "owzek", 200.0, "Instes, come.", "aside")
    assert woke()[-1] == "Instes, come."


def test_god_speech_wakes_are_capped_between_player_check_ins(registrar, fake_llm, monkeypatch):
    """After MAX_GOD_WAKES_PER_ADVANCE calls woken only by other gods' speech
    since the last player check-in, another such check-in carries on with no
    call and says so; a contact or the player's line is never capped.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    monkeypatch.setattr(character, "MAX_GOD_WAKES_PER_ADVANCE", 2)
    session = MagicMock()
    character.configure(session, ["owzek"])
    _chose(registrar, "owzek_check_in_2", 10.0, 0.1)
    choices = []
    for n, t in enumerate((11.0, 12.0, 13.0), start=3):
        _say(registrar, "anhes", t, f"Ready, round {n}?")
        _check_in(registrar, f"owzek_check_in_{n}", "owzek", t, 0.2)
        choices.append(asyncio.run(character.choose(
            registrar, session, "owzek", f"owzek_check_in_{n}", t + 0.2, TurnReplay())))
    assert len(fake_llm) == 2
    assert choices[2] == character.CAPPED and "cap" in character.CAPPED
    registrar.update(yaml_strings={SOURCE_KEY: "owzek:\n    - collision:\n        time: 14.0\n        other: anhes\n"})
    _check_in(registrar, "owzek_check_in_6", "owzek", 14.0, 0.2)
    asyncio.run(character.choose(registrar, session, "owzek", "owzek_check_in_6", 14.2, TurnReplay()))
    assert len(fake_llm) == 3
    _say(registrar, "anhes", 15.0, "Again?")
    _check_in(registrar, "owzek_check_in_7", "owzek", 15.0, 0.2)
    assert asyncio.run(character.choose(
        registrar, session, "owzek", "owzek_check_in_7", 15.2, TurnReplay())) == character.CAPPED
    _say(registrar, "player", 16.0, "Begin.")
    _check_in(registrar, "owzek_check_in_8", "owzek", 16.0, 0.2)
    asyncio.run(character.choose(registrar, session, "owzek", "owzek_check_in_8", 16.2, TurnReplay()))
    assert len(fake_llm) == 4
    # A completed player check-in starts a new count.
    registrar.update(yaml_strings={SOURCE_KEY: """
player_check_in_2:
    - object:
        type: event
    - event:
        start_time: 16.5
        duration: 0.1
    - event_state:
        value: complete
    - involved_entity: player
"""})
    _say(registrar, "anhes", 17.0, "Now?")
    _check_in(registrar, "owzek_check_in_9", "owzek", 17.0, 0.2)
    asyncio.run(character.choose(registrar, session, "owzek", "owzek_check_in_9", 17.2, TurnReplay()))
    assert len(fake_llm) == 5


def test_an_arrival_always_wakes_the_god_even_after_a_choice_mid_walk(registrar, fake_llm):
    """A long action's end check-in (continue in N s) calls the model at the
    arrival even when the god chose again mid-walk; so does its walk event ending.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["owzek"])
    _check_in(registrar, "owzek_check_in_5", "owzek", 20.0, 0.2)
    replay = TurnReplay(answers=["I walk to the ground.", "Owzek sets off.", "continue: owzek in 28 s"])
    asyncio.run(core.process_event(registrar, "owzek_check_in_5", replay, session))
    (arrival,) = _pending_check_ins(registrar, "owzek", after=20.1)
    assert character._attention(registrar)[arrival].get("arrival")
    _chose(registrar, "owzek_check_in_9", 25.0, 0.2)  # a choice mid-walk
    assert character.wants_call(registrar, "owzek", arrival, 48.2)
    registrar.update(yaml_strings={SOURCE_KEY: """
owzek_walk:
    - object:
        type: event
    - event:
        start_time: 20.2
        duration: 28.0
    - event_state:
        value: in_progress
    - involved_entity: owzek
"""})
    assert character.news(registrar, "owzek", 48.2, inclusive=True) == ["owzek_walk ended"]


def test_a_no_call_check_in_marks_its_input_seen(registrar, fake_llm, monkeypatch):
    """A check-in that carries on without a call (here, past the god-speech cap)
    still marks what reached the god as seen, so it doesn't wake it again.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    monkeypatch.setattr(character, "MAX_GOD_WAKES_PER_ADVANCE", 0)
    session = MagicMock()
    character.configure(session, ["owzek"])
    _chose(registrar, "owzek_check_in_2", 10.0, 0.1)
    _say(registrar, "anhes", 11.0, "Ready?")
    _check_in(registrar, "owzek_check_in_3", "owzek", 11.0, 0.2)
    resolved, _ = asyncio.run(core.process_event(registrar, "owzek_check_in_3", TurnReplay(), session))
    assert resolved == character.CAPPED and fake_llm == []
    assert character.news(registrar, "owzek", 11.5, inclusive=True) == []
    assert core.schedule_news_check_ins(registrar, session, 11.5) == []
    _check_in(registrar, "owzek_check_in_4", "owzek", 12.0, 0.2, wake=True)  # a continue still wakes it
    assert character.wants_call(registrar, "owzek", "owzek_check_in_4", 12.2)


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


def test_a_line_wakes_only_the_one_it_is_meant_for(registrar):
    """Named, or the other side of the speaker's exchange or fight; everybody still hears it.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    def woken(*after):
        """Who each of the player's lines from `after` on wakes."""
        found = {}
        for who in ("owzek", "anhes", "instes"):
            for row in character._waking_speech(registrar, who, character._positions(registrar)):
                if row["alias"] in ("player", "anhes") and row["at"] >= after[0]:
                    found.setdefault(row["at"], set()).add(who)
        return found

    _say(registrar, "player", 300.0, "Instes, I will start here.")
    _say(registrar, "anhes", 300.5, "The player has taken their mark.")
    _say(registrar, "player", 301.0, "Confirmed.")
    _say(registrar, "anhes", 302.0, "Player, may I watch?")
    _say(registrar, "player", 303.0, "Yes.")
    assert woken(300.0) == {300.0: {"instes"}, 300.5: {"owzek", "instes"}, 301.0: {"instes"}, 303.0: {"anhes"}}
    assert "Confirmed." in character.perception(registrar, "owzek", "owzek_check_in_1", 302.5)
    assert not any("player" in found for found in character.news(registrar, "owzek", 303.5, first=False) if "said" in found)

    registrar.update(yaml_strings={SOURCE_KEY: "owzek:\n    - collision: {time: 304.0, other: player, body_part: arm}\n"})
    _say(registrar, "player", 305.0, "Ready.")
    _say(registrar, "player", 306.0, "Everyone, look.")
    assert woken(304.0) == {305.0: {"owzek"}, 306.0: {"owzek", "anhes", "instes"}}


def test_a_line_naming_nobody_reaches_everyone_the_speaker_fights_or_all_who_hear_it(registrar):
    """Both of two opponents are meant; a partner out of hearing leaves a line for whoever does hear it.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    def woken(t):
        """Who the player's line at `t` wakes."""
        positions = character._positions(registrar)
        return {w for w in ("owzek", "anhes", "instes") if any(r["at"] == t for r in character._waking_speech(registrar, w, positions))}

    registrar.update(yaml_strings={SOURCE_KEY: """
owzek:
    - collision: {time: 304.0, other: player}
player:
    - collision: {time: 304.5, other: anhes}
"""})
    _say(registrar, "player", 305.0, "Ready.")
    assert woken(305.0) == {"owzek", "anhes"}
    _say(registrar, "player", 306.0, "Dolris, come.")  # 30 m off
    _say(registrar, "player", 307.0, "Now then.")
    assert woken(306.0) == set() and woken(307.0) == {"owzek", "anhes", "instes"}
