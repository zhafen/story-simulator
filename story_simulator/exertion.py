"""What characters spend, absorb and walk, written into the world's record.

A store is recorded as `character_energy` rows, the later ones included: a
cost is a row just before it and one just after, then one when the store is
full again. So whatever changes a store at one moment changes every later
row. The later rows are read back as costs, taken back (a logged soft mark,
`Registrar.retract`) and written anew with the change in them. If the store
can't pay for all of it, nothing is written.

Components
----------
- how: How is the energy that actions take kept true in the world's record?
- how_parent: story_simulator.combat_tools.spend_energy
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import yaml
from emc2p.mcp_server import SOURCE_KEY
from emc2p.registrar import Registrar

from story_simulator.combat_values import BINDING_J, BODY_KG, CHARGE_S, POWER_W, STORE_J
from story_simulator.movement import energy_rows, hop_power, store_course, turn_cost, walk

# Joules a store may fall short by, for rows are rounded.
ROUNDING_J = 0.05


@dataclass
class Account:
    """A character's energy at a moment, and what is recorded as still to come.

    `later` holds (time, joules spent, binding lost), `drains` the (time,
    watts) of its steps, `stale` the rows from this moment on, and
    `caught_up` points between its last row and this moment.

    Components
    ----------
    - how: How are somebody's means at one moment read from the record?
    - how_parent: story_simulator.exertion.account
    """
    store: float
    binding: float
    cap: float
    power: float
    mass: float
    later: list[tuple[float, float, float]] = field(default_factory=list)
    drains: list[tuple[float, float]] = field(default_factory=list)
    stale: list[tuple[str, str]] = field(default_factory=list)
    caught_up: list[tuple[float, float]] = field(default_factory=list)


def exists(registrar: Registrar, alias: str) -> bool:
    """Whether the world has an entity of exactly this name; a part of a longer name doesn't count.

    Components
    ----------
    - how: How is a misspelt name told from a real one?
    - how_parent: story_simulator.exertion.live_rows
    """
    return alias in set(registrar.registry.get("entity_id").to_pandas()["display_alias"])


def live_rows(registrar: Registrar, component: str, who: str) -> list[dict]:
    """`who`'s `component` rows not taken back, oldest first, each with the key (`_row`) that takes it back.

    Components
    ----------
    - how: How are the rows of one character found and named for a later retraction?
    """
    if component not in registrar.registry.component_types or not exists(registrar, who):
        return []
    table = registrar.registry.rows(component)
    if table.empty:
        return []
    mine = table[(table["entity_id"] == registrar.get_entity_id(who)) & ~table["_retracted"]]
    rows = [{k: v for k, v in r.items() if v is not None and v == v} for r in mine.to_dict("records")]
    return sorted(rows, key=lambda r: (float(r.get("time", 0.0)), r.get("component_index", 0)))


def body_mass(registrar: Registrar, who: str) -> float:
    """`who`'s recorded mass in kg, or a body's usual one.

    Components
    ----------
    - how: How heavy is somebody?
    - how_parent: story_simulator.exertion.account
    """
    rows = live_rows(registrar, "mass", who)
    return float(rows[-1]["value"]) if rows else BODY_KG


def limits(registrar: Registrar, who: str) -> tuple[float, float, float]:
    """`who`'s full store (J), power (W) and full binding energy (J): the `energy_limits` row, or everybody's usual ones.

    Components
    ----------
    - how: How is somebody stronger than usual told from the others?
    - how_parent: story_simulator.exertion.account
    """
    row = next(reversed(live_rows(registrar, "energy_limits", who)), {})
    return float(row.get("store", STORE_J)), float(row.get("power", POWER_W)), float(row.get("binding", BINDING_J))


def whereabouts(registrar: Registrar, who: str, t: float) -> tuple[tuple[float, float, float], tuple[float, float]] | None:
    """`who`'s place and ground velocity at `t`, going straight on from the last rows before; None if no place is recorded.

    Components
    ----------
    - how: How is somebody's place between two recorded ones found?
    - how_parent: story_simulator.exertion.set_off
    """
    places = live_rows(registrar, "position", who)
    if not places:
        return None
    last = next((r for r in reversed(places) if float(r.get("time", 0.0)) <= t), places[0])
    since, x, y = float(last.get("time", 0.0)), float(last["x"]), float(last["y"])
    velocity = (0.0, 0.0)
    for row in live_rows(registrar, "velocity", who):
        at = float(row.get("time", 0.0))
        if at > t:
            break
        if at > since:
            x, y, since = x + velocity[0] * (at - since), y + velocity[1] * (at - since), at
        velocity = float(row.get("x", 0.0)), float(row.get("y", 0.0))
    left = max(t - since, 0.0)
    return (x + velocity[0] * left, y + velocity[1] * left, float(last.get("z", 0.0))), velocity


def account(registrar: Registrar, who: str, t: float) -> Account:
    """`who`'s energy at `t`; somebody with none recorded starts full.

    `limits` say how fast the store fills and how far, or as far as
    `who` was ever recorded with if that is more. Between two rows energy is linear, as
    `character_energy` is defined; after the last, the store goes on
    filling. A fall between two later rows is a cost still to come.

    Components
    ----------
    - how: How much can somebody spend at a given moment?
    """
    rows = live_rows(registrar, "character_energy", who)
    points = [(float(r.get("time", 0.0)), float(r["store"]), float(r["binding"])) for r in rows]
    mass = body_mass(registrar, who)
    cap, power, whole = limits(registrar, who)
    found = Account(
        0.0, points[0][2] if points else whole, max([cap, *(p[1] for p in points)]), power, mass,
        drains=[
            (float(r.get("time", 0.0)), hop_power(mass) if float(r.get("x", 0.0)) or float(r.get("y", 0.0)) else 0.0)
            for r in live_rows(registrar, "velocity", who)
        ],
        stale=[("character_energy", r["_row"]) for r in rows if float(r.get("time", 0.0)) >= t],
    )
    past = [p for p in points if p[0] <= t]
    if not past:
        found.store = points[0][1] if points else found.cap
    elif len(past) == len(points):
        at, store, found.binding = past[-1]
        course = store_course(at, store, [(t, 0.0)], found.drains, found.cap, found.power)
        found.store = next(joules for now, joules in reversed(course) if now == t)
        found.caught_up = [p for p in course if at < p[0] < t]
    for (a, before, held), (b, after, left) in zip(points, points[1:]):
        if b <= t:
            continue
        spent, lost, due = before - after, held - left, a
        if a <= t:
            found.store, found.binding = before, held
            if a < t:
                # Within the moment a cost takes, it has been paid; otherwise, part of the way.
                part = 1.0 if b - a <= 2 * CHARGE_S else (t - a) / (b - a)
                found.store, found.binding = before - part * spent, held - part * lost
                spent, lost, due = (1 - part) * spent, (1 - part) * lost, b
        if spent > 1e-9 or abs(lost) > 1e-9:
            found.later.append((due, max(spent, 0.0), lost))
    return found


def _written(found: Account, t: float, course: list[tuple[float, float]], losses: list[tuple[float, float]]) -> list[dict]:
    """`course` as rows, the binding energy falling at each of the (time, joules) `losses`.

    Components
    ----------
    - how: How are the store and the binding energy put down side by side?
    - how_parent: story_simulator.exertion.changed
    """
    rows = energy_rows([*found.caught_up, *course], found.binding)
    for row in rows:
        energy = row["character_energy"]
        energy["binding"] = round(max(found.binding - sum(lost for at, lost in losses if at < energy["time"]), 0.0), 2)
    return rows


def commit(registrar: Registrar, t: float, rows: dict[str, list[dict]], stale: list[tuple[str, str]], note: str) -> None:
    """Take the `stale` rows back and write `rows`; if the writing fails, the stale rows stand again.

    In this order, since writing a row that was taken back restores it.

    Components
    ----------
    - how: How are outdated rows replaced without a moment of loss?
    """
    entry = registrar.retract(stale, time=t, note=note) if stale else None
    try:
        registrar.update(yaml_strings={SOURCE_KEY: yaml.safe_dump(rows, sort_keys=False)}, time=t)
    except Exception:
        if entry is not None:
            registrar.retract(entries=[entry], time=t, note=f"undo: {note}")
        raise


def changed(
    registrar: Registrar, who: str, t: float, spent: float = 0.0, lost: float = 0.0,
) -> tuple[list[dict], list[tuple[str, str]], dict]:
    """`who` spending `spent` J from the store and losing `lost` J of binding at `t`: the new rows, the stale ones and a summary.

    Writes nothing. Raises ValueError if the store can't pay for it and
    for what is recorded as still to come, such as the stop at the end of
    a walk.

    Components
    ----------
    - how: How does one cost carry over to all later rows?
    - how_parent: story_simulator.exertion.spend
    """
    if not (math.isfinite(spent) and math.isfinite(lost) and spent >= 0 and lost >= 0):
        raise ValueError("Energy spent or absorbed can't be negative.")
    t = round(t, 4)
    found = account(registrar, who, t)
    later = [(at, cost) for at, cost, _ in found.later]

    def course(joules: float) -> list[tuple[float, float]]:
        return store_course(t, found.store, [(t, joules), *later], found.drains, found.cap, found.power)

    def pays(joules: float) -> bool:
        return min(held for _, held in course(joules)) >= -ROUNDING_J

    if spent and not pays(spent):
        low, high = 0.0, min(spent, max(found.store, 0.0))
        for _ in range(40):
            middle = (low + high) / 2
            low, high = (middle, high) if pays(middle) else (low, middle)
        why = "" if spent > found.store + ROUNDING_J else ", since later costs already recorded (the stop of a walk, say) still have to be paid"
        raise ValueError(
            f"{who} can't spend {spent:g} J at {t:g} s: the store holds {found.store:.1f} J, of which {low:.1f} J can be spent{why}."
            " Nothing was written."
        )
    points = course(spent)
    losses = [(t, lost), *((at, loss) for at, _, loss in found.later)]
    binding = max(found.binding - lost, 0.0)
    # points[1] is just after t, with whatever else falls due at that very moment paid as well.
    return _written(found, t, points, losses), found.stale, {
        "who": who, "time": t, "store_before": round(found.store, 2), "store_after": round(max(points[1][1], 0.0), 2),
        "full_again_at": round(points[-1][0], 4), "binding": round(binding, 2), "beaten": binding <= 0,
    }


def spend(registrar: Registrar, who: str, joules: float, t: float) -> dict:
    """Take `joules` from `who`'s store at `t`, or refuse; the store refills from then on.

    Components
    ----------
    - how: How does an action get paid for?
    """
    if joules <= 0:
        raise ValueError("Say how many joules, above 0.")
    rows, stale, summary = changed(registrar, who, t, joules)
    commit(registrar, summary["time"], {who: rows}, stale, f"{who} spends {joules:g} J")
    return summary


def set_off(
    registrar: Registrar, who: str, points: list[tuple[float, float]], speed: float, t: float,
) -> dict:
    """`who` walks from where they are at `t` through `points`, in place of any walk still under way.

    The old walk's later places, speeds and costs are taken back. What was
    to be spent on other things meanwhile stays: a cost at a turn is the
    walk's only as far as the turn accounts for it.

    Components
    ----------
    - how: How does a new course replace one that somebody is still on?
    """
    t = round(t, 4)
    if (here := whereabouts(registrar, who, t)) is None:
        raise ValueError(f"{who} has no recorded position to walk from.")
    (x, y, z), _ = here
    found = account(registrar, who, t)
    speeds = [(float(r.get("time", 0.0)), (float(r.get("x", 0.0)), float(r.get("y", 0.0)))) for r in live_rows(registrar, "velocity", who)]
    moving = next((v for at, v in reversed(speeds) if at < t), (0.0, 0.0))
    turns, before, paid_now = {}, moving, sum(cost for at, cost, _ in found.later if at == t)
    for at, after in speeds:
        if at < t:
            continue
        cost = turn_cost(before, after, found.mass)
        if at == t and cost > paid_now + ROUNDING_J:
            moving = after  # not of its own doing, such as a knock: the new walk starts from it
        else:
            turns[at] = cost
        before = after
    others = [(at, cost - turns.get(at, 0.0), lost) for at, cost, lost in found.later]
    others = [(at, cost if cost > 0.5 else 0.0, lost) for at, cost, lost in others if cost > 0.5 or lost]
    rows, arrival, spent = walk(
        t, [(x, y), *points], speed, z=z, mass=found.mass, store=found.store, cap=found.cap, power=found.power,
        moving=moving, others=[(at, cost) for at, cost, _ in others],
    )
    course = [(e["time"], e["store"]) for r in rows if (e := r.get("character_energy"))]
    moves = [r for r in rows if "character_energy" not in r]
    stale = found.stale + [
        (kind, r["_row"]) for kind in ("position", "velocity") for r in live_rows(registrar, kind, who)
        if float(r.get("time", 0.0)) >= t
    ]
    losses = [(at, lost) for at, _, lost in others]
    commit(registrar, t, {who: moves + _written(found, t, course, losses)}, stale, f"{who} sets off at {t:g} s")
    first = next(r["velocity"] for r in moves if "velocity" in r)
    return {
        "who": who, "from": [round(x, 4), round(y, 4)], "to": [round(v, 4) for v in points[-1]], "time": t,
        "speed": round(math.hypot(first["x"], first["y"]), 3), "arrival": arrival, "takes": round(arrival - t, 4), "spent": spent,
        "store_at_arrival": round(next(held for at, held in reversed(course) if at <= arrival + CHARGE_S), 2),
    }
