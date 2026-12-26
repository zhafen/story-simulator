# Map and world-geography generation: review

Written 2026-12-26. Feeds three open questions in the how graph: "How is the world built?", "How are geographic features developed?" and "How are structures built?".

**How sources are marked.** Unmarked links are pages opened for this review through a fetch tool that summarises them. **[s]** means only a search result was seen, not the page. arxiv.org could not be opened from here, so every paper is [s].

## Summary

- **The relevant Chris Arsenault is very probably GitHub's [chris-arsenault](https://github.com/chris-arsenault?tab=repositories).** That account holds a detailed physical world generator and a lore-history generator, both close to this project. Nothing found links the account to the user, so the user should confirm.
- **The most useful idea there** is to simulate the land in fine detail, turn it into a short list of named features (a peak, a river system, a lake), and give the simulation only those features plus a small summary per map cell.
- **Classical methods still suit coherent land best.** They are seeded, cheap and inspectable. The LLM papers found mostly pair the model with a layout stage, checker or solver.
- **Try first:** a small seeded region generator that treats recorded places as fixed, then writes its features out as entities. Let agents propose structures as relations ("beside the river, 12 m wide"), with code choosing and checking the coordinates.
- **Gap to close first:** neither emc2p's builtins nor `manifest/builtins.yaml` has a component for an outline or a path. A box from `dimensions` cannot describe a river, a coast or a road.

## 1. Chris Arsenault

### Evidence for the match

GitHub's user search lists [several people with the name](https://github.com/search?q=Chris+Arsenault&type=users). Of the five profiles opened, only `chris-arsenault` shows world-generation work. The others show [web development and music](https://github.com/chrisstanarsenault?tab=repositories), [AI orchestration tools](https://github.com/chrisarseno?tab=repositories), [one student repository](https://github.com/carsenault595?tab=repositories) and [nothing public](https://github.com/wake5150?tab=repositories).

- **High confidence:** this account did the work below.
- **Good but unproven:** this is the person the user meant. The match rests on name and subject only.
- **False lead:** one search summary called Arsenault the developer of Cogmind. That is wrong: it is [Josh Ge](https://www.gamedeveloper.com/author/josh-ge) [s].

### The Canonry Game (C#, Godot)

[the-canonry-game](https://github.com/chris-arsenault/the-canonry-game) is "a civilization simulation where you don't command anyone". It has 583 commits, the [latest seen on 12 August 2026](https://github.com/chris-arsenault/the-canonry-game/commits/main).

- **Land is built in causal order.** Plates move, then mountains, rivers, impacts, volcanoes, ice and coasts follow, over four epochs ([map design](https://raw.githubusercontent.com/chris-arsenault/the-canonry-game/main/docs/systems/04-map-spatial.md)). The code has [54 layer files](https://github.com/chris-arsenault/the-canonry-game/tree/main/src/Engine.WorldGen/PhysicalGeneration/Layers).
- **Fine detail stays outside the simulation.** Land is computed on small triangles, 24 to a hex. The simulation gets one summary per hex. The [contract proposal](https://raw.githubusercontent.com/chris-arsenault/the-canonry-game/main/docs/design/runtime-physical-geography-contract-proposal.md) says "a fact enters the kernel when a consumer exists".
- **Features are extracted, not authored.** [One class](https://raw.githubusercontent.com/chris-arsenault/the-canonry-game/main/src/Engine.WorldGen/PhysicalGeologicalFeatureIdentification.cs) finds peaks, craters, river systems and lakes, giving each an id, kind, anchor, magnitude and size. That is almost an entity already.
- **The map grows without contradicting itself.** The whole area is generated once, but only a [small starting "heart"](https://raw.githubusercontent.com/chris-arsenault/the-canonry-game/main/docs/systems/26-growing-map.md) is live. Cells are revealed as characters arrive. Ice can cover a cell but never deletes its terrain.

No licence was found (none in the README; the usual `LICENSE` path returned 404). Use the ideas and do not copy code without permission.

### The Canonry / Penguin Tales (TypeScript)

[the-canonry](https://github.com/chris-arsenault/the-canonry) is a "procedural worldbuilding suite", free for non-commercial use only (PolyForm Noncommercial).

- [Lore Weave](https://raw.githubusercontent.com/chris-arsenault/the-canonry/main/apps/lore-weave/README.md) grows a small seed into a graph of entities, relations and events, using growth templates, simulation systems and eras.
- [Cosmographer](https://raw.githubusercontent.com/chris-arsenault/the-canonry/main/apps/cosmographer/README.md) places entities on planes of *meaning* (such as lawful to chaotic). It is not a geographic map.

### Agents of Glass (Python)

[agents-of-glass](https://github.com/chris-arsenault/agents-of-glass) runs a tabletop game with one game-master agent and four player agents. Its README describes no map generation, but it is relevant to the agent-orchestration question.

## 2. Classical generation

| Method | What it gives | Limits here |
|---|---|---|
| Noise ([FastNoiseLite](https://github.com/Auburn/FastNoiseLite)) | Cheap, seeded height and variation | No causes: rivers and ranges do not follow from it |
| Plate tectonics ([Cortial et al. 2019](https://diglib.eg.org/handle/10.1111/cgf13614) [s]) | Continents, ranges and island arcs, steerable by the user | Planet scale, far larger than the recorded world |
| Uplift plus river erosion ([Cordonnier et al. 2016](https://hal.archives-ouvertes.fr/hal-01262376) [s]) | Believable ridges and branching rivers, with high-level control | Outputs a height grid that needs feature extraction |
| Polygon maps ([mapgen2](https://github.com/amitp/mapgen2)) | About 1,000 polygons instead of 1,000,000 tiles; regions can be named, with rivers on edges and roads between | Stylised, not physical |
| Wave function collapse ([original](https://github.com/mxgmn/WaveFunctionCollapse)) | Local patterns from an example; can complete a partly made map | Can hit contradictions; its rules are local |
| Road and building grammars ([Parish and Müller 2001](https://history.siggraph.org/?p=116923) [s]) | Streets, blocks, lots and buildings that follow terrain and population | Aimed at whole cities |
| Settlement growth ([Emilien et al. 2012](https://hal.archives-ouvertes.fr/hal-00694525) [s]) | Villages on any terrain; roads attract houses and houses extend roads | No code found |

Two points matter most here:

- **Polygon maps are the closest fit to entities.** Each region already has neighbours, a boundary and room for a name.
- **Village growth is the closest fit to agent-built structures.** [AgentCraft](https://ceur-ws.org/Vol-3217/paper3.pdf) [s] does something similar in Minecraft and also writes the settlement's history.

## 3. Learned and LLM-driven generation

**Diffusion terrain.** [Terrain Diffusion](https://github.com/xandergos/terrain-diffusion) makes unbounded, seeded terrain, exporting height in metres plus climate. A coarse map can steer it, including one converted from Azgaar's generator. It strongly recommends an NVIDIA GPU, and its finest listed model is 30 m per pixel, too coarse for places built at human scale.

**LLMs setting up generators.** A [2025 paper](https://arxiv.org/abs/2512.10501) [s] uses two agents to configure existing generation tools, and reports a 20% higher task success rate than one agent. The model picks settings; it does not draw the land.

**LLMs laying out places.**

- [Holodeck](https://arxiv.org/html/2312.09067v2) [s] has the LLM state relations (near, beside, against an edge) and a solver find positions. Objects have x, y, width, depth and rotation, close to this project's data.
- [World Craft](https://arxiv.org/abs/2601.09150) [s] turns text into a playable small-town scene. Its authors say general LLMs struggle with complex geometric constraints.
- [WorldX](https://github.com/YGYOOO/WorldX) has an image model paint the map and a vision model find its regions. It looks good quickly, but the picture becomes the source of truth, the reverse of what is wanted here.

**Reinforcement learning.** [PCGRL+](https://arxiv.org/abs/2408.12525v1) [s] trains level-editing agents and supports tiles frozen in place, which is a direct analogue of "keep what is recorded". It needs training and a reward per map type, so it is poor value for one world.

**Agent-built worlds.**

- [SwarmWorld](https://www.alphaxiv.org/abs/2608.26081) [s] has LLM agents build lasting artifacts in a physically constrained world, tested by a deterministic simulator. Reports of its agent count disagree.
- [VibeWorlding](https://huggingface.co/papers/2608.15265) [s] checks collisions and floating objects with plain geometry, and uses a model only to judge intent.

**Consistency.** [LLM-MapRepair](https://aclanthology.org/2026.acl-long.2222/) [s] finds that maps LLM agents build from text accumulate contradictions. It keeps the full edit history so conflicts can be traced and rolled back. `world_history/` already offers the raw material for that.

**Broader survey:** [Maleki and Zhao 2024](https://arxiv.org/abs/2410.15644v1) [s].

## 4. Repositories

Stars and dates are as shown on GitHub on 2026-12-26. "To entities?" is this review's judgement; no tool was run.

| Repository | What it does | Language | Licence | Activity | Output | To entities? |
|---|---|---|---|---|---|---|
| [the-canonry-game](https://github.com/chris-arsenault/the-canonry-game) | Physical world generation inside a game | C# | None found | Aug 2026 | Hex and triangle fields, feature list | Very well in concept; code not reusable as is |
| [Fantasy-Map-Generator](https://github.com/Azgaar/Fantasy-Map-Generator) (Azgaar) | Full fantasy maps: land, states, towns, routes | JavaScript, moving to TypeScript | [MIT](https://raw.githubusercontent.com/Azgaar/Fantasy-Map-Generator/master/LICENSE) | 6.3k stars; [Dec 2026](https://github.com/Azgaar/Fantasy-Map-Generator/commits/master) | [GeoJSON, CSV, JSON](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/GIS-data-export) | Yes. Browser app with no documented headless mode; a [third-party wrapper](https://glama.ai/mcp/servers/jz6spqiujn) [s] drives it |
| [worldengine](https://github.com/Mindwerks/worldengine) | Plates, rain shadow, erosion, biomes | Python 3.11+ | MIT | 1.1k stars; [Dec 2026](https://github.com/Mindwerks/worldengine/commits/master), newest are dependency bumps | Protobuf or HDF5 grids, images | After feature extraction; world scale |
| [mapgen4](https://github.com/redblobgames/mapgen4) | Paintable wilderness, mountains and rivers | JavaScript/TypeScript | Apache-2.0 | 995 stars; [Dec 2026](https://github.com/redblobgames/mapgen4/commits), badged unmaintained | Rendered map; no data export described | Method yes, needs export code |
| [mapgen2](https://github.com/amitp/mapgen2) | Polygon islands | ActionScript | Not confirmed | 1.4k stars; badged "No Maintenance Intended" | Polygons, bitmap | Method yes, code obsolete |
| [fastscapelib](https://github.com/fastscape-lem/fastscapelib) | Landscape evolution algorithms | C++/Python | GPL-3.0 | 51 stars; [Jun 2025](https://github.com/fastscape-lem/fastscapelib/commits) | Library; output format not checked | After extraction; check GPL fit |
| [FastNoiseLite](https://github.com/Auburn/FastNoiseLite) | Noise library | Many; Python not listed | MIT | 3.7k stars; [Jun 2026](https://github.com/Auburn/FastNoiseLite/commits) | Numbers | Building block only |
| [WaveFunctionCollapse](https://github.com/mxgmn/WaveFunctionCollapse) | Tile maps from examples | C# | [MIT](https://raw.githubusercontent.com/mxgmn/WaveFunctionCollapse/master/LICENSE) | 25.7k stars; [Mar 2026](https://github.com/mxgmn/WaveFunctionCollapse/commits/master) | Bitmap, tilemap | Tiles to entities; best for interiors |
| [TownGeneratorOS](https://github.com/watabou/TownGeneratorOS) (watabou) | Medieval towns | Haxe (inferred) | GPL-3.0 | 2.0k stars; [Apr 2019](https://github.com/watabou/TownGeneratorOS/commits/master) | Web version [exports GeoJSON](https://watabou.itch.io/medieval-fantasy-city-generator/devlog/112574/073-bug-fixes-geojson-export) [s] | Yes, from the web version; terms for its output not found |
| [MapGenerator](https://github.com/ProbableTrain/MapGenerator) | American-style city streets | TypeScript | LGPL-3.0 | 1.5k stars; [Jan 2022](https://github.com/ProbableTrain/MapGenerator/commits/master) | STL, PNG, SVG | Awkward |
| [terrain-diffusion](https://github.com/xandergos/terrain-diffusion) | Learned terrain and climate | Python | MIT | 1.6k stars; [Aug 2026](https://github.com/xandergos/terrain-diffusion/commits) | GeoTIFF in metres, API | After extraction |
| [Holodeck](https://github.com/allenai/Holodeck) | LLM plus solver for 3D rooms | Python | Apache-2.0 | 587 stars; [Aug 2024](https://github.com/allenai/Holodeck/commits) | 3D scenes; format not checked | Method maps directly |
| [World-Craft](https://github.com/HerzogFL/World-Craft) | Text to small-town scene | Not shown | MIT code, separate art terms | 58 stars, 11 commits; partial release | Not documented | Unknown |
| [WorldX](https://github.com/YGYOOO/WorldX) | Prompt to painted world with agents | TypeScript | MIT | 1.7k stars; [Oct 2026](https://github.com/YGYOOO/WorldX/commits), alpha | Image plus detected regions | Weakly |
| [gdpc](https://github.com/avdstaaij/gdpc) | Python building in Minecraft | Python | MIT | 35 stars; [Sep 2026](https://github.com/avdstaaij/gdpc/commits) | Minecraft blocks | No, ideas only |

## 5. Recommendation

These are design judgements drawn from the above, not findings from a source.

### A. Seeded region generator that respects the record (try first)

Divide an area into polygons and fix the cells holding recorded entities. Fill in height, water and ground cover around them, then extract named features as entities with a position, size, material and description. Store the seed and the cell data as a file beside the save, and put only features in the registry.

- **For:** repeatable, no GPU, small enough to write in Python, and agents read ordinary entities. Growth works as in The Canonry Game: generate once, reveal on arrival.
- **Against:** needs an outline/path component and a rule for conflicts. Simple versions look stylised.

### B. Agents propose, code places (use for structures)

An agent names what it wants built and its relations to existing things. Code finds a free spot, checks overlap, slope, water and access, then records it or returns the reason for refusal. Roads and houses then grow together, as in the village paper.

- **For:** suits NPCs building what their tasks need, and avoids relying on LLM geometry.
- **Against:** needs a set of relations and a solver, and is only as good as the land beneath it.

### C. Import a finished map from Azgaar's generator

- **For:** the richest result for the least code, MIT licensed, with GeoJSON output.
- **Against:** no way was found to make it respect places already recorded. It brings its own states and cultures, and it is regional, not human, in scale. Best as a one-off backdrop for the distant mortal world.

### D. Learned terrain

- **For:** the most realistic land.
- **Against:** GPU, coarse scale, and still needs feature extraction. Leave until realism matters.

**Order:** A for the land, then B on top. Avoid free-form LLM coordinates and image-first maps as the source of truth.

**A small first trial:** generate one area of a few kilometres that includes Relere, and pass it only if:

1. no recorded entity moves or ends up under water;
2. every river runs downhill to a lake, the sea or the map edge;
3. the same seed gives the same map;
4. an agent given only the exported entities can correctly say what lies between two places.

**Rule to settle first:** the record wins over the generator. Generated land becomes fixed once a character has seen it or an event refers to it.

## What could not be checked

- Whether the GitHub account belongs to the Chris Arsenault the user meant. Its linked site, ahara.io, could not be opened.
- All arXiv papers beyond search results, so their claims are the authors' own.
- Whether any of these tools run as described.
