"""Model-only mass/length/time row: constant-force predictions at E = 200 J and 1000 J.

steps:   m = 85 kg, L = 0.8 m, each step adds E; step k starts at v_k = sqrt(2kE/m),
         lasts T_k = 2L / (v_k + v_{k+1}); k = 0 (from rest) .. 5.
strikes: from rest, m = 4 kg, L = 0.7 m (punch) / 1.0 m (kick), T = 2L / sqrt(2E/m).
"""
import math, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
ENERGIES = {200: "#2b6cb0", 1000: "#c05621"}
PAIRS = [("mass", "length"), ("mass", "time"), ("length", "time")]
UNIT = dict(mass="kg", length="m", time="s")

def model(E):
    m, L = 85, 0.8
    steps = []
    for k in range(6):
        v0, v1 = math.sqrt(2 * k * E / m), math.sqrt(2 * (k + 1) * E / m)
        steps.append((k, dict(mass=m, length=L, time=2 * L / (v0 + v1))))
    strikes = {s: dict(mass=4, length=Ls, time=2 * Ls / math.sqrt(2 * E / 4)) for s, Ls in (("punch", .7), ("kick", 1.0))}
    return steps, strikes

fig, axs = plt.subplots(1, 3, figsize=(12, 3.8), dpi=150)
for E, c in ENERGIES.items():
    steps, strikes = model(E)
    print(f"E = {E} J: steps " + ", ".join(f"k{k} {d['time']:.3f}s" for k, d in steps)
          + f"; punch {strikes['punch']['time']:.3f}s, kick {strikes['kick']['time']:.3f}s")
    for ax, (xd, yd) in zip(axs, PAIRS):
        for k, d in steps:
            ax.plot(d[xd], d[yd], "^", ms=10, mfc="none", mec=c, mew=1.1, label=f"step, {E} J" if k == 0 else None)
            if yd == "time":
                ax.annotate(str(k), (d[xd], d[yd]), xytext=(6 if E == 200 else -10, 0), textcoords="offset points",
                            fontsize=7, color=c, va="center")
        for s, mk in (("punch", "o"), ("kick", "s")):
            d = strikes[s]
            ax.plot(d[xd], d[yd], mk, ms=10, mfc="none", mec=c, mew=1.2, label=f"{s}, {E} J")
for ax, (xd, yd) in zip(axs, PAIRS):
    if xd == "mass":
        ax.set_xscale("log"); ax.set_xlim(3, 120)
        ax.set_xticks([4, 10, 20, 50, 85]); ax.set_xticklabels(["4", "10", "20", "50", "85"])
        ax.xaxis.set_minor_formatter(plt.NullFormatter())
    ax.set_xlabel(f"{xd} ({UNIT[xd]})"); ax.set_ylabel(f"{yd} ({UNIT[yd]})")
    if yd == "time": ax.set_ylim(bottom=0)
    for sp in ("top", "right"): ax.spines[sp].set_visible(False)
h, l = axs[0].get_legend_handles_labels()
fig.legend(h, l, loc="center right", fontsize=8, frameon=False)
fig.suptitle("Constant-force model: steps 0.8 m, 85 kg, +E each (label = steps already taken); "
             "strikes 4 kg from rest", fontsize=9)
fig.tight_layout(rect=(0, 0, .87, 1)); fig.savefig("docs/combat/plots/mlt_row_model.png")
