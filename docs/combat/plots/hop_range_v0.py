"""Hop range vs launch angle for several initial horizontal speeds v0, under three kick rules.
Kick of energy E (200 J) in direction θ above horizontal, mass 85 kg, flat ground, no drag.
  A body-frame / impulse:   Δv = sqrt(2E/m) along θ, added to v0            (Galilean)
  B ground-frame energy:    Δv along θ chosen so ΔKE (ground frame) = E      (push off the ground)
  C free redirection:       |v| = sqrt(v0² + 2E/m), pointed along θ          (energy only)
Range = vx · 2 vy / g."""
import numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
E, m, g = 200.0, 85.0, 9.81
u = np.sqrt(2 * E / m); th = np.radians(np.linspace(0.5, 45, 200)); c, s = np.cos(th), np.sin(th)
V0 = [0, 2.17, 3.07, 3.76]
def rule(name, v0):
    if name == "A": vx, vy = v0 + u * c, u * s
    elif name == "B": dv = -v0 * c + np.sqrt((v0 * c) ** 2 + u ** 2); vx, vy = v0 + dv * c, dv * s
    else: sp = np.sqrt(v0 ** 2 + u ** 2); vx, vy = sp * c, sp * s
    return vx * 2 * vy / g, 2 * vy / g
TITLE = {"A": "A: body frame (impulse Δv = 2.17 m/s)", "B": "B: ground frame (ΔKE = 200 J)", "C": "C: free redirection (|v|² + 2E/m)"}
cmap = plt.get_cmap("viridis")
fig, axs = plt.subplots(1, 3, figsize=(12, 3.8), dpi=150, sharey=True)
for ax, r in zip(axs, "ABC"):
    for k, v0 in enumerate(V0):
        R, T = rule(r, v0); ax.plot(np.degrees(th), R, color=cmap(k / (len(V0) - 1) * .85), lw=2, label=f"v0 = {v0:.2f} m/s")
        print(f"{r} v0={v0:.2f}: R(15°)={np.interp(15, np.degrees(th), R):.2f} m, R(45°)={R[-1]:.2f} m, T(45°)={T[-1]:.2f} s")
    ax.set_title(TITLE[r], fontsize=9); ax.set_xlabel("launch angle (°)"); ax.set_xlim(0, 45)
    for sp in ("top", "right"): ax.spines[sp].set_visible(False)
axs[0].set_ylabel("range (m)"); axs[0].legend(fontsize=7, frameon=False); axs[0].set_ylim(0)
fig.suptitle("Hop range with 200 J, 85 kg, for different existing horizontal speeds", fontsize=10)
fig.tight_layout(); fig.savefig("docs/combat/plots/hop_range_v0.png")
