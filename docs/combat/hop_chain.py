"""Draft: a chain of hops, each paid for by the energy gathered during the last.

Components
----------
- how: How far and how fast does a fighter travel by chaining hops?
- how_parent: docs.combat
"""
import math

M, G, P = 75.0, 9.81, 600.0  # mass (kg), gravity (m/s^2), power (W)


def hops(energy: float, vx: float = 0.0, t: float = 0.0, x: float = 0.0, n: int = 2) -> list[dict]:
    """Return n hops, each a dict of launch t, energy, vx, vz, flight time, landing t and x.

    Spend `energy` on one kick: first raise the vertical speed to match the
    forward speed vx; split whatever is left evenly between vertical and
    forward. From rest (vx = 0) that is an even split, i.e. 45 degrees. The
    store refills at P during the flight, and that is spent on the next hop
    the moment it lands; the downward speed is absorbed on landing, the
    forward speed carries over.

    Components
    ----------
    - how: How is one hop's energy split between up and forward, and what does it pay for next?
    - how_parent: docs.combat.hop_chain
    """
    if n == 0:
        return []
    e_match = min(energy, 0.5 * M * vx**2)       # vertical up to the forward speed
    rest = energy - e_match
    vz = math.sqrt(2 * (e_match + rest / 2) / M)  # one vertical release
    vx = vx + math.sqrt(2 * (rest / 2) / M)       # forward speed adds
    flight = 2 * vz / G
    land_t, land_x = t + flight, x + vx * flight
    hop = {"t": t, "energy": energy, "vx": vx, "vz": vz, "flight": flight, "land_t": land_t, "land_x": land_x}
    return [hop] + hops(P * flight, vx, land_t, land_x, n - 1)


if __name__ == "__main__":
    for h in hops(300.0, t=0.2, n=2):
        print({k: round(v, 3) for k, v in h.items()})
