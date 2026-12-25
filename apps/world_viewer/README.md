# World viewer

`template.html` is filled in by `scripts/build_world_viewer.py`. It is built
phone-first (390 px wide, no sideways scroll, 44 px touch targets) and still
works on a desktop; one self-contained file, no network.

At the top, always in reach: the world and bout time, a slider over every
moment the save's `world_history/` recorded (long quiet gaps are squeezed to
1.2 s of slider so a fight or a pile-up of voices gets the room; ⏮ ⏭ step to
the previous or next recorded moment, ▶ plays), ticks for each spoken line
(cream) and event (blue), ✸ for each hit, and the current event with whoever
is speaking. Under it four tabs, all following the slider:

- **Chat**: the conversation as bubbles in time order (the player on the
  right), speaker, bout time, words. Lines are read from check-in `outcome`
  rows by `scripts/world_viewer_timeline.py` (a quoted line followed by its
  syllable count is a line begun; its speaker is voted across every check-in
  that retells it). A line still being said shows as much as had been heard
  (4.5 syllables/s); a line cut off shows only what was heard ("Th—") with
  what was meant beneath. Lines sit in threads; for now one, the encounter's
  ground, and a line only needs a `thread` to go elsewhere (e.g. per topic).
- **Events**: every event begun by then, newest first, its state then, its
  description, and its outcome once complete.
- **Log**: every `world_history/` row with a world time, grouped by time,
  newest (at the slider) first, each as entity, component and fields; filter
  by entity, component or text; rows with no time in an "Unplaced" group.
  The rows ride in the page gzipped and are unpacked by the browser's
  DecompressionStream.
- **3/4 view** (collapsible): the map below, then its legend, the energy
  cards, search, "Jump to…" and the tapped entity's card.

The 3/4 view draws all of a save's world as one continuous, pannable map,
looking down 40° from straight down (`--angle`, never 0): floor at 16 px per
metre east-west and 16·cos 40° north-south, heights lifted 16·sin 40° px per
metre; the hand-drawn art is squashed to match and bodies stand upright, each
with a shadow. It opens on the encounter's fighters. Search finds any entity
by id, name or description and flies to it; `#entity_id` in the URL does the
same; tapping anything shows its registry description. Drag or one finger
pans; pinch, the wheel or the + and − buttons zoom.

The latest encounter (an event other events name as involved, such as the
sparring bout) is replayed by the slider. Its fighters
are drawn at the slider's time from their position and velocity history in
`world_history/`: straight between recorded contacts, with each hop's arc in
height. The legend shows each fighter's speed. Each fighter's two energy pools
are shown as cards under the map, labelled with their name (the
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
slider marks each hit and jumps to it.
Two thin rings on the ground around the player's feet (the fighter whose id
is `player`) show their strike reach, centre to centre as the bout uses it:
kick 1.05 m (brass, solid; 0.9 m leg travel plus the opponent's 0.15 m
half-depth) and punch 0.85 m (cream, dashed; 0.7 m plus 0.15 m). A dotted line
joins the two fighters' feet. The legend under the map, not the drawing,
carries their numbers, so no label ever overlaps another: the two reaches, the
gap and how long the player would take to close to kick range moving forward
as fast as possible, in seconds and in 0.2 s polls (e.g. "gap 1.75 m · 0.31 s
(1.6 polls) to kick range"), or "in kick range". When the sprites cover most
of the line, it is drawn offset to the side (screen-left) with thin leaders
back to each fighter's feet. Fastest forward is the agreed jump model with the
whole store going forward (docs/combat/jumping_movement.md, "Agreed model
(2026-12-23)", explorer option `airall`): 0.15 s hops with v_z = g·0.15/2, whose
½·m·v_z² (≈ 20.3 J at the player's 75 kg `mass`) is paid at every launch and
again at every landing; everything else in the store goes into forward speed,
v = √(v² + 2·spare/m), starting from the store at the slider's time and the
player's current speed toward the opponent, with the store refilling at 900 W
(capped at 300 J) in the air. From rest on a full store the first hop goes
about 2.73 m/s. Both are drawn under the sprites.
In this projection a ground circle is an ellipse on screen, cos 40° as deep
as it is wide. The map's scale label (east-west) sits at the top left.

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

## Rebuilt by the sim each turn

The sim can rebuild the page itself after every export of the save, so the
page always shows every tab (Chat, Events, Log, 3/4 view) as of the latest
registry write. It is off unless `STORY_SIM_VIEWER_OUT` is set in the
environment the sim (the `story-simulator-mcp` server, or any in-process
driver) runs in:

```bash
export STORY_SIM_VIEWER_OUT=/abs/path/world_viewer.html
# optional: the rest of build_world_viewer.py's options, shell-quoted
export STORY_SIM_VIEWER_ARGS="--towers /abs/tower.html --art relere_commons=/abs/art/commons.png@24,48 ..."
```

`story_simulator/world_viewer_refresh.py` hooks the save's export (every
`update_registry` write re-exports `world/` and `world_history/`) and calls
`build_world_viewer.write_viewer` in-process. Beside the page it writes
`<out>.stamp.json`: `world_time` (the slider's latest time), `rows` (history
rows in the Log), `history_sha256` (of the exported yaml), `built_at` and
`seconds`. An export that leaves the history, options and save unchanged is
not rebuilt. The sim cannot publish a Claude artifact, so the orchestrating
Claude publishes the page after each turn, using the stamp to see it is
fresh. A failed rebuild (bad options, a missing art file) logs a warning and
the registry write carries on. Relative paths in `STORY_SIM_VIEWER_ARGS` are
read from the sim's working directory, so absolute ones are safer. Restart
`story-simulator-mcp` (`pkill -f story-simulator-mcp`) for it to see a change
to either variable.

A rebuild of the Illacc save (about 3,000 history rows, five art places and
the towers) takes about 0.6 s; the save's yaml is read with libyaml's C
parser, without which it took about 4 s.
