"""alpha = 0 (constant force from rest): let M, L, T float per movement type.

Prediction: E_pred = ½·M·(n·L/T)², n = alpha + 2 = 2  ->  E_pred = 2·M·L²/T².
Residuals per dimension, normalised by the observed half-range σ:
  mass, length, time: linear,  r = (x − x_obs)/σ,  σ = (hi − lo)/2
  energy:             log,     r = (ln E_pred − ln E_obs)/σ,  σ = ln(hi/lo)/2
Loss per type = Σ_dims (exp(r²) − 1): grows faster than r², so large misses
are penalised heavily and the error is spread across dimensions.
Run: uv run --with scipy python docs/combat/plots/scale_fit_alpha0.py
"""
import sys, math, numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.optimize import minimize
sys.path.insert(0, "docs/combat/plots")
from movement_pairplot import DATA, COL, MK, FMT  # noqa: E402
from matplotlib.ticker import NullFormatter, LogLocator
ALPHA = 0.0; N = ALPHA + 2
LIN = ("mass", "length", "time")

def resid(p, d):
    M, L, T = p
    r = [(v - d[k][0]) / ((d[k][2] - d[k][1]) / 2) for k, v in zip(LIN, p)]
    Ep = .5 * M * (N * L / T) ** 2
    r.append((math.log(Ep) - math.log(d["energy"][0])) / (math.log(d["energy"][2] / d["energy"][1]) / 2))
    return np.array(r), Ep

def loss(p, d):
    if min(p) <= 0: return 1e12
    r, _ = resid(p, d); return float(np.sum(np.expm1(np.minimum(r * r, 50))))

FIT = {}
print(f"{'type':7s} {'M':>6s} {'L':>6s} {'T':>6s} {'E_pred':>8s}  residuals (σ): M L T lnE")
for k, d in DATA.items():
    x0 = [d[q][0] for q in LIN]
    res = minimize(loss, x0, args=(d,), method="Nelder-Mead", options=dict(xatol=1e-6, fatol=1e-9, maxiter=20000))
    r, Ep = resid(res.x, d)
    FIT[k] = dict(zip(LIN, res.x)); FIT[k]["energy"] = Ep
    print(f"{k:7s} {res.x[0]:6.2f} {res.x[1]:6.2f} {res.x[2]:6.3f} {Ep:8.0f}  " + " ".join(f"{v:+.2f}" for v in r))

DIMS = [("mass", "kg"), ("length", "m"), ("time", "s"), ("energy", "J")]
k = len(DIMS)
fig, axs = plt.subplots(k, k, figsize=(9, 9), dpi=130)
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
            ax.plot(FIT[mv][xd], FIT[mv][yd], MK[mv], ms=9, mfc="none", mec=COL[mv], mew=1.2)
            ax.plot([xm, FIT[mv][xd]], [ym, FIT[mv][yd]], color=COL[mv], lw=.6, ls=":")
        ax.set_xscale("log"); ax.set_yscale("log"); ax.tick_params(labelsize=7)
        for a in (ax.xaxis, ax.yaxis):
            a.set_major_locator(LogLocator(subs=(1, 2, 5))); a.set_major_formatter(FMT); a.set_minor_formatter(NullFormatter())
        if i == k - 1: ax.set_xlabel(f"{xd} ({xu})", fontsize=8)
        if j == 0: ax.set_ylabel(f"{yd} ({yu})", fontsize=8)
h, l = axs[1, 0].get_legend_handles_labels()
fig.legend(h, l, loc="upper right", bbox_to_anchor=(.95, .9), fontsize=10, frameon=False)
fig.suptitle("alpha = 0, M/L/T free (loss Σ exp(r²)−1)\nfilled: observed median ~IQR; hollow: fitted", fontsize=11)
fig.tight_layout(); fig.savefig("docs/combat/plots/scale_fit_alpha0.png")
