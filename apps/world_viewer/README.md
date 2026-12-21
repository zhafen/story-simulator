# World viewer

`template.html` is filled in by `scripts/build_world_viewer.py`, which reads a
save's current state and draws all of it as one continuous, pannable map in
the 3/4 view of `scripts/sprite_drafts/README.md` (16 px per metre of floor,
heights lifted 11 px per metre). Search finds any entity by id, name or
description and flies to it; `#entity_id` in the URL does the same; tapping
anything shows its registry description. Drag or one finger pans; pinch, the
wheel or the + and − buttons zoom, from a 1 m stool up to the whole great tablet.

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
