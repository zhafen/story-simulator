# Allsides reference tables

Reusable source tables from the Allsides world, the
`allsides/world/` folder of the `zhafen/stories` repository, written as emc2p EC
yaml. One entity per table row, one yaml per source table. Every entity key
starts with `allsides_` so it can't collide with Illacc's own entities.

Each row becomes:
- `description`: `Name: Description`, as the source writes them.
- `object.type`: what the row is (spell, magic archetype, creature, ...).
- `likelihood`: the source's Likelihood column, a weight for drawing the row
  at random (0 means never drawn at random). This component type is new, in
  `manifest/builtins.yaml`.
- `reference_value`: one row per other non-empty column, with `quantity` set to
  the column name, `text` set to the cell as written, and `value` set where the
  cell is a number. Units are only set where the source makes them clear.

| File | Source | Entities |
|---|---|---|
| `archetypes.yaml` | `magic/archetypes.xlsx` | 25 magic archetypes |
| `spells.yaml` | `magic/{exciter,hefter,mover,water_sculptor}/spells.xlsx` | 11 spells, each linked to its archetype with `magic_archetype` (new component type, a directed_relation) |
| `creatures.yaml` | `creatures/creatures.xlsx` | 2 creatures (Zher, Puppeh), plus Food Chain Rank |
| `events.yaml` | `events.xlsx` | 5 event types (kinds of event, not scheduled `event`s), plus Number / Max Number |
| `historical_events.yaml` | `historical_events.xlsx` | 5 historical events: Start/End in years, Participants, Number of Stories |
| `artifacts.yaml` | `artifacts/artifacts.xlsx` | 4 magical artifacts |
| `secrets.yaml` | `secrets.xlsx` | 2 world secrets, plus Secrecy |
| `languages.yaml` | `languages/languages.xlsx` | 4 constructed languages: phoneme counts, phoneme lists, consonant/vowel chains |
| `settings.yaml` | `settings/nodes.xlsx`, `settings/Lightblood/zones.xlsx` | 1 node (Lightblood) and its 7 zones. Each zone has `parent` set to the node, since a zone is spatially bound to it. X/Y/Z/DX/DY/DZ, Population and Founding/Ending Time are reference values with no units, because the source gives none. They are not `position`/`dimensions`, because Allsides coordinates are not on Illacc's map. |
| `magic_reference_values.yaml` | `magic/magic.ipynb` (printed output), `magic/physics.py` | 6 characteristic magic-output energies (J) and 2 specific heat capacities (J/g/K) |

## Left out

- Everything about individual characters: `world/characters/` (characters.xlsx,
  per-character traits and motifs), `stories/`, `our_world/`, and the
  top-level notebooks (`notes.ipynb`, `world_story.ipynb`).
- `.ipynb_checkpoints/` and `__pycache__/`.
- Prose-only notebooks with no tables: the species notebooks (Arohk, Bauth,
  Kauar, Node Souls), the per-archetype notebooks, and `magic.ipynb`'s
  explanation of the First Magic equation. The species that appear only in
  those notebooks are not rows of `creatures.xlsx`, so they are not
  extracted here.
- `settings/*.tld` (not tables) and `organizations/`.
- `languages.xlsx`'s `Phonemes Dir` column, a path on the author's machine,
  and its unnamed index column.
- The code in `magic.py`/`physics.py`. Only the specific heats from
  `physics.py` were kept. `TheFirstMagic`'s three 100 h knowledge scales were
  left with the equation they belong to.

## Loading

These files are **not** loaded by `start_world`. Its first-open loader reads
exactly one source, in this order: `world_history/`, then `world/`, then a
recursive glob of the whole save. It only does this when the registry is
empty. `data/illacc` already has `world_history/`, so this folder is skipped.
To bring the tables into the registry, either:
- pass a file's contents to `update_registry`, or
- run `registrar.update(input_dirs=["data/illacc/allsides"])` on the open
  registrar.

Either way, the tables then become part of the world and are re-exported into
`world/` and `world_history/`.
