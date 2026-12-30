"""Strikes, throws, steps and collisions, worked out from energy, reach and mass.

Pure arithmetic: nothing here reads or writes a world. The rules are those
of docs/combat/rules.md; whether a guard or a grab succeeds is settled in
story_simulator.contest.

Components
----------
- how: How do speed, time and damage follow from the energy put into a blow?
- how_parent: story_sim_combat_rules_drafts
"""
from __future__ import annotations

import math
from typing import NamedTuple

from story_simulator.combat_values import PARRY_FACTOR, PARRY_LIMIT, STORE_J, Material


class Motion(NamedTuple):
    """How long a movement takes, the speed it ends at and the energy it arrives with.

    Components
    ----------
    - how: How is the course of a blow summed up?
    - how_parent: story_simulator.combat.strike
    """
    time: float
    speed: float
    delivered: float


def strike(energy: float, reach: float, mass: float) -> Motion:
    """`mass` kg pushed evenly from rest over `reach` m: T = D sqrt(2m/E), ending at v = sqrt(2E/m).

    Any limb or weapon, and with a specialty's work for the energy, any magic push.

    Components
    ----------
    - how: How fast does a blow land?
    """
    if energy <= 0 or mass <= 0 or reach < 0:
        raise ValueError("A movement needs an energy and a mass above 0, and a distance.")
    speed = math.sqrt(2 * energy / mass)
    return Motion(2 * reach / speed, speed, energy)


def least_energy(mass: float, distance: float, deadline: float) -> float:
    """The least energy that moves `mass` kg over `distance` m from rest by `deadline`: E = 2 m D^2 / T^2.

    Components
    ----------
    - how: How much must be spent to be in time?
    - how_parent: story_simulator.combat.strike
    """
    if deadline <= 0:
        raise ValueError("The deadline has to be later than now.")
    return 2 * mass * distance**2 / deadline**2


def built_up(energy: float, elapsed: float, time: float) -> float:
    """What a movement of `energy` J that takes `time` s holds after `elapsed` s: E (t/T)^2, which is E x/D.

    Components
    ----------
    - how: How strong is a swing that is caught halfway?
    - how_parent: story_simulator.combat.strike
    """
    return energy * min(max(elapsed / time, 0.0), 1.0) ** 2


def throw(
    energy: float, reach: float, arm: float, thing: float, distance: float, closing: float = 0.0,
) -> tuple[Motion, float]:
    """A thing of `thing` kg swung with an `arm`, let go at the end of `reach` and flying on to `distance` m.

    The motion is the whole of it: its time until the hit, the speed it hits
    with (`closing` m/s, the speed thrower and target near each other at,
    included) and what the thing alone delivers. With it, the time at which
    it leaves the hand.

    Components
    ----------
    - how: How does a weapon travel once let go?
    """
    swing = strike(energy, reach, arm + thing)
    if (left := distance - reach - closing * swing.time) < 0:
        raise ValueError(f"The target comes within the reach of {reach:g} m before the throw is let go: that is a strike.")
    if (speed := swing.speed + closing) <= 0:
        raise ValueError("The target moves away faster than the throw flies.")
    return Motion(swing.time + left / speed, speed, thing * speed**2 / 2), swing.time


def least_throw_energy(reach: float, mass: float, distance: float, deadline: float, closing: float = 0.0) -> float:
    """The least energy with which a throw of `mass` kg, the arm included, hits by `deadline`: v = (d + D)/T - closing.

    Components
    ----------
    - how: How much must be spent for a throw to hit in time?
    - how_parent: story_simulator.combat.throw
    """
    if deadline <= 0:
        raise ValueError("The deadline has to be later than now.")
    return mass * max((distance + reach) / deadline - closing, 0.0) ** 2 / 2


def step(energy: float, distance: float, mass: float, speed: float = 0.0) -> Motion:
    """A body already going `speed` m/s along the way, pushed evenly over `distance` m: v1 = sqrt(v0^2 + 2E/m), T = 2L/(v0 + v1).

    Components
    ----------
    - how: How quickly does a body get out of the way?
    """
    if energy < 0 or mass <= 0 or (end := math.sqrt(speed**2 + 2 * energy / mass)) + speed <= 0:
        raise ValueError("A step needs an energy above 0, or a speed to coast at, and a mass.")
    return Motion(2 * distance / (speed + end), end, mass * end**2 / 2)


def least_step_energy(distance: float, mass: float, deadline: float, speed: float = 0.0) -> float:
    """The least energy with which `step` covers `distance` m by `deadline`; 0 if coasting does.

    Components
    ----------
    - how: How much must be spent to be out of the way in time?
    - how_parent: story_simulator.combat.step
    """
    if deadline <= 0:
        raise ValueError("The deadline has to be later than now.")
    end = 2 * distance / deadline - speed
    return mass * max(end**2 - speed**2, 0.0) / 2 if end > 0 else 0.0


def reaction_time(drawn: float, cap: float) -> float:
    """The reaction time of somebody whose store holds `cap` J: the usual draw (0.15 to 0.25 s) times sqrt(600 / cap).

    Components
    ----------
    - how: How does a larger store make somebody quicker to react?
    - how_parent: story_simulator.combat.step
    """
    return drawn * math.sqrt(STORE_J / cap)


def parrying(material: Material) -> Material:
    """`material` as it is in a bare-limb parry: e raised by half, to 0.9 at most.

    Components
    ----------
    - how: How does meeting a blow with a limb soften the blow?
    - how_parent: story_simulator.combat.collide
    """
    return material._replace(restitution=min(PARRY_LIMIT, PARRY_FACTOR * material.restitution))


class Impact(NamedTuple):
    """What a collision does: pairs are (first body, second body).

    `energy` is what is stored at the moment of impact, `damage` what each
    body absorbs of it, `impulse` (N s) the push each gets, and `knockback`
    the change of speed (m/s) that push gives the mass each struck with.

    Components
    ----------
    - how: How is the effect of a blow on both sides summed up?
    - how_parent: story_simulator.combat.collide
    """
    energy: float
    restitution: float
    damage: tuple[float, float]
    impulse: float
    knockback: tuple[float, float]


def collide(speed: float, masses: tuple[float, float], materials: tuple[Material, Material]) -> Impact:
    """Two bodies meeting at `speed` m/s, each a contact spring (the spring model of 2026-12-25).

    W = 1/2 mu v^2 is stored in proportion to compliance 1/k; each body
    gives back e^2 of its share and absorbs the rest.

    Components
    ----------
    - how: How is the energy of a blow divided between the two that meet?
    """
    (m1, m2), (a, b) = masses, materials
    mu = m1 * m2 / (m1 + m2)
    stored = mu * speed**2 / 2
    shares = b.stiffness / (a.stiffness + b.stiffness), a.stiffness / (a.stiffness + b.stiffness)
    restitution = math.sqrt(shares[0] * a.restitution**2 + shares[1] * b.restitution**2)
    impulse = (1 + restitution) * mu * speed
    damage = tuple(share * (1 - m.restitution**2) * stored for share, m in zip(shares, materials))
    return Impact(stored, restitution, damage, impulse, (impulse / m1, impulse / m2))
