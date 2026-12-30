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

from story_simulator.combat_values import BINDING_J, BODY_KG, CHARGE_S, GRAVITY, HOP_S, POWER_W, STORE_J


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


def store_course(
    t: float, store: float, costs: list[tuple[float, float]], drains: list[tuple[float, float]], cap: float, power: float,
) -> list[tuple[float, float]]:
    """(time, joules) points of a store holding `store` J at `t`, through all `costs` to when it is full again.

    `costs` are (time, joules), each a point just before it and one just
    after; `drains` are (time, watts), what steps use from that time on.
    A point below 0 is a cost the store can't pay.

    Components
    ----------
    - how: How do the joules somebody holds fall and rise over time?
    """
    due: dict[float, float] = {}
    for at, cost in costs:
        due[max(at, t)] = due.get(max(at, t), 0.0) + cost
    times = sorted({t, *due, *(at for at, _ in drains if at > t)})
    points = []
    for now, until in zip(times, [*times[1:], math.inf]):
        points.append((now, store))
        if now in due:
            store -= due[now]
            points.append((now + CHARGE_S, store))
        rate = power - next((watts for at, watts in reversed(drains) if at <= now), 0.0)
        if rate > 0 and store < cap and (full := (cap - store) / rate) < until - now:
            points.append((now + full, cap))
        if until < math.inf:
            store = min(cap, store + rate * (until - now))
    return points


def walk(
    t: float, points: list[tuple[float, float]], speed: float, *, z: float = 1.0, mass: float = BODY_KG,
    store: float = STORE_J, cap: float = STORE_J, power: float = POWER_W, binding: float = BINDING_J,
    moving: tuple[float, float] = (0.0, 0.0), others: list[tuple[float, float]] | None = None,
) -> tuple[list[dict], float, float]:
    """Rows of a walk along `points` from world time `t`, its arrival time and the joules it takes.

    `speed` is the pace the character chose, in m/s; it goes slower if its
    store can't pay for that. `moving` is the velocity it has already, and
    `others` the (time, joules) it spends on other things meanwhile. The
    rows are its position, velocity and `character_energy`.

    Components
    ----------
    - how: How is a chosen pace held to what a character can pay for?
    """
    if speed <= 0 or not _legs(points, speed):
        raise ValueError("A walk needs a pace above 0 and two different points.")
    while True:
        stretches, costs, now, before = [], [], t, moving
        for seconds, velocity in [*_legs(points, speed), (0.0, (0.0, 0.0))]:
            costs.append((now, turn_cost(before, velocity, mass)))
            stretches.append((now, seconds, velocity))
            now, before = now + seconds, velocity
        course = store_course(t, store, [*costs, *(others or [])], [(t, hop_power(mass)), (now, 0.0)], cap, power)
        if min(joules for _, joules in course) >= -1e-9:
            break
        if (speed := speed * 0.98) < 0.01:
            raise ValueError("The store is too empty to set off.")
    rows, (x, y) = [], points[0]
    for start, seconds, (vx, vy) in stretches:
        at = round(start, 4)
        rows += [{"position": {"time": at, "x": round(x, 4), "y": round(y, 4), "z": z}},
                 {"velocity": {"time": at, "x": round(vx, 4), "y": round(vy, 4), "z": 0.0}}]
        x, y = x + vx * seconds, y + vy * seconds
    rows += energy_rows(course, binding)
    return rows, round(now, 4), round(sum(cost for _, cost in costs) + hop_power(mass) * (now - t), 1)


def energy_rows(course: list[tuple[float, float]], binding: float) -> list[dict]:
    """`course` (`store_course`) as `character_energy` rows, one per moment.

    Components
    ----------
    - how: How is the course of a store written down?
    - how_parent: story_simulator.movement.store_course
    """
    joules = {round(at, 4): round(max(held, 0.0), 2) for at, held in course}
    return [{"character_energy": {"time": at, "store": held, "binding": binding}} for at, held in sorted(joules.items())]
