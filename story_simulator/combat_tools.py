"""The combat rules as a game master calls them: one function per MCP tool.

Each takes the session's open world for what the rules need (masses,
reaches, materials, stores of energy) and leaves the arithmetic to
story_simulator.combat, .specialties and .contest and the record to
story_simulator.exertion.

Components
----------
- how: How does the AI host apply the combat rules without doing the arithmetic?
- how_parent: story_simulator.mcp_server
"""
from __future__ import annotations

import math

from emc2p.registrar import Registrar

from story_simulator import combat, contest, core, exertion, specialties
from story_simulator.combat_values import (
    ARM_KG, BARE_STRIKES, BODY_KG, HUMAN_BODY, MATERIALS, PARRY_KG, STRIKE_KG, Material,
)

KINDS = ("strike", "throw", "limb", "step", "push", "stop", "teleport", "freeze", "beam")
# How far above somebody's recorded place a blow lands, unless the point of contact is given.
CONTACT_HEIGHT_M = 0.2


def _open(session, time: float | None = None) -> tuple[Registrar, float]:
    """The session's world and the moment meant: `time`, or the world's now.

    Components
    ----------
    - how: How does a combat rule find the right world and moment?
    """
    registrar = core.registrar_sessions.get_registrar(session)
    return registrar, core._next_time_stamp(registrar) if time is None else float(time)


def _known(registrar: Registrar, *aliases: str | None) -> None:
    """Refuse an alias the world doesn't have, rather than working with a default for it.

    Components
    ----------
    - how: How is a misspelt name caught?
    - how_parent: story_simulator.combat_tools._open
    """
    if missing := [a for a in aliases if a is not None and not exertion.exists(registrar, a)]:
        raise ValueError(f"Not in this world: {', '.join(missing)}.")


def _latest(registrar: Registrar, component: str, who: str) -> dict:
    """`who`'s last `component` row, empty if there is none.

    Components
    ----------
    - how: How is one present fact about a fighter or weapon read?
    - how_parent: story_simulator.combat_tools._open
    """
    return next(reversed(exertion.live_rows(registrar, component, who)), {})


def _item_mass(registrar: Registrar, item: str) -> float:
    """The recorded mass of `item` in kg; an item without one can't be worked with.

    Components
    ----------
    - how: How heavy is a weapon?
    - how_parent: story_simulator.combat_tools._latest
    """
    if (mass := _latest(registrar, "mass", item).get("value")) is None:
        raise ValueError(f"{item} has no recorded mass: write one, or give `mass`.")
    return float(mass)


def _laden(registrar: Registrar, who: str) -> float:
    """`who`'s mass in kg with everything equipped to them, as a teleport or a freeze carries it.

    Components
    ----------
    - how: How much goes along when somebody vanishes?
    - how_parent: story_simulator.combat_tools._mass_of
    """
    held = {r["alias"] for r in core.character._rows(registrar, "equipment") if who in str(r.get("equipped_to") or "").split()}
    return exertion.body_mass(registrar, who) + sum(float(_latest(registrar, "mass", a).get("value", 0.0)) for a in held)


def _material(registrar: Registrar, name: str) -> Material:
    """The contact material called `name`, or the one the entity `name` is made of; a character is a human body.

    Components
    ----------
    - how: How are the springiness and stiffness of a fighter or weapon found?
    - how_parent: story_simulator.combat_tools.resolve_collision
    """
    name = _latest(registrar, "made_of", name).get("value", name)
    if row := _latest(registrar, "material", name):
        return Material(float(row["restitution"]), float(row["stiffness"]))
    if name in MATERIALS:
        return MATERIALS[name]
    if _latest(registrar, "object", name).get("type") in core.character._CHARACTER_TYPES:
        return _material(registrar, HUMAN_BODY)
    raise ValueError(f"No contact material is recorded for {name}: give it a made_of row, or name one of {', '.join(MATERIALS)}.")


def _mass_of(registrar: Registrar, alias: str | None) -> float:
    """What goes when `alias` is pushed, teleported or frozen: a character with all they hold, or a thing.

    Components
    ----------
    - how: How much does a spell have to move?
    - how_parent: story_simulator.combat_tools.plan_action
    """
    if alias is None:
        raise ValueError("Give `who` or `item`, or `mass`.")
    person = _latest(registrar, "object", alias).get("type") in core.character._CHARACTER_TYPES
    return _laden(registrar, alias) if person else _item_mass(registrar, alias)


def _plan_blow(
    registrar: Registrar, kind: str, energy: float | None, deadline: float | None, item: str | None,
    distance: float | None, mass: float | None, reach: float | None, closing: float,
) -> dict:
    """A strike or a throw with `item`, or a bare strike.

    Components
    ----------
    - how: How are a swing and a throw worked out from the weapon's recorded facts?
    - how_parent: story_simulator.combat_tools.plan_action
    """
    bare = item is None or item in BARE_STRIKES
    if kind == "throw" and bare:
        raise ValueError("A throw needs the item that is thrown.")
    if reach is None:
        reach = _latest(registrar, "equipment", item).get("distance") if item else None
    if reach is None and (reach := BARE_STRIKES.get(item or "unarmed")) is None:
        raise ValueError(f"{item} has no recorded reach (equipment.distance): give `reach`.")
    if kind == "strike":
        moving = mass or (STRIKE_KG if bare else ARM_KG + _item_mass(registrar, item))
        energy = combat.least_energy(moving, reach, deadline) if energy is None else energy
        motion = combat.strike(energy, reach, moving)
        near = {} if distance is None else {"in_reach": distance - closing * motion.time <= reach + 1e-9}
        return {
            "energy": energy, "mass": moving, "reach": reach, "time": motion.time,
            "contact_speed": motion.speed + closing, **near,
        }
    thing = mass or _item_mass(registrar, item)
    energy = combat.least_throw_energy(reach, ARM_KG + thing, distance, deadline, closing) if energy is None else energy
    motion, leaves = combat.throw(energy, reach, ARM_KG, thing, distance, closing)
    return {
        "energy": energy, "mass": thing, "reach": reach, "leaves_hand": leaves, "time": motion.time,
        "contact_speed": motion.speed, "delivered": motion.delivered,
    }


def _plan_magic(
    registrar: Registrar, kind: str, energy: float | None, deadline: float | None, who: str | None, item: str | None,
    distance: float | None, mass: float | None, speed: float, on_other: bool, rise: float,
) -> dict:
    """A push, a stop, a teleport, a freeze or a beam.

    Components
    ----------
    - how: How is a spell worked out from the recorded facts of caster and target?
    - how_parent: story_simulator.combat_tools.plan_action
    """
    if kind == "beam":
        caster = mass or (exertion.body_mass(registrar, who) if who else BODY_KG)
        energy = specialties.least_beam_energy(distance, caster, deadline) if energy is None else energy
        beam = specialties.beam(energy, distance, caster)
        return {
            "energy": energy, "mass": beam.mass, "appears": beam.appears, "time": beam.appears + beam.growth.time,
            "contact_speed": beam.growth.speed, "delivered": beam.growth.delivered,
        }
    moved = mass or _mass_of(registrar, item or who)
    if kind == "stop":
        energy = specialties.stop_energy(moved, speed, on_other)
        if energy <= 0:
            raise ValueError("Give the `speed` of what is to be stopped.")
        return {"energy": energy, "mass": moved} | ({} if distance is None else {"time": 2 * distance / speed})
    if kind == "freeze":
        energy = specialties.least_freeze_energy(deadline, moved, on_other) if energy is None else energy
        return {"energy": energy, "mass": moved, "lasts": specialties.freeze_time(energy, moved, on_other)}
    if kind == "teleport":
        energy = specialties.least_teleport_energy(distance, moved, deadline, rise, on_other) if energy is None else energy
        return {"energy": energy, "mass": moved, "time": specialties.teleport_time(energy, distance, moved, rise, on_other)}
    energy = combat.least_energy(moved, distance, deadline) / specialties.factor(on_other) if energy is None else energy
    motion = specialties.push(energy, distance, moved, on_other)
    return {"energy": energy, "mass": moved, "time": motion.time, "contact_speed": motion.speed, "delivered": motion.delivered}


def plan_action(
    session, kind: str, energy: float | None = None, deadline: float | None = None, who: str | None = None,
    item: str | None = None, distance: float | None = None, mass: float | None = None, reach: float | None = None,
    speed: float = 0.0, on_other: bool = False, rise: float = 0.0, time: float | None = None,
) -> dict:
    """What an action takes and gives, or the least energy that has it done by a deadline. Writes nothing.

    Components
    ----------
    - how: How does a game master learn the time and energy of a deed beforehand?
    """
    registrar, now = _open(session, time)
    if kind not in KINDS:
        raise ValueError(f"kind is one of {', '.join(KINDS)}, not {kind!r}.")
    _known(registrar, who, None if item in BARE_STRIKES else item)
    if kind != "stop" and (energy is None) == (deadline is None):
        raise ValueError("Give either the energy to spend or a deadline (for a freeze, how long it is to last) to get the least energy for.")
    if energy is not None and energy <= 0 or deadline is not None and deadline <= 0:
        raise ValueError("Energy and deadline are above 0.")
    if kind not in ("strike", "freeze", "stop") and distance is None:
        raise ValueError(f"A {kind} needs a distance.")
    if kind in ("strike", "throw"):
        plan = _plan_blow(registrar, kind, energy, deadline, item, distance, mass, reach, speed)
    elif kind == "limb":
        moving = mass or (PARRY_KG if item is None else ARM_KG + _item_mass(registrar, item))
        energy = combat.least_energy(moving, distance, deadline) if energy is None else energy
        plan = {
            "energy": energy, "mass": moving, "time": contest.action_time(distance, moving, energy),
            "holds_for": contest.hold_time(moving, energy),
        }
    elif kind == "step":
        moving = mass or (exertion.body_mass(registrar, who) if who else BODY_KG)
        energy = combat.least_step_energy(distance, moving, deadline, speed) if energy is None else energy
        motion = combat.step(energy, distance, moving, speed)
        plan = {"energy": energy, "mass": moving, "time": motion.time, "end_speed": motion.speed}
    else:
        plan = _plan_magic(registrar, kind, energy, deadline, who, item, distance, mass, speed, on_other, rise)
    if who:
        store = exertion.account(registrar, who, now).store
        plan |= {"store_now": store, "enough_now": store + exertion.ROUNDING_J >= plan["energy"]}
    return {"kind": kind} | {k: round(v, 4) if isinstance(v, float) else v for k, v in plan.items()}


def spend_energy(session, who: str, energy: float, time: float | None = None) -> dict:
    """`exertion.spend` in the session's world, exported to the save.

    Components
    ----------
    - how: How does a game master have an action paid for?
    """
    registrar, now = _open(session, time)
    _known(registrar, who)
    result = exertion.spend(registrar, who, energy, now)
    core.registrar_sessions.export_registrar(registrar)
    return result


def walk(session, who: str, points: list[list[float]], speed: float, time: float | None = None) -> dict:
    """`exertion.set_off` in the session's world, exported to the save.

    Components
    ----------
    - how: How does a game master send a character somewhere on foot?
    - how_parent: story_simulator.combat_tools.spend_energy
    """
    registrar, now = _open(session, time)
    _known(registrar, who)
    if not points or any(len(p) != 2 for p in points):
        raise ValueError("points is a list of [x, y] places to go through, the last one the goal.")
    result = exertion.set_off(registrar, who, [(float(x), float(y)) for x, y in points], speed, now)
    core.registrar_sessions.export_registrar(registrar)
    return result


def settle_contest(
    session, event: str, energy: float, opposing: float = 0.0, takes: float = 0.0, deadline: float | None = None,
    material: str | None = None, opposing_material: str | None = None, weight: float = 1.0, opposing_weight: float = 1.0,
) -> dict:
    """`contest.attempt`, weighted by two materials' stiffness if they are given. Writes nothing.

    Components
    ----------
    - how: How does a game master find out whether a guard holds or a grab works?
    """
    registrar, _ = _open(session)
    if (material is None) != (opposing_material is None):
        raise ValueError("Give both materials, or neither.")
    if material is not None:
        weight, opposing_weight = (_material(registrar, m).stiffness for m in (material, opposing_material))
    result = contest.attempt(
        registrar, event, takes, math.inf if deadline is None else deadline, energy, opposing, weight, opposing_weight)
    return {"event": event, "in_time": deadline is None or takes <= deadline, **result}


def resolve_collision(
    session, target: str, speed: float, striker: str | None = None, weapon: str | None = None, guard: str | None = None,
    struck_mass: float | None = None, moving_mass: float | None = None, time: float | None = None,
    body_part: str = "chest", contact: list[float] | None = None, record: bool = True,
) -> dict:
    """What a blow does to both sides (`combat.collide`), taken off their binding energy and logged as `collision` rows.

    Only bodies lose binding energy: what a weapon or shield absorbs isn't
    tracked. Who strikes bare-handed absorbs a share too.

    Components
    ----------
    - how: How does a game master find out and record what a blow does?
    """
    registrar, now = _open(session, time)
    now = round(now, 4)
    bare_blow, bare_guard = weapon is None or weapon in BARE_STRIKES, guard == "bare"
    _known(registrar, target, striker, None if bare_blow else weapon, None if bare_guard else guard)
    if striker is None and bare_blow:
        raise ValueError("Say who strikes (`striker`), or which thing hits by itself (`weapon`).")
    if target in (striker, weapon):
        raise ValueError("A body can't strike itself.")
    if speed <= 0:
        raise ValueError("The two have to be nearing each other: a speed above 0.")
    moving = moving_mass or (STRIKE_KG if bare_blow else _item_mass(registrar, weapon) + (ARM_KG if striker else 0.0))
    whole = exertion.body_mass(registrar, target)
    if guard is None:
        struck, against = whole, _material(registrar, target)
    elif bare_guard:
        struck, against = PARRY_KG, combat.parrying(_material(registrar, target))
    else:
        struck, against = ARM_KG + _item_mass(registrar, guard), _material(registrar, guard)
    struck = struck_mass or struck
    impact = combat.collide(speed, (moving, struck), (_material(registrar, striker if bare_blow else weapon), against))
    losses = {striker or weapon: impact.damage[0] if bare_blow else 0.0, target: impact.damage[1] if guard is None or bare_guard else 0.0}
    result = {
        "time": now, "impact_energy": impact.energy, "restitution": impact.restitution, "absorbed_by_blow": impact.damage[0],
        "absorbed_by_struck": impact.damage[1], "impulse": impact.impulse, "target_knockback": impact.impulse / whole,
        "damage": losses,
    }
    if record:
        result["binding_left"] = _record_collision(registrar, now, losses, striker or weapon, target, moving * speed**2 / 2, {
            striker or weapon: (weapon or "limb") if striker else "side", target: body_part if guard is None or bare_guard else guard,
        }, contact)
    return {
        k: round(v, 4) if isinstance(v, float) else {a: round(x, 2) for a, x in v.items()} if isinstance(v, dict) else v
        for k, v in result.items()
    }


def _record_collision(
    registrar: Registrar, now: float, losses: dict[str, float], striker: str, target: str, energy: float,
    parts: dict[str, str], contact: list[float] | None,
) -> dict[str, float]:
    """Write a blow's two `collision` rows and the binding energy lost, in one write; gives what each body has left.

    Components
    ----------
    - how: How is a blow kept in the world's record?
    - how_parent: story_simulator.combat_tools.resolve_collision
    """
    if contact is None:
        if (place := exertion.whereabouts(registrar, target, now)) is None:
            raise ValueError(f"{target} has no recorded position: give the point of contact.")
        contact = [*place[0][:2], place[0][2] + CONTACT_HEIGHT_M]
    x, y, z = (round(float(v), 4) for v in contact)
    rows, stale, left = {}, [], {}
    for body, other in ((striker, target), (target, striker)):
        rows[body] = [{"collision": {
            "time": now, "other": other, "energy": round(energy, 2), "damage": round(losses[body], 2), "body_part": parts[body],
            "x": x, "y": y, "z": z,
        }}]
        if losses[body] > 0:
            energy_rows, old, summary = exertion.changed(registrar, body, now, lost=losses[body])
            rows[body] += energy_rows
            stale += old
            left[body] = summary["binding"]
    exertion.commit(registrar, now, rows, stale, f"{striker} hits {target}")
    core.registrar_sessions.export_registrar(registrar)
    return left


def judge_by_eye(session, event: str, observer: str, energy: float, time_left: float, sensor: bool = False) -> dict:
    """`contest.estimate` in the session's world. Writes nothing.

    Components
    ----------
    - how: How does a game master know what a fighter makes of an incoming blow?
    - how_parent: story_simulator.combat_tools.settle_contest
    """
    registrar, _ = _open(session)
    _known(registrar, observer)
    store, _, binding = exertion.limits(registrar, observer)
    return {k: round(v, 4) for k, v in contest.estimate(registrar, event, observer, energy, time_left, store + binding, sensor).items()}
