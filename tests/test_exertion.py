"""Energy spent, absorbed and walked off, in a small world held in memory.

Components
----------
- how: How is the record of energy checked to stay true when plans change?
- how_parent: tests.test_combat
"""
import pytest
from emc2p.mcp_server import SOURCE_KEY
from emc2p.registrar import Registrar
from pytest import approx

from story_simulator import enemy, exertion
from story_simulator.config import MANIFEST_DIR
from story_simulator.movement import hop_power, turn_cost

pytestmark = pytest.mark.slow

WORLD = """
ann:
    - object: {type: god}
    - position: {x: 0.0, y: 0.0, z: 1.0, time: 5.0}
    - character_energy: {store: 600.0, binding: 1500.0, time: 5.0}
giant:
    - object: {type: player}
    - energy_limits: {store: 6000.0, power: 9000.0, binding: 15000.0}
"""
HOP = hop_power()


@pytest.fixture
def world():
    """An in-memory registrar holding the world schema plus WORLD.

    Components
    ----------
    - how: How does each check of the energy record start from a clean slate?
    - how_parent: story_sim_exertion_test_helpers
    """
    registrar = Registrar()
    registrar.update(input_dirs=[str(MANIFEST_DIR)], yaml_strings={SOURCE_KEY: WORLD})
    return registrar


def _store(world, t, who="ann"):
    """What `who`'s store holds at `t`, as a fighter's prompt reads it.

    Components
    ----------
    - how: How are recorded joules read back in a check?
    - how_parent: story_sim_exertion_test_helpers
    """
    return enemy.energy(world, who, t)[0]


def _times(world, component, who="ann"):
    """The times of `who`'s rows not taken back.

    Components
    ----------
    - how: How are leftover rows looked for in a check?
    - how_parent: story_sim_exertion_test_helpers
    """
    return [r["time"] for r in exertion.live_rows(world, component, who)]


def test_a_cost_is_paid_and_refilled(world):
    """600 J less 300 J at 10 s; 390 J at 10.1 s, full again a third of a second after the cost.

    Components
    ----------
    - how: How is a single cost checked?
    - how_parent: story_sim_spending_tests
    """
    told = exertion.spend(world, "ann", 300, 10.0)
    assert (told["store_before"], told["store_after"], told["full_again_at"]) == (600, 300, 10.3333)
    assert _times(world, "character_energy") == [5.0, 10.0, 10.001, 10.3333]
    assert _store(world, 10.0) == 600 and _store(world, 10.1) == approx(390, abs=1)
    assert _store(world, 11.0) == 600


def test_costs_add_up(world):
    """Two at one moment and a third while refilling: 600 - 200 - 100 + 89.4 - 389.4 = 0 (the rows leave out a cost's own millisecond of refilling); more is refused.

    Components
    ----------
    - how: How are several expenses close together checked?
    - how_parent: story_sim_spending_tests
    """
    exertion.spend(world, "ann", 200, 10.0)
    assert exertion.spend(world, "ann", 100, 10.0)["store_after"] == 300
    before = exertion.live_rows(world, "character_energy", "ann")
    with pytest.raises(ValueError, match=r"holds 389\.4 J, of which 389\.4 J can be spent.*Nothing was written"):
        exertion.spend(world, "ann", 391, 10.1)
    assert exertion.live_rows(world, "character_energy", "ann") == before
    exertion.spend(world, "ann", 389.4, 10.1)
    assert _store(world, 10.101) == approx(0, abs=0.1)
    assert _times(world, "character_energy")[-1] == approx(10.1 + 600 / 900, abs=1e-3)
    assert _store(world, 10.5) == approx(360, abs=1)


def test_who_has_no_record_starts_full_at_their_own_limits(world):
    """A 6000 J store that fills at 9000 W.

    Components
    ----------
    - how: How is a character stronger than usual checked?
    - how_parent: story_sim_spending_tests
    """
    told = exertion.spend(world, "giant", 4500, 10.0)
    assert (told["store_before"], told["store_after"], told["binding"]) == (6000, 1500, 15000)
    assert told["full_again_at"] == 10.5


def test_a_cost_during_a_walk_keeps_the_stop(world):
    """10 m at 2 m/s from 10 s; 300 J spent at 12 s leaves the stop at 15 s as it was, and no outdated row.

    Components
    ----------
    - how: How is spending on the move checked?
    - how_parent: story_sim_moving_cost_tests
    """
    told = exertion.set_off(world, "ann", [(10, 0)], 2.0, 10.0)
    assert (told["arrival"], told["takes"], told["spent"]) == (15.0, 5.0, approx(300 + 5 * HOP, abs=0.1))
    exertion.spend(world, "ann", 300, 12.0)
    assert _store(world, 12.001) == approx(300, abs=0.1)
    assert _store(world, 12.2) == approx(300 + 0.2 * (900 - HOP), abs=1)
    assert (_store(world, 15.0), _store(world, 15.001)) == (600, approx(450, abs=0.1))
    assert _times(world, "character_energy") == approx(
        [5, 10, 10.001, 10 + 150 / (900 - HOP), 12, 12.001, 12 + 300 / (900 - HOP), 15, 15.001, 15 + 150 / 900], abs=2e-4)


def test_the_stop_ahead_has_to_stay_payable(world):
    """Just before the end of a fast walk not all of the store can go.

    Components
    ----------
    - how: How is a cost checked against the end of a journey?
    - how_parent: story_sim_moving_cost_tests
    """
    exertion.set_off(world, "ann", [(10, 0)], 3.0, 10.0)  # 337.5 J to start and to stop
    stop = 10 + 10 / 3
    with pytest.raises(ValueError, match="stop of a walk"):
        exertion.spend(world, "ann", 500, stop - 0.1)
    exertion.spend(world, "ann", 600 + 0.1 * (900 - HOP) - 337.5 - 1, stop - 0.1)
    assert 0 <= _store(world, round(stop, 4) + 0.001) < 2


def test_a_new_walk_replaces_the_old(world):
    """East, then north from halfway: nothing of the old way is left, and the turn is paid for in place of the stop.

    Components
    ----------
    - how: How is changing course on the way checked?
    - how_parent: story_sim_course_change_tests
    """
    exertion.set_off(world, "ann", [(5, 0), (10, 0)], 2.0, 10.0)
    told = exertion.set_off(world, "ann", [(4, 4)], 2.0, 12.0)
    assert (told["from"], told["arrival"], told["spent"]) == ([4, 0], 14.0, approx(turn_cost((2, 0), (0, 2)) + 150 + 2 * HOP, abs=0.1))
    assert _times(world, "velocity") == [10.0, 12.0, 14.0]
    assert _times(world, "position") == [5.0, 10.0, 12.0, 14.0]
    assert exertion.whereabouts(world, "ann", 13.0) == ((4, 2, 1), (0, 2))
    assert exertion.whereabouts(world, "ann", 20.0) == ((4, 4, 1), (0, 0))
    assert _store(world, 12.001) == approx(300, abs=0.1) and _store(world, 14.001) == approx(450, abs=0.1)
    assert _times(world, "character_energy")[-1] == approx(14 + 150 / 900, abs=1e-3)
    assert len(world.registry.rows("position")) > 4  # the old way stays in the full history


def test_a_new_walk_at_the_same_moment_starts_over(world):
    """Changing one's mind before the first step costs nothing extra.

    Components
    ----------
    - how: How is a change of mind before the first step checked?
    - how_parent: story_sim_course_change_tests
    """
    exertion.set_off(world, "ann", [(10, 0)], 2.0, 10.0)
    assert exertion.set_off(world, "ann", [(0, 10)], 2.0, 10.0)["spent"] == approx(300 + 5 * HOP, abs=0.1)
    assert _store(world, 10.001) == approx(450, abs=0.1)
    assert exertion.whereabouts(world, "ann", 11.0) == ((0, 2, 1), (0, 2))


def test_a_new_walk_keeps_what_else_is_to_be_spent(world):
    """A cost and a wound planned for 13 s outlast a change of course at 12 s.

    Components
    ----------
    - how: How are planned expenses checked to outlast an abandoned route?
    - how_parent: story_sim_course_change_tests
    """
    exertion.set_off(world, "ann", [(10, 0)], 1.0, 10.0)
    exertion.spend(world, "ann", 200, 13.0)
    rows, stale, _ = exertion.changed(world, "ann", 13.0, lost=100)
    exertion.commit(world, 13.0, {"ann": rows}, stale, "a wound")
    exertion.set_off(world, "ann", [(2, 5)], 1.0, 12.0)
    assert _store(world, 13.001) == approx(400, abs=0.1)
    assert enemy.energy(world, "ann", 12.9)[1] == 1500 and enemy.energy(world, "ann", 17.0)[1] == 1400
    assert _store(world, 17.001) == approx(562.5, abs=0.1)
    assert _times(world, "character_energy")[-1] < 17.1


def test_a_wound_lowers_everything_later(world):
    """300 J absorbed on the move come off every later row, and binding energy ends at 0.

    Components
    ----------
    - how: How is a loss of binding energy checked?
    - how_parent: story_sim_moving_cost_tests
    """
    exertion.set_off(world, "ann", [(10, 0)], 2.0, 10.0)
    for lost, left in ((300, 1200), (5000, 0)):
        rows, stale, told = exertion.changed(world, "ann", 12.0, lost=lost)
        exertion.commit(world, 12.0, {"ann": rows}, stale, "a wound")
        assert (told["binding"], told["beaten"]) == (left, left == 0)
        assert enemy.energy(world, "ann", 12.0)[1] == 1500
        assert {enemy.energy(world, "ann", t)[1] for t in (12.001, 14.0, 15.0, 16.0)} == {left}
        assert (_store(world, 15.0), _store(world, 15.001)) == (600, approx(450, abs=0.1))


def test_a_knock_is_where_the_next_walk_starts(world):
    """Somebody knocked north at 1 m/s and walking on north at that speed pays only for the stop.

    Components
    ----------
    - how: How is a push from outside told from a walk's own start?
    - how_parent: story_sim_course_change_tests
    """
    world.update(yaml_strings={SOURCE_KEY: "ann:\n    - velocity: {x: 0.0, y: 1.0, z: 0.0, time: 10.0}\n"})
    told = exertion.set_off(world, "ann", [(0, 1)], 1.0, 10.0)
    assert told["spent"] == approx(37.5 + HOP, abs=0.1)


def test_a_failed_write_leaves_the_old_rows_standing(world, monkeypatch):
    """What was taken back comes back when the new rows can't be written.

    Components
    ----------
    - how: How is a loss-free failure checked?
    - how_parent: story_sim_spending_tests
    """
    exertion.spend(world, "ann", 300, 10.0)
    before = _times(world, "character_energy")

    def fails(*_, **__):
        raise RuntimeError("no database")

    monkeypatch.setattr(world, "update", fails)
    with pytest.raises(RuntimeError):
        exertion.spend(world, "ann", 100, 10.2)
    assert _times(world, "character_energy") == before
