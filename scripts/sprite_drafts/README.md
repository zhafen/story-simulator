# Sprite drafts

The scripts behind the pixel-art body drafts for the Illacc gods, kept in
the order they were tried. Each writes a PNG sheet into the current
directory. `ff_flat.py` is the current direction (flat chibi figures in the
style of 16-bit JRPG field sprites, and Owzek's variants in Owzek's own
palette). Run with the project venv, e.g.
`uv run python scripts/sprite_drafts/ff_flat.py`.
- `owzek_lodging.py`: Owzek's counting-house at person scale (16 px/m, 3/4 view), Apollo colours. Run from a directory holding `ff_flat_apollo.py`.
- `anhes_apollo.py`: Anhes in the Apollo palette, front-view colour variants. Run beside `ff_flat_apollo.py`.
- `anhes_room.py`: Anhes's round room at person scale (16 px/m), from above. Run beside `anhes_apollo.py` and `ff_flat_apollo.py`.
- `dolris_apollo.py`, `instes_apollo.py`: Dolris and Instes in the Apollo palette, front, sides and back.
- `dolris_room.py`, `instes_room.py`: their rooms at person scale (16 px/m), from above.

## Style rules

- Flat chibi field sprites, 20 x 28 px for a 1.8 m body (16 px per metre), Apollo palette, no shading.
- No character ever gets a mouth: faces are eyes only.
- Never draw from a pure top-down view: rooms and sprites are seen from a little in front and above (a 3/4 view), so upright things show their south-facing fronts. `room3q.py` holds the shared helpers (16 px per metre of floor, 11 px per metre of height).
- Draw each side view on its own rather than mirroring the other: anything held or worn on one side (a stylus, a trowel, a hair streak) shows only from that side.
- Anything behind a limb (clasps, a cord, a hem band) stays hidden by the limb and its outline; it never paints over the outline.
- `cast_lineup.py`: all four gods side by side, front view.
- `room3q.py`: shared 3/4-view helpers used by the room scripts.
