"""Reachable regions from the current v2 state (ignores collisions and other entities).

Player: 1, 2, 3 consecutive 0.8 m steps of up to 1000 J in any fixed direction
(store-limited, braking costs energy). Each TDTFB: repeated 300 J steps in any
direction, evaluated at the median end time of the player's step k. The defeated
or in-flight strikes are ignored for the reach estimate."""
import copy, json, math, os, statistics, sys
sys.path.insert(0, os.path.dirname(__file__))
from sim_v2 import advance
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
HERE = os.path.dirname(os.path.abspath(__file__))
S0 = json.load(open(os.path.join(HERE, "state_v2.json")))
ANG = [math.radians(a) for a in range(0, 360, 5)]

def run_dir(name, th, E_s, n_steps=None, times=None, tmax=2.0):
    S = dict(t=S0["t"], ents={name: copy.deepcopy(S0["ents"][name])})
    e = S["ents"][name]; e["strike"] = None
    d = (math.cos(th), math.sin(th)); e["action"] = ["step", d, E_s]; e["work"] = 0.0
    out, k, log = [], 0, []
    while S["t"] < S0["t"] + tmax:
        advance(S, S["t"] + 0.001, log)
        if e["work"] >= E_s - 1e-6:  # step complete -> next step
            k += 1
            if n_steps: out.append((S["t"] - S0["t"], list(e["pos"])))
            if n_steps and k >= n_steps: break
            e["action"] = ["step", d, E_s]; e["work"] = 0.0
        if times and len(out) < len(times) and S["t"] - S0["t"] >= times[len(out)] - 1e-9:
            out.append((S["t"] - S0["t"], list(e["pos"])))
            if len(out) == len(times): break
    return out

P = {th: run_dir("player", th, 1000, n_steps=3) for th in ANG}
T = [statistics.median(P[th][k][0] for th in ANG) for k in range(3)]
TR = [(min(P[th][k][0] for th in ANG), max(P[th][k][0] for th in ANG)) for k in range(3)]
alive = [n for n, e in S0["ents"].items() if n != "player" and e["absorbed"] <= e["H"]]
D = {n: {th: run_dir(n, th, 300, times=T) for th in ANG} for n in alive}

fig, ax = plt.subplots(figsize=(7, 6), dpi=150)
LS = ["-", "--", ":"]
for k in range(3):
    xs = [P[th][k][1][0] for th in ANG] + [P[ANG[0]][k][1][0]]
    ys = [P[th][k][1][1] for th in ANG] + [P[ANG[0]][k][1][1]]
    ax.plot(xs, ys, color="#2b6cb0", ls=LS[k], lw=1.2,
            label=f"player after {k+1} step{'s' if k else ''}: {TR[k][0]:.2f}–{TR[k][1]:.2f} s (median {T[k]:.2f})")
    for n in alive:
        xs = [D[n][th][k][1][0] for th in ANG] + [D[n][ANG[0]][k][1][0]]
        ys = [D[n][th][k][1][1] for th in ANG] + [D[n][ANG[0]][k][1][1]]
        ax.plot(xs, ys, color="#c05621", ls=LS[k], lw=1, label=f"TDTFBs at +{T[k]:.2f} s" if n == alive[0] else None)
for n, e in S0["ents"].items():
    c = "#2b6cb0" if n == "player" else "#c05621"
    x, y = e["pos"]; vx, vy = e["vel"]
    ax.add_patch(Circle((x, y), .225, color=c, alpha=.4))
    ax.annotate("", xy=(x + vx * .1, y + vy * .1), xytext=(x, y), arrowprops=dict(arrowstyle="->", color=c, lw=1.2))
    ax.text(x - .3, y + .28, n.replace("TDTFB-", ""), fontsize=8, color=c)
ax.set_aspect("equal"); ax.set_xlabel("m"); ax.legend(fontsize=7, frameon=False, loc="upper left")
ax.set_title(f"From t = {S0['t']:.2f} s: reachable positions (centres), collisions ignored", fontsize=9)
for s in ("top", "right"): ax.spines[s].set_visible(False)
fig.tight_layout(); fig.savefig(os.path.join(HERE, "..", "frames", f"v2_reach_t{S0['t']:.2f}.png"))
print("player step end times (min, median, max):", [(round(a, 3), round(m, 3), round(b, 3)) for (a, b), m in zip(TR, T)])
