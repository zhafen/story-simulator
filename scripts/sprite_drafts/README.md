# Sprite drafts

The scripts behind the pixel-art body drafts for the Allsides gods, kept in
the order they were tried. Each writes a PNG sheet into the current
directory. `ff_flat.py` is the current direction (flat chibi figures in the
style of 16-bit JRPG field sprites, and Owzek's variants in Owzek's own
palette). Run with the project venv, e.g.
`uv run python scripts/sprite_drafts/ff_flat.py`.
- `owzek_lodging.py`: Owzek's counting-house at person scale (16 px/m, 3/4 view), Apollo colours, as first laid out east-west. Run from a directory holding `ff_flat_apollo.py`.
- `owzek_room.py`: the counting-house as agreed, running north-south on the commons' west side, with the debt shelf and Anhes's thread, drawn with `room3q.py`.
- `commons.py`: the commons between the rooms, with the table for four and Dolris's weighing stone.
- `anhes_apollo.py`: Anhes in the Apollo palette, front-view colour variants. Run beside `ff_flat_apollo.py`.
- `anhes_room.py`: Anhes's round room at person scale (16 px/m), from above. Run beside `anhes_apollo.py` and `ff_flat_apollo.py`.
- `dolris_apollo.py`, `instes_apollo.py`: Dolris and Instes in the Apollo palette, front, sides and back.
- `dolris_room.py`, `instes_room.py`: their rooms at person scale (16 px/m), as agreed around the commons (Dolris's facing north, Instes's with a gap eaten in its west face).
- The room scripts draw the rooms only; the world viewer stands the gods in them from the registry. Run them from any scratch directory; each writes `NAME.png` and `NAME_1x.png` there and prints the footprint's north-west corner pixel.

## Style rules

- Flat chibi field sprites, 20 x 28 px for a 1.8 m body (16 px per metre), Apollo palette, no shading.
- No character ever gets a mouth: faces are eyes only.
- Never draw from a pure top-down view: rooms and sprites are seen from a little in front and above (a 3/4 view), so upright things show their south-facing fronts. `room3q.py` holds the shared helpers (16 px per metre of floor, 11 px per metre of height).
- Draw each side view on its own rather than mirroring the other: anything held or worn on one side (a stylus, a trowel, a hair streak) shows only from that side.
- Anything behind a limb (clasps, a cord, a hem band) stays hidden by the limb and its outline; it never paints over the outline.
- `base_template.py`: the base character all sprites start from (front edited by the user in the pixel editor, side drawn from it). No outlines in this style: parts are separated by a darker mid-tone.
- `cast_lineup.py`: all four gods side by side, front view.
- `gods_from_base.py`: the four gods' fronts redrawn from `base_template.py`'s front in its outline-free style, as sprite text for the pixel editor; writes `gods_from_base.png` (base plus gods at 12x and 2x).
- `room3q.py`: shared 3/4-view helpers used by the room scripts.
- `first_clash.py`: the first clash of the sparring bout (t = 2.53 s, the kick meeting Owzek's checking shin) as a 320 x 180 illustration upscaled x4, the fighters redrawn from their sprites in fighting poses on the sparring ground; writes `docs/combat/art/first_clash.png`.
