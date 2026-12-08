"""Player-only view: the recorded player path (NPCs removed) and, for every player poll so far,
the region reachable within 3 steps from that instant (same step model as the replay UI:
up to 3 consecutive steps in one fixed direction, step energy 25-100% of step_E, |F·v| work
from a store refilling at P; collisions and NPCs ignored)."""
import json, math, numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
D = json.load(open("docs/combat/ui/v2_record.json"))
p = D["params"]["player"]; F = D["frames"]; dt_rec = D["dt"]
CELL, DT = 0.025, 0.004

def reach_mask(e, X0, Y0, nx, ny):
    x0, y0, vx0, vy0, st0 = e[:5]; m = np.zeros((ny, nx), bool)
    for a in np.arange(0, 360, 1.5):
        dx, dy = math.cos(math.radians(a)), math.sin(math.radians(a))
        for fr in (.25, .5, .75, 1):
            Es = fr * p["step_E"]; Fo = Es / p["step_L"]; acc = Fo / p["m"]
            x, y, vx, vy, st, t = x0, y0, vx0, vy0, st0, 0.0
            for _ in range(3):
                w = 0.0
                while w < Es - 1e-6 and t < 2:
                    if st > 0:
                        vd = vx * dx + vy * dy
                        dw = min(abs(Fo * (vd + .5 * acc * DT) * DT), st, Es - w)
                        st -= dw; w += dw; vx += acc * dx * DT; vy += acc * dy * DT
                    x += vx * DT; y += vy * DT; st = min(p["cap"], st + p["P"] * DT); t += DT
                    i, j = int((x - X0) / CELL), int((y - Y0) / CELL)
                    if 0 <= i < nx and 0 <= j < ny: m[j, i] = True
    for _ in range(4):  # close gaps between sampled rays (no wrap-around)
        g = m.copy(); g[1:] |= m[:-1]; g[:-1] |= m[1:]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]; m = g
    for _ in range(3):  # erode back so the outline isn't inflated
        g = m.copy(); g[1:] &= m[:-1]; g[:-1] &= m[1:]; g[:, 1:] &= m[:, :-1]; g[:, :-1] &= m[:, 1:]; m = g
    return m

X0, X1, Y0, Y1 = -1.5, 8.5, -5.0, 5.0
nx, ny = int((X1 - X0) / CELL), int((Y1 - Y0) / CELL)
xs = X0 + (np.arange(nx) + .5) * CELL; ys = Y0 + (np.arange(ny) + .5) * CELL
polls = [k for k in range(len(F)) if abs(F[k]["t"] / 0.1 - round(F[k]["t"] / 0.1)) < 1e-6]  # every other player poll, for legibility
cmap = plt.get_cmap("viridis")
fig, ax = plt.subplots(figsize=(8, 7), dpi=150)
for n, k in enumerate(polls):
    m = reach_mask(F[k]["e"]["player"], X0, Y0, nx, ny); c = cmap(n / max(1, len(polls) - 1))
    ax.contourf(xs, ys, m.astype(float), levels=[.5, 1.5], colors=[c], alpha=.07)
    ax.contour(xs, ys, m.astype(float), levels=[.5], colors=[c], linewidths=1.6)
    x, y = F[k]["e"]["player"][:2]; ax.plot(x, y, "o", color=c, ms=5, zorder=5)
    ax.annotate(f"{F[k]['t']:.2f} s", (x, y), xytext=(0, -14), textcoords="offset points", ha="center", fontsize=7, color=c)
path = np.array([f["e"]["player"][:2] for f in F]); ax.plot(path[:, 0], path[:, 1], color="#1f5fbf", lw=2, zorder=4)
sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(0, F[polls[-1]]["t"])); fig.colorbar(sm, ax=ax, label="poll time (s)", shrink=.7)
ax.set_aspect("equal"); ax.set_xlim(X0, X1); ax.set_ylim(Y0, Y1); ax.set_xlabel("x (m)"); ax.set_ylabel("y (m)")
ax.set_title("Player only (NPCs removed): reach within 3 steps, from the player's position every 0.1 s", fontsize=10)
for s in ("top", "right"): ax.spines[s].set_visible(False)
fig.tight_layout(); fig.savefig("docs/combat/plots/player_reach_history.png")
