"""Fit the power-law force exponent alpha (n = alpha + 2) to observed energies.

Model: from rest, force F ∝ t^alpha over length L in time T gives
  E_pred(alpha) = ½·M·(n·L/T)², n = alpha + 2.
Loss: mean squared log error, (ln E_pred − ln E_obs)², optionally weighted by
1/σ² with σ the log half-width of the observed energy range.
"""
import sys, math, numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, "docs/combat/plots")
from movement_pairplot import DATA, COL  # noqa: E402  (re-renders the pair plot; harmless)

def n_i(d):  # per-type n that reproduces the observed median energy exactly
    M, L, T, E = d["mass"][0], d["length"][0], d["time"][0], d["energy"][0]
    return (T / L) * math.sqrt(2 * E / M)

def sig(d):
    _, lo, hi = d["energy"]; return max(.5 * math.log(hi / lo), 1e-3)

def fit(names, weighted):
    ln = np.array([math.log(n_i(DATA[k])) for k in names])
    w = np.array([1 / (2 * sig(DATA[k])) ** 2 if weighted else 1.0 for k in names])
    return math.exp((w * ln).sum() / w.sum())  # loss is quadratic in ln n -> closed form

def loss(alpha, names):
    n = alpha + 2
    return np.mean([(2 * math.log(n) - 2 * math.log(n_i(DATA[k]))) ** 2 for k in names])

ALL, STRIKES = list(DATA), ["punch", "kick"]
for k in ALL: print(f"{k:7s} n_i = {n_i(DATA[k]):.2f}  alpha_i = {n_i(DATA[k]) - 2:+.2f}")
for lab, names in (("all five", ALL), ("strikes only", STRIKES), ("jump+strikes", STRIKES + ["jump"])):
    for wt in (False, True):
        n = fit(names, wt)
        print(f"{lab:13s} {'weighted' if wt else 'unweighted':10s} n = {n:.2f}, alpha = {n - 2:+.2f}, "
              f"rms log error = {math.sqrt(loss(n - 2, names)):.2f}")
a = np.linspace(-0.95, 6, 500)
fig, ax = plt.subplots(figsize=(5.5, 3.2), dpi=150)
for lab, names, c in (("all five", ALL, "#333"), ("strikes only", STRIKES, "#2b6cb0")):
    ax.plot(a, [loss(x, names) for x in a], color=c, label=lab)
    nb = fit(names, False); ax.axvline(nb - 2, color=c, ls=":", lw=1)
ax.set_xlabel("alpha (force ∝ t^alpha)"); ax.set_ylabel("mean (ln E_pred − ln E_obs)²")
ax.set_ylim(0, 6); ax.legend(fontsize=7, frameon=False)
for s in ("top", "right"): ax.spines[s].set_visible(False)
fig.tight_layout(); fig.savefig("docs/combat/plots/alpha_fit.png")
