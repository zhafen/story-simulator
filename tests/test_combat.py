"""The combat rules against the worked examples of docs/combat/rules.md and blows recorded in play.

Components
----------
- how: How are the arithmetic of blows and of magic checked?
- how_parent: story_sim_runtime_tests
"""
import pytest
from pytest import approx

from story_simulator import combat, specialties
from story_simulator.combat_values import ARM_KG, BARE_STRIKES, MATERIALS

BODY, STEEL, RAWHIDE = MATERIALS["human_body"], MATERIALS["steel"], MATERIALS["leather"]
CANE = ARM_KG + 1.83


@pytest.mark.parametrize("energy, reach, mass, time", [
    (300, 1.035, CANE, 0.1996), (600, 1.035, CANE, 0.141), (600, 3.445, ARM_KG + 0.274, 0.399),
    (200, BARE_STRIKES["punch"], 4, 0.14), (200, BARE_STRIKES["kick"], 4, 0.20),
])
def test_a_blow_lands_when_the_rules_say(energy, reach, mass, time):
    """The cane, Anhes's cord, a punch and a kick; the energy needed to be that fast is the energy spent.

    Components
    ----------
    - how: How are the times of strikes checked?
    - how_parent: story_sim_motion_tests
    """
    assert combat.strike(energy, reach, mass).time == approx(time, abs=6e-4)
    assert combat.least_energy(mass, reach, combat.strike(energy, reach, mass).time) == approx(energy)


def test_a_swing_builds_up():
    """Halfway through its time a 400 J swing holds a quarter; past its end, all of it.

    Components
    ----------
    - how: How is a swing caught on the way checked?
    - how_parent: story_sim_motion_tests
    """
    assert combat.built_up(400, 0.1, 0.2) == 100
    assert combat.built_up(400, 0.3, 0.2) == 400


def test_a_thrown_weapon_leaves_the_arms_share_behind():
    """The cane at 600 J: 14.66 m/s, let go at 0.141 s, 3 m away at 0.275 s, with 1.83/5.58 of the energy.

    Components
    ----------
    - how: How is a throw checked?
    - how_parent: story_sim_motion_tests
    """
    motion, leaves = combat.throw(600, 1.035, ARM_KG, 1.83, 3.0)
    assert (leaves, motion.speed) == (approx(0.1412, abs=1e-4), approx(14.665, abs=1e-3))
    assert motion.time == approx(0.1412 + 1.965 / 14.665, abs=1e-4)
    assert motion.delivered == approx(600 * 1.83 / 5.58)
    assert combat.least_throw_energy(1.035, CANE, 3.0, motion.time) == approx(600)
    nearing, _ = combat.throw(600, 1.035, ARM_KG, 1.83, 3.0, closing=2.0)
    assert combat.least_throw_energy(1.035, CANE, 3.0, nearing.time, closing=2.0) == approx(600)
    with pytest.raises(ValueError, match="that is a strike"):
        combat.throw(600, 1.035, ARM_KG, 1.83, 1.0)


def test_a_step_starts_from_the_speed_already_had():
    """0.8 m with 200 J and 85 kg takes 0.74 s, with 1000 J 0.33 s, and less on the move.

    Components
    ----------
    - how: How is a step checked?
    - how_parent: story_sim_motion_tests
    """
    assert combat.step(200, 0.8, 85).time == approx(0.74, abs=5e-3)
    assert combat.step(1000, 0.8, 85).time == approx(0.33, abs=5e-3)
    moving = combat.step(200, 0.8, 85, speed=1.0)
    assert moving.speed == approx((1 + 400 / 85) ** 0.5)
    assert combat.least_step_energy(0.8, 85, moving.time, speed=1.0) == approx(200)
    assert combat.least_step_energy(0.8, 85, 1.0, speed=1.0) == 0


def test_a_fuller_store_reacts_sooner():
    """At 6000 J, 0.15 to 0.25 s becomes 0.047 to 0.079 s.

    Components
    ----------
    - how: How is the reaction time of somebody stronger checked?
    - how_parent: story_sim_motion_tests
    """
    assert combat.reaction_time(0.15, 6000) == approx(0.047, abs=5e-4)
    assert combat.reaction_time(0.25, 6000) == approx(0.079, abs=5e-4)
    assert combat.reaction_time(0.2, 600) == 0.2


@pytest.mark.parametrize("speed, masses, materials, energy, damage, impulse", [
    (14.66, (CANE, 75), (STEEL, BODY), 558.5, (1.5, 503.2), 99.8),
    (14.78, (CANE, 75), (STEEL, combat.parrying(BODY)), 567.1, (1.6, 447.8), 111.7),
    (12.46, (CANE, 1.25), (STEEL, BODY), 79.3, (0.2, 71.4), 16.7),
    (15.5, (4.024, 7.05), (RAWHIDE, STEEL), 307.7, (248.5, 3.3), 56.6),
    (4.89, (80, 75), (BODY, BODY), 462.5, (210.4, 210.4), 246.0),
])
def test_blows_in_play_come_out_the_same(speed, masses, materials, energy, damage, impulse):
    """A cane on a back, on a braced parry and on a hand; a cord on a shield; two bodies: worked out by hand in play.

    Components
    ----------
    - how: How is the spring model checked?
    """
    impact = combat.collide(speed, masses, materials)
    assert impact.energy == approx(energy, rel=4e-3)
    assert impact.damage == approx(damage, rel=1e-2, abs=0.06)
    assert impact.impulse == approx(impulse, rel=4e-3)


def test_steel_on_a_body():
    """The body takes 0.90 of the energy at impact and the steel 0.003; a parry raises 0.3 to 0.45, steel to 0.9 at most.

    Components
    ----------
    - how: How are the shares of steel and body checked?
    """
    impact = combat.collide(10, (1, 1), (STEEL, BODY))
    assert [d / impact.energy for d in impact.damage] == approx([0.003, 0.90], abs=2e-3)
    assert combat.parrying(BODY).restitution == approx(0.45)
    assert combat.parrying(STEEL).restitution == 0.9


def test_a_mover():
    """A stone of 1 kg goes 3 m in 0.055 s; a ball of steel 6 m in 0.11 s and 0.27 s; a stop costs what the push did.

    Components
    ----------
    - how: How is pushing things about checked?
    - how_parent: story_sim_specialty_tests
    """
    assert specialties.push(600, 3, 1)[:2] == approx((0.055, 109.5), abs=5e-2)
    assert specialties.push(600, 6, 1).time == approx(0.11, abs=5e-3)
    assert specialties.push(100, 6, 1).time == approx(0.27, abs=5e-3)
    for energy, damage in ((600, 5300), (100, 890)):
        flight = specialties.push(energy, 6, 1)
        assert flight.delivered == 10 * energy
        assert combat.collide(flight.speed, (1, 75), (STEEL, BODY)).damage[1] == approx(damage, rel=1e-2)
        assert specialties.stop_energy(1, flight.speed) == approx(energy)
    assert specialties.push(100, 6, 1, others=True).delivered == 500


@pytest.mark.parametrize("distance, time", [(1, 0.16), (2, 0.33), (6, 0.98), (10, 1.63)])
def test_a_teleporter(distance, time):
    """80 kg at 600 J, and the least energy that is as quick, upwards too.

    Components
    ----------
    - how: How is vanishing and appearing checked?
    - how_parent: story_sim_specialty_tests
    """
    assert specialties.teleport_time(600, distance, 80) == approx(time, abs=5e-3)
    up = specialties.teleport_time(600, distance, 80, rise=1)
    assert up > specialties.teleport_time(600, distance, 80)
    assert specialties.least_teleport_energy(distance, 80, up, rise=1) == approx(600)


def test_a_teleport_refilled_on_arrival():
    """80 kg at 9000 W: 1090 J for 1 m, 2510 J for 3.5 m, 3990 J for 7 m, and past 12.9 m the whole 6000 J.

    Components
    ----------
    - how: How is the fastest teleport that leaves the store full checked?
    - how_parent: story_sim_specialty_tests
    """
    for distance, energy, time in ((1, 1090, 0.12), (3.5, 2510, 0.28), (7, 3990, 0.44), (13, 6000, None)):
        spent = specialties.refilled_teleport_energy(distance, 80, 9000, 6000)
        assert spent == approx(energy, abs=6)
        assert time is None or specialties.teleport_time(spent, distance, 80) == approx(time, abs=5e-3)


def test_a_preserver():
    """A body of 75 kg stays 0.53, 0.91 and 1.29 s; an opponent of 80 kg 0.36, 0.62 and 0.88 s.

    Components
    ----------
    - how: How is freezing checked?
    - how_parent: story_sim_specialty_tests
    """
    for energy, own, other in ((100, 0.53, 0.36), (300, 0.91, 0.62), (600, 1.29, 0.88)):
        assert specialties.freeze_time(energy, 75) == approx(own, abs=6e-3)
        assert specialties.freeze_time(energy, 80, others=True) == approx(other, abs=6e-3)
        assert specialties.least_freeze_energy(specialties.freeze_time(energy, 75), 75) == approx(energy)


def test_a_constructor():
    """At 600 J a beam appears after 0.16 to 1.11 s, is up 0.068 s later at 58.6 m/s, and deals 4970 J, or 2480 J half grown.

    Components
    ----------
    - how: How is a beam out of the ground checked?
    - how_parent: story_sim_specialty_tests
    """
    for distance, time in ((1, 0.16), (3.5, 0.55), (7, 1.11)):
        assert specialties.beam(600, distance, 75).appears == approx(time, abs=5e-3)
    beam = specialties.beam(600, 3.5, 75)
    assert (beam.mass, beam.growth.time, beam.growth.speed) == (approx(3.5), approx(0.068, abs=5e-4), approx(58.6, abs=0.1))
    for part, damage in ((1.0, 4970), (0.5, 2480)):
        speed = (2 * part * beam.growth.delivered / beam.mass) ** 0.5
        assert combat.collide(speed, (beam.mass, 75), (MATERIALS["hardwood"], BODY)).damage[1] == approx(damage, abs=6)
    assert specialties.least_beam_energy(3.5, 75, beam.appears + beam.growth.time) == approx(600)
