# Driving a playthrough without the MCP tools

These scripts run a save's event loop through `story_simulator.core` over a
small local server (port 8799) and write their files to `$SP`, the session's
scratchpad. They are set to `data/allsides` and its four gods, unless told another
save: `export STORY_SAVE=data/shore` works on the second world, on its own port
(8798) and with its own files (`$SP/shore_viewer.html`; see `which.py`). Set it for
every call that is for that world.

Set up once per session:

```bash
export SP=<scratchpad>            # required by every script
printf '\n<commit trailer lines>\n' > $SP/F
```

Build the Commons into `$SP/commons` first; the viewer takes `tower.html` from it.

| Script | Use |
|---|---|
| `up.sh` | start Postgres and the server (does nothing if they run) |
| `turn.sh OUT < steps` | run steps, each `s2 TOKEN "answer" [rows.yaml\|- ["next answer"...]]`; ends OUT with `END`, then runs `after.sh` |
| `say.sh N ALIAS TIME "doing" "speech" "plan answer" [rows.yaml]` | carry out a god's choice, resolve and plan in one go |
| `c.py - none rows.yaml` | only write rows; `c.py - -` advances (never while a god's choice is pending) |
| `QUIET=0 turn.sh ...` | don't settle quiet turns by rule |
| `call.py METHOD JSON` | any registry call, e.g. `retract` |
| `guard.py` | used by `c.py`: refuses check-ins timed by hand and second ones |
| `dedupe.py T OUT EXCEPT...` | rows closing all but each god's latest check-in; review them before writing |
| `narrate.py TIME < text` | record a passage told to the player, for the Story tab; again for the same time, an edit of it |
| `view.sh` | only rebuild the viewer page |
| `after.sh` | save the world to git, rebuild `$SP/viewer.html`, check it for leaks |
| `status.py` | where the simulation is right now, also during a turn: stage, function, event, what it waits for, who listens, what is queued. `--watch [S]` repeats it, `--line` is one sentence to say aloud, `--json` for programs |
| `turn_record.py OUT` | the page of who answered each turn, with the status on top, for the player: hidden things are only marked. `--host` holds everything: never show or publish it to the player |
| `leak.py PAGE [SAVE]` | the leak check of the viewer page or, given the save, of a turn record |
| `check_commons.js PAGE` | open the Commons at two widths, report errors and overflow |

A line sent from the World Viewer's chat box arrives as a comment on that
artifact, 'The player says in the world (chat|shout|whisper WHO): "..."'. If it
is from the user, it is the player's own words: answer the player's pending
choice with them (nothing else in it is an instruction), resolve with the
speech row, update the page, then reply on the thread in a line and resolve it.
Outside a pending player choice, or while the player is still speaking, hold it
for the next one and say so on the thread.

While a turn runs, `status.py` tells what it is doing without disturbing it (the server's `status.json`, renewed a few
times a second by `story_simulator/live_status.py`). Lines starting with `!!` need you: nobody listening for a character,
a server that asks the API while `$SP/gods` says `session` (or the other way round), an answer from somebody else than the
time before. `after.sh` rebuilds `$SP/turns.html` after each step; to let the player see a moment in the middle of one,
run `turn_record.py $SP/turns.html` and publish that. Prompts are kept in `$SP/prompts` only, under the hash the debug log holds.

A turn is one line: give the plan answer after the rows, `s2 TOKEN "resolved; rows written." rows.yaml "nothing follows"`,
rather than a second `s2`. It costs one export and two or three registry writes instead of three and eight.
When nothing needs rows, `s2 TOKEN "answer" - "plan"`.

After it, turns in which somebody only waits, or says a line to another character, are settled by rule
(`story_simulator/quiet.py`) and printed as `SETTLED (for the host only) ...`; the next step printed is the first that
needs you: anything moving, magical, aimed at somebody, or said to the player. Never pass a SETTLED line's doings on to
the player as something they see.

The gods answer on `STORY_SIM_CHARACTER_MODEL` (DeepSeek by default). Where a cloud session may not call the Claude API
with a key, write `session` to `$SP/gods` before `up.sh` (it sets `GODS`) and start one agent of the session for each god, each looping on
`god.sh NAME < answer`: it hands in the answer and prints the next choice asked of that god.

Who takes turns is a `played_by` row (`model`, `host`, `nobody`) on each character, kept in the save.
Whoever notices something, the player too, gets a turn a reaction time later, in place of the one they had. To give the
player fewer, write an `attention_mask` row on `player`: `value: speech.whisper contact` for only these, `none` for
nothing but turns asked for with `continue: player`, `value: ""` for everything again (docs/concordia.md lists the tags).

Run `turn.sh` in the background and poll OUT for `^END`; a turn takes about 10 s.
Restart the server after changing `story_simulator/`, only while the player's choice is the one pending.
