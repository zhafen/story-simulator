"""Estimate: time to cover a distance D by repeated jumps, for each launch-angle approach.

Rules used (to be checked against the user's own code):
- The store starts full (E_CAP) and refills at P while in the air.
- Each kick spends all available energy: kick speed v_k = sqrt(2E/m), added at
  angle theta_k to the forward speed v_0 already carried (which is kept).
- Landing costs the vertical KE, 1/2 m (v_k sin theta_k)^2, taken from what
  was gathered in flight; the store can't go below zero (floored at 0).
- The next kick is the moment it lands (no ground time, no check-in wait).
- The run ends at the landing that reaches D.
"""
import math

from jump_angles import G, max_distance_angle, target_distance_angles

M, P, E_CAP = 75.0, 600.0, 300.0


def fixed(theta_deg):
    return lambda vk, v0: math.radians(theta_deg)


def max_distance(vk, v0):
    return max_distance_angle(vk, v0)


def target(d):
    """Lower angle landing d away; the max-distance angle when d is out of reach."""
    def pick(vk, v0):
        angles = target_distance_angles(vk, v0, d)
        return angles[0] if angles else max_distance_angle(vk, v0)
    return pick


def travel(choose, D: float, max_hops: int = 10000) -> list[tuple]:
    """Return the landings (t, x, v0, energy at landing) until x >= D."""
    t, x, v0, e = 0.0, 0.0, 0.0, E_CAP
    out = [(t, x, v0, e)]
    while x < D and len(out) <= max_hops:
        vk = math.sqrt(2 * e / M)
        if vk < 1e-9:
            return out  # stalled
        th = choose(vk, v0)
        vz, v0 = vk * math.sin(th), v0 + vk * math.cos(th)
        flight = 2 * vz / G
        t, x = t + flight, x + v0 * flight
        e = max(0.0, min(E_CAP, P * flight) - 0.5 * M * vz * vz)
        out.append((t, x, v0, e))
    return out


def time_to(path, D):
    """Interpolated time the body's centre passes D (the landing past D is later still)."""
    for (t0, x0, *_), (t1, x1, *_) in zip(path, path[1:]):
        if x1 >= D:
            return t0 + (t1 - t0) * (D - x0) / (x1 - x0)
    return math.inf


APPROACHES = {
    **{f"fixed {a} deg": fixed(a) for a in (15, 30, 45, 60)},
    "max distance": max_distance,
    **{f"target {d} m": target(d) for d in (0.5, 1.0, 1.5)},
}

if __name__ == "__main__":
    Ds = (6.0, 14.0, 50.0)
    print(f"{'approach':16}" + "".join(f"{'D=' + str(D) + ' m':>22}" for D in Ds))
    for name, choose in APPROACHES.items():
        row = []
        for D in Ds:
            p = travel(choose, D)
            row.append(f"{time_to(p, D):6.2f} s {len(p) - 1:3d} hops {p[-1][2]:4.1f} m/s")
        print(f"{name:16}" + "".join(f"{r:>22}" for r in row))
