# World viewer

`template.html` is filled in by `scripts/build_world_viewer.py`, which reads a
save's current state and makes one scene per place. `art/` holds hand-drawn
pictures of places (made by the scripts in `scripts/sprite_drafts/`); a place
without art is drawn from its entities' sprites.

Current build for the Illacc save:

```bash
uv run python scripts/build_world_viewer.py data/illacc OUT.html \
  --art owzek_counting_house=apps/world_viewer/art/owzek_counting_house.png@24,64,11.4 \
  --art anhes_room=apps/world_viewer/art/anhes_room.png@24,48,11 \
  --art dolris_room=apps/world_viewer/art/dolris_room.png@24,48,11 \
  --art instes_room=apps/world_viewer/art/instes_room.png@24,48,11
```

`@X,Y` is the pixel of the place footprint's north-west corner in the art;
the optional third number is the 3/4-view tilt (pixels per metre of height).
