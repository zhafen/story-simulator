"""A minimal enemy: a character of object type `enemy`, with no personality and no history.

Its prompt (`enemy_prompt`, in place of the gods') holds only who it is,
its body, what it holds, its energy and magic, what it sees now, and that
the player character is in front of it and is an enemy; it answers with
one action. It neither speaks nor hears, and its model is called when
something it sees changes (a character it fights moves, comes into or
leaves sight, or starts something at it; going on along the same course is no change), at a contact, and when an
action of its own ends. The rules it plays by are in docs/combat/rules.md.

Components
----------
- how: How does somebody with no personality choose what to do in a fight?
- how_parent: story_sim_ai_judgment
"""

from __future__ import annotations

import math
import re

from story_simulator import character

ENEMY_TYPE = "enemy"
# Defaults of docs/combat/rules.md, used where the registry records nothing.
BODY_KG, ARM_KG, POWER_W, BARE_REACH_M = 75.0, 3.75, 900.0, 1.0
# How far off a loose thing is still listed, and how many at most.
LOOSE_RANGE_M, LOOSE_SHOWN = 20.0, 8
# How far off its course (m), or its velocity (m/s), somebody seen has to be to have moved, past rounding.
COURSE_TOLERANCE = 0.05
# How many outcomes of its own last actions an enemy is told.
OUTCOMES_SHOWN = 2

# docs/combat/rules.md, "Magic", in one line per specialty; any other shows its own description.
MAGIC = {
    "mover": (
        "Mover: you push things through the air, any loose thing you can see or your own body, several at once if you like, "
        "each with its own energy out of your one store. Energy E counts ten times: a thing of mass m (kg) covers the D metres "
        "from where it is to where you send it in D*sqrt(2m/(10E)) s, however far, and hits with up to 10E joules (1 kg, 6 m: "
        "0.27 s at 100 J, 0.11 s at 600 J). If it hits nothing it flies on, straight and at the "
        "same speed. Stopping it takes as much energy as it took to bring it to that speed; to send it elsewhere, or back, pay "
        "for the stop and then for a new push, which starts from rest again: the time already flown is lost. You can walk and use your hands meanwhile. On another's body, or what they hold, energy counts "
        "five times, and they can resist."
    ),
    "teleporter": (
        "Teleporter: you, or one whole thing you touch, vanish and appear at an empty spot you can see, D metres away, "
        "D*sqrt(2m/(10E)) s later (you, 2 m, 600 J: 0.32 s). Until then you stand still and can be hit. You can break it off, which loses the energy."
    ),
    "preserver": (
        "Preserver: you freeze one thing you touch, directly or through what you hold, unharmed and in place, for "
        "sqrt(20E/m)/9.81 s (your own body, 600 J: 1.29 s); half the energy counts on another's body."
    ),
    "constructor": (
        "Constructor: a hardwood beam comes up out of the ground at a spot you can see, D metres away, D*sqrt(2m/(10E)) s "
        "later with m your own mass (3.5 m, 600 J: 0.55 s), and grows to 2 m, hitting what is there with up to 10E joules. "
        "Until it appears you do nothing else. You can break it off, which loses the energy."
    ),
}


def is_enemy(registrar, who: str) -> bool:
    """Whether `who` is a minimal enemy (object type `enemy`).

    Components
    ----------
    - how: How is a character without a personality told from a god?
    """
    return character._object_type(registrar, who) == ENEMY_TYPE


def energy(registrar, who: str, now: float) -> tuple[float, float] | None:
    """`who`'s (store, binding) in joules at `now`; None if none is recorded.

    Linear between two recorded rows, as `character_energy` is defined;
    past the last one, that one.

    Components
    ----------
    - how: How much energy is left at a moment between two recorded ones?
    """
    rows = sorted(
        ((float(r.get("time") or 0.0), float(r.get("store") or 0.0), float(r.get("binding") or 0.0))
         for r in character._rows(registrar, "character_energy", who, current=False)),
    )
    if not rows:
        return None
    before = [r for r in rows if r[0] <= now]
    after = [r for r in rows if r[0] > now]
    if not before or not after:
        return (before[-1] if before else after[0])[1:]
    a, b = before[-1], after[0]
    f = (now - a[0]) / (b[0] - a[0])
    return a[1] + f * (b[1] - a[1]), a[2] + f * (b[2] - a[2])


def _masses(registrar) -> dict[str, float]:
    """Recorded mass, in kg, per alias.

    Components
    ----------
    - how: How is a fighter told what there is to swing or throw?
    """
    return {r["alias"]: float(r["value"]) for r in character._rows(registrar, "mass") if r.get("value") is not None}


def _body_lines(registrar, who: str, now: float) -> list[str]:
    """`who`'s body, energy, magic and what it holds, a line each.

    Components
    ----------
    - how: How is a fighter told what it can do?
    """
    masses, balls = _masses(registrar), _own_balls(registrar, who)
    lines = [f"Your body: {masses.get(who, BODY_KG):g} kg."]
    if (left := energy(registrar, who, now)) is not None:
        lines[0] += (
            f" Your store holds {left[0]:.0f} J, which every action is paid from (it refills at {POWER_W:g} W). "
            f"You are beaten once your binding energy, now {left[1]:.0f} J, has been absorbed from hits."
        )
    held = [r for r in character._rows(registrar, "equipment") if who in str(r.get("equipped_to") or "").split()]
    strikes = []
    for row in sorted(held, key=lambda r: r["alias"]):
        if row["alias"] in balls:
            continue
        if row.get("distance") is None:
            strikes.append(f"{row['alias']} (to guard with)")
        elif row["alias"] != "unarmed":
            strikes.append(f"{row['alias']} (reach {float(row['distance']):g} m, {ARM_KG + masses.get(row['alias'], 0.0):g} kg with your arm)")
    lines.append(
        f"You hold: {', '.join(strikes)}." if strikes
        else f"You hold nothing: a bare strike reaches {BARE_REACH_M:g} m and moves about 4 kg."
    )
    if balls:
        lines.append(f"Your weapon, moved by your magic alone: {' and '.join(balls)}.")
    lines.append(
        "A strike of m kg and energy E lands after reach*sqrt(2m/E) s. A step of energy E adds sqrt(2E/m) m/s to your body."
    )
    magic = next((str(r.get("value")) for r in character._rows(registrar, "magic_archetype", who)), None)
    if magic:
        said = next((str(r.get("value")) for r in character._rows(registrar, "description", magic)), magic)
        lines.append("Your magic. " + MAGIC.get(magic.rsplit("_archetype_", 1)[-1], said))
    return lines


def _gone(registrar) -> set[str]:
    """Things cleared from the world: their current `dimensions` row gives no size.

    Components
    ----------
    - how: How is a thing that was cleared away told from one still there?
    """
    return {r["alias"] for r in character._rows(registrar, "dimensions") if not any(axis in r for axis in ("x", "y", "z"))}


_BALL = re.compile(r"_ball_\d+$")


def _own_balls(registrar, who: str) -> list[str]:
    """The balls that are `who`'s weapon: entities named `<who>_ball_<n>` with a position.

    Components
    ----------
    - how: How is a fighter told what it can do?
    """
    return sorted(a for a in character._positions(registrar).keys() - _gone(registrar) if _BALL.sub("", a) == who and _BALL.search(a))


def _things(registrar, now: float, aliases: list[str]) -> list[str]:
    """A line per thing: its mass, material, where it is by `now` and how fast it moves.

    Components
    ----------
    - how: How is a fighter told what there is to swing or throw?
    """
    masses, positions, motion = _masses(registrar), character._positions(registrar), character._ground_motion(registrar, now)
    made = {r["alias"]: str(r.get("value")) for r in character._rows(registrar, "made_of")}
    lines = []
    for a in aliases:
        x, y, z = positions[a]
        vx, vy, elapsed = motion.get(a, (0.0, 0.0, 0.0))
        lines.append(
            f"- {a}: {masses.get(a, 1.0):g} kg{' of ' + made[a] if a in made else ''}, at x {x + vx * elapsed:.2f}, "
            f"y {y + vy * elapsed:.2f}, z {z:.2f}" + (f", moving at {math.hypot(vx, vy):.1f} m/s" if a in motion else "")
        )
    return lines


def _stopping(registrar, who: str, now: float, aliases: list[str]) -> list[str]:
    """After each of `who`'s balls: what stopping it costs, what is missing now and when the store has that.

    Plain numbers, no advice. A mover's energy counts ten times, so a stop
    costs a tenth of the ball's energy of motion.

    Components
    ----------
    - how: How is a fighter told what stopping a flying ball takes?
    """
    masses, motion, left = _masses(registrar), character._ground_motion(registrar, now), energy(registrar, who, now)
    notes = []
    for a in aliases:
        vx, vy, _ = motion.get(a, (0.0, 0.0, 0.0))
        cost = masses.get(a, 1.0) * (vx * vx + vy * vy) / 20
        note = f"; stopping it takes {cost:.0f} J" if cost >= 0.5 else ""
        if note and left is not None and cost > left[0]:
            short = cost - left[0]
            note += (
                f", {short:.0f} J more than your store holds now. Energy put in already slows it for good, "
                f"and your store regains {short:.0f} J in {short / POWER_W:.2f} s"
            )
        notes.append(note)
    return notes


def under_way(registrar, who: str, now: float) -> list[tuple[str, float, str, bool]]:
    """The events now running that involve `who`: (alias, start, description, its own?).

    Only events naming `who` as involved count, so a charge that doesn't
    show, recorded on its caster alone, stays hidden. An event is `who`'s
    own when its alias starts with `who`'s.

    Components
    ----------
    - how: How does a fighter see a blow coming?
    """
    running = character._event_ends(registrar)
    states = {r["alias"]: r.get("value") for r in character._rows(registrar, "event_state")}
    said = {r["alias"]: r.get("value") for r in character._rows(registrar, "description")}
    involved = {r["alias"] for r in character._rows(registrar, "involved_entity", current=False) if r.get("value") == who}
    return sorted(
        ((e, running[e][0], character._undrawn(str(said.get(e) or e)), e.startswith(f"{who}_"))
         for e in involved
         if "_check_in_" not in e and e in running and running[e][0] <= now < running[e][1]
         and states.get(e) not in character._TERMINAL_STATES),
        key=lambda x: x[1],
    )


def _loose_things(registrar, here: tuple, positions: dict) -> list[str]:
    """The nearest things with a mass that nobody holds, still there; a fighter's own ball isn't loose.

    Components
    ----------
    - how: How is a fighter told what there is to swing or throw?
    """
    masses, types = _masses(registrar), {r["alias"]: r.get("type") for r in character._rows(registrar, "object")}
    held = {r["alias"] for r in character._rows(registrar, "equipment") if str(r.get("equipped_to") or "").strip()}
    gone = _gone(registrar)
    near = sorted(
        (math.dist(here, positions[a]), a) for a in masses
        if a in positions and a not in held and a not in gone and types.get(a) not in character._CHARACTER_TYPES
        and not (_BALL.search(a) and _BALL.sub("", a) in types)
    )
    return [a for d, a in near[:LOOSE_SHOWN] if d <= LOOSE_RANGE_M]


def _changed_course(registrar, who: str, within) -> bool:
    """Whether a row of `who`'s `within` the time puts it off the course its earlier rows gave it.

    Components
    ----------
    - how: When does an enemy get to act?
    """
    def timed(kind: str) -> list[tuple[float, tuple[float, ...]]]:
        return sorted(
            (float(r["time"]), tuple(float(r.get(axis) or 0.0) for axis in "xyz"))
            for r in character._rows(registrar, kind, who, current=False) if r.get("time") is not None
        )

    places, speeds = timed("position"), timed("velocity")
    still = (0.0, 0.0, 0.0)
    for i, (t, v) in enumerate(speeds):
        if within(t) and math.dist(v, speeds[i - 1][1] if i else still) > COURSE_TOLERANCE:
            return True
    for i, (t, place) in enumerate(places):
        if not within(t):
            continue
        if not i:
            return True
        start, before = places[i - 1]
        v = next((v for at, v in reversed(speeds) if at <= start), still)
        # A change of velocity in between is caught above; here the straight course from the last place.
        if math.dist(place[:2], [before[k] + v[k] * (t - start) for k in (0, 1)]) > COURSE_TOLERANCE:
            return True
    return False


def led_shot(
    start: tuple, mass: float, joules: float, target: tuple, velocity: tuple,
) -> tuple[float, tuple[float, float]] | None:
    """How long a push of `joules` from rest takes to meet a target that keeps its velocity, and where; None if it never does.

    The push covers D metres in D*sqrt(2m/(10E)) s, so it is as fast on
    average as a steady 1/sqrt(2m/(10E)): the meeting is where a circle
    growing at that rate reaches the target.

    Components
    ----------
    - how: How is a fighter told how long its shots take?
    """
    if joules <= 0:
        return None
    pace = 10 * joules / (2 * mass)
    dx, dy, (vx, vy) = target[0] - start[0], target[1] - start[1], velocity[:2]
    a, b, c = pace - vx * vx - vy * vy, dx * vx + dy * vy, dx * dx + dy * dy
    if a <= 0:
        return None
    t = (b + math.sqrt(b * b + a * c)) / a
    return t, (target[0] + vx * t, target[1] + vy * t)


def _foes(registrar, who: str, now: float) -> dict[str, tuple[tuple[float, float], tuple[float, float]]]:
    """Where each character `who` sees and fights is by `now`, and its velocity; those sitting out aside.

    Components
    ----------
    - how: How is a fighter told how long its shots take?
    """
    positions, motion = character._positions(registrar), character._ground_motion(registrar, now)
    aside = character.sitting_out(registrar)
    foes = {}
    for a in character._in_sight(registrar, who, positions):
        if a in aside or is_enemy(registrar, a):
            continue
        vx, vy, elapsed = motion.get(a, (0.0, 0.0, 0.0))
        foes[a] = ((positions[a][0] + vx * elapsed, positions[a][1] + vy * elapsed), (vx, vy))
    return foes


def _shot_lines(registrar, who: str, now: float, balls: list[str]) -> list[str]:
    """Per ball and foe, when and where a new push would meet it, with all the store holds and with half.

    Plain numbers, no advice; the stop is paid for first.

    Components
    ----------
    - how: How is a fighter told how long its shots take?
    """
    left = energy(registrar, who, now)
    if left is None:
        return []
    masses, positions, motion = _masses(registrar), character._positions(registrar), character._ground_motion(registrar, now)
    lines = []
    for ball in balls:
        vx, vy, elapsed = motion.get(ball, (0.0, 0.0, 0.0))
        here, mass = (positions[ball][0] + vx * elapsed, positions[ball][1] + vy * elapsed), masses.get(ball, 1.0)
        stop = mass * (vx * vx + vy * vy) / 20
        for foe, (place, velocity) in _foes(registrar, who, now).items():
            told = []
            for total in (left[0], left[0] / 2):
                if total - stop >= 1 and (shot := led_shot(here, mass, total - stop, place, velocity)):
                    t, (x, y) = shot
                    told.append(f"{total:.0f} J, stop included, get there in {t:.2f} s, at ({x:.2f}, {y:.2f}), with {10 * (total - stop):.0f} J")
            if told:
                lines.append(f"- {ball} to {foe}, led for their present course: {'; '.join(told)}")
    return lines


def _last_outcomes(registrar, who: str, now: float) -> list[str]:
    """What came of `who`'s last few choices, oldest first.

    Components
    ----------
    - how: How does a fighter know what its last actions did?
    """
    ends = character._event_ends(registrar)
    said = sorted(
        (ends[r["alias"]][1], str(r["value"]).strip()) for r in character._rows(registrar, "outcome")
        if r["alias"].startswith(f"{who}_check_in_") and r.get("value") and r["alias"] in ends and ends[r["alias"]][1] < now
    )
    return [f"- {text}" for _, text in said[-OUTCOMES_SHOWN:]]


def seen_news(registrar, who: str, within) -> list[str]:
    """What `who` sees that is new: somebody it fights moved, or started something at it.

    `within` says whether a time is after its last choice and by now.
    Going on along the same course, however often it is recorded, isn't moving.
    Other enemies' moves don't count, or a group would keep waking itself.

    Components
    ----------
    - how: When does an enemy get to act?
    """
    foes = {a for a in character._in_sight(registrar, who, character._positions(registrar)) if not is_enemy(registrar, a)}
    moved = {a for a in foes if _changed_course(registrar, a, within)}
    ends = character._event_ends(registrar)
    states = {r["alias"]: r.get("value") for r in character._rows(registrar, "event_state")}
    involved = {r["alias"] for r in character._rows(registrar, "involved_entity", current=False) if r.get("value") == who}
    begun = [
        e for e in sorted(involved)
        if "_check_in_" not in e and not e.startswith(f"{who}_") and states.get(e) != "interrupted"
        and e in ends and within(ends[e][0])
    ]
    return [f"{a} moved" for a in sorted(moved)] + [f"{e} began" for e in begun]


def _done_in(left: float, foes: dict) -> str:
    """When something under way is done, and where each foe on a steady course is by then.

    Components
    ----------
    - how: How is a fighter told how long its shots take?
    """
    then = " and ".join(f"{a} is then at ({x + vx * left:.2f}, {y + vy * left:.2f})" for a, ((x, y), (vx, vy)) in foes.items())
    return f" Done in {left:.2f} s" + (f"; on their present course {then}." if then else ".")


def enemy_prompt(registrar, who: str, alias: str, now: float) -> str:
    """The whole prompt for enemy `who` at check-in `alias`: no persona, story, speech or gods.

    Components
    ----------
    - how: How is an enemy asked for its one action?
    """
    positions = character._positions(registrar)
    here = positions.get(who)
    lines = [f"World time now: {now:g} s."]
    if here is not None:
        lines.append(f"You are at x {here[0]:g}, y {here[1]:g}, z {here[2]:g} (metres).")
    moment = next((str(r.get("value")) for r in character._rows(registrar, "description", alias)), "")
    if moment and "takes in the surroundings and may act" not in moment:
        lines.append(f"This moment: {character._undrawn(moment.strip())}")
    foes = _foes(registrar, who, now)
    seen = character._seen_lines(registrar, who, now, positions)
    for foe, (_, (vx, vy)) in foes.items():
        if vx or vy:
            seen = [line + f", velocity ({vx:.2f}, {vy:.2f}) m/s" if line.startswith(f"- {foe}:") else line for line in seen]
    lines.append("In sight:\n" + ("\n".join(seen) or "- nobody"))
    if balls := _own_balls(registrar, who):
        told = zip(_things(registrar, now, balls), _stopping(registrar, who, now, balls))
        lines.append("Your balls:\n" + "\n".join(line + note for line, note in told))
        if shots := _shot_lines(registrar, who, now, balls):
            lines.append("What a new push would take now:\n" + "\n".join(shots))
    running = under_way(registrar, who, now)
    ends = character._event_ends(registrar)
    for own, title in ((False, "Under way, involving you"), (True, "What you are still doing")):
        if told := [
            f"- since t {start:g} s: {text}" + (_done_in(ends[e][1] - now, foes) if own else "")
            for e, start, text, mine in running if mine == own
        ]:
            lines.append(f"{title}:\n" + "\n".join(told))
    if did := _last_outcomes(registrar, who, now):
        lines.append("What came of your last actions:\n" + "\n".join(did))
    if felt := character._contact_lines(registrar, who, now):
        lines.append("Last contact:\n" + felt[-1])
    if here is not None and (loose := _loose_things(registrar, here, positions)):
        lines.append("Loose things in sight:\n" + "\n".join(_things(registrar, now, loose)))
    others = sorted(r["alias"] for r in character._rows(registrar, "object")
                    if r.get("type") == ENEMY_TYPE and r["alias"] != who)
    side = f" {' and '.join(others)} {'is' if len(others) == 1 else 'are'} on your side." if others else ""
    return (
        f"You are {who}, a fighter. The player character is in front of you and is an enemy.{side}\n\n"
        + "\n".join(_body_lines(registrar, who, now)) + "\n\nWhat you perceive:\n" + "\n".join(lines) + "\n\n"
        "Fight to win: aim where it will tell, and if what you tried did nothing, try something else. "
        "Others' choices for this same instant are not visible to you yet.\n\n"
        "Answer with one action and nothing else, in one to three short sentences: what you do, at whom or to what spot "
        "(x, y), and how many joules it spends, no more than your store holds. Pushing several things at the same moment is one action: "
        "say where each goes and give each its own joules. Guarding, dodging, stepping and waiting are "
        "actions too; waiting spends nothing. You don't speak. You will be asked again when something you see changes, when "
        "you are hit, and when your action ends. To act again sooner with nothing new, end with a line "
        f"'continue: {who} in <seconds> s'."
    )
