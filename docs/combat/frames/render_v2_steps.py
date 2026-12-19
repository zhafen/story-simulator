"""Player decision aid at t = 0 (v2): where 1, 2, 3 steps from rest take the player."""
import math, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
m, L, Es = 85, 0.8, 1000  # player mass, step length, energy per step (J)
DUM = {"1": (3.0, 0), "2": (2.30, 1.93), "3": (2.30, -1.93)}
t, v, rows = 0.0, 0.0, []
for k in range(1, 4):
    v1 = math.sqrt(v * v + 2 * Es / m); t += 2 * L / (v + v1); v = v1
    rows.append((k, k * L, t, v))
fig, ax = plt.subplots(figsize=(6.4, 5.2), dpi=150)
for k, r, tk, vk in rows:
    ax.add_patch(Circle((0, 0), r, fill=False, color="#2b6cb0", ls="--", lw=1))
    ax.text(r * math.cos(2.3), r * math.sin(2.3), f"{k} step{'s' if k > 1 else ''}\n{tk:.2f} s, {vk:.1f} m/s",
            fontsize=7, color="#2b6cb0", ha="center", va="center",
            bbox=dict(fc="white", ec="none", pad=.5))
ax.add_patch(Circle((0, 0), .225, color="#2b6cb0", alpha=.4)); ax.text(0, -.32, "Player", ha="center", va="top", fontsize=8, color="#2b6cb0")
for n, (x, y) in DUM.items():
    ax.add_patch(Circle((x, y), .225, color="#c05621", alpha=.4))
    ax.text(x, y - .32, n, ha="center", va="top", fontsize=8, color="#c05621")
ax.set_aspect("equal"); ax.set_xlim(-2.8, 3.6); ax.set_ylim(-2.8, 2.8)
ax.set_xlabel("m"); ax.set_title(f"t = 0: player's reach after 1–3 steps from rest ({Es} J per step, any direction)", fontsize=9)
for s in ("top", "right"): ax.spines[s].set_visible(False)
fig.tight_layout(); fig.savefig("docs/combat/frames/v2_t0_steps.png")
for r in rows: print(r)
