# World viewer

`template.html` is filled in by `scripts/build_world_viewer.py`, which reads a
save's current state and draws all of it as one continuous, pannable map in
the 3/4 view of `scripts/sprite_drafts/README.md` (16 px per metre of floor,
heights lifted 11 px per metre). Search finds any entity by id, name or
description and flies to it; `#entity_id` in the URL does the same; tapping
anything shows its registry description. Drag or one finger pans; pinch, the
wheel or the + and − buttons zoom, from a 1 m stool up to the whole great tablet.

The latest encounter (an event other events name as involved, such as the
sparring bout) gets a time slider under the map, with play (at real time),
pause and 0.1 s step buttons, from its start to the latest recorded time. Its fighters
are drawn at the slider's time from their position and velocity history in
`world_history/`: straight between recorded contacts, with each hop's arc in
height. It shows bout and world time, each fighter's speed and the gap between
them, and marks each check-in on the slider. Each fighter's two energy pools
are shown as bars in the map's bottom corners, labelled with their name (the
fighter further south at the start on the left, the other on the right):
"offense", the store (of 300 J), and "defense", the binding energy (of
1500 J), each with its value in joules, read from the `energy` rows in
`world_history/`. Between rows the store refills at 900 W (up to 300 J, not
past the next row's value) and the binding holds, so a spend or a hit shows
as an instant drop at its row rather than a ramp.
A lighter segment after the offense bar shows how much the store will refill
(at 900 W, up to 300 J) before that fighter's next poll (every 0.2 s from the
bout's start), with the amount in brackets.
Each contact between the fighters (their `collision` rows in `world_history/`,
one per body, joined on time and point of contact) shows for 0.22 s of bout
time from the contact, fading: a starburst (brass, cream, white core, speed
lines) at the point of contact, projected like the fighters (a sprite's height
spans the body's 1.8 m, so the contact's height lifts it up the sprite), its
area growing with the strike's energy (radius 10 map px at 100 J, about 14 at
200 J); and each fighter struck flashes white, stronger with the binding
energy they lost (faint at about 19 J, near full at about 112 J). A ✸ above the
slider marks each hit and jumps to it; 0.1 s steps landing within the window
show it too.
Two thin rings on the ground around the player's feet (the fighter whose id
is `player`) show their strike reach, centre to centre as the bout uses it:
kick 1.05 m (brass, solid; 0.9 m leg travel plus the opponent's 0.15 m
half-depth) and punch 0.85 m (cream, dashed; 0.7 m plus 0.15 m). A dotted line
joins the two fighters' feet, labelled with the gap and how long the player
would take to close to kick range moving forward as fast as possible, in
seconds and in 0.2 s polls (e.g. "1.75 m · 0.31 s (1.6 polls) to kick
range"), or "in kick range". When the sprites cover most of that line, it is drawn
offset to the side (screen-left) with thin leaders back to each fighter's feet. Fastest forward is the agreed jump model with the
whole store going forward (docs/combat/jumping_movement.md, "Agreed model
(2026-12-23)", explorer option `airall`): 0.15 s hops with v_z = g·0.15/2, whose
½·m·v_z² (≈ 20.3 J at the player's 75 kg `mass`) is paid at every launch and
again at every landing; everything else in the store goes into forward speed,
v = √(v² + 2·spare/m), starting from the store at the slider's time and the
player's current speed toward the opponent, with the store refilling at 900 W
(capped at 300 J) in the air. From rest on a full store the first hop goes
about 2.73 m/s. Both are drawn under the sprites.
In this projection a ground circle stays a circle on screen (floor is 16 px
per metre both ways).
The slider runs to the latest position or energy row. The map's scale label
sits at the top left, out of the bars' way.

`art/` holds hand-drawn pictures of places (made by the scripts in
`scripts/sprite_drafts/`: `owzek_room.py`, `anhes_room.py`, `dolris_room.py`,
`instes_room.py`, `commons.py`; save their `_1x.png` here). The gods are not in
the art: they stand where the registry puts them, drawn from their sprites.
Anything without art is drawn from its position and dimensions: the great
tablet as a framed slab, each Tower's floors as ledges with parapets, its
stairs as switchback flights. The Towers themselves are carved spire by spire
from the code they stand for, measured by `scripts/relere_towers.py` from a
built infrastructure-tower page, and stand out of recesses in the great
tablet's face. An entity whose current dimensions have no size (the dropped
mountain and cliff) is left off the map but can still be searched for.

Current build for the Illacc save (sibling checkouts of emc2p and iacs):

```bash
(cd ../emc2p && uv run python apps/infra_tower/build.py /tmp/tower.html . ../iacs ../story-simulator)
A=apps/world_viewer/art
uv run python scripts/build_world_viewer.py data/illacc OUT.html --towers /tmp/tower.html \
  --art owzek_counting_house=$A/owzek_counting_house.png@24,48 \
  --art anhes_room=$A/anhes_room.png@24,48 \
  --art dolris_room=$A/dolris_room.png@24,48 \
  --art instes_room=$A/instes_room.png@24,48 \
  --art relere_commons=$A/commons.png@24,48
```

`@X,Y` is the pixel of the place footprint's north-west corner in the art
(what each room script prints).
