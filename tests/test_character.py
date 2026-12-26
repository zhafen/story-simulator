"""Tests for story_simulator.character: a model-driven god's own check-in
choice (LiteLLM mocked, no live call), its prompt built from the
registry, and the player's check-in always pausing for input.

Components
----------
- how: How are characters' own choices checked?
- how_parent: story_sim_judgment_tests
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from emc2p.mcp_server import SOURCE_KEY
from emc2p.registrar import Registrar

from story_simulator import character, config, core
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

    monkeypatch.setattr("story_simulator.character.litellm.acompletion", acompletion)
    monkeypatch.setattr(character, "USAGE_LOG_PATH", MagicMock())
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


def test_model_driven_god_answers_with_one_tool_less_call_and_replays(registrar, fake_llm, monkeypatch):
    """A configured god's choice comes from the character model, with no
    tools, and a replay of the same turn reuses it without re-asking.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    monkeypatch.setenv("STORY_SIM_CHARACTER_MODEL", "deepseek/deepseek-chat")
    session = MagicMock()
    character.configure(session, ["owzek"])
    replay = TurnReplay()
    choice = asyncio.run(character.choose(registrar, session, "owzek", "owzek_check_in_1", 10.0, replay))
    assert choice.startswith("I wait and watch.")
    assert fake_llm[0]["model"] == "deepseek/deepseek-chat"
    assert "tools" not in fake_llm[0]["kwargs"]
    again = TurnReplay(answers=list(replay.answers))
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


def test_an_answer_that_gives_the_god_a_mouth_is_asked_again_once(monkeypatch):
    """A reply mentioning a mouth is re-asked once; the clean rewrite is returned.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    replies = iter(["I keep my mouth shut and watch.", "I keep my eyes on the slate and wait."])
    sent = []

    async def acompletion(*, model, messages, **kwargs):
        sent.append(messages)
        message = SimpleNamespace(content=next(replies), tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=None, model=model)

    monkeypatch.setattr("story_simulator.character.litellm.acompletion", acompletion)
    answer = asyncio.run(character.call_character("prompt", "dolris"))
    assert answer == "I keep my eyes on the slate and wait."
    assert len(sent) == 2 and "mouth" not in sent[1][-1]["content"].lower()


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
    assert "respond to that directly" in prompt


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


def _check_in(registrar, alias, who, start, duration, wake=False):
    """A planned check-in of `who`, optionally a wake (asked-for) one.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    extra = "\n    - check_in_attention:\n        wake: true" if wake else ""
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
    replay = TurnReplay(answers=[None, "Owzek sets off for the sparring ground.", "continue: owzek in 28 s"])
    replay.answers[0] = asyncio.run(character.call_character("x", "owzek"))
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
    # Having chosen again, the old arrival check-in is no longer forced.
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
    """A line the resolve records a hair after the check-in's own instant still
    gives each god who heard it a wake check-in, stamped at that instant even
    when the world clock is already further on; once the god has chosen there,
    the line is not news again.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["owzek"])
    _chose(registrar, "owzek_check_in_2", 9.5, 0.1)
    registrar.update(yaml_strings={SOURCE_KEY: """
simulation_clock:
    - world_clock:
        value: 11.0
player:
    - speech:
        start_time: 10.1001
        text: Choose the cord yourself.
        heard_by: owzek
"""})
    replay = TurnReplay(answers=["I tell Owzek to choose.", "The player speaks.", "Nothing more."])
    scheduled: list[dict] = []
    asyncio.run(core.process_event(registrar, "player_check_in_1", replay, session, scheduled))
    (alias, span), = _pending_check_ins(registrar, "owzek", after=10.0).items()
    assert span[0] == pytest.approx(10.1)
    assert [s["alias"] for s in scheduled] == [alias]
    assert character._attention(registrar)[alias].get("wake")
    stamps = registrar.safe_view("event_state.time", alias).to_pandas()["event_state.time"]
    assert list(stamps) == [pytest.approx(10.1)]
    assert character.wants_call(registrar, "owzek", alias, span[1])
    with pytest.raises(NeedsExternalInput):
        asyncio.run(core.process_event(registrar, alias, TurnReplay(), session))
    assert "Choose the cord yourself." in fake_llm[-1]["prompt"]
    assert character.news(registrar, "owzek", 10.5, inclusive=True) == []
    assert core.schedule_news_check_ins(registrar, session, 10.5) == []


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
    assert "- quirk: kind: grudge; target_type: phrase" in card
    assert "Owzek distrusts anyone who says it." in card
