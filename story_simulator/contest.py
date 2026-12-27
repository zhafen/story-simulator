"""Whether an action succeeds: a grab or push with no rule of its own, a block, a parry, a dodge.

Two parts. Time: an action not finished by its deadline fails, always.
Energy: one that is in time succeeds with a chance that compares the
energy put into it with the energy put into resisting it (a guard's
with the strike's), each weighted by its material's stiffness; a grab is no collision, so there
only the energies count. A dodge is the time part alone: nothing opposes it.

Components
----------
- how: How does a grab, push, block, parry or dodge succeed or fail?
- how_parent: story_sim_in_time_then_energy
"""
from __future__ import annotations

import hashlib
import math

from emc2p.registrar import Registrar

from story_simulator.core import WORLD_CLOCK_ALIAS

GRAVITY = 9.81  # m/s^2


def action_time(distance: float, mass: float, energy: float) -> float:
    """Seconds to move `mass` kg over `distance` m from rest with `energy` J: D * sqrt(2m/E); no energy never gets there.

    Components
    ----------
    - how: How do distance and energy set how long a movement lasts?
    """
    return distance * math.sqrt(2 * mass / energy) if energy > 0 else math.inf


def hold_time(mass: float, energy: float) -> float:
    """Seconds `energy` J keeps backing `mass` kg held still: sqrt(2E/m) / g, the rise of a launch against gravity.

    Past it nothing is left behind the guard; up to it, all of it is.

    Components
    ----------
    - how: How long does the energy behind a fixed guard last?
    """
    return math.sqrt(2 * energy / mass) / GRAVITY


def success_chance(
    time: float, deadline: float, energy: float, opposing: float = 0.0,
    stiffness: float = 1.0, opposing_stiffness: float = 1.0,
) -> float:
    """The chance an action taking `time` s succeeds: 0 past `deadline`, else k E / (k E + k_opposing E_opposing).

    `stiffness` is the material's k in N/m (the `material` component), a
    guard's against a weapon's; only the ratio counts, so two bodies
    without weapons can leave both out. With equal k, equal energies give
    0.5, twice the opposing energy 0.67, no resistance 1.

    Components
    ----------
    - how: How do lateness and the energies on each side set the odds?
    """
    if time > deadline or energy <= 0:
        return 0.0
    own, other = stiffness * energy, opposing_stiffness * max(opposing, 0.0)
    return own / (own + other)


def draw(registrar: Registrar, event: str) -> float:
    """A number in [0, 1) fixed by the world's seed and the `event` alias, so a replayed turn gets the same one.

    Components
    ----------
    - how: How is chance kept the same when a turn is replayed?
    """
    seed = registrar.safe_view_current("random_seed.value", WORLD_CLOCK_ALIAS).to_scalar()
    digest = hashlib.sha256(f"{0 if seed is None else int(seed)}:contest:{event}".encode()).digest()
    return int.from_bytes(digest[:8], "big") / 2**64


def attempt(
    registrar: Registrar, event: str, time: float, deadline: float, energy: float, opposing: float = 0.0,
    stiffness: float = 1.0, opposing_stiffness: float = 1.0,
) -> dict:
    """Settle the action `event`: its `chance`, the number drawn (`draw`) and whether it `succeeds`.

    Components
    ----------
    - how: How is a single action settled?
    """
    chance = success_chance(time, deadline, energy, opposing, stiffness, opposing_stiffness)
    drawn = draw(registrar, event)
    return {"chance": chance, "draw": drawn, "succeeds": drawn < chance}
