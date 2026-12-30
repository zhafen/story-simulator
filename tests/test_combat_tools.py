"""The combat tools, registered on the server and played through in an opened world.

Components
----------
- how: How are the combat rules checked from a game master's side?
- how_parent: story_sim_tool_surface_tests
"""
import pytest
from pytest import approx

from conftest import _make_ctx, update_registry
from story_simulator import core, enemy, exertion, mcp_server
from story_simulator.movement import hop_power

TOOLS = {"plan_action", "spend_energy", "walk", "settle_contest", "resolve_collision", "judge_by_eye"}

WORLD = """
simulation_clock:
    - random_seed: 7
    - world_clock: {value: 10.0}
steel:
    - material: {restitution: 0.85, stiffness: 5000000.0}
ann:
    - object: {type: god}
    - position: {x: 0.0, y: 0.0, z: 1.0, time: 5.0}
    - character_energy: {store: 600.0, binding: 1500.0, time: 5.0}
bob:
    - object: {type: enemy}
    - position: {x: 5.0, y: 0.0, z: 1.0, time: 5.0}
cane:
    - made_of: steel
    - mass: 1.83
    - equipment: {distance: 1.035, equipped_to: ann}
shield:
    - made_of: steel
    - mass: 3.3
    - equipment: {equipped_to: bob}
pebble:
    - made_of: {value: stone}
    - mass: 1.0
stone:
    - description: Rock.
"""


@pytest.fixture
def ctx(tmp_path):
    """The context of a session with WORLD open in a schema of its own.

    Components
    ----------
    - how: How does each check of the combat tools start from a clean slate?
    """
    ctx = _make_ctx()
    mcp_server.start_world(str(tmp_path / "save"), ctx)
    update_registry(WORLD, ctx=ctx)
    return ctx


def _world(ctx):
    """The registrar behind `ctx`.

    Components
    ----------
    - how: How do the checks look past the tools at the record?
    - how_parent: tests.test_combat_tools.ctx
    """
    return core.registrar_sessions.get_registrar(ctx.request_context.session)


def test_the_tools_are_on_the_server():
    """All six are registered, described, and named in the server's instructions.

    Components
    ----------
    - how: How are the combat rules checked to be within a host's reach?
    """
    tools = {t.name: t for t in mcp_server.server._tool_manager.list_tools()}
    assert TOOLS <= set(tools)
    assert all(tools[name].description and name in mcp_server.server.instructions for name in TOOLS)


@pytest.mark.slow
def test_plans_use_what_the_world_records(ctx):
    """Masses, reaches and stores come from the world, for every kind of action; wrong requests say what is missing.

    Components
    ----------
    - how: How are planned actions checked?
    """
    def plan(kind, **given):
        return mcp_server.plan_action(kind, ctx, **given)

    swing = plan("strike", energy=300, who="ann", item="cane", distance=1.0)
    assert (swing["time"], swing["mass"], swing["reach"]) == (approx(0.1996, abs=1e-4), 5.58, 1.035)
    assert swing["in_reach"] and swing["enough_now"] and swing["store_now"] == 600
    assert not plan("strike", energy=300, item="punch", distance=1.0)["in_reach"]
    assert plan("strike", deadline=0.1996, item="cane")["energy"] == approx(300, abs=0.2)
    assert plan("throw", energy=600, item="cane", distance=3)["delivered"] == approx(196.8, abs=0.1)
    guard = plan("limb", energy=50, item="shield", distance=0.3)
    assert (guard["mass"], guard["holds_for"]) == (7.05, approx(0.38, abs=5e-3))
    assert plan("limb", energy=60, distance=0.5)["time"] == approx(0.102, abs=5e-4)
    assert plan("step", energy=200, distance=0.8, who="bob")["time"] == approx(0.8 * 0.75**0.5, abs=1e-4)
    assert plan("push", energy=600, item="pebble", distance=3)["time"] == approx(0.055, abs=5e-4)
    assert plan("push", deadline=0.27, item="pebble", distance=6)["energy"] == approx(98.8, abs=0.1)
    assert plan("stop", item="pebble", speed=109.545, distance=3) == {
        "kind": "stop", "energy": approx(600, abs=0.1), "mass": 1.0, "time": approx(0.055, abs=5e-4)}
    assert plan("teleport", energy=600, who="ann", distance=1)["mass"] == 76.83
    assert plan("freeze", energy=300, item="bob", on_other=True)["lasts"] == approx((3000 / 78.3) ** 0.5 / 9.81, abs=1e-4)
    assert plan("beam", energy=600, who="ann", distance=3.5)["appears"] == approx(0.55, abs=5e-3)
    for wrong, given in {
        "kind is one of": {"kind": "headbutt", "energy": 1}, "Not in this world: can": {"kind": "strike", "item": "can", "energy": 1},
        "either the energy": {"kind": "strike"}, "needs a distance": {"kind": "push", "item": "pebble", "energy": 1},
        "no recorded reach": {"kind": "strike", "item": "pebble", "energy": 1}, "above 0": {"kind": "strike", "energy": 0},
    }.items():
        with pytest.raises(ValueError, match=wrong):
            plan(**given)


@pytest.mark.slow
def test_blows_find_their_materials_and_who_pays(ctx):
    """A bare blow hurts both, a shield spares its bearer, a thing on its own hits with its own mass, and a trial writes nothing.

    Components
    ----------
    - how: How are the sides of a collision told apart in a check?
    """
    def hit(**given):
        return mcp_server.resolve_collision("bob", 10.0, ctx, record=False, **given)

    bare = hit(striker="ann")
    assert bare["damage"]["ann"] == bare["damage"]["bob"] == approx(0.455 * 0.5 * 4 * 75 / 79 * 100, abs=0.01)
    assert hit(striker="ann", weapon="cane", guard="shield")["damage"] == {"ann": 0, "bob": 0}
    flying = hit(weapon="pebble")
    assert flying["impact_energy"] == approx(50 * 75 / 76, abs=1e-3)
    assert flying["damage"]["bob"] == approx(0.91 * 60 / 61 * 50 * 75 / 76, abs=0.01)
    assert hit(striker="ann", weapon="cane", guard="bare", struck_mass=75)["damage"]["bob"] < hit(striker="ann", weapon="cane")["damage"]["bob"]
    assert "binding_left" not in bare
    assert exertion.live_rows(_world(ctx), "collision", "bob") == []
    with pytest.raises(ValueError, match="Say who strikes"):
        hit()


@pytest.mark.slow
def test_an_exchange_from_approach_to_answer(ctx):
    """Ann walks up, swings her cane, Bob's shield comes in time but doesn't hold, and he punches back.

    By hand. Walk, 4 m at 2 m/s: 150 J to start and to stop, 2 s of steps.
    Swing, 300 J of 5.58 kg over 1.035 m: 0.1996 s at 10.37 m/s. Shield,
    100 J of 7.05 kg over 0.3 m: 0.1127 s; steel on steel it holds with
    100/400. Hit: 1/2 * 5.58*75/80.58 * 10.37^2 = 279.2 J, of which Bob
    takes 100/101 * 0.91 = 251.6 J. Punch, 200 J of 4 kg over 0.7 m: 0.14 s
    at 10 m/s, 189.9 J, 0.455 of it to each: 86.4 J.

    Components
    ----------
    - how: How is a whole exchange of blows checked against sums done by hand?
    """
    world, steps = _world(ctx), 2 * hop_power()
    way = mcp_server.walk("ann", [[4.0, 0.0]], 2.0, ctx)
    assert (way["time"], way["speed"], way["arrival"], way["spent"]) == (10.0, 2.0, 12.0, approx(300 + steps, abs=0.1))
    assert steps == approx(541.3, abs=0.1)
    assert way["store_at_arrival"] == 450

    swing = mcp_server.plan_action("strike", ctx, energy=300, who="ann", item="cane", distance=1.0, time=12.0)
    assert (swing["time"], swing["contact_speed"], swing["in_reach"]) == (approx(0.1996, abs=1e-4), approx(10.3695, abs=1e-4), True)
    assert mcp_server.spend_energy("ann", 300, ctx, time=12.0)["store_after"] == 150
    with pytest.raises(ValueError, match="ann can't spend 300 J"):
        mcp_server.spend_energy("ann", 300, ctx, time=12.1)

    shield = mcp_server.plan_action("limb", ctx, energy=100, who="bob", item="shield", distance=0.3, time=12.0)
    assert shield["time"] == approx(0.1126, abs=1e-4)
    assert mcp_server.spend_energy("bob", 100, ctx, time=12.0)["store_after"] == 500
    outcomes = {
        event: mcp_server.settle_contest(event, 100, ctx, 300, shield["time"], swing["time"], "shield", "cane")
        for event in (f"bob_guard_{n}" for n in range(12))
    }
    assert all(o["in_time"] and o["chance"] == 0.25 and o["succeeds"] == (o["draw"] < 0.25) for o in outcomes.values())
    assert any(not o["succeeds"] for o in outcomes.values())
    assert outcomes["bob_guard_0"] == mcp_server.settle_contest("bob_guard_0", 100, ctx, 300, 0.1, 0.2, "steel", "steel")
    assert not mcp_server.settle_contest("bob_guard_0", 100, ctx, 0, 0.21, 0.2)["succeeds"]

    lands = 12.0 + swing["time"]
    hit = mcp_server.resolve_collision("bob", swing["contact_speed"], ctx, striker="ann", weapon="cane", time=lands)
    assert (hit["impact_energy"], hit["damage"]) == (approx(279.2, abs=0.05), {"ann": 0, "bob": approx(251.6, abs=0.05)})
    assert hit["binding_left"] == {"bob": approx(1248.4, abs=0.05)}
    assert hit["target_knockback"] == approx((1 + hit["restitution"]) * 5.58 * 10.3695 / 80.58, abs=1e-3)

    # Bob's store is back at 600 J 0.111 s after the guard; the punch leaves at 12.3 s.
    punch = mcp_server.plan_action("strike", ctx, energy=200, who="bob", item="punch", time=12.3)
    assert (punch["time"], punch["contact_speed"], punch["store_now"]) == (0.14, 10.0, 600)
    mcp_server.spend_energy("bob", 200, ctx, time=12.3)
    back = mcp_server.resolve_collision("ann", 10.0, ctx, striker="bob", weapon="punch", time=12.44)
    assert back["binding_left"] == {"ann": approx(1413.6, abs=0.05), "bob": approx(1162.05, abs=0.1)}

    # Ann: 150 J at 12 s and 0.44 s of 900 W; Bob: 400 J at 12.3 s and 0.14 s of it.
    assert enemy.energy(world, "ann", 12.44) == (approx(546, abs=1), approx(1500))
    assert enemy.energy(world, "bob", 12.44)[0] == approx(526, abs=1)
    assert enemy.energy(world, "ann", 13.0) == (600, approx(1413.6, abs=0.05))
    assert enemy.energy(world, "bob", 13.0) == (600, approx(1162.05, abs=0.1))
    blows = [(r["time"], r["other"], r["energy"], r["body_part"]) for r in exertion.live_rows(world, "collision", "bob")]
    assert blows == [(12.1996, "ann", approx(300, abs=0.01), "chest"), (12.44, "ann", 200, "punch")]
    seen = mcp_server.judge_by_eye("ann_swing", "bob", 300, 0.2, ctx)
    assert seen["energy_give_or_take"] == approx(seen["energy"] ** 2 / (seen["energy"] + 2100), abs=1e-2)

    # The save on disk says the same as the registry.
    saved = (core.registrar_sessions.export_dir(ctx.request_context.session) / "world" / "session.yaml")
    saved = saved if saved.exists() else next(saved.parent.glob("*.yaml"))
    assert "1413.6" in saved.read_text()
