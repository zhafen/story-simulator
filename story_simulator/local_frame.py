"""Where a world's own metres are in the larger place it is part of.

A scene keeps its positions in metres from its own middle, x east-like, y
north-like and z straight up against gravity there. One `local_frame` row, on
the entity that stands for the spot, says where that middle is in the larger
place's coordinates and which way north and up point there. Places are turned
one way or the other when needed; nothing is stored twice.

Components
----------
- how: How is a spot in a scene found in the whole it belongs to?
- how_parent: story_sim_rule_scene_with_one_up
"""

from dataclasses import dataclass

Triple = tuple[float, float, float]


def _dot(a: Triple, b: Triple) -> float:
    return sum(p * q for p, q in zip(a, b))


@dataclass(frozen=True)
class LocalFrame:
    """The place and directions of a scene's metres in a larger place.

    Components
    ----------
    - how: How are a middle, two directions and a scale enough to place a scene?
    - how_parent: story_simulator.local_frame
    """

    origin: Triple
    north: Triple
    up: Triple
    metres_per_unit: float
    repeats_every: float | None = None

    @classmethod
    def of(cls, row: dict) -> "LocalFrame":
        """Return the frame a `local_frame` row describes."""
        triple = lambda name: tuple(float(row[f"{name}_{k}"]) for k in "xyz")
        every = row.get("repeats_every")
        return cls(triple("origin"), triple("north"), triple("up"), float(row["metres_per_unit"]), None if every is None else float(every))

    @property
    def east(self) -> Triple:
        """The third direction, at right angles to north and up."""
        (a, b, c), (d, e, f) = self.north, self.up
        return b * f - c * e, c * d - a * f, a * e - b * d

    def outward(self, place: Triple) -> Triple:
        """Return where a place in the scene's metres is in the larger place."""
        found = [o + sum(p * axis[k] for p, axis in zip(place, (self.east, self.north, self.up))) / self.metres_per_unit for k, o in enumerate(self.origin)]
        return tuple(v % self.repeats_every if self.repeats_every else v for v in found)

    def inward(self, place: Triple) -> Triple:
        """Return where a place in the larger place is in the scene's metres, by the nearest of its repeats."""
        apart, every = [p - o for p, o in zip(place, self.origin)], self.repeats_every
        if every:
            apart = [(d + every / 2) % every - every / 2 for d in apart]
        return tuple(_dot(apart, axis) * self.metres_per_unit for axis in (self.east, self.north, self.up))
