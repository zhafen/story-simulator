# Pisloop: an ordinary morning

A test of how the world's mortals live, move about and might form
civilisations: three mortals placed in a river-ford hamlet, Pisloop, far
from Relere, with an open event for the morning they wake into. It was
never played past its opening, and it was never part of the Illacc story.
This file is the whole record of it.

## Where it came from

- **Prompt** (2026-12-21, about 20:20 UTC): "Test how the world's mortals
  move about and form civilizations: place characters somewhere for an
  adventure." (recorded in emc2p `docs/manifest/discussions.yaml`, topic
  `cairn_playtest`).
- **Recorded** in story-simulator commit `225ff6e` (2026-12-21 20:32 UTC,
  "Place three mortals in Pisloop, a river-ford hamlet far from Relere"),
  which wrote all 14 entities below into `data/illacc/world/` and
  `data/illacc/world_history/` and added the people rules group and
  `story_sim_rule_mortals_live_beyond_relere` to
  `docs/how_graph/domain_model.yaml`. The residents' gender and orientation
  were drawn from the character demographics at seed 2026; names came from
  `name_entity` (seeds 41 to 45).
- **Never touched again**: no later commit changed any of these rows. Every
  row has time 0 s. The event was left `in progress` with no `outcome`; no
  check-ins were ever made for the residents. The next prompt moved the
  mortals test to a Cairn party instead (`playtests/cairn_twin_lakes/`).
- **Moved out of Illacc** at the user's request ("This test was not part of
  Illacc. Record just with markdown", a comment on the event in the world
  viewer, 2026-12-25). The 89 rows were deleted from `data/illacc/world/`,
  `data/illacc/world_history/` and the Postgres registry in the same commit
  that added this file; `48436b1` is the last commit whose save still holds
  them (`git show 48436b1:data/illacc/world_history/session.yaml`). The
  registry's state before the removal is kept as the Postgres schema
  `save_02a0070ea446dee926cef81e_pre_pisloop_removal`.

Positions are metres on Relere's map (origin at the commons table, x east,
y north, z up); Pisloop is about 25 km south-east of it. Times are world
seconds.

## The event's description and outcome

Description, verbatim:

> An ordinary morning in Pisloop, soon after sunrise: cool, the river a little high from rain upstream, mist lifting off the water. Obrad is at the ford, Celets at her vats, Hofon at the well. The first scene of mortal life written in Illacc, and the opening of the adventure the three are about to have. Morning is told here in words: world time counts only seconds since the world began, with no time of day.

Outcome: none. The event was recorded with `event_state: in progress`
(start 0 s, duration 14400 s) and never resolved, so it has no `outcome`
row.

## Map

| entity | type | x | y | size x × y × z (m) |
|---|---|---|---|---|
| `pisloop` | place | 20000 | -15000 | 100 × 70 × 0 |
| `pisloop_alehouse` | alehouse | 20005 | -15000 | 10 × 7 × 4.5 |
| `pisloop_dye_works` | workshop | 20025 | -15025 | 8 × 6 × 3 |
| `pisloop_empty_cottage` | house | 19990 | -14985 | 6 × 5 × 3 |
| `pisloop_ford` | ford | 20040 | -15000 | 22 × 5 × 0.5 |
| `pisloop_ford_house` | house | 20022 | -14995 | 6 × 5 × 3.5 |
| `pisloop_marker` | standing stone | 20062 | -14992 | 0.5 × 0.8 × 1.6 |
| `pisloop_river` | river | 20040 | -15000 | 22 × 400 × 0.6 |
| `pisloop_stepping_stones` | stepping stones | 20040 | -15000 | 22 × 0.6 × 0.6 |
| `pisloop_well` | well | 20008 | -15010 | 1.2 × 1.2 × 0.8 |
| `obrad` | mortal | 20029 | -15000 | 0.3 × 0.5 × 1.75 |
| `celets` | mortal | 20026 | -15024 | 0.25 × 0.4 × 1.62 |
| `hofon` | mortal | 20009 | -15008 | 0.32 × 0.5 × 1.83 |

## Entities, in full

### The event

#### `pisloop_ordinary_morning` (event)

**description** (time 0 s):

> An ordinary morning in Pisloop, soon after sunrise: cool, the river a little high from rain upstream, mist lifting off the water. Obrad is at the ford, Celets at her vats, Hofon at the well. The first scene of mortal life written in Illacc, and the opening of the adventure the three are about to have. Morning is told here in words: world time counts only seconds since the world began, with no time of day.

**event**

| duration | start_time |
|---|---|
| 14400 | 0 |

**event_state:** in progress (time 0 s; never changed)

**involved_entity:** `pisloop`, `obrad`, `celets`, `hofon`

### The hamlet

#### `pisloop` (place)

**position**

| time | x | y | z |
|---|---|---|---|
| 0 | 20000 | -15000 | 0 |

**dimensions**

| time | x | y | z |
|---|---|---|---|
| 0 | 100 | 70 | 0 |

**description** (time 0 s):

> Pisloop, a mortal hamlet in Illacc at a river ford, far from Relere: about 25 km south-east of the gods' home, which no one here has ever seen or knows the way to. Three households on the west bank of a shallow river that runs north to south, a trodden green with a shared well at its middle, and one more cottage standing empty. A cart track comes in from the west, crosses the river by the stepping stones and goes on east into alder woods. On the far bank, just above the water, stands an old stone marker nobody remembers the meaning of. The name blends piscina (Italian/Spanish, "pool") and verloop (Dutch, "course, flow"), as a river's pool and its run (name_entity seed 41).

**name_source**

| language | meaning | word |
|---|---|---|
| Italian/Spanish | pool, basin | piscina |
| Dutch | course, flow | verloop |

### Places and things in Pisloop

#### `pisloop_alehouse` (alehouse)

**position**

| time | x | y | z |
|---|---|---|---|
| 0 | 20005 | -15000 | 0 |

**dimensions**

| time | x | y | z |
|---|---|---|---|
| 0 | 10 | 7 | 4.5 |

**description** (time 0 s):

> The alehouse, Hofon's home and trade: the largest building in Pisloop, timber-framed with a thatched roof, 10 m by 7 m, on the cart track where it reaches the green. One long room with a hearth, two tables and benches, a brewing corner at the back with a copper and three casks, and a loft where Hofon sleeps and travellers bed down for a coin. A bundle of barley straw over the door marks it as the place to drink.

#### `pisloop_dye_works` (workshop)

**position**

| time | x | y | z |
|---|---|---|---|
| 0 | 20025 | -15025 | 0 |

**dimensions**

| time | x | y | z |
|---|---|---|---|
| 0 | 8 | 6 | 3 |

**description** (time 0 s):

> The dye-works, Celets's home and workplace: a timber shed 8 m by 6 m on the riverbank just downstream of the ford, with a sleeping loft, three wooden vats under an open lean-to (woad for blue, weld for yellow, one standing empty) and drying poles strung with cloth. The water below it runs faintly blue. It was her aunt's until last winter.

#### `pisloop_empty_cottage` (house)

**position**

| time | x | y | z |
|---|---|---|---|
| 0 | 19990 | -14985 | 0 |

**dimensions**

| time | x | y | z |
|---|---|---|---|
| 0 | 6 | 5 | 3 |

**description** (time 0 s):

> The empty cottage: a small wattle-and-daub house, 6 m by 5 m, at the north-west edge of the green. The family who lived in it moved downriver last spring; its door is propped shut with a log and nettles grow against its walls.

#### `pisloop_ford` (ford)

**position**

| time | x | y | z |
|---|---|---|---|
| 0 | 20040 | -15000 | 0 |

**dimensions**

| time | x | y | z |
|---|---|---|---|
| 0 | 22 | 5 | 0.5 |

**description** (time 0 s):

> The ford: the one place for a long way up and down the river shallow enough to cross, a 5 m wide band of gravel bed where the cart track meets the water, knee-deep in an ordinary season. Carts can't manage it; people cross on the stepping stones and animals wade.

#### `pisloop_ford_house` (house)

**position**

| time | x | y | z |
|---|---|---|---|
| 0 | 20022 | -14995 | 0 |

**dimensions**

| time | x | y | z |
|---|---|---|---|
| 0 | 6 | 5 | 3.5 |

**description** (time 0 s):

> The ford house, Obrad's home: a one-room cottage of river stone with a turf roof, 6 m by 5 m, the nearest house to the ford, its door facing the first stepping stone. A pry bar, a mallet and a coil of rope hang by the door.

#### `pisloop_marker` (standing stone)

**position**

| time | x | y | z |
|---|---|---|---|
| 0 | 20062 | -14992 | 0 |

**dimensions**

| time | x | y | z |
|---|---|---|---|
| 0 | 0.5 | 0.8 | 1.6 |

**description** (time 0 s):

> The old marker: a squared standing stone, 1.6 m tall and darker than any rock nearby, on the far (east) bank about 8 m north of where the stepping stones come ashore. Ivy and thick moss cover most of it; where the moss has peeled, worn grooves show that something was once cut into its west face, toward the hamlet. No one in Pisloop remembers who set it or what it means, and no one has cleared it.

#### `pisloop_river` (river)

**position**

| time | x | y | z |
|---|---|---|---|
| 0 | 20040 | -15000 | 0 |

**dimensions**

| time | x | y | z |
|---|---|---|---|
| 0 | 22 | 400 | 0.6 |

**description** (time 0 s):

> The river at Pisloop: clear, brown-bottomed water about 22 m wide, flowing north to south past the hamlet. Knee-deep (about 0.5 m) at the ford, deeper and faster just below it. Shown here only for the 400 m stretch that passes the hamlet.

#### `pisloop_stepping_stones` (stepping stones)

**position**

| time | x | y | z |
|---|---|---|---|
| 0 | 20040 | -15000 | 0 |

**dimensions**

| time | x | y | z |
|---|---|---|---|
| 0 | 22 | 0.6 | 0.6 |

**description** (time 0 s):

> The stepping stones: fourteen flat-topped grey stones in a line across the ford, about 1.5 m apart, each some 60 cm across, their tops a hand above the water in an ordinary season. Obrad's father set them, and Obrad resets them after every flood. The seventh, mid-river, has begun to rock.

#### `pisloop_well` (well)

**position**

| time | x | y | z |
|---|---|---|---|
| 0 | 20008 | -15010 | 0 |

**dimensions**

| time | x | y | z |
|---|---|---|---|
| 0 | 1.2 | 1.2 | 0.8 |

**description** (time 0 s):

> The well: a round stone well-head 1.2 m across and 0.8 m high in the middle of the green, about 8 m deep, with a wooden windlass, a rope and one shared bucket. Everyone draws water here and stops to talk; a ring of blackened stones beside it is where the hamlet lights a fire on feast nights.

### The three residents

#### `obrad` (mortal)

**description** (time 0 s):

> Obrad, a mortal living in Pisloop, 61, the ford-keeper who resets the stepping stones; he lives in the ford house. Gruff, slow to speak and slower to change his mind, he trusts only what he has seen with his own eyes. About 1.75 m tall, broad and a little stooped, with weathered tan skin, iron-grey hair cut close to the head and heavy grey brows. A sleeved tunic of undyed brown wool, belted, sleeves pushed up; big scarred hands; dark leather boots, wet to the ankle. Name from porad (Polish, "advice") and obdob (Czech, as in období, "period, season") (name_entity seed 45).

**gender**

| time | pronouns | value |
|---|---|---|
| 0 | he/him | man |

**sexual_orientation**

| time | value |
|---|---|
| 0 | straight |

**form**

| time | shape |
|---|---|
| 0 | particle body, to be drawn from the base character (about 1.75 m tall in reality) |

**dimensions**

| time | x | y | z |
|---|---|---|---|
| 0 | 0.3 | 0.5 | 1.75 |

**position**

| time | x | y | z |
|---|---|---|---|
| 0 | 20029 | -15000 | 0 |

**name_source**

| language | meaning | word |
|---|---|---|
| Polish | advice (a form of porada) | porad |
| Czech | fragment of období, period or season | obdob |

**memory** (no time; in order):

1.
> I am Obrad. I keep the ford at Pisloop: fourteen stepping stones my father set and I reset after every flood. I live in the ford house, a stone's throw from the first of them.

2.
> This morning I want to wade out and look at the seventh stone. It rocked under my foot yesterday, and if it turns over, someone goes into the river.

3.
> Celets's aunt was my oldest friend. Since she died I keep an eye on the girl, though she would rather I didn't. She keeps asking about the old stone on the far bank. I tell her to leave it be, and she doesn't listen.

4.
> It rained hard upstream two nights ago. The water is a hand higher than it should be, and my knees are not what they were.

#### `celets` (mortal)

**description** (time 0 s):

> Celets, a mortal living in Pisloop, 19, the hamlet's dyer; she lives alone at the dye-works by the river. Quick, restless and curious, she asks questions faster than anyone can answer them and acts before she has finished thinking. About 1.62 m tall and slight, with light olive skin, short black hair she crops unevenly herself and thin straight brows. A sleeved tunic of indigo-dyed linen, darker at the cuffs; hands and forearms stained blue to the elbow; soft brown boots. Name from cepat (Indonesian/Malay, "quick") and wallets (name_entity seed 42).

**gender**

| time | pronouns | value |
|---|---|---|
| 0 | she/her | woman |

**sexual_orientation**

| time | value |
|---|---|
| 0 | lesbian |

**form**

| time | shape |
|---|---|
| 0 | particle body, to be drawn from the base character (about 1.62 m tall in reality) |

**dimensions**

| time | x | y | z |
|---|---|---|---|
| 0 | 0.25 | 0.4 | 1.62 |

**position**

| time | x | y | z |
|---|---|---|---|
| 0 | 20026 | -15024 | 0 |

**name_source**

| language | meaning | word |
|---|---|---|
| Indonesian/Malay | quick, fast | cepat |
| English |  | wallets |

**memory** (no time; in order):

1.
> I am Celets, the dyer. My aunt left me the dye-works by the river when she died last winter, and I live there alone now, among the vats.

2.
> I want to know what the old stone on the far bank says. There are marks under the moss, I'm sure of it. This morning, once the woad vat is stirred, I mean to cross over and scrape it clean.

3.
> Hofon sells my blue cloth to the travellers who stop at his alehouse and keeps a share. He says it's a fair share. I've started counting, and I'm not sure it is.

4.
> My woad vat smells wrong this morning, sour instead of sweet. If it has spoiled, I have nothing to dye blue until the next harvest.

#### `hofon` (mortal)

**description** (time 0 s):

> Hofon, a mortal living in Pisloop, 36, keeper of the alehouse at the ford, where he brews, cooks and beds travellers; he lives in its loft. Warm, talkative and always counting, he is charming to strangers and a little too eager to turn anything into coin. About 1.83 m tall, soft around the middle, with deep brown skin, short neat dark hair and high arched brows. A sleeved tunic of good russet wool under a clean apron; polished black boots. Name hand-shortened from the generated Hofonary, from hoffen (German, "to hope") and dictionary (name_entity seed 42).

**gender**

| time | pronouns | value |
|---|---|---|
| 0 | he/him | man |

**sexual_orientation**

| time | value |
|---|---|
| 0 | bisexual |

**form**

| time | shape |
|---|---|
| 0 | particle body, to be drawn from the base character (about 1.83 m tall in reality) |

**dimensions**

| time | x | y | z |
|---|---|---|---|
| 0 | 0.32 | 0.5 | 1.83 |

**position**

| time | x | y | z |
|---|---|---|---|
| 0 | 20009 | -15008 | 0 |

**name_source**

| language | meaning | word |
|---|---|---|
| German | to hope | hoffen |
| English |  | dictionary |

**memory** (no time; in order):

1.
> I am Hofon. I keep the alehouse at the ford: I brew my own barley ale, and I feed and bed whoever crosses at Pisloop. I talk to everyone; it's how I hear the news.

2.
> I want more travellers. A plank bridge over the river would bring the carts that can't take the stones, and carts mean coin. I have the timber promised, if only Obrad would agree.

3.
> Obrad won't hear a word about a bridge. The stones are his father's and his, and he looks at me as if I meant to pull down his house. I like the old man. I wish he'd see sense.

4.
> Fewer people have crossed this year than last, and my last brew turned sour in the cask. I owe the barley seller downriver more than I've told anyone.
