"""Launch angles for a jumping kick (scanned notes, docs/combat/jumping_movement.md).

A kick of speed v_k at angle th, on top of a forward speed v_0 already
carried, from and back to the same height:
    t = 2 v_k sin th / g,   d = (2 v_k sin th / g) (v_k cos th + v_0)
"""
import math

G = 9.81


def distance(vk: float, v0: float, th: float, g: float = G) -> float:
    """Return the jump's distance d(th)."""
    return 2 * vk * math.sin(th) / g * (vk * math.cos(th) + v0)


def max_distance_angle(vk: float, v0: float) -> float:
    """2b: the angle that maximizes d. From d'(th) = 0: 2cos^2 th + (v0/vk) cos th - 1 = 0,
    so cos th = (-v0/vk + sqrt(v0^2/vk^2 + 8)) / 4 (the + root; the - root is negative)."""
    b = v0 / vk
    return math.acos((-b + math.sqrt(b * b + 8)) / 4)


def target_distance_angles(vk: float, v0: float, d: float, g: float = G) -> list[float]:
    """2c: every angle in (0, 90] degrees whose jump lands exactly d away, lowest first.

    With A = 2 vk^2/g and B = 2 vk v0/g, d = A s c + B s (s = sin th, c = cos th).
    Isolating A s c and squaring gives a quartic in s with no cubic term:
        s^4 + p s^2 + q s + r = 0,  p = beta^2 - 1,  q = -2 beta delta,  r = delta^2
    where beta = v0/vk and delta = d/A = d g / (2 vk^2). It is solved in closed
    form by Ferrari's method; squaring can add roots with c < 0, which are
    dropped (c = (d - B s)/(A s) must be >= 0). Empty when d is out of reach.
    """
    beta, delta = v0 / vk, d * g / (2 * vk * vk)
    p, q, r = beta * beta - 1, -2 * beta * delta, delta * delta
    roots = []
    if abs(q) < 1e-12:  # v0 = 0: biquadratic, s^2 = (1 +- sqrt(1 - 4 delta^2)) / 2
        disc = p * p - 4 * r
        if disc >= 0:
            roots = [math.sqrt(u) for u in ((-p - math.sqrt(disc)) / 2, (-p + math.sqrt(disc)) / 2) if u >= 0]
    else:  # Ferrari: m > 0 solving 8m^3 + 8p m^2 + (2p^2 - 8r) m - q^2 = 0
        m = _cubic_positive_root(8, 8 * p, 2 * p * p - 8 * r, -q * q)
        sm = math.sqrt(2 * m)
        for s1 in (1, -1):
            inner = -(2 * p + 2 * m + s1 * math.sqrt(2) * q / math.sqrt(m))
            if inner < 0:
                continue
            for s2 in (1, -1):
                roots.append((s1 * sm + s2 * math.sqrt(inner)) / 2)
    A, B = 2 * vk * vk / g, 2 * vk * v0 / g
    out = []
    for s in roots:
        for _ in range(20):  # Newton polish on the quartic
            df = 4 * s**3 + 2 * p * s + q
            if df == 0:
                break
            s -= (s**4 + p * s * s + q * s + r) / df
        if 0 < s <= 1 + 1e-12:
            s = min(s, 1.0)
            c = (d - B * s) / (A * s)
            if c >= -1e-9 and abs(s * s + c * c - 1) < 1e-6:
                out.append(math.atan2(s, max(c, 0.0)))
    return sorted(set(round(a, 12) for a in out))


def _cubic_positive_root(a: float, b: float, c: float, d: float) -> float:
    """Return the largest real root of a x^3 + b x^2 + c x + d (Cardano / trigonometric form)."""
    b, c, d = b / a, c / a, d / a
    p = c - b * b / 3
    q = 2 * b**3 / 27 - b * c / 3 + d
    disc = (q / 2) ** 2 + (p / 3) ** 3
    if disc > 0:
        u = -q / 2 + math.sqrt(disc)
        v = -q / 2 - math.sqrt(disc)
        x = math.copysign(abs(u) ** (1 / 3), u) + math.copysign(abs(v) ** (1 / 3), v)
    else:
        rho = math.sqrt(-p / 3)
        phi = math.acos(max(-1.0, min(1.0, -q / (2 * rho**3))))
        x = 2 * rho * math.cos(phi / 3)
    x -= b / 3
    for _ in range(50):  # Newton polish: Cardano loses precision when the root is tiny
        f, df = ((x + b) * x + c) * x + d, (3 * x + 2 * b) * x + c
        if df == 0:
            break
        x -= f / df
    return x


if __name__ == "__main__":
    vk, v0 = math.sqrt(2 * 300 / 75), 2.0
    th = max_distance_angle(vk, v0)
    print(f"2b: vk={vk:.3f} v0={v0}: best angle {math.degrees(th):.2f} deg, d={distance(vk, v0, th):.3f} m")
    print(f"2b: v0=0: best angle {math.degrees(max_distance_angle(vk, 0)):.2f} deg")
    for d in (0.5, 1.0, 1.5):
        print(f"2c: d={d}: angles", [round(math.degrees(a), 2) for a in target_distance_angles(vk, v0, d)])
