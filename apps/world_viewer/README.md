# World viewer

`template.html` is filled in by `scripts/build_world_viewer.py`. It is built
phone-first (390 px wide, no sideways scroll, 44 px touch targets) and still
works on a desktop; one self-contained file, no network.

At the top, always in reach: the world and bout time, a slider over every
moment the save's `world_history/` recorded (long quiet gaps are squeezed to
1.2 s of slider so a fight or a pile-up of voices gets the room), the event
timeline under it (display only: a tall blue tick where each event begins, a
short grey one where it ends; spoken lines and hits have no ticks for now),
and the current event with whoever is speaking. ⟲ jumps back to the first
moment (and stops play); ⏮ ⏭ jump to the previous or next event boundary,
the start or end of an event (the ticks; the `,` `.` keys too); ▶ plays.
Play runs world time at real time, or 4× or 16× (the speed button next to the
clock cycles them): the squeezed gaps are for scrubbing only, so a walk at
1.4 m/s plays as a walk. Under it the tabs, all following the slider
except Debug, which moves it, and Workflow, which does both:

- **Scene** (opens first; collapsible): the map below, centred on the player
  and following them as the slider moves until you pan or zoom; "Recenter on
  player" snaps back and follows again. Then its legend and the tapped entity's
  card. The + and − buttons zoom; "All" shows the whole
  map (it is a zoom control, so it stays; search and "Jump to…" are gone for
  now). If the player is followed when ▶ starts, the view keeps following
  them through the whole play; only a pan or zoom stops it.
  Over each speaker a speech bubble shows the last line they began by the
  slider's time (as much as had been heard while it is being said, clamped
  to two lines), until it is 5 s of world time old, then fading out over
  1 s. Bubbles are placed lowest first, each moved up clear of the others
  and of the scale label and zoom buttons (losing its tail when moved);
  tapping one opens Chat at that line.
- **Map** (after Scene, only when `viewer.yaml` names an entity under `map`): the
  flat maps on that entity's `flat_map` rows, with where the player is, from
  their position by way of the world's `local_frame` (`scripts/viewer_map.py`).
  Drag, pinch and zoom as in the Scene; a button on each opens the other. The
  picture is embedded; names, rings, ways and the marker are drawn over it
  (`map_tab.js`). `python apps/cosmic_web/city_map.py --viewer LAND.json SAVE_DIR`
  redraws the files in `maps/`.
- **Chat box** (bottom of Chat): the player writes a line (to everyone
  near, a shout or a whisper) and sees how long saying it takes. Sending
  posts it as a comment to Claude, which wakes the orchestrator's session;
  the orchestrator writes it into the world and updates the page. Needs the
  published page to declare the `comments` capability and that session to be
  there; elsewhere it says so and Send stays off. An unsent draft, and who
  it is for, survives the page's updates. A failed send keeps the draft and
  says whether the line may have been posted.
- **Chat**: the whole conversation as bubbles, oldest first (the player on
  the right), speaker, bout time, words. Moving the slider (or opening the
  tab) scrolls to the last line begun by then, marked with a brass ring;
  later lines stay listed, dimmed. The list scrolls by itself only then,
  never while you scroll it. Lines are read from check-in `outcome`
  rows by `scripts/world_viewer_timeline.py` (a quoted line followed by its
  syllable count is a line begun; its speaker is voted across every check-in
  that retells it). A line shows whole from the moment it is sent, marked
  "speaking…" while its speaker is busy with it (4.5 syllables/s); a line cut
  off in an old bout shows only what was heard ("Th—") with what was meant
  beneath. Lines sit in threads; for now one, the encounter's
  ground, and a line only needs a `thread` to go elsewhere (e.g. per topic).
- **Events**: every event, oldest first, grouped by start time, each as a
  collapsed card: its name, state then, duration, row count and the start
  of its description. Moving the slider (or opening the tab) scrolls to the
  last group begun by then, its heading in brass; later groups stay listed,
  dimmed. Tapping a card opens the description, the outcome once complete,
  and every `world_history/` row the event wrote (those after the slider's
  time dimmed), grouped by world time, each as entity, component and fields (long text
  clamped, tap to show all; tap an entity to filter by it). The entity,
  component and text filter above the list keeps only the cards with
  matching rows and shows only those rows. Rows no event can claim sit in
  one "Unplaced" card at the top (world setup before any event, rows with
  no time, things no event involves or names), so nothing is lost. The rows
  ride in the page gzipped and are unpacked by the browser's
  DecompressionStream.

  Each row's event is chosen when the page is built
  (`owning_event` in `scripts/world_viewer_timeline.py`), best key first:
  (1) a row on an event entity is that event's own, the one explicit link
  the save records; (2) else an event that involves the row's entity
  (`involved_entity`, or a check-in's owner) and whose span holds the row's
  time, preferring the one ending then (a check-in's resolution writes its
  rows at its end, when the next only begins), then the shortest (a check-in
  over the bout around it); (3) else the same among events whose own rows
  name the entity's id (a tree a check-in planted); (4) else, in a gap
  between the entity's events, the last one to end before it (a hop's
  positions between polls). In the Allsides save that places about 78% of
  rows; the rest are Unplaced.
  Retracted rows (taken back with `retract` or `rewind`; each export lists
  them in the save's `retracted.json`) stay in the list, greyed out, struck
  through and tagged "retracted", as does an event whose own rows all were,
  and a retracted line in Chat. They count for nothing else: not the scene,
  the slider, the current event or an energy bar. The Data tab shows them,
  marked the same way, under Show all history.
- **Data**: the registry as of the slider's time, one card per entity, by
  emc2p's shared registry data viewer (`emc2p/entity_graph/data_viewer.js`,
  inlined at build by `emc2p.entity_graph.data_viewer_js()`): the same
  logic and markup as the topics page's World registry tab, styled here.
  Tap an entity to see its description and every component, each a
  collapsible group of rows; filter by component (an entity must hold every
  selected type), with each selected type's definition (its description and
  fields) shown under the chips, or find an entity by name or field. It is
  built in the page from the same history rows as Events. By default each current-value
  component (a position, a description: the types the save's collapsed
  `world/` export cuts to one row, found by `current_value_types` comparing
  `world/` with `world_history/`) shows its latest row by then, as `world/`
  does; "Show all history" shows every row recorded by then. An entity
  appears with its first timed row.
- **Workflow** (`workflow_tab.js`): the event loop as a graph, and below it
  the call history, the Debug tab's events, newest first. The graph is what
  `story_simulator/workflow_graph.py`'s `graph()` returns, laid out by the
  page, which knows none of its nodes. The chosen event's path through it is
  lit and numbered, each step with its time or, after ⏸, how long it waited
  for an answer; the rest is dashed. The panel (at the bottom of a phone's
  screen, beside the graph on a wide one) steps from event to event (⏮ ⏭)
  and through the event's steps (← →, or the arrow keys), and tells of the
  step its question, what it did, why a character was asked, and the events
  that passed there. The last step lists the check-ins the event scheduled.
  Tapping a node goes to it, reached or not. The slider picks the last event
  by its time, and choosing an event moves the slider; the newest one, if
  still waiting, opens at the step where it waits. The path is found from
  the debug log when the page is built (`event_path` in
  `scripts/world_viewer_debug.py`).
- **Debug**: how long the simulation took, from the save's
  `debug_log.jsonl`. On top, count, median, total and own time (leaving out
  what was timed inside) by kind and name, slowest first. Then one row per
  event the loop processed, newest first: its steps, with the answers and
  function calls inside them indented, each with its duration and a bar.
  Tapping an event moves the slider to its world time and lists the rows it
  wrote; "All data at world …" opens the Data tab as of then, and an entity's
  name opens it there. The page carries the latest 40 events and says when
  it left some out; a save with no log says so.

  The log is written by `story_simulator/debug_log.py` (its docstring says
  how to time something new): one line per finished step, answer (a model's
  in-process, or the wait from a pause to the call that resumes it, for the
  host and the player apart) and function call. It holds names, aliases,
  model names, sizes and times only, never prompts, answers, argument values
  or error messages, since the player sees this page. Under an event the tab
  also leaves out a paused turn's stored answers and whispers the player is
  no party to. It is committed with the save, because a container can be
  reclaimed between a pause and its answer and the wait would be lost with
  it; past 1 MB (about 100 events) the older half is dropped. Rebuilt during
  a turn, the page shows what had finished by then.

The Scene, a 3/4 view, draws all of a save's world as one continuous, pannable map,
looking down 40° from straight down (`--angle`, never 0): floor at 16 px per
metre east-west and 16·cos 40° north-south, heights lifted 16·sin 40° px per
metre; the hand-drawn art is squashed to match and bodies stand upright, each
with a shadow. It opens centred on the player, zoomed to take in the
encounter's fighters, and keeps the player centred as the slider moves; a
drag, pinch, wheel, the + and − buttons, "All", the arrow keys or
`#entity_id` in the URL (which flies to that entity) stop following until
"Recenter on player" is tapped. Tapping anything shows its registry
description. Drag or one finger pans; pinch, the wheel or the + and −
buttons zoom.

The latest encounter (an event other events name as involved, such as the
sparring bout) is replayed by the slider. Its fighters
are drawn at the slider's time from their position and velocity history in
`world_history/`: straight between recorded contacts, with each hop's arc in
height. The legend shows each fighter's speed. Energy panels sit over the scene's
bottom corners at the slider's time: the player's bottom left, always, and
the selected target's (whatever the selection box is on) bottom right, with
its name. Each shows "Binding" (the binding energy, what the body can still
absorb) and, for the player alone, "Offense" (the store every action is paid
from; another character's is not in the page's data at all, nor are the
joules in their check-ins' prose or a strike of theirs still under way), as current / maximum J, read from every entity's `character_energy`
rows in `world_history/`. A thing with only binding shows only that; a
target with neither, or no selection, hides the right panel. A maximum is
the row's `capacity` field if it records one, else the highest value
recorded so far (the store's cap, the binding's starting 1500 J). Between
rows the store refills at 900 W (up to its cap, not past the next row's
value) and the binding holds, so a spend or a hit shows as an instant drop
at its row rather than a ramp. During the encounter a lighter segment after
the offense bar shows how much the store will refill before that fighter's
next poll (every 0.2 s from the bout's start), with the amount in brackets.
Each contact between the fighters (their `collision` rows in `world_history/`,
one per body, joined on time and point of contact) shows for 0.22 s of bout
time from the contact, fading: a starburst (brass, cream, white core, speed
lines) at the point of contact, projected like the fighters (a sprite's height
spans the body's 1.8 m, so the contact's height lifts it up the sprite), its
area growing with the strike's energy (radius 10 map px at 100 J, about 14 at
200 J); and each fighter struck flashes white, stronger with the binding
energy they lost (faint at about 19 J, near full at about 112 J).
One thin ring on the ground around the player's feet (the fighter whose id
is `player`) shows their attack distance at the slider's time, centre to
centre, read from the save's `equipment` rows: the held weapon equipped to
them (the longest, if several), where the one `unarmed` entity is equipped to
everyone fighting with no weapon; with nothing equipped there is no ring. A dotted line
joins the player's feet to whatever the selection box is on (tap an entity
on the map, or open `#entity_id`): a fighter's feet as they move, anything
else at its position. With nothing selected (or the player) there is no
line and no gap row in the legend. The legend under the map, not the drawing,
carries their numbers, so no label ever overlaps another: the attack distance
and its weapon, the
gap and how fast it is opening or closing (both fighters' motion counted), or
"in attack distance". Under it, "Closing on NAME" plans the approach: the
player's energy into moving and top cruise speed go in, and the time to attack
distance (seconds and 0.2 s polls), the speed, what it costs and the store on
arrival come out (`closePlan`). The target is taken to keep its present
velocity and the player to head for where it will be. When the sprites cover most
of the line, it is drawn offset to the side (screen-left) with thin leaders
back to each fighter's feet. The plan uses the agreed
jump model (docs/combat/jumping_movement.md): 0.15 s hops with v_z = g·0.15/2,
whose ½·m·v_z² (≈ 20.3 J at the player's 75 kg `mass`) is paid at every launch
and every landing. The chosen energy is spent at once, that much on the first
hop and the rest on speed; the speed then holds, with later hops paid from the
900 W refill, not spent on going faster. Both are drawn under the sprites.
In this projection a ground circle is an ellipse on screen, cos 40° as deep
as it is wide. The map's scale label (east-west) sits at the top left.

`art/` holds hand-drawn pictures of places (made by the scripts in
`scripts/sprite_drafts/`: `owzek_room.py`, `anhes_room.py`, `dolris_room.py`,
`instes_room.py`, `commons.py`; save their `_1x.png` here). The gods are not in
the art: they stand where the registry puts them, drawn from their sprites.
A body with a `picture` row (a drawing in `docs/images/characters/`) is shown from
that instead, cut out by `scripts/character_pictures.py`: smooth at any zoom, as
tall as the body, its feet on its spot (14 px lower beside pixel sprites, which
stand that way). If the file is missing, its sprite is drawn.

A body shows the side it faces at the slider's time: its front facing south
(towards you), its back facing north, its left or right side facing west or
east. Setting off turns it the way it goes, and it stays so once it stops. A
recorded `facing` (`manifest/builtins.yaml`) turns it where that can't be told:
seated, turned on the spot, backing away. It holds until the body next sets
off. Before any of these, or for a view it lacks, it is seen from the front.

Everything is where it was at the slider's time. A thing with a velocity
recorded as it set off (a home, a shrine, what stands in a home) glides to its
next place; one without was carried there, and jumps.

Things are drawn from back to front, in layers: bodies are in layer 1, over
houses, trees and furniture (0) even when they stand behind them. A
`drawing_layer` row (`manifest/builtins.yaml`) puts an entity, and what has it
as `parent`, in another layer.

Anything without art is drawn from its position and dimensions: the great
tablet as a framed slab, each Tower's floors as ledges with parapets, its
stairs as switchback flights. The Towers themselves are carved spire by spire
from the code they stand for, measured by `scripts/relere_towers.py` from a
built infrastructure-tower page, and stand out of recesses in the great
tablet's face. An entity whose current dimensions have no size (the dropped
mountain and cliff) is left off the map.

Current build for the Allsides save (sibling checkouts of emc2p and iacs):

```bash
(cd ../emc2p && uv run python apps/infra_tower/build.py /tmp/tower.html . ../iacs ../story-simulator)
A=apps/world_viewer/art
uv run python scripts/build_world_viewer.py data/allsides OUT.html --towers /tmp/tower.html \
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
page always shows every tab (Scene, Chat, Events, Data, Workflow, Debug) as of the latest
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
rows the Events tab carries), `history_sha256` (of the exported yaml), `built_at` and
`seconds`. An export that leaves the history, options and save unchanged is
not rebuilt. The sim cannot publish a Claude artifact, so the orchestrating
Claude publishes the page after each turn, using the stamp to see it is
fresh. A failed rebuild (bad options, a missing art file) logs a warning and
the registry write carries on. Relative paths in `STORY_SIM_VIEWER_ARGS` are
read from the sim's working directory, so absolute ones are safer. Restart
`story-simulator-mcp` (`pkill -f story-simulator-mcp`) for it to see a change
to either variable.

A rebuild of the Allsides save (about 3,000 history rows, five art places and
the towers) takes about 0.6 s; the save's yaml is read with libyaml's C
parser, without which it took about 4 s.

## Settings of one save's page

`viewer.yaml` in the save holds `config` rows (`key`, `value`): `title` (the
heading), `about` (the line under "All of ..."), `background` (the colour around
everything drawn), `reference_time` (the world time the page starts from) and `map`
(the entity whose flat maps the Map tab shows; without it there is no such tab).
Left out, the first three are Relere's. In a world without a player the scene
follows its first person, and the chat box, and the slider while nothing has
happened yet, are left out.

## Pictures

An entity with a `picture` row is drawn from that image, and one with a
`texture` row keeps its shape with that image repeated over it (ground, sea,
boards). Both name a file in `docs/images`; `data/assets/catalog.yaml` says
which model made each. To add one: write its catalogue entry with the prompt,
run `uv run python scripts/assets.py draw`, look at it, then give the entity
its row. `scripts/assets.py list --save data/shore` shows what a world uses,
and warns of images that aren't catalogued.
