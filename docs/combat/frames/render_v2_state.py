"""Top-down frame from sim/state_v2.json (positions, velocity arrows, defeated marked)."""
import json, sys, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
S = json.load(open("docs/combat/sim/state_v2.json"))
fig, ax = plt.subplots(figsize=(6.4, 5.2), dpi=150)
for n, e in S["ents"].items():
    c = "#2b6cb0" if n == "player" else "#c05621"
    dead = e["absorbed"] > e["H"]
    x, y = e["pos"]; vx, vy = e["vel"]
    ax.add_patch(Circle((x, y), .225, color="#999" if dead else c, alpha=.4))
    ax.annotate("", xy=(x + vx * .1, y + vy * .1), xytext=(x, y), arrowprops=dict(arrowstyle="->", color=c, lw=1.5))
    lab = n.replace("TDTFB-", "") + (" (defeated)" if dead else "")
    ax.text(x, y - .3, lab, ha="center", va="top", fontsize=8, color=c)
ax.set_aspect("equal"); ax.set_xlim(-.6, 3.6); ax.set_ylim(-2.4, 2.4); ax.set_xlabel("m")
ax.set_title(f"t = {S['t']:.2f} s (arrows: 0.1 s of travel)", fontsize=9)
for s in ("top", "right"): ax.spines[s].set_visible(False)
fig.tight_layout(); fig.savefig(f"docs/combat/frames/v2_t{S['t']:.2f}.png")
