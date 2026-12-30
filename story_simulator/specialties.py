"""The four specialties: mover, teleporter, preserver and constructor.

Pure arithmetic, after docs/combat/rules.md, "Magic". Energy spent on a
specialty does ten times the work, five times on another's body or what
another holds. In a contest only the energy spent counts, not the work.

Components
----------
- how: How does energy turn into magic?
- how_parent: story_sim_spellcraft
"""
from __future__ import annotations

import math
from typing import NamedTuple

from story_simulator.combat import Motion, least_energy, strike
from story_simulator.combat_values import (
    BEAM_ACROSS_M, BEAM_DENSITY, BEAM_M, GRAVITY, MAGIC_WORK, MAGIC_WORK_ON_OTHERS,
)
from story_simulator.contest import hold_time


def factor(others: bool = False) -> float:
    """What a joule spent counts for: ten, or five on another's body or what another holds (`others`).

    Components
    ----------
    - how: How much more does a specialty do than plain effort?
    """
    return MAGIC_WORK_ON_OTHERS if others else MAGIC_WORK


def push(energy: float, distance: float, mass: float, others: bool = False) -> Motion:
    """A mover's push of a thing from rest to a spot `distance` m away. It hits with the work; after the push it coasts.

    Components
    ----------
    - how: How does a mover send something flying?
    """
    return strike(factor(others) * energy, distance, mass)


def stop_energy(mass: float, speed: float, others: bool = False) -> float:
    """What a mover spends to stop `mass` kg going at `speed` m/s; a change of course is this and then a new push.

    Components
    ----------
    - how: How much does halting a flying thing take?
    - how_parent: story_simulator.specialties.push
    """
    return mass * speed**2 / 2 / factor(others)


def teleport_time(energy: float, distance: float, mass: float, rise: float = 0.0, others: bool = False) -> float:
    """Seconds until `mass` kg appears `distance` m away, `rise` m of it upwards, whose m g h comes off the work.

    Components
    ----------
    - how: How long does vanishing from one spot to another take?
    """
    work = factor(others) * energy - mass * GRAVITY * max(rise, 0.0)
    if work <= 0:
        raise ValueError(f"Going up {rise:g} m takes more than {mass * GRAVITY * rise / factor(others):.0f} J.")
    return strike(work, distance, mass).time


def least_teleport_energy(distance: float, mass: float, deadline: float, rise: float = 0.0, others: bool = False) -> float:
    """The least energy with which `teleport_time` is up by `deadline`.

    Components
    ----------
    - how: How much must be spent to be gone in time?
    - how_parent: story_simulator.specialties.teleport_time
    """
    return (least_energy(mass, distance, deadline) + mass * GRAVITY * max(rise, 0.0)) / factor(others)


def refilled_teleport_energy(distance: float, mass: float, power: float, cap: float) -> float:
    """The energy of the fastest teleport whose cost is refilled on arrival: E = P T, held at the store's `cap`.

    Components
    ----------
    - how: How does somebody vanish as fast as possible and still arrive with a full store?
    - how_parent: story_simulator.specialties.teleport_time
    """
    return min(cap, power * (2 * mass * distance**2 / (MAGIC_WORK * power)) ** (1 / 3))


def freeze_time(energy: float, mass: float, others: bool = False) -> float:
    """Seconds a preserver keeps `mass` kg as it is: sqrt(2 * work / m) / g. It starts at once.

    Components
    ----------
    - how: How long does something stay frozen?
    """
    return hold_time(mass, factor(others) * energy)


def least_freeze_energy(seconds: float, mass: float, others: bool = False) -> float:
    """The energy that keeps `mass` kg frozen for `seconds`.

    Components
    ----------
    - how: How much must be spent to keep something frozen for a given time?
    - how_parent: story_simulator.specialties.freeze_time
    """
    return mass * (GRAVITY * seconds) ** 2 / 2 / factor(others)


class Beam(NamedTuple):
    """A constructor's beam: seconds until it appears, how it then grows, and its mass at full length.

    Components
    ----------
    - how: How are the two parts of a constructor's strike summed up?
    - how_parent: story_simulator.specialties.beam
    """
    appears: float
    growth: Motion
    mass: float


def beam(energy: float, distance: float, caster: float, length: float = BEAM_M) -> Beam:
    """A beam `length` m long out of the ground `distance` m from a caster of `caster` kg, paid for once.

    x m long, it hits with x / `length` of what it delivers when fully
    grown; then it stands still and hits nobody.

    Components
    ----------
    - how: How does a constructor strike from the ground?
    """
    if not 0 < length <= BEAM_M:
        raise ValueError(f"A beam grows to at most {BEAM_M:g} m.")
    mass, work = BEAM_DENSITY * BEAM_ACROSS_M**2 * length, MAGIC_WORK * energy
    return Beam(strike(work, distance, caster).time, strike(work, length, mass), mass)


def least_beam_energy(distance: float, caster: float, deadline: float, length: float = BEAM_M) -> float:
    """The least energy with which a beam is fully grown by `deadline`: both its times go as 1/sqrt(E).

    Components
    ----------
    - how: How much must be spent for a constructor's strike to be in time?
    - how_parent: story_simulator.specialties.beam
    """
    if deadline <= 0:
        raise ValueError("The deadline has to be later than now.")
    one = beam(1.0, distance, caster, length)
    return ((one.appears + one.growth.time) / deadline) ** 2
