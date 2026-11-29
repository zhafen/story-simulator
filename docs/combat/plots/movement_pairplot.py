"""Pair plot of observed scales (median, ~IQR/16-84 range) per movement type.

Strike values: docs/research (b1_b2, b3, aggregated_table). Walking, sprinting,
jumping: textbook biomechanics values (general knowledge, NOT from the research
reports; unverified). Definitions per movement:
  mass   = moving (effective) mass: measured effective limb mass for strikes, body mass otherwise
  length = fist/foot travel (strikes), step length (walk/sprint), CMJ jump height (jump)
  time   = start->contact (strikes), one step (walk/sprint), propulsive push-off (jump)
  energy = strike KE; body KE at walking/sprint speed; m*g*h for jump
  force  = peak impact force (strikes); peak vertical ground reaction force (others)
Each entry: (median, low, high).
"""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, NullFormatter, LogLocator
FMT = FuncFormatter(lambda v, _: f"{v:g}")
DATA = {
    "punch":  dict(mass=(2.9, 1.3, 4.1), length=(0.6, 0.5, 0.7), time=(0.36, 0.22, 0.41),
                   energy=(160, 96, 228), force=(3640, 2910, 4380)),
    "kick":   dict(mass=(3.5, 3.0, 5.0), length=(1.0, 0.8, 1.2), time=(0.31, 0.26, 0.35),
                   energy=(140, 35, 339), force=(1400, 1145, 7210)),
    "walk":   dict(mass=(75, 65, 90), length=(0.7, 0.6, 0.8), time=(0.55, 0.5, 0.6),
                   energy=(74, 54, 96), force=(850, 800, 900)),
    "sprint": dict(mass=(75, 65, 90), length=(2.0, 1.6, 2.4), time=(0.22, 0.20, 0.25),
                   energy=(3040, 1840, 4540), force=(2200, 1840, 2940)),
    "jump":   dict(mass=(75, 65, 90), length=(0.40, 0.30, 0.55), time=(0.30, 0.20, 0.40),
                   energy=(294, 221, 405), force=(1650, 1470, 1840)),
}
DIMS = [("mass", "kg"), ("length", "m"), ("time", "s"), ("energy", "J"), ("force", "N")]
COL = dict(punch="#2b6cb0", kick="#c05621", walk="#2f855a", sprint="#805ad5", jump="#b7791f")
MK = dict(punch="o", kick="s", walk="^", sprint="D", jump="v")
# Hollow markers: constant force from rest over the whole length L in time T
# (no separate stroke length), using observed median M, L, T:
#   a = 2L/T^2, F = 2ML/T^2, v_end = 2L/T, E = 2ML^2/T^2
PRED = {}
for mv, d in DATA.items():
    M, L, T = d["mass"][0], d["length"][0], d["time"][0]
    PRED[mv] = dict(mass=M, length=L, time=T, energy=2 * M * L**2 / T**2, force=2 * M * L / T**2)
    print(mv, {k: round(v, 1) for k, v in PRED[mv].items()})
k = len(DIMS)
fig, axs = plt.subplots(k, k, figsize=(11, 11), dpi=130)
for i, (yd, yu) in enumerate(DIMS):
    for j, (xd, xu) in enumerate(DIMS):
        ax = axs[i, j]
        if j >= i:
            ax.axis("off")
            if i == j: ax.text(.5, .5, f"{yd}\n({yu})", ha="center", va="center", fontsize=12, transform=ax.transAxes)
            continue
        for mv, d in DATA.items():
            (xm, xl, xh), (ym, yl, yh) = d[xd], d[yd]
            ax.errorbar(xm, ym, xerr=[[xm - xl], [xh - xm]], yerr=[[ym - yl], [yh - ym]],
                        fmt=MK[mv], color=COL[mv], ms=5, capsize=2, lw=1, label=mv)
            pm = PRED[mv]
            ax.plot(pm[xd], pm[yd], MK[mv], ms=9, mfc="none", mec=COL[mv], mew=1.2)
        ax.set_xscale("log"); ax.set_yscale("log"); ax.tick_params(labelsize=7)
        for a in (ax.xaxis, ax.yaxis):
            a.set_major_locator(LogLocator(subs=(1, 2, 5))); a.set_major_formatter(FMT); a.set_minor_formatter(NullFormatter())
        if i == k - 1: ax.set_xlabel(f"{xd} ({xu})", fontsize=8)
        if j == 0: ax.set_ylabel(f"{yd} ({yu})", fontsize=8)
h, l = axs[1, 0].get_legend_handles_labels()
fig.legend(h, l, loc="upper right", bbox_to_anchor=(.92, .9), fontsize=10, frameon=False)
fig.suptitle("Observed scales by movement type (filled: median, ~IQR)\nhollow: constant force from rest over L in T, from observed M, L, T", fontsize=11)
fig.tight_layout(); fig.savefig("docs/combat/plots/movement_pairplot.png")
