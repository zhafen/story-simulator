"""Fit the exponent gamma of a polynomial force to the speed of sprinting hops.

F(t) = F0 (t/T)^gamma from rest gives x = D (t/T)^(gamma+2) and v = (gamma+2) D/T (t/T)^(gamma+1).
The force averaged over the distance is the energy spent over D, so m v(T)^2 / 2 = W, with
  power only:      W = P T       ->  T = ((gamma+2)^2 m D^2 / (2 P))^(1/3)
  store and power: W = E + P T   ->  (gamma+2)^2 m D^2 / (2 T^2) = E + P T
See docs/combat/power_law_force_kinematics.md (its alpha is gamma here). Run: python docs/combat/polynomial_force_fit.py
"""
import numpy as np

M, G, P, E, AIR = 75.0, 9.81, 900.0, 600.0, 0.15
UP = M * (G * AIR / 2) ** 2  # J a hop's kick up and landing take together
NET = P - UP / AIR  # W left for speed
GOALS = (2, 5, 10, 20)


def hops(t_end=5.0):
    """Hop start times, positions and speeds: each hop puts all that is left forward (as the jump explorer)."""
    t = x = v = 0.0
    store, out = E, []
    while t < t_end:
        kick = UP / 2
        v = np.sqrt(v * v + 2 * (store - kick) / M)
        out.append((t, x, v))
        store = min(E, P * AIR) - UP / 2  # refilled in the air, less the landing
        t, x = t + AIR, x + v * AIR
    return np.array(out)


def trip_time(gamma, D, power, store):
    """T for which the work over D is store + power T (bisection; the work needed falls with T)."""
    lo, hi = 1e-6, 1e3
    for _ in range(100):
        T = (lo + hi) / 2
        lo, hi = (T, hi) if (gamma + 2) ** 2 * M * D * D / (2 * T * T) > store + power * T else (lo, T)
    return T


H = hops()


def hop_speed(t):
    return H[np.searchsorted(H[:, 0], t, side="right") - 1, 2]


def hop_time(D):
    i = np.searchsorted(H[:, 1], D, side="left") - 1
    return H[i, 0] + (D - H[i, 1]) / H[i, 2]


def error(gamma, D, power, store):
    """RMS difference in speed from the hops over the trip, relative to the hops' mean speed."""
    T = trip_time(gamma, D, power, store)
    t = (np.arange(400) + 0.5) / 400 * T
    v, h = (gamma + 2) * D / T * (t / T) ** (gamma + 1), hop_speed(t)
    return np.sqrt(np.mean((v - h) ** 2)) / h.mean()


def shortfall(gamma, T, power, store):
    """J the spending gets ahead of a full store and what `power` has added by then."""
    s = np.linspace(0, 1, 2001)
    return max(0.0, np.max((store + power * T) * s ** (2 * gamma + 2) - E - power * T * s))


if __name__ == "__main__":
    grid = np.arange(-0.99, 0.5, 0.005)
    for name, power, store in (("power only, P", P, 0), ("power only, P'", NET, 0), ("store + P", P, E), ("store + P'", NET, E)):
        each = [grid[np.argmin([error(g, D, power, store) for g in grid])] for D in GOALS]
        both = grid[np.argmin([sum(error(g, D, power, store) ** 2 for D in GOALS) for g in grid])]
        print(f"{name}: best gamma per goal {np.round(each, 2)}, one for all {both:.2f}")
        for D in GOALS:
            T = trip_time(both, D, power, store)
            print(f"   {D:2d} m: T {T:.2f} s (hops {hop_time(D):.2f}), end speed {(both + 2) * D / T:.2f} m/s "
                  f"(hops {hop_speed(hop_time(D)):.2f}), speed error {error(both, D, power, store):.0%}, store short by {shortfall(both, T, power, store):.0f} J")
