"""Tests for story_simulator.enemy and for who plays whom (`played_by`): LiteLLM mocked, no live call.

Components
----------
- how: How are fighters without a personality checked?
- how_parent: story_sim_judgment_tests
"""

import asyncio
from unittest.mock import MagicMock

import pytest
from emc2p.mcp_server import SOURCE_KEY
from emc2p.registrar import Registrar

from conftest import noticed, play
from story_simulator import character, core, enemy
from story_simulator.config import MANIFEST_DIR
from story_simulator.resolve import TurnReplay
from tests.test_character import fake_llm  # noqa: F401 -- a fixture

pytestmark = pytest.mark.slow

WORLD = """
arch_archetype_mover:
    - description:
        value: Floats things.
player:
    - object:
        type: player
    - position: {x: 0.0, y: 6.0, z: 0.0, time: 9.0}
    - velocity: {x: 0.0, y: -2.0, z: 0.0, time: 9.0}
    - speech:
        start_time: 9.5
        text: Enemy_1, are you ready?
owzek:
    - object:
        type: god
    - played_by: {value: nobody, time: 0.0}
    - position: {x: 3.0, y: 0.0, z: 0.0, time: 0.0}
enemy_1:
    - object:
        type: enemy
    - description:
        value: A secret past in the mountains.
    - magic_archetype: arch_archetype_mover
    - character_energy: {store: 0.0, binding: 1500.0, time: 9.0}
    - character_energy: {store: 600.0, binding: 1500.0, time: 11.0}
    - position: {x: 0.0, y: 0.0, z: 0.0, time: 0.0}
stone:
    - object:
        type: thing
    - mass: 1.0
    - position: {x: 2.0, y: 0.0, z: 0.0, time: 0.0}
cleared_stone:
    - mass: 1.0
    - position: {x: 1.0, y: 0.0, z: 0.0, time: 0.0}
    - dimensions: {x: 0.1, y: 0.1, z: 0.1, time: 0.0}
    - dimensions: {time: 9.0}
enemy_1_ball_1:
    - object:
        type: weapon
    - made_of: steel
    - equipment: {equipped_to: enemy_1, time: 0.0}
    - mass: 1.0
    - position: {x: 0.5, y: 0.0, z: 1.0, time: 9.5}
    - velocity: {x: 2.0, y: 0.0, z: 0.0, time: 9.5}
enemy_2_ball_1:
    - mass: 1.0
    - position: {x: 0.7, y: 0.0, z: 1.0, time: 9.5}
enemy_2:
    - object:
        type: enemy
player_swing:
    - object:
        type: event
    - event: {start_time: 9.9, duration: 0.5}
    - event_state: {value: planned, time: 9.9}
    - involved_entity: player
    - involved_entity: enemy_1
    - description:
        value: The player's cane swings at enemy_1's arm.
player_teleport:
    - object:
        type: event
    - event: {start_time: 9.9, duration: 0.6}
    - event_state: {value: planned, time: 9.9}
    - involved_entity: player
    - description:
        value: Hidden charge.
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


def _write(registrar, text):
    """Merge `text`.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    registrar.update(yaml_strings={SOURCE_KEY: text})


def _check_in(who, n, start, chose=False):
    """A check-in of `who`'s from `start`, 0.1 s long: planned, or already chosen at.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    return (
        f"{who}_check_in_{n}:\n    - object: {{type: event}}\n    - event: {{start_time: {start}, duration: 0.1}}\n"
        f"    - event_state: {{value: {'complete' if chose else 'planned'}, time: {start}}}\n    - involved_entity: {who}\n"
        + ("    - check_in_attention: {chose: true, in_sight: player}\n" if chose else "")
    )


def test_an_enemy_prompt_is_only_its_body_and_what_it_sees(registrar):
    """Body, energy, magic, the player's motion and a blow on its way; no past, speech, gods or hidden charge.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    prompt = character.build_prompt(registrar, MagicMock(), "enemy_1", "enemy_1_check_in_1", 10.0)
    for part in (
        "You are enemy_1", "The player character is in front of you and is an enemy. enemy_2 is on your side.", "store holds 300 J", "Mover:",
        "player: 4.0 m away, at x 0.00, y 4.00, moving at 2.0 m/s, toward you", "cane swings at enemy_1's arm",
        "Loose things in sight:\n- stone: 1 kg, at x 2.00, y 0.00, z 0.00\n",
        "Your weapon, moved by your magic alone: enemy_1_ball_1.", "You hold nothing",
        "Your balls:\n- enemy_1_ball_1: 1 kg of steel, at x 1.50, y 0.00, z 1.00, moving at 2.0 m/s", "several at once",
        "it flies on, straight and at the same speed", "how many joules", "continue: enemy_1 in <seconds> s",
    ):
        assert part in prompt, part
    for part in ("mountains", "are you ready", "owzek", "god", "Hidden charge", "chat", "enemy_2_ball_1", "cleared_stone"):
        assert part not in prompt, part


def test_clothes_are_not_something_to_fight_with(registrar):
    """What an enemy wears isn't listed among what it holds.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    _write(registrar, "coat:\n    - object: {type: clothing}\n    - equipment: {equipped_to: enemy_1, time: 0.0}\n")
    prompt = character.build_prompt(registrar, MagicMock(), "enemy_1", "enemy_1_check_in_1", 10.0)
    assert "You hold nothing" in prompt and "coat" not in prompt


def test_what_gives_an_enemy_a_turn(registrar):
    """The player moving, a blow begun at it and a contact do; speech, a move by another enemy and its own action don't.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    found = noticed(registrar, """
enemy_2:
    - position: {x: 1.0, y: 0.0, z: 0.0, time: 10.15}
enemy_1_throw:
    - object: {type: event}
    - event: {start_time: 10.15, duration: 1.0}
    - event_state: {value: planned, time: 10.15}
    - involved_entity: enemy_1
player_kick:
    - object: {type: event}
    - event: {start_time: 10.15, duration: 1.0}
    - event_state: {value: planned, time: 10.15}
    - involved_entity: enemy_1
player:
    - speech: {start_time: 10.15, text: "Enemy_1?"}
    - position: {x: 1.0, y: 1.0, z: 0.0, time: 10.16}
enemy_1:
    - collision: {time: 10.17, other: player, body_part: chest}
""")
    assert {tag for tag, who in found.items() if "enemy_1" in who} == {"began.player_kick", "moved.player", "contact.player"}


def test_who_plays_whom_is_kept_in_the_save(registrar):
    """An enemy is the model's with nothing said; a `played_by` row beats the session's list, both ways.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["owzek"])
    assert character.model_characters(session, registrar) == ["enemy_1", "enemy_2"]
    assert character.sitting_out(registrar) == {"owzek"}
    _write(registrar, "owzek:\n    - played_by: {value: model, time: 5.0}\nenemy_1:\n    - played_by: {value: host, time: 5.0}\n"
           "player:\n    - played_by: {value: nobody, time: 5.0}\n")
    assert character.model_characters(session, registrar) == ["owzek", "enemy_2"]
    assert character.sitting_out(registrar) == set()


def test_someone_sitting_out_holds_nothing_up(registrar, fake_llm):  # noqa: F811
    """Their waiting check-ins go in one write with the clock still; the enemy's turn comes, and nobody plans one for them.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    session = MagicMock()
    character.configure(session, ["owzek"])
    _write(registrar, _check_in("owzek", 1, 9.0) + _check_in("owzek", 2, 9.1) + _check_in("enemy_1", 1, 9.2)
           + "simulation_clock:\n    - world_clock: {value: 8.0}\n")
    alias, replay, _, responder, _, step = asyncio.run(play(registrar, session))
    assert (alias, responder, step) == ("enemy_1_check_in_1", "host", "resolve")
    assert "You are enemy_1" in fake_llm[0]["prompt"] and len(fake_llm) == 1
    states = {r["alias"]: r["value"] for r in character._rows(registrar, "event_state")}
    assert states["owzek_check_in_1"] == states["owzek_check_in_2"] == "interrupted"
    assert core._next_time_stamp(registrar) == pytest.approx(9.3)

    _write(registrar, "enemy_1_check_in_1:\n    - event_state: {value: complete, time: 9.3}\n")
    replay = TurnReplay(answers=[*replay.answers, "resolved", "continue: owzek, enemy_1 in 0.5 s"])
    asyncio.run(play(registrar, session, alias, replay))
    planned = {r["alias"] for r in character._rows(registrar, "event_state") if r["value"] == "planned" and "_check_in_" in r["alias"]}
    assert planned == {"enemy_1_check_in_2"}
    assert enemy.energy(registrar, "enemy_1", 12.0) == (600.0, 1500.0)


def test_a_ball_too_costly_to_stop_now_says_what_is_missing(monkeypatch):
    """The stop's cost, the shortfall and when the store has it; only the cost if the store holds enough; nothing for a still ball.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    monkeypatch.setattr(enemy, "_masses", lambda r: {"a": 1.0, "b": 1.0, "c": 1.0})
    monkeypatch.setattr(character, "_ground_motion", lambda r, now: {"a": (0.0, -60.0, 0.0), "b": (20.0, 0.0, 0.0)})
    monkeypatch.setattr(enemy, "energy", lambda r, who, now: (90.0, 1500.0))
    a, b, c = enemy._stopping(None, "enemy_1", 0.0, ["a", "b", "c"])
    assert "takes 180 J, 90 J more than your store holds now" in a and "regains 90 J in 0.10 s" in a
    assert b == "; stopping it takes 20 J" and c == ""


def test_a_steady_glide_gives_no_enemy_a_turn(registrar):
    """Rows that only follow the player along the same course are nothing to notice; a changed velocity, or a place off it, is.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    def rows(y, vy, t):
        return (f"player:\n    - position: {{x: 0.0, y: {y}, z: 0.0, time: {t}}}\n"
                f"    - velocity: {{x: 0.0, y: {vy}, z: 0.0, time: {t}}}\n")

    assert "moved.player" not in noticed(registrar, rows(3.6, -2.0, 10.2))
    assert "enemy_1" in noticed(registrar, rows(3.4, -4.0, 10.3))["moved.player"]
    assert "enemy_1" in noticed(registrar, rows(9.0, -4.0, 10.4))["moved.player"]


def test_an_enemy_is_told_what_its_shots_take(registrar):
    """The player's velocity, a push under way against where the player will be, led shots, and its last outcome.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    _write(registrar, _check_in("enemy_1", 1, 9.8, chose=True) + """    - outcome: {progress: complete, value: The ball goes north.}
enemy_1_ball_1_flight_1:
    - object: {type: event}
    - event: {start_time: 9.9, duration: 0.6}
    - event_state: {value: planned, time: 9.9}
    - description: {value: A ball goes north., time: 9.9}
    - involved_entity: enemy_1
    - involved_entity: enemy_1_ball_1
""")
    prompt = character.build_prompt(registrar, MagicMock(), "enemy_1", "enemy_1_check_in_2", 10.0)
    for part in (
        "toward you, velocity (0.00, -2.00) m/s", "A ball goes north. Done in 0.50 s; on their present course player is then at (0.00, 3.00).",
        "starts from rest again", "What came of your last actions:\n- The ball goes north.",
        "- enemy_1_ball_1 to player, led for their present course: ",
    ):
        assert part in prompt, part


def test_a_led_shot_meets_what_it_is_aimed_at():
    """The time is the push's own for the distance to where the target then is.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    t, (x, y) = enemy.led_shot((0.0, 0.0), 1.0, 100.0, (6.0, 0.0), (3.0, 0.0))
    assert (x, y) == pytest.approx((6.0 + 3.0 * t, 0.0))
    assert t == pytest.approx(x * (2 / 1000) ** 0.5)
    assert enemy.led_shot((0.0, 0.0), 1.0, 1.0, (6.0, 0.0), (30.0, 0.0)) is None
