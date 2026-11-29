"""Mass/length/time pair row: observed gaits + strikes vs constant-force model points.

Observed gaits: docs/research/gait_step_parameters.md summary table (abstract-level).
Observed strikes: movement_pairplot.DATA (docs/research B1-B3).
Model (hollow, constant force over the stroke):
  steps:   m = 85 kg, L = 0.8 m, each step adds E = 200 J; step k starts at
           v_k = sqrt(2kE/m) and lasts T_k = 2L / (v_k + v_{k+1}).
  strikes: from rest, m = 4 kg, E = 200 J, L = 0.7 m (punch) / 1.0 m (kick); T = 2L/v.
"""
import math, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
OBS = {  # (median, lo, hi); None range = not reported
    "walk":      dict(mass=(84, 78, 90), length=(0.68, .59, .77), time=(0.51, None, None)),
    "fast walk": dict(mass=(84, 78, 90), length=(0.81, .69, .93), time=(0.47, None, None)),
    "jog":       dict(mass=(84, 78, 90), length=(1.04, None, None), time=(0.375, None, None)),
    "run":       dict(mass=(84, 78, 90), length=(1.32, 1.25, 1.40), time=(0.375, None, None)),
    "sprint":    dict(mass=(75, 65, 92), length=(2.05, 1.8, 2.3), time=(0.22, None, None)),
    "punch":     dict(mass=(2.9, 1.3, 4.1), length=(0.6, .5, .7), time=(0.36, .22, .41)),
    "kick":      dict(mass=(3.5, 3.0, 5.0), length=(1.0, .8, 1.2), time=(0.31, .26, .35)),
}
COL = {"walk": "#9ae6b4", "fast walk": "#48bb78", "jog": "#2f855a", "run": "#22543d",
       "sprint": "#805ad5", "punch": "#2b6cb0", "kick": "#c05621"}
MK = {"walk": "^", "fast walk": "^", "jog": "^", "run": "^", "sprint": "D", "punch": "o", "kick": "s"}
# model points
m, L, E = 85, 0.8, 200
STEPS = []
for k in range(6):
    v0, v1 = math.sqrt(2 * k * E / m), math.sqrt(2 * (k + 1) * E / m)
    STEPS.append((k, v0, dict(mass=m, length=L, time=2 * L / (v0 + v1))))
STRIKES = {s: dict(mass=4, length=Ls, time=2 * Ls / math.sqrt(2 * E / 4)) for s, Ls in (("punch", .7), ("kick", 1.0))}
for k, v0, d in STEPS: print(f"step {k}: v0 = {v0:.2f} m/s, T = {d['time']:.3f} s")
for s, d in STRIKES.items(): print(f"{s}: T = {d['time']:.3f} s")

PAIRS = [("mass", "length"), ("mass", "time"), ("length", "time")]
UNIT = dict(mass="kg", length="m", time="s")
fig, axs = plt.subplots(1, 3, figsize=(12, 3.8), dpi=150)
for ax, (xd, yd) in zip(axs, PAIRS):
    for mv, d in OBS.items():
        (xm, xl, xh), (ym, yl, yh) = d[xd], d[yd]
        ax.errorbar(xm, ym, xerr=None if xl is None else [[xm - xl], [xh - xm]],
                    yerr=None if yl is None else [[ym - yl], [yh - ym]],
                    fmt=MK[mv], color=COL[mv], ms=6, capsize=2, lw=1, label=mv)
    for k, v0, d in STEPS:
        ax.plot(d[xd], d[yd], "^", ms=10, mfc="none", mec="#555", mew=1.1,
                label="model step (k = 0…5)" if k == 0 else None)
        if xd != "mass" or yd == "time":
            ax.annotate(str(k), (d[xd], d[yd]), xytext=(6, 0), textcoords="offset points", fontsize=7, color="#555", va="center")
    for s, d in STRIKES.items():
        ax.plot(d[xd], d[yd], MK[s], ms=11, mfc="none", mec=COL[s], mew=1.3, label=f"model {s}")
    if xd == "mass": ax.set_xscale("log")
    ax.set_xlabel(f"{xd} ({UNIT[xd]})"); ax.set_ylabel(f"{yd} ({UNIT[yd]})")
    for sp in ("top", "right"): ax.spines[sp].set_visible(False)
h, l = axs[0].get_legend_handles_labels()
fig.legend(h, l, loc="center right", fontsize=8, frameon=False)
fig.suptitle("Observed (filled) vs constant-force model (hollow): steps 0.8 m, 85 kg, +200 J each "
             "(label = steps already taken); strikes 4 kg, 200 J from rest", fontsize=9)
fig.tight_layout(rect=(0, 0, .86, 1)); fig.savefig("docs/combat/plots/mlt_row.png")
