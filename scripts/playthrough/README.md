# Driving a playthrough without the MCP tools

These scripts run a save's event loop through `story_simulator.core` over a
small local server (port 8799) and write their files to `$SP`, the session's
scratchpad. They are set to `data/illacc` and its four gods.

Set up once per session:

```bash
export SP=<scratchpad>            # required by every script
printf '\n<commit trailer lines>\n' > $SP/F
```

Build the Commons into `$SP/commons` first; the viewer takes `tower.html` from it.

| Script | Use |
|---|---|
| `up.sh` | start Postgres and the server (does nothing if they run) |
| `turn.sh OUT < steps` | run steps, each `s2 TOKEN "answer" [rows.yaml]`; ends OUT with `END`, then runs `after.sh` |
| `say.sh N ALIAS TIME "doing" "speech" "plan answer" [rows.yaml]` | carry out a god's choice, resolve and plan in one go |
| `c.py - none rows.yaml` | only write rows; `c.py - -` advances (never while a god's choice is pending) |
| `call.py METHOD JSON` | any registry call, e.g. `retract` |
| `guard.py` | used by `c.py`: refuses check-ins timed by hand and second ones |
| `dedupe.py T OUT EXCEPT...` | rows closing all but each god's latest check-in; review them before writing |
| `after.sh` | save the world to git, rebuild `$SP/viewer.html`, check it for leaks |
| `check_commons.js PAGE` | open the Commons at two widths, report errors and overflow |

Run `turn.sh` in the background and poll OUT for `^END`; a god's answer takes 10 to 15 s.
Restart the server after changing `story_simulator/`, only while the player's choice is the one pending.
