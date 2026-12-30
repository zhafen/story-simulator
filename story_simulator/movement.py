"""Going somewhere on foot, paid from the store of energy a character has.

The hop model of docs/combat/jumping_movement.md ("Agreed model"), at a steady
pace: hops of the least air time, each costing a small push up and a landing,
while the store refills at a constant power. Speeding up costs the speed
gained, and stopping or turning costs the speed taken away.

Components
----------
- how: How does going somewhere on foot cost energy?
- how_parent: story_sim_jumping_movement
"""
from __future__ import annotations

import math

from story_simulator.contest import GRAVITY
from story_simulator.enemy import BODY_KG, POWER_W

STORE_J = 600.0  # what a character's store holds when full
HOP_S = 0.15  # least time in the air per step
CHARGE_S = 0.001  # a cost is a row just before it and one this long after


def hop_power(mass: float = BODY_KG) -> float:
    """Watts that steps at a steady pace use, whatever the pace: m * v_z^2 per hop.

    Components
    ----------
    - how: How much does keeping up a pace cost?
    """
    return mass * (GRAVITY * HOP_S / 2) ** 2 / HOP_S


def turn_cost(before: tuple[float, float], after: tuple[float, float], mass: float = BODY_KG) -> float:
    """Joules to change velocity: along the old course the change of kinetic energy, braking included, plus the sideways push.

    Components
    ----------
    - how: What does speeding up, turning or stopping cost?
    """
    v = math.hypot(*before)
    if not v:
        return mass * (after[0] ** 2 + after[1] ** 2) / 2
    along = (before[0] * after[0] + before[1] * after[1]) / v
    aside = (before[0] * after[1] - before[1] * after[0]) / v
    forward = abs(v**2 - along**2) if along >= 0 else v**2 + along**2
    return mass * (forward + aside**2) / 2


def _legs(points: list[tuple[float, float]], speed: float) -> list[tuple[float, tuple[float, float]]]:
    """Seconds and velocity of each stretch between two points.

    Components
    ----------
    - how: How is a route split where its course changes?
    """
    legs = []
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if d := math.hypot(x1 - x0, y1 - y0):
            legs.append((d / speed, ((x1 - x0) / d * speed, (y1 - y0) / d * speed)))
    return legs


def _store_course(legs, store, cap, mass, power) -> tuple[list[tuple[float, float]], float]:
    """(time, store) points along `legs`, with a last one when it is full again, and the joules spent.

    Components
    ----------
    - how: How does the store fall and fill along a route?
    """
    points, spent, t, now = [], 0.0, 0.0, (0.0, 0.0)

    def fill(watts: float, seconds: float) -> None:
        nonlocal t, store
        if watts > 0 and store < cap and (full := (cap - store) / watts) < seconds:
            points.append((t + full, cap))
        t, store = t + seconds, min(cap, store + watts * seconds)

    for seconds, velocity in [*legs, (0.0, (0.0, 0.0))]:
        cost = turn_cost(now, velocity, mass)
        points += [(t, store), (t + CHARGE_S, store - cost)]
        store, spent, now = store - cost, spent + cost + hop_power(mass) * seconds, velocity
        fill(power - hop_power(mass), seconds)
    points.append((t + (cap - store) / power, cap))
    return points, spent


def walk(
    t: float, points: list[tuple[float, float]], speed: float, *, z: float = 1.0, mass: float = BODY_KG,
    store: float = STORE_J, cap: float = STORE_J, power: float = POWER_W, binding: float = 1500.0,
) -> tuple[list[dict], float, float]:
    """Rows of a walk along `points` from world time `t`, its arrival time and the joules it takes.

    `speed` is the pace the character chose, in m/s; it goes slower if its
    store can't pay for that. The rows are its position, velocity and
    `character_energy`.

    Components
    ----------
    - how: How is a chosen pace held to what a character can pay for?
    """
    if speed <= 0 or not (legs := _legs(points, speed)):
        raise ValueError("A walk needs a pace above 0 and two different points.")
    course, spent = _store_course(legs, store, cap, mass, power)
    while min(s for _, s in course) < 0:
        speed *= 0.98
        if speed < 0.01:
            raise ValueError("The store is too empty to set off.")
        legs = _legs(points, speed)
        course, spent = _store_course(legs, store, cap, mass, power)
    rows, (x, y), now = [], points[0], t
    for seconds, (vx, vy) in [*legs, (0.0, (0.0, 0.0))]:
        at = round(now, 3)
        rows += [{"position": {"time": at, "x": round(x, 4), "y": round(y, 4), "z": z}},
                 {"velocity": {"time": at, "x": round(vx, 4), "y": round(vy, 4), "z": 0.0}}]
        now, x, y = now + seconds, x + vx * seconds, y + vy * seconds
    energy = {round(t + s, 3): round(j, 1) for s, j in course}
    rows += [{"character_energy": {"time": s, "store": j, "binding": binding}} for s, j in sorted(energy.items())]
    return rows, round(now, 3), round(spent, 1)
