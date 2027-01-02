"""Fit the maximum spend rate S, the power that can go into motion, to the reference data.

At constant S from rest: m v^3 = 3 S D and T^3 = 9 m D^2 / (8 S), so a strike gives S from its final speed
or from its duration. A sprint spends at S until the 600 J store is empty, then at 900 W.
Values: docs/research/data/*.yaml. Starred inputs are assumed: no source measured the distance a strike travels,
nor a kick's moving mass. Run: python docs/combat/spend_rate_fit.py
"""
import numpy as np

P, E, M = 900.0, 600.0, 75.0
PUNCH, KICK = 0.6, 1.0  # m*, as in plots/movement_pairplot.py
SPEED = [  # name, kg, m/s, m
    ("untrained punch", 1.3, 5.0, PUNCH), ("trained martial artist, punch", 2.6, 6.7, PUNCH),
    ("Olympic straight punch", 2.9, 9.14, PUNCH), ("maximal punch, pooled (mass*)", 2.9, 9.26, PUNCH),
    ("Olympic hook (mass*)", 2.9, 11.0, PUNCH), ("bag punch", 4.1, 11.5, PUNCH),
    ("side kick (mass*)", 3.5, 5.65, KICK), ("roundhouse on a board (mass*)", 3.5, 10.61, KICK),
    ("turning kick, toe (mass*)", 3.5, 13.4, KICK), ("fastest roundhouse (mass*)", 3.5, 18.3, KICK)]
TIME = [  # name, kg, s, m
    ("single maximal cross", 2.9, 0.223, PUNCH), ("karate reverse punch", 2.9, 0.26, PUNCH),
    ("straight punch, review", 2.9, 0.357, PUNCH), ("roundhouse, short", 3.5, 0.261, KICK), ("roundhouse, normal", 3.5, 0.306, KICK)]
SPRINT = [  # name, m, s
    ("PE students", 10, 1.75), ("rugby league", 10, 1.84), ("national-team soccer", 10, 2.01),
    ("Bolt less reaction", 10, 1.744), ("Bolt less reaction", 20, 2.734)]
DIRECT = [  # name, W at 75 kg where given per kg
    ("sprint Pmax, one athlete", 16.1 * M), ("sprint Pmax, elite", 27.4 * M), ("sprint Pmax, Bolt", 30 * M), ("track cyclist Pmax", 1600),
    ("jump 40 cm, peak", 3800), ("single movement, ceiling", 4500)]


def sprint(S, D):
    """Time to cover D: at S while the store lasts, then at P."""
    c = (2 / 3) * np.sqrt(2 / M)
    ts = E / (S - P) if S > P else np.inf
    T = (9 * M * D * D / (8 * S)) ** (1 / 3)
    if T <= ts:
        return T
    K = S * ts
    return ts + ((K**1.5 + P / c * (D - c / S * K**1.5)) ** (2 / 3) - K) / P


def center(w):
    """Geometric mean and the one-sd factor about it."""
    w = np.log(w)
    return np.exp(w.mean()), np.exp(w.std(ddof=1))


if __name__ == "__main__":
    by_v = [m * v**3 / (3 * D) for _, m, v, D in SPEED]
    by_t = [9 * m * D * D / (8 * T**3) for _, m, T, D in TIME]
    for title, rows, W in (("from final speed", SPEED, by_v), ("from duration", TIME, by_t)):
        print(title, "| geometric mean %.0f W, x/÷ %.1f | median %.0f W" % (*center(W), np.median(W)))
        for r, w in zip(rows, W):
            print(f"  {r[0]:32s}{w:6.0f} W")
    print("direct | geometric mean %.0f W" % center([w for _, w in DIRECT])[0], [(n, round(w)) for n, w in DIRECT])
    grid = np.geomspace(901, 1e5, 4000)
    err = [np.sqrt(np.mean([np.log(sprint(S, D) / T) ** 2 for _, D, T in SPRINT])) for S in grid]
    print("sprint best %.0f W, rms %.1f%%" % (grid[np.argmin(err)], 100 * min(err)))
    for S in (900, 1000, 1250, 1500, 2000, 3000, 1e6):
        row = [(9 * m * D * D / (8 * S)) ** (1 / 3) for m, D in ((2.9, PUNCH), (4, 1), (5.58, 1.035))]
        print(f"S {S:7.0f}: sprint 10 m {sprint(S, 10):.2f} 20 m {sprint(S, 20):.2f} (rms {100*np.sqrt(np.mean([np.log(sprint(S,D)/T)**2 for _,D,T in SPRINT])):.1f}%)"
              f" | punch {row[0]:.3f} s {S*row[0]:.0f} J, game bare {row[1]:.3f} s {S*row[1]:.0f} J, cane {row[2]:.3f} s {S*row[2]:.0f} J")
    for d in (0.5, 0.7):
        print("punch travel", d, "m:", round(2.9 * 9.14**3 / (3 * d)), "W (Olympic straight)")
