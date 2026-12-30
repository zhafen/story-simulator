"""Whether an action succeeds: a grab or push with no rule of its own, a block, a parry, a dodge.

Two parts. Time: an action not finished by its deadline fails, always.
Energy: one that is in time succeeds with a chance that compares the
energy put into it with the energy put into resisting it (a guard's
with the strike's), each times a weight: how likely that outcome is at
equal energies. In a strike the weight is the material's stiffness; where
nothing sets them apart, as in a grab, both are 1. A dodge is the time part alone: nothing opposes it.

Components
----------
- how: How does a grab, push, block, parry or dodge succeed or fail?
- how_parent: story_sim_weighted_energy_contest
"""
from __future__ import annotations

import hashlib
import math
from statistics import NormalDist

from emc2p.registrar import Registrar

from story_simulator.combat_values import GRAVITY
from story_simulator.core import WORLD_CLOCK_ALIAS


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
    weight: float = 1.0, opposing_weight: float = 1.0,
) -> float:
    """The chance an action taking `time` s succeeds: 0 past `deadline`, else w E / (w E + w_opposing E_opposing).

    The weights are unnormalized probabilities: how likely each outcome is
    at equal energies. Only their ratio counts. For a guard against a
    strike they are the materials' stiffness k in N/m (the `material`
    component); for an outcome with no rule they are the world
    soul's to set, before the draw, and left out when nothing favours
    either side. With equal weights, equal energies give
    0.5, twice the opposing energy 0.67, no resistance 1.

    Components
    ----------
    - how: How do lateness and the energies on each side set the odds?
    """
    if time > deadline or energy <= 0:
        return 0.0
    own, other = weight * energy, opposing_weight * max(opposing, 0.0)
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
    weight: float = 1.0, opposing_weight: float = 1.0,
) -> dict:
    """Settle the action `event`: its `chance`, the number drawn (`draw`) and whether it `succeeds`.

    Components
    ----------
    - how: How is a single action settled?
    """
    chance = success_chance(time, deadline, energy, opposing, weight, opposing_weight)
    drawn = draw(registrar, event)
    return {"chance": chance, "draw": drawn, "succeeds": drawn < chance}


def misreading(energy: float, total: float, sensor: bool = False) -> float:
    """The spread of an observer's error in reading an action of `energy` J: E / (E + E_observer).

    `total` is the observer's binding cap plus store cap, counted ten
    times for a `sensor`. The error is a factor, so this is the standard
    deviation of its logarithm: 0.125 for 300 J seen by a 2100 J fighter.

    Components
    ----------
    - how: How far off is an observer's reading of an action?
    """
    return energy / (energy + total * (10 if sensor else 1)) if energy > 0 else 0.0


def estimate(
    registrar: Registrar, event: str, observer: str, energy: float, time_left: float, total: float, sensor: bool = False,
) -> dict:
    """What `observer` makes of somebody else's action `event`: its `energy` and `time_left`, each with a give-or-take.

    Lognormal about the truth. One draw z per action and observer moves
    both, since T goes as 1/sqrt(E): E * exp(s z) and t * exp(-s z / 2), s
    from `misreading`. What reads as stronger also reads as sooner, and
    looking again gives the same error in proportion. The give-or-takes
    (one standard deviation) come from the estimate, not the truth, so
    they don't give it away.

    Components
    ----------
    - how: How are an incoming action's energy and arrival judged by eye?
    """
    drawn = min(max(draw(registrar, f"{event}:seen_by:{observer}"), 1e-9), 1 - 1e-9)
    error = misreading(energy, total, sensor) * NormalDist().inv_cdf(drawn)
    seen, left = energy * math.exp(error), time_left * math.exp(-error / 2)
    spread = misreading(seen, total, sensor)
    return {"energy": seen, "energy_give_or_take": seen * spread, "time_left": left, "time_give_or_take": left * spread / 2}
