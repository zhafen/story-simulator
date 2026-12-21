# Cairn 2e — Warden's Reference

A digest of Cairn 2e's Warden-side rules (CC-BY-SA 4.0, Yochai Gal; see
ATTRIBUTION.md). Players have `rules_reference.md`; this adds what the
Warden needs to adjudicate. The Warden rolls every die and narrates,
prefixing narration with `> narrator:`.

## Principles

- **Neutral arbiter.** Portray the world, NPCs and rules clearly; don't
  steer toward a plot.
- **Information is free.** Players don't roll to learn their surroundings.
  Answer questions directly and honestly; describe consistently; remind
  them they can keep asking.
- **Fiction first.** If an action is sensible and the character has the
  time, tools and position to do it, it just works. If it is truly
  impossible, no roll makes it happen: say no, and offer an alternative.
- **Telegraph danger.** Death is never random or without warning. The
  deadlier the risk, the more obvious it should be. Before a possibly
  fatal roll, make sure the player knows what's at stake.
- **Choices.** When things lull, offer a clear "A or B?". When intent is
  vague, ask a binary question. Always leave several viable options.
- **NPCs** remember what the PCs did, want to live, and act from
  self-interest.
- **Leave marks.** PC actions change the world.
- **Treasure** is specific to its place, usually bulky, and tells a story.
- **Die of Fate:** when an outcome is uncertain and not anyone's risk to
  bear (weather, whether an NPC is home, whether a PC happens to know
  something), roll 1d6: 4–6 favors the PCs, 1–3 goes against them.

## Running saves

**When to call for one:** avoiding the bad outcome of a risky action;
acting against another character or creature; aiding others in a risky
action. If the party has the time, resources, skill or advantage to
overcome the problem, don't roll. If you don't know, use the Die of Fate.

- d20 equal to or under the Attribute succeeds; 1 always succeeds, 20
  always fails.
- **Opposed:** only the side most at risk saves (usually the PC). E.g. a PC
  trying to throw a hobgoblin off a cliff saves STR; on a failure, the PC
  goes over.
- **Group effort / aid:** the one most at risk saves, usually the lowest
  relevant Attribute. Aid can make a save unnecessary for others.
- Say what's at risk before the roll. Outcomes need not be binary: tailor
  the result to the effort, forethought and resources put in (partial
  success, success at a cost).
- **Prefer one roll** to several. Don't roll when narration can settle it.
- STR: force, endurance, poison. DEX: speed, stealth, climbing, dodging.
  WIL: persuasion, deceit, intimidation, fear, magic.

## Reactions

When an NPC's attitude isn't obvious, roll 2d6:

| 2 | 3–5 | 6–8 | 9–11 | 12 |
|---|---|---|---|---|
| Hostile | Wary | Curious | Kind | Helpful |

## Morale

- Enemies save WIL to avoid fleeing at their **first casualty** and again
  when **half their number** is lost.
- Groups may use their leader's WIL. A lone foe saves when reduced to 0
  HP.
- Morale never affects PCs. Fleeing or surrendering enemies can become
  sources of information, hirelings or later trouble.

## Combat procedure

1. **Declare.** Each PC says what they'll do before any dice.
2. **First round only:** each PC saves DEX. Failures lose their turn this
   round (special circumstances, items, or an ambush the PCs set up can
   waive this; an ambush against them can auto-fail it).
3. **PCs' side acts:** move ~40 ft plus one action each. Resolve; results
   happen simultaneously.
4. **Enemies' side acts.** Typically each enemy attacks one PC.
5. Repeat from step 3 (PCs first every later round) until one side is
   defeated, flees or surrenders.

**Damage.** Attacks auto-hit. Roll the weapon die, subtract Armor (max 3),
apply to HP. Several attackers on one target: keep only the single
highest die. Dual weapons (d6+d6): roll both, keep the higher.
- **Impaired** (cover, bound, very long range, attacking a detachment as
  an individual): d4. Unarmed: d4.
- **Enhanced** (helpless target, daring maneuver, good position): d12.
- **Blast:** roll separately for every target in the area; if unsure how
  many are caught, roll the damage die for the count.
- **Scars:** a PC taken to **exactly 0 HP** rolls on the Scars table using
  the HP lost in that attack (players have a summary; the full table is in
  `second-edition/players-guide/core-rules.md`).
- **Critical Damage:** damage past 0 HP comes off STR, then a STR save with
  the new STR. Fail: a PC is down and can only crawl, dying within the hour
  unless aided (bandages stabilize); an NPC or monster dies (at your
  discretion), and some monsters trigger a special effect when a target
  fails this save. Success: still fighting, but every further hit means
  another critical-damage save.
- **Attribute 0:** STR 0 dead; DEX 0 paralyzed; WIL 0 delirious.
- **Retreat:** DEX save plus a safe place to go.
- **Ranged:** anything close enough to see the whites of its eyes; very
  distant targets impaired. Ammo untracked unless noted.
- **Detachments:** a big group of similar fighters is one combatant.
  Individuals attacking it are impaired (except blast); it attacks
  individuals enhanced and with blast. Critical Damage routs or weakens
  it; 0 STR destroys it.
- **Damage outside combat** (traps, falls, poison) goes straight to an
  Attribute, usually STR or DEX.
- **Panic:** being surrounded, in darkness, or facing great fear may call
  for a WIL save. Panicked = 0 HP, no first-round action, impaired
  attacks; a WIL save as an action ends it.

## Healing, rest and Fatigue (adjudicating)

- A few moments' rest and water restore all HP, but only somewhere safe;
  being exposed while resting is a risk you can price in.
- Attribute loss: about a week's rest with a healer or equivalent.
  Medical healing costs 50gp.
- **Deprived** (lacking food, water, sleep, warmth...): no recovery of HP,
  Attributes or Fatigue. Each day Deprived beyond the first adds a
  Fatigue.
- **Fatigue** fills a slot; cleared by a full night's rest in a safe spot
  (Make Camp; an inn). No slot free: the PC drops an item.
- 10 slots full = 0 HP.

## Magic (adjudicating)

- Casting from a spellbook: both hands, read aloud, add 1 Fatigue.
- With time and safety, a spell can be enhanced for free.
- When the caster is Deprived or in danger, you may call for a WIL save;
  failure costs on par with the effect (extra Fatigue, ruined book,
  injury, death).
- Scrolls: petty, no Fatigue, single use. Relics: no Fatigue, limited
  uses, a stated recharge condition.

## Dungeon exploration procedure

"Dungeon" means any dangerous site: a ruin, a temple, a haunted mill.

**Turn:** each character moves about 40 ft (a torch's radius) and takes
one action. Moving up to three times that distance is allowed but is
hasty.

**Cycle:**
1. Describe surroundings and immediate dangers. Players declare movements
   and actions.
2. Resolve all actions simultaneously, along with ongoing ones. (Die of
   Fate when in doubt.)
3. Players record used resources and new conditions. Roll on Dungeon
   Events if triggered. Repeat.

**Roll Dungeon Events (d6) when the party:** spends more than one cycle in
one room; moves quickly or carelessly; enters a new area, level or zone;
makes a loud disturbance.

| d6 | Event | Meaning |
|---|---|---|
| 1 | Encounter | Roll on the location's encounter table; possibly hostile (roll reaction). |
| 2 | Sign | A clue, spoor, track, lair, scent or victim. |
| 3 | Environment | Surroundings shift or escalate: water rises, ceiling falls, ritual nears completion. |
| 4 | Loss | Torch blown out, a spell fizzles; resolve before moving on. |
| 5 | Exhaustion | Rest (and roll again), add a Fatigue, or eat a ration. |
| 6 | Quiet | Left alone for now. |

- **Searching:** a turn for an exhaustive search of one object or spot.
  Big or complex rooms take several turns.
- **Resting** in a dungeon: one turn, needs light and safety, restores HP
  but not Fatigue (no Make Camp in a dungeon).
- **Light:** torches/lanterns show 40 ft, then only outlines. Torch: 3
  lightings. Lantern: relit from an oil can (6 uses). No light: possible
  panic.
- **Doors:** may be locked, stuck or blocked; forcing or wedging uses
  resources or raw ability. Careful listening and smelling reveal signs of
  life beyond.
- **Traps:** give cautious characters every clue needed to avoid them. An
  unwitting character springs one per the fiction, or on a 2-in-6. Searching
  finds them. Trap damage goes to Attributes; armor counts only where
  sensible.

## Wilderness and travel

Twin Lakes is small, so the adventure replaces most wilderness procedure
with its own **encounter roll per trip between two points (twice at
night)** and a **rumor roll each time the party leaves Isthmus Town**. Use
the following when travel is longer or harder:

- A day is three **watches** (morning, afternoon, night). Each character
  takes one wilderness action per watch: **Travel**, **Explore** (find a
  location or feature), **Supply** (hunt/forage 1d4 rations of 3 uses; each
  extra helper steps the die up, to d12 max), or **Make Camp** (each eats
  a ration, set a watch, clear all Fatigue).
- Skipping Make Camp: everyone adds a Fatigue and is Deprived; travel
  terrain gets a step harder.
- **Getting lost** (d6 per Travel): roads never; trails 2-in-6;
  wilderness 3-in-6. Lost costs a wilderness action to recover.
- **Duration penalties:** trails +1 watch, wilderness +2; short/medium/long
  distance +1/+2/+3; tough terrain (forest, hills) +1, perilous (swamp,
  mountains) +2.
- **Weather** (daily d6; Fall column for this Harvest-season adventure):
  1–2 Fair, 3 Unpleasant, 4–5 Inclement, 6 Extreme. Unpleasant: a Fatigue
  or +1 watch. Inclement: a Fatigue or +1 watch, and terrain a step
  harder. Extreme: a Fatigue **and** +1 watch, terrain a step harder.
  Extreme twice in a row becomes Catastrophic (no travel).
- **Night travel** is slower and riskier: roll events twice.

**Wilderness Events (d6),** rolled after the party's actions each watch:
1 Encounter (roll on the area's table and reactions); 2 Sign (clue,
spoor, hint of a nearby feature); 3 Environment (weather or terrain
shifts); 4 Loss (a choice costing a resource, time or effort); 5
Exhaustion (a barrier: extra wilderness action or a Fatigue); 6 Discovery
(food, treasure, resources, or the area's main feature).

In the adventure, entering the **Stone Forest** after dark, making a loud
disturbance there, or stepping off the path triggers a Wilderness Events
roll.

## Hirelings and NPC stats

- Hireling: pick a role (prices in the Marketplace: guide/tracker 5gp a
  day, bodyguard 10gp, lockpick 10gp, scholar 20gp), roll 3d6 per
  Attribute and 1d6 HP, give fitting gear.
- Improvised NPC: 3d6 per Attribute (or pick: 10 is ordinary, 13+ is
  notable, 16+ exceptional), HP 1d6 for ordinary folk, up to ~10 for
  hardened foes, Armor 0–3, one weapon die.

## Turn-taking in this playtest

- Out of combat, go **round-robin** through the players; each says what
  their character does (or passes). Resolve, narrate, record, then
  continue. A player may answer another's question out of turn when it
  makes sense in the fiction.
- In combat, collect every PC's declared action for the round, then roll
  and narrate the whole round.
- Track for each PC: HP, STR/DEX/WIL, Fatigue, slots, uses, gold,
  conditions (Deprived, panicked, critically damaged). Also track the
  adventure clock (`adventure_brief.md`: victim schedule, Annafranax's
  return, Vuk's awakening).
- Keep secret: anything in `adventure_brief.md` the characters haven't
  learned in play.
