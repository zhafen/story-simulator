"""Draft: travel by repeated jumps, following the user's scanned jump_move loop.

Loop while the distance travelled is short of the goal: allocate energy (from
the character's own store, by the energy approach), choose a launch angle
(by the angle approach), which defines a ProjectileMotion; it gives the
distance, the landing time and how hard the landing is; landing (by the
landing approach) then sets the character's energy for the next jump.
Scan: scans/jump_move_2026-12-22.jpg; notes: jumping_movement.md.
"""
import math
from dataclasses import dataclass

from jump_angles import G, max_distance_angle, target_distance_angles


@dataclass
class Character:
    mass: float = 75.0     # kg
    power: float = 600.0   # W, refills the store, also in the air
    cap: float = 300.0     # J, store capacity
    energy: float = 300.0  # J, store now (starts full)
    v0: float = 0.0        # m/s, forward speed carried
    x: float = 0.0         # m, distance travelled
    t: float = 0.0         # s


@dataclass
class ProjectileMotion:
    t_launch: float
    v0: float      # forward speed before the kick
    vk: float      # kick speed
    theta: float   # kick angle (rad)

    @property
    def vx(self) -> float:
        return self.v0 + self.vk * math.cos(self.theta)

    @property
    def vz(self) -> float:
        return self.vk * math.sin(self.theta)

    @property
    def flight(self) -> float:
        return 2 * self.vz / G

    @property
    def distance(self) -> float:
        return self.vx * self.flight

    @property
    def t_land(self) -> float:
        return self.t_launch + self.flight


def allocate_energy(char: Character, energy_appr: str) -> float:
    """Energy put into this kick. 'all': everything in the store."""
    if energy_appr == "all":
        return char.energy
    raise ValueError(energy_appr)


def choose_launch_angle(char: Character, e: float, angle_appr: str, arg: float = 0.0) -> ProjectileMotion:
    """The jump that spending e gives, by the angle approach.

    'fixed': arg is the angle in degrees. 'max': the max-distance angle.
    'target': the lower angle landing arg metres away (the max-distance
    angle if out of reach).
    """
    vk = math.sqrt(2 * e / char.mass)
    if angle_appr == "fixed":
        th = math.radians(arg)
    elif angle_appr == "max":
        th = max_distance_angle(vk, char.v0)
    elif angle_appr == "target":
        angles = target_distance_angles(vk, char.v0, arg)
        th = angles[0] if angles else max_distance_angle(vk, char.v0)
    else:
        raise ValueError(angle_appr)
    char.energy -= e
    return ProjectileMotion(char.t, char.v0, vk, th)


def land_jump(pm: ProjectileMotion, char: Character, land_appr: str) -> float:
    """Land; return the energy available for the next jump.

    'absorb': the store refills at power during the flight (to its cap), and
    landing spends from it the downward KE, 1/2 m vz^2 (never below zero).
    The forward speed is kept.
    """
    if land_appr != "absorb":
        raise ValueError(land_appr)
    gathered = min(char.cap, char.energy + char.power * pm.flight)
    char.energy = max(0.0, gathered - 0.5 * char.mass * pm.vz**2)
    char.v0, char.x, char.t = pm.vx, char.x + pm.distance, pm.t_land
    return char.energy


def jump_move(char: Character, angle_appr: str, energy_appr: str, land_appr: str,
              d_goal: float, angle_arg: float = 0.0, max_jumps: int = 10000) -> list[ProjectileMotion]:
    """Jump until the distance travelled reaches d_goal; return each jump."""
    jumps = []
    while char.x < d_goal and len(jumps) < max_jumps:
        e = allocate_energy(char, energy_appr)
        if e <= 0:
            break  # nothing to jump with
        pm = choose_launch_angle(char, e, angle_appr, angle_arg)
        land_jump(pm, char, land_appr)
        jumps.append(pm)
    return jumps


def position(jumps: list[ProjectileMotion], t: float) -> float:
    """Distance travelled at time t (forward speed is constant within a jump)."""
    x = 0.0
    for pm in jumps:
        if t <= pm.t_launch:
            break
        x += pm.vx * (min(t, pm.t_land) - pm.t_launch)
    return x


APPROACHES = {
    **{f"fixed {a}°": ("fixed", a) for a in (15, 30, 45, 60)},
    "max distance": ("max", 0.0),
    "target 0.2 m (a pace)": ("target", 0.2),
    "target 0.4 m": ("target", 0.4),
}

if __name__ == "__main__":
    for name, (appr, arg) in APPROACHES.items():
        js = jump_move(Character(), appr, "all", "absorb", 14.0, arg)
        print(f"{name:22} {len(js):3d} jumps to 14 m, {js[-1].t_land:5.2f} s, end speed {js[-1].vx:5.1f} m/s")
