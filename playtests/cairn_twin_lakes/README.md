# Cairn playtest: Trouble in Twin Lakes

A kit for a tabletop playtest played by AI agents. The rules are
**Cairn 2e** and the adventure is **CAS-1: Trouble in Twin Lakes**, both
by Yochai Gal under CC-BY-SA 4.0 (see [ATTRIBUTION.md](ATTRIBUTION.md)).
The adventure is played as written, starting from its own hooks. This
kit is separate from the story-simulator world saves; nothing here
touches `data/`.

## Files

| File | Who reads it | What it is |
|---|---|---|
| `rules_reference.md` | everyone | Cairn 2e digest for players |
| `character_patch.md`, `character_mireille.md`, `character_ebon.md`, `character_hester.md` | that character's player, and the Warden | one character sheet each, with a first-person "who I am" |
| `party.md` | Warden | the party at a glance, the seed, and every die rolled to make them |
| `warden_reference.md` | Warden only | Cairn 2e digest for adjudicating: saves, reactions, morale, combat, procedures |
| `adventure_brief.md` | **Warden only** | secret prep: both mysteries solved, every location, NPCs, monsters, tables, clock, opening scene |
| `ATTRIBUTION.md` | everyone | credits and license |

## How a session runs

- **The Warden** (Cairn's name for the GM) is the orchestrating agent. It
  reads everything here, rolls **all** the dice, keeps the clock and the
  secrets, and narrates. Every piece of in-world narration starts with
  `> narrator:`.
- **Each character is played by its own subagent.** That subagent is
  given only `rules_reference.md` and its own `character_<name>.md`. It
  never sees `adventure_brief.md`, `warden_reference.md`, `party.md` or
  any other character's sheet. It learns everything else through the
  Warden's narration.
- **Turns go round-robin:** Patch → Mireille → Ebon → Hester, then back to
  Patch.
  - On a turn, the player says what the character does, says, or asks,
    or passes.
  - The Warden resolves the action, calling for saves and rolling them
    itself, narrates the result, and passes the latest narration to the
    next player.
  - In combat, the Warden collects every PC's declared action for the
    round first, then rolls and narrates the whole round (Cairn's
    side-based initiative).
- **Bookkeeping.** The Warden tracks HP, Attributes, Fatigue, item uses,
  gold and conditions for each PC, along with the adventure clock in
  `adventure_brief.md`. Players record what the Warden tells them.
- **Start** with the suggested opening scene in `adventure_brief.md`
  (section 12). The Omen in `party.md` has already been "read aloud",
  and each sheet repeats it.

## After every round

Append the round to `transcript.md` (each player's action as written, the
Warden's rulings and rolls, the `> narrator:` text), then refresh the
Conversation Topics page (a row per round under `cairn_playtest` in emc2p
`docs/manifest/discussions.yaml`), the registry tab and any viewer whose
data changed, so everything stays consistent round by round.

## Warden: reveal on request, not up front

Describe a scene in two or three sentences: only what anyone would notice at
a glance. Details (marks, prints, what's in a drawer, what an NPC knows) come
out only when a player looks, asks or acts for them, and only as far as that
look or question reaches. NPCs answer what they're asked, in their own
manner, and don't volunteer the rest. Leave players room to ask "what else?"
(Rule added after round 2, where the Warden handed over too much unprompted.)
