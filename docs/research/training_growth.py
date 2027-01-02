"""The growth model of training_growth.md: prints its tables and draws training_growth.png.

Run from anywhere: uv run --no-project --with numpy --with matplotlib python docs/research/training_growth.py
"""
import math
from pathlib import Path
from typing import NamedTuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

MONTH, YEAR = 30.4, 365.25  # days


class Ability(NamedTuple):
    """One growth curve: untrained value, a professional's value, and how form and its loss are paced."""
    name: str
    unit: str
    untrained: float
    professional: float
    form_hours: float  # effective hard hours that close 63% of the gap in form
    form_half_life: float  # days without training that halve form
    magic_power: float  # the value goes as M**magic_power


ABILITIES = {
    "refill": Ability("Refilling power P", "W", 550, 900, 5, 2 * MONTH, 1),
    "store": Ability("Energy cap E", "J", 370, 600, 5, 6 * MONTH, 1),
    "spend": Ability("Spending power S", "W", 4500, 7400, 5, 6 * MONTH, 1),
    "binding": Ability("Durability H", "J", 1150, 1500, 12, 12 * MONTH, 1),
    "reaction": Ability("Reaction time t", "s", 0.25, 0.20, 5, 12 * MONTH, -0.5),
    "dexterity": Ability("Dexterity w", "x", 0.5, 1.0, 5, 9 * MONTH, 0),
}
PROFESSIONAL_AT = 0.75  # how far along the curve today's "professional" defaults sit
FORM_SHARE = 0.5
FOUNDATION_HOURS, FOUNDATION_HALF_LIFE = 300.0, 15 * YEAR
FATIGUE_HOURS, FATIGUE_DAYS, FATIGUE_COST = 0.5, 2.0, 0.3
DEPTH_HOURS, DEPTH_SLOWDOWN = 190.0, 2.0

# How much of a session's dose reaches each ability; what is left out is 0.
KINDS = {
    "endurance": {"refill": 1.0, "store": 0.2, "binding": 0.3},
    "strength": {"refill": 0.1, "store": 1.0, "spend": 0.5, "binding": 0.5},
    "explosive": {"refill": 0.1, "store": 0.5, "spend": 1.0, "binding": 0.5, "reaction": 0.1, "dexterity": 0.1},
    "sparring": {"refill": 0.4, "store": 0.3, "spend": 0.3, "binding": 0.5, "reaction": 1.0, "dexterity": 1.0},
    "magic": {"depth": 1.0},
}


class Body:
    """Form and foundation (0 to 1) per ability, one fatigue (0 to 1), one magical depth (tenfolds)."""

    def __init__(self):
        self.form = dict.fromkeys(ABILITIES, 0.0)
        self.foundation = dict.fromkeys(ABILITIES, 0.0)
        self.fatigue = self.depth = 0.0

    def rest(self, days):
        for key, a in ABILITIES.items():
            self.form[key] *= 0.5 ** (days / a.form_half_life)
            self.foundation[key] *= 0.5 ** (days / FOUNDATION_HALF_LIFE)
        self.fatigue *= math.exp(-days / FATIGUE_DAYS)

    def train(self, kind, load, gifted=False):
        """A session of `load` hard hours: hours x effort out of 10 / 10."""
        spent = 1 - math.exp(-load / FATIGUE_HOURS)
        dose = (1 - self.fatigue) * FATIGUE_HOURS * spent
        for key, share in KINDS[kind].items():
            if key == "depth":
                if gifted:
                    k = DEPTH_SLOWDOWN
                    self.depth = math.log(k**self.depth + dose * share * math.log(k) / DEPTH_HOURS, k)
                continue
            self.form[key] += (1 - self.form[key]) * (1 - math.exp(-dose * share / ABILITIES[key].form_hours))
            self.foundation[key] += (1 - self.foundation[key]) * (1 - math.exp(-dose * share / FOUNDATION_HOURS))
        self.fatigue += (1 - self.fatigue) * spent

    def value(self, key):
        """The rested value."""
        a = ABILITIES[key]
        g = FORM_SHARE * self.form[key] + (1 - FORM_SHARE) * self.foundation[key]
        return a.untrained * (a.professional / a.untrained) ** (g / PROFESSIONAL_AT) * 10 ** (self.depth * a.magic_power)

    def now(self, key):
        """The value as tired as the body is: fatigue costs the three energies and powers of a fight."""
        tired = key in ("refill", "store", "spend")
        return self.value(key) * (1 - FATIGUE_COST * self.fatigue * tired)


def ceiling(a):
    return a.untrained * (a.professional / a.untrained) ** (1 / PROFESSIONAL_AT)


def live(body, week, days, gifted=False, each_day=None):
    """`week` is {weekday: (kind, load)}; each day's session comes first, then a day's rest."""
    for day in range(round(days)):
        if day % 7 in week:
            body.train(*week[day % 7], gifted=gifted)
        body.rest(1)
        if each_day:
            each_day(body)
    return body


def change(body, key):
    return 100 * (body.value(key) / ABILITIES[key].untrained - 1)


ALL_ROUND = {0: ("endurance", 0.7), 2: ("strength", 0.7), 4: ("explosive", 0.7), 5: ("sparring", 0.7)}
CASTER = ALL_ROUND | {1: ("magic", 0.7), 3: ("magic", 0.7), 6: ("magic", 0.7)}
SPANS = (("1 month", MONTH), ("1 year", YEAR), ("10 years", 10 * YEAR))


def show(title, week, gifted):
    print(f"\n{title}")
    bodies = [Body()] + [live(Body(), week, d, gifted) for _, d in SPANS]
    print("| Quantity | Untrained | " + " | ".join(n for n, _ in SPANS) + " | Human ceiling |")
    for key, a in ABILITIES.items():
        digits = 3 if a.unit == "s" else 2 if a.unit == "x" else 0
        cells = [f"{b.value(key):,.{digits}f}" for b in bodies] + [f"{ceiling(a):,.{digits}f}"]
        print(f"| {a.name} ({a.unit}) | " + " | ".join(cells) + " |")
    print("M:", [round(10**b.depth, 2) for b in bodies], "depth:", [round(b.depth, 2) for b in bodies])
    return bodies


def checks():
    """The model beside the studies it was set against."""
    def three(kind, load=0.7):
        return {0: (kind, load), 2: (kind, load), 4: (kind, load)}

    print("\nChecks, % change from untrained unless said otherwise")
    for weeks in (4, 6, 8):
        print(f"endurance 3/week, {weeks} weeks: P {change(live(Body(), three('endurance'), 7 * weeks), 'refill'):.0f}%, "
              f"E {change(live(Body(), three('endurance'), 7 * weeks), 'store'):.0f}%")
        b = live(Body(), three("strength"), 7 * weeks)
        print(f"strength 3/week, {weeks} weeks: E {change(b, 'store'):.0f}%, P {change(b, 'refill'):.0f}%")
    for years in (1, 2, 6):
        print(f"strength 1/week (0.35), {years} y: E {change(live(Body(), {0: ('strength', 0.35)}, years * YEAR), 'store'):.0f}%")
    b = live(Body(), three("endurance"), 3 * YEAR)
    top = b.value("refill")
    for days in (21, 35, 28):
        b.rest(days)
        print(f"P after {days} more days off: {100 * (b.value('refill') / top - 1):.0f}% from the trained value")
    b = live(Body(), three("strength"), 16 * 7)
    top = b.value("store")
    for name, week in (("no training", {}), ("one session a week", {0: ("strength", 0.7)})):
        c = Body()
        c.form, c.foundation = dict(b.form), dict(b.foundation)
        print(f"32 weeks of {name} after 16 of three: E {100 * (live(c, week, 32 * 7).value('store') / top - 1):+.0f}%")
    b = live(Body(), ALL_ROUND, YEAR - 1)  # ends on the morning after a rest day
    b.rest(7)
    b.train("strength", 0.7)
    print("E after a hard hour, as a share of the rested value:", end=" ")
    for days in (0, 1, 1, 1):
        b.rest(days)
        print(f"{100 * b.now('store') / b.value('store'):.0f}%", end=" ")
    print("(at once, then 1, 2 and 3 days later)")
    week = live(Body(), CASTER, 10 * YEAR, True).depth
    yearly = DEPTH_HOURS * (DEPTH_SLOWDOWN**week - 1) / math.log(DEPTH_SLOWDOWN) / 10
    for m in (1, 2, 3):
        print(f"M = {10**m}: {DEPTH_HOURS * (DEPTH_SLOWDOWN**m - 1) / math.log(DEPTH_SLOWDOWN):.0f} effective hours of magic, "
              f"{DEPTH_HOURS * (DEPTH_SLOWDOWN**m - 1) / math.log(DEPTH_SLOWDOWN) / yearly:.0f} years of the magical week")
    print("Weekly dose by sessions of 0.7 hard hours:")
    for n in (1, 2, 3, 5, 7, 14):
        f = total = 0.0
        for _ in range(60 * n):
            f *= math.exp(-7 / n / FATIGUE_DAYS)
            dose = (1 - f) * FATIGUE_HOURS * (1 - math.exp(-0.7 / FATIGUE_HOURS))
            total, f = dose * n, 1 - (1 - f) * math.exp(-0.7 / FATIGUE_HOURS)
        print(f"  {n:2d}/week: {total:.2f} effective hard hours; fatigue after a session {f:.2f}")


def chart(path):
    """Energy cap over ten years for three people. Simulated, not measured."""
    lines = {"gifted": [], "steady": [], "break": []}
    live(Body(), CASTER, 10 * YEAR, True, lambda b: lines["gifted"].append(b.value("store")))
    live(Body(), ALL_ROUND, 10 * YEAR, False, lambda b: lines["steady"].append(b.value("store")))
    b = Body()
    for week, years in ((ALL_ROUND, 3), ({}, 2), (ALL_ROUND, 5)):
        live(b, week, years * YEAR, False, lambda b: lines["break"].append(b.value("store")))
    print("Break: after 3 y {:.0f} J, after 2 y off {:.0f} J, 3 months back {:.0f} J, a year back {:.0f} J; a beginner at 3 months {:.0f} J".format(
        *(lines["break"][round(y * YEAR) - 1] for y in (3, 5, 5.25, 6)), lines["steady"][round(0.25 * YEAR) - 1]))

    ink, muted, grid = "#0b0b0b", "#52514e", "#e1e0d9"
    fig, ax = plt.subplots(figsize=(8, 4.8), dpi=150, facecolor="#fcfcfb")
    ax.set_facecolor("#fcfcfb")
    store = ABILITIES["store"]
    for x, y, text in ((3, ceiling(store), f"human ceiling, {ceiling(store):.0f} J"),
                       (0.05, 6000, "the player's store in the bout of many, 6,000 J")):
        ax.axhline(y, color="#898781", lw=1, ls=(0, (4, 3)), zorder=1)
        ax.text(x, y * 1.04, text, color=muted, fontsize=8.5, va="bottom")
    for key, color, label in (("gifted", "#2a78d6", "Magical: the same week plus three magic sessions"),
                              ("steady", "#eb6834", "Human: four sessions a week"),
                              ("break", "#1baf7a", "Human who stops for two years")):
        y = np.array(lines[key])
        ax.plot(np.arange(1, len(y) + 1) / YEAR, y, color=color, lw=2, label=label)
    ax.text(3, 480, "stops", color=ink, fontsize=8.5, ha="right", va="center")
    ax.text(5.05, 385, "starts again", color=ink, fontsize=8.5, va="center")
    ax.set_yscale("log")
    ax.set_ylim(300, 9000)
    ax.set_xlim(0, 10)
    ax.set_yticks([300, 600, 1000, 2000, 4000, 8000], ["300", "600", "1,000", "2,000", "4,000", "8,000"])
    ax.minorticks_off()
    ax.set_xticks(range(0, 11, 2))
    ax.grid(axis="y", color=grid, lw=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#c3c2b7")
    ax.tick_params(colors=muted, length=0)
    ax.set_xlabel("Years of training, starting untrained", color=muted)
    ax.set_ylabel("Energy cap E (J, log scale)", color=muted)
    ax.set_title("Human growth levels off; magical growth keeps going, ever slower (model output)", color=ink, fontsize=11, loc="left")
    ax.legend(loc="upper left", bbox_to_anchor=(0, 0.83), frameon=False, fontsize=8, labelcolor=ink)
    fig.tight_layout()
    fig.savefig(path)


if __name__ == "__main__":
    show("Human, all-round week (endurance, strength, explosive, sparring; one hour each at effort 7)", ALL_ROUND, False)
    show("Magical character, the same plus three hours of magic at effort 7", CASTER, True)
    checks()
    chart(Path(__file__).with_suffix(".png"))
