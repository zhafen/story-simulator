"""Locomotion as small jumps: range and flight time vs launch angle (flat ground, no drag).
Launch speed v = sqrt(2E/m); range R = v² sin(2θ)/g; flight time T = 2 v sinθ / g."""
import numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
E, m, g = 200.0, 85.0, 9.81
v = np.sqrt(2 * E / m); th = np.linspace(0, 45, 181); r = np.radians(th)
R, T, Hm = v**2 * np.sin(2 * r) / g, 2 * v * np.sin(r) / g, (v * np.sin(r))**2 / (2 * g)
fig, ax = plt.subplots(figsize=(6, 3.6), dpi=150)
ax.plot(th, R, color="#1f5fbf", lw=2, label="range (m)")
ax2 = ax.twinx(); ax2.plot(th, T, color="#c4501b", lw=1.5, ls="--", label="flight time (s)")
for a in (15, 30, 45):
    k = np.argmin(abs(th - a)); ax.plot(th[k], R[k], "o", color="#1f5fbf")
    ax.annotate(f"{R[k]:.2f} m\n{T[k]:.2f} s", (th[k], R[k]), xytext=(-8, 8), textcoords="offset points", ha="right", fontsize=7)
ax.set_xlabel("launch angle (°)"); ax.set_ylabel("range (m)", color="#1f5fbf"); ax2.set_ylabel("flight time (s)", color="#c4501b")
ax.set_xlim(0, 45); ax.set_ylim(0); ax2.set_ylim(0)
ax.set_title(f"Hop with {E:.0f} J, {m:.0f} kg: launch speed {v:.2f} m/s", fontsize=9)
for s in ("top",): ax.spines[s].set_visible(False); ax2.spines[s].set_visible(False)
fig.tight_layout(); fig.savefig("docs/combat/plots/hop_range.png")
for a in (5, 10, 15, 30, 45):
    k = np.argmin(abs(th - a)); print(f"{a:2d}°: R {R[k]:.3f} m, T {T[k]:.3f} s, apex {Hm[k]*100:.1f} cm, horiz speed {v*np.cos(r[k]):.2f} m/s")
