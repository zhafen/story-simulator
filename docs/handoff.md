# Handoff: the gods' table, then the player and the settler

Written 2026-12-29. The user plays; you are the world soul and host. Two scenes, in this order:

1. **The table on the commons** (`data/allsides`): go on with the relaxed chat with the gods. No renders needed.
2. **Shore** (`data/shore`): the player and the settler talk. Start it only when the user moves on to it.

Work on `claude/kind-cannon-l2fp4j` in emc2p, iacs and story-simulator, and push there. If the session is given
another branch, start that one from this. Read each repo's CLAUDE.md, `scripts/playthrough/README.md`
(how to run a world) and `docs/how_graph/domain_model.yaml` first.

## Start up

```bash
export SP=<this session's scratchpad>
```

Put the session's own commit trailer lines in `$SP/F`, build the Commons into `$SP/commons` (emc2p's CLAUDE.md),
then run `scripts/playthrough/up.sh`. The worlds are rebuilt from the committed saves. The gods' AI needs
`STORY_SIM_ANTHROPIC_API_KEY` in the environment.

## Scene 1: the table

- World time 722.5435, and **it is the player's turn** (`player_check_in_139`). Nothing has moved since the last passage.
- Seated: player west; Anhes and Owzek on the north side; Dolris and Instes on the south; the world soul east.
- Last passage: the `narration` row at 722.5435 with the highest `revision` in
  `data/allsides/world_history/session.yaml`. Give the user a short recap from it, then ask for their move.
  It ends with Dolris about to weigh the bread, Owzek ready to enter it in the ledger, and nobody having touched the tea.
- The user wants to chat, get to know everyone and relax. The duel debrief comes after, when they ask for it.
- Pronouns: Owzek they, Anhes he, Dolris she, Instes she.

## Scene 2: the player and the settler

- Shore is its own save: `export STORY_SAVE=data/shore` for every call. Its clock is at 0 and it has never been run.
- The user said not to run it yet; this scene is their go-ahead, but say so before the first step.
- Both stand 1.5 m apart on bare level ground by the sea: settler at (0, -8), player at (1.5, -8). No tablet, no building.
- The settler (they) is enthusiastic, tasteful and melodramatic, loves formal wear and wears rags for want of it, and goes
  through self-improvement phases. No name or history. They have `played_by: nobody`: give them a `model` row, on this world's clock, when the scene starts.
- The player is the user's creator-player (they), there to guide the settler and build with them.
- Undecided, for the user: the settler's name (suggested: the settler's own AI rates a drawn batch) and look; what the
  settler knows of the world's origin. Don't tell the settler, or invent, what isn't in the world.
- It stands at the official Shore city: on the shoreline 740 m from the city's middle, at (12.4497, 8.6936, 3.7913) Mpc/h.
- `shore_site`'s `local_frame` row says where Shore's metres lie in the whole box (`story_simulator/local_frame.py` turns places
  both ways). Up holds within 5 degrees out to 380 m from the spot: a scene larger than that needs a middle of its own.
- The viewer's Map tab is the walking map the user picked, with ground over 45 degrees as cliffs; it marks where the player is.

## How the user likes it

- Brief, easy to read aloud. Narration starts with `> narrator:` and is also recorded with `narrate.py`.
- Never suggest or hint at a move, buttons included. Pass on what is said to the player; keep hidden things hidden.
- Never invent quotes: only words from `speech` rows, and only what the player could hear.
- Never time a check-in by hand.
- Big work goes to background subagents. Pictures and renders that cost money or time only when asked.
- Commit and push at once. No pull request or merge without the user's explicit go-ahead.
- Record topics in `emc2p/docs/manifest/discussions.yaml` and update the Commons. The how-graph audit stays at 123.

## Pages (private to the user; update in place)

- Commons: https://claude.ai/artifact/V1NkBggu4k671yAh1ZyBpk
- World Viewer (Allsides table): https://claude.ai/artifact/UBojTGMvrh6sz2EsWruaLs
- Shore World Viewer: https://claude.ai/artifact/RBNdn94kTBWWd3rQcZtTWs
- Allsides explorer: https://claude.ai/artifact/Kzs3fJTtia5jYRugg2zQtA
- Render explorer: https://claude.ai/artifact/1FsjwsF2TJiVxZeK7c45uh

## Waiting, not to be started unasked

- **Characters:** the player's look is `docs/images/characters/player.png`; the settler has the base
  body (`base.png`) until their look is chosen. Shore's viewer shows both, from `picture` rows; more can be drawn along the
  way. The gods have no look in this style yet and keep their pixel sprites.
- **Renders:** haze is dark by default (`apps/cosmic_web/render.py`). Before Shore city is rendered at its new place, the sea
  must be laid out again. Known bugs: the `ground` light with a rock set, and renders without a rock.
- **emc2p:** the integration branch waits for the user's sign-off to main. After that: write `world/` on demand, append
  to `write_log.jsonl`, stop re-logging the schema at each start, and drop `work_state` from iacs once it pins the new emc2p.
- **story-simulator:** still pins an older emc2p; the picture step needs the newer one, tried on copies of the saves first.
- **Rules:** friction, and the duel debrief. A likely bug in `story_simulator/character.py`, `_positions`, is unchecked.
