# D4: replaying an old sparring-bout turn through `advance_until`

An experiment, not a change to the world. One short exchange of the Relere
sparring bout (save `data/illacc`) was replayed on a scratch copy, through
the code-side scheduling that has since landed (`continue: <who>` lines and
seeded check-in draws, commit e735571 `advance_until`). Every resolve and
plan pause was answered from the original record. No character choice was
new, and no god subagents were used. The live save, its schema and its
committed files were not touched.

## The turn

Bout t = 2.2 s to 2.4 s (world 3.2 to 3.4 s; bout time = world time − 1.0 s):
the "2.2 s halt / kick" moment and the defence that answers it.

- `owzek_check_in_4` (ends world 3.2): Owzek holds, guard up, mid-sentence.
- `player_check_in_4` (ends 3.2): the newcomer sees the raised guard and,
  instead of halting, switches from the planned punch to a 100 J kick at
  Owzek's legs (contact due world ~3.533).
- `owzek_check_in_5` (ends 3.4): Owzek stops speaking and raises a
  turned-out shin to meet the kick (78 J). The contact at 3.533 is recorded.
- `player_check_in_5` (ends 3.4): the newcomer is mid-kick and committed.

## How it was run

1. **Rewind.** Rebuilt `world_history/session.yaml` from the live save's
   export, cut at world clock 3.2 (exclusive), into a scratch save under
   the session scratchpad. Rules:
   - An event entity is kept only if it has an `event_state` row before 3.2.
   - Rows with `time >= 3.2` are dropped, and `world_clock` values >= 3.2.
   - On check-ins 4, which are still planned at the cut, `outcome` and
     `pending_resolution` are dropped.
   - "Corrected outcome" rows are dropped. They were retro-edits made on
     2026-12-24 and can only be recognised by their text prefix.

   This kept 134 entities and dropped 198. Clock 3.0, with only
   `owzek_check_in_4` and `player_check_in_4` pending.
2. **Open.** `core.start_world` on the scratch path gave its own schema
   (`save_c94d36a9…`). `STORY_SIM_RESPONDER=host`, viewer output unset.
   The driver called `core.advance_until` / `update_registry` in-process
   with a mock session, as the tests do. It did not go through the MCP
   tool.
3. **Drive.** `advance_until(until_time=3.4)`, then
   `advance_until(until_event="player_check_in_5")`. That second call was
   needed; see F1.
4. **Answers.**
   - Resolve: the original's first `outcome` text, `event_state: complete`,
     and the physics rows the original turn wrote (`character_energy`,
     `position`, `velocity`, `collision`, at their original times). These
     rows were attributed by reading the outcome texts. The answer string
     was the original `pending_resolution` answer, verbatim.
   - Plan: `"<who> keeps polling every t_r.\ncontinue: <who>"`. The original
     plan answers were never stored (F6), so the plan answer was inferred
     from what the original created: one next check-in per character. Code
     then created the check-in. The host then restored the original
     description and the `involved_entity: sparring_bout` link (F4).
5. **Cleanup.** Both scratch schemas were dropped. One was the scratch save.
   The other came from a first run that passed `start_world`'s arguments in
   the wrong order: it seeded a stray `MagicMock/…` save into the repo's
   working directory and its schema, and both were removed. Postgres now
   reports no such schema.

## Timeline: original vs replay

World times. "Drawn" is `check_in_duration` = U[0.15, 0.25] from seed
20261224. Neither character has a `check_in_interval`, so the default range
applies.

| # | Event | Original start + dur = end | Replay start + dur = end | Pop order (orig / replay) | Hand answers |
|---|-------|---------------------------|--------------------------|---------------------------|--------------|
| 1 | owzek_check_in_4 | 3.0 + 0.2 = 3.2 | 3.0 + 0.2 = 3.2 (seeded, not redrawn) | 1 / 1 | resolve + plan |
| 2 | player_check_in_4 | 3.0 + 0.2 = 3.2 | 3.0 + 0.2 = 3.2 | 2 / 2 (tie broken by alias) | resolve + plan |
| 3 | owzek_check_in_5 | 3.2 + 0.2 (hand) = 3.4000000000000004 | 3.2 + **0.1862** (drawn) = **3.3862** | 3 / 3 | resolve + plan |
| 4 | player_check_in_5 | 3.2 + 0.2 (hand) = 3.4000000000000004 | 3.2 + **0.2004** (drawn) = **3.4004** | 4 / 4 (second call) | resolve + plan |
| 5 | player_check_in_6 (planned) | 3.4 + 0.2 = 3.6 | 3.4004 + **0.1630** = **3.5634** | 6 / **5** | not reached |
| 6 | owzek_check_in_6 (planned) | 3.4 + 0.2 = 3.6 | 3.3862 + **0.1891** = **3.5753** | 5 / **6** | not reached |

- **Pauses.** All 8 pauses (4 events × resolve + plan) needed a hand
  answer, the same as in the original. Nothing was resolved by code alone.
  Code did write the world clock and created and timed the 4 next
  check-ins.
- **Order.** The order through check-in 5 matches. At check-in 6 it flips:
  the player now polls 0.012 s before Owzek. In the original they were tied
  at 3.6, and alias order put Owzek first.
- **Clock.** At the first "reached" the clock was 3.3862, not 3.4.
  `advance_until` leaves the clock at the last processed event; it does not
  move it to `until_time`.

### Rows

- **Physics, outcome and pending rows: identical.** The host wrote the
  original rows, so this matches by construction. The only change is the
  stamps on `event_state` / `pending_resolution`: 3.3862 and 3.4004
  instead of 3.4000000000000004.
- **Rows only in the replay:**
  - One extra generic description per code-made check-in ("owzek's
    check-in 5: owzek takes in the surroundings and may act."). The host's
    original-text description supersedes it only through write order;
    both rows have the same `time` (see B1).
  - Check-ins 6 exist with drawn timing (planned).
- **Rows only in the original:**
  - The 2026-12-24 "Corrected outcome" rows (deliberately not replayed).
  - Check-in 6/7 resolutions and the world-3.6 rows, which are past the
    replay window.
- **Lost without a hand write:** code-made check-ins involve only `who`.
  The original's check-ins also involve `sparring_bout`; that link was
  added back by hand.
- **Future-dated rows.** `owzek_check_in_5` now resolves at clock 3.3862,
  but its original rows are stamped 3.399 and 3.4 (store 300 → 222 "at bout
  2.4 s"), which is ahead of the clock. The original also wrote
  future-dated rows (3.4867, 3.533), so the format allows it. Here, though,
  the "decision instant" itself is now in the future.

### Does the replayed story still hold?

Mostly, but the texts no longer match their times:

- **Owzek's poll.** Owzek polls at bout 2.3862, not 2.4. The kick started
  at 2.25, so the foot is about 0.24 m along its path, not the "about
  0.28 m" the outcome states. Raising the shin is still in time (in place
  ~2.51, contact 2.533).
- **The player's poll.** The player polls at bout 2.4004, 0.014 s *after*
  Owzek. The original text says Owzek's choice "made at the same instant,
  was not yet visible". With independent draws there is no "same instant"
  any more. Only the 0.2 s reaction time, which code does not model, keeps
  the text right.
- **Simultaneity.** The whole bout was written around simultaneous
  0.2 s polls, and outcomes repeatedly reason "could not see the other's
  t = X choice (simultaneous poll)". Independent per-character draws remove
  that structure after one poll.

## Bugs found

- **B1: `description.time` is typed `int` (emc2p builtins).** Every
  description written at clock 3.2, 3.3862 or 3.4004 is recorded with
  `time: 3.0`. The original shows the same: check-in 2's description,
  written at clock 1.2, has `time: 1.0`, and check-ins 4–6 all have 3.0.
  - Effect: all fractional world times are truncated. When several
    descriptions land in the same second, which one is current depends only
    on the `_seq_time` write order, not on time.
  - Cause: the field schema `emc2p_component.description` / `time` has
    `type: int`. Every other time_dimension field in
    `manifest/builtins.yaml` (position, velocity, …) is a float world time.
  - Fix: probably make it `float`, in emc2p.
- **B2: `until_time` excludes events that end exactly at it, because of
  float drift.** 3.2 + 0.2 = 3.4000000000000004 > 3.4. So
  `advance_until(until_time=3.4)` would have stopped before the
  *original's* check-ins 5 too. The comparison `advance_clock(alias) >
  until_time` has no tolerance, while saves record times to 0.1 ms. Values
  like 3.4004000000000003 also go into `event_state.time`,
  `event.start_time` and `world_clock`, because `schedule_next_check_in`
  writes `now` unrounded; only the draw is rounded.

## Friction list

- **F1: "until the end of the turn" needed two calls.** With drawn
  durations the pair no longer ends together. `until_time=3.4` stopped
  after Owzek's check-in 5 (3.3862), and the player's (3.4004) needed a
  second call, `until_event=player_check_in_5`. Combined with B2, there is
  no simple `until_time` that means "this exchange".
- **F2: no way to keep two characters' polls in lock-step.** The original's
  0.2 s simultaneous polls cannot be reproduced through `continue:`.
  Workarounds:
  - Write explicit event rows, which means not using code scheduling.
  - Give each character `check_in_interval: {min: 0.2, max: 0.2}`.

  For a synchronised duel, a shared poll clock or one draw per tick would
  be needed.
- **F3: the original's hand-written check-in timing is lost.** The plan
  prompt advertises U[0.15, 0.25]. The bout's own rule was t_r = 0.20 s,
  and nothing in the save encodes it as `check_in_interval`, so the default
  range silently applied.
- **F4: `continue:` check-ins are thin.** They get a generic description
  and `involved_entity: who` only, without the bout link.
  - Getting the rich description and the `sparring_bout` link back takes
    a second hand write.
  - That write can only happen once the check-in's alias is known, i.e. at
    the *next* pause. For `player_check_in_5` that pause came after the
    clock had already moved on to 3.3862. `scheduled_check_ins` reports a
    check-in only with the next returned result.
  - The alternative, pre-writing an untimed `<who>_check_in_<n>` with its
    description, means guessing n. Doing both would create an extra
    check-in.
- **F5: rewinding is guesswork; there is no transaction time.**
  - `time` fields are valid time. For example, rows at 3.099–3.1448 were
    written at clock 3.0 by check-in 3.
  - `event`, `outcome`, `involved_entity` and `object` rows carry no time
    at all.
  - Retro-corrections can only be recognised by their text.
  - Descriptions are truncated (B1).

  So attributing rows to the turn that wrote them meant reading outcome
  prose. Undatable rows on non-event entities created later (the council,
  Anhes's room and so on) stay in the rewound copy. They are harmless here
  because they are not events, but the copy is not a true "as of 3.0"
  world. Postgres's `_seq_*` write order might allow an exact rewind, but
  it is not exported.
- **F6: plan answers are never stored.** `pending_resolution.answers`
  holds the resolve answer only. Once plan answers, the turn completes and
  nothing more is saved. So the original record cannot say *what* a plan
  answer said. It shows only what got created, and the replay's plan
  answers had to be inferred from that.
- **F7: bout time versus world time.** Prompts give world time (for
  example "world time 3.3862"). The bout's texts use bout time (world −
  1.0), so the host converts by hand at every pause.
- **F8: outcomes are not portable across timing.** Because the original
  outcomes name exact poll instants ("at bout t = 2.4 s"), replaying them
  at drawn instants yields texts that contradict the event's own end_time.
  A faithful replay needs the outcomes regenerated, and that would be new
  character judgment.
- **F9: driving in-process.** No story-simulator MCP tool was attached to
  this session, so `core` was driven directly with a mock session.
  `core.start_world(session, save_dir)` takes the session first, unlike the
  MCP tool. Getting that wrong silently creates a save dir named after the
  mock's repr in the current working directory, plus a schema for it.
