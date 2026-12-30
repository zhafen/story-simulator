"""The numbers of docs/combat/rules.md, each kept here and nowhere else.

A world's own rows (`mass`, `equipment`, `material`, `character_energy`)
come before these, which are for what a world doesn't record.

Components
----------
- how: How are the constants of a fight kept in step across the code?
- how_parent: story_simulator.combat
"""
from __future__ import annotations

from typing import NamedTuple


class Material(NamedTuple):
    """How something behaves as a contact spring: its restitution e and its stiffness k in N/m.

    Components
    ----------
    - how: How do bodies and weapons differ in a blow?
    """
    restitution: float
    stiffness: float


# Contact materials (2026-12-25), under the names worlds give their `material` entities.
HUMAN_BODY = "human_body"
MATERIALS = {
    HUMAN_BODY: Material(0.3, 5e4),
    "steel": Material(0.85, 5e6),
    "bronze": Material(0.8, 4e6),
    "stone": Material(0.75, 3e6),
    "hardwood": Material(0.65, 1e6),
    "bone": Material(0.6, 1e6),
    "leather": Material(0.4, 2e5),
}
# A bare-limb parry raises the body's e by half, up to a limit.
PARRY_FACTOR, PARRY_LIMIT = 1.5, 0.9

GRAVITY = 9.81  # m/s^2

# Masses, in kg, of a body and of what moves or is struck when a part of it isn't braced.
BODY_KG, ARM_KG = 75.0, 3.75
STRIKE_KG = 4.0  # a bare punch or kick, and a lifted leg
PARRY_KG = 1.25  # a bare arm moved to meet a blow: a third of the arm

# How far a strike goes, in metres; a held weapon goes the arm's length plus its own past the grip.
ARM_REACH_M, BARE_REACH_M = 0.75, 1.0
BARE_STRIKES = {"unarmed": BARE_REACH_M, "kick": 1.0, "punch": 0.7}

# A character's store of energy when full, what refills it, and the binding energy a body starts with.
STORE_J, POWER_W, BINDING_J = 600.0, 900.0, 1500.0

# Steps: the least time in the air, and how long after a cost its second row is written.
HOP_S, CHARGE_S = 0.15, 0.001

# What a specialty's energy counts for, and what it counts for on another's body or what they hold.
MAGIC_WORK, MAGIC_WORK_ON_OTHERS = 10.0, 5.0
# A constructor's beam at its full length: metres, metres across, kg/m^3, material.
BEAM_M, BEAM_ACROSS_M, BEAM_DENSITY, BEAM_MATERIAL = 2.0, 0.05, 700.0, "hardwood"
