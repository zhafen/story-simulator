# Concordia as the simulation core

The event loop is Concordia's (github.com/google-deepmind/concordia).
Concordia decides what happens next and who acts. This project keeps the world
(the registry), what a character perceives, the prompts, and the judging. The
adapters are in `story_simulator/turns.py`.

What Concordia lacked and others could use too is in our fork,
github.com/zhafen/concordia, one commit per change, each with its tests and
with Concordia's defaults left as they were. Its branches build on each other:

1. `fix-truncated-replies`: a small fix, meant as the first pull request.
2. `whole-responses`: each reply is handed over separately.
3. `story-sim-support`: the rest of the table below. `pyproject.toml` pins a
   commit of it, and further changes go there.

## What maps to what

| Here | In Concordia |
|---|---|
| World time, float seconds | the time model, `NumericTimeModel` with one unit, `s` |
| A character (player included) | an entity, whose act component calls `character.choose` |
| The world itself: events that end | one more entity, whose timer is the next event's end |
| A planned check-in | that entity's one `Timer` |
| Speech, a contact, sight gained or lost, an event ending | an `Event` in the shared queue, with a tag |
| What a character wants to be disturbed by (`attention_mask`) | its `InterruptMask` |
| The host's resolve and plan | the game master's resolution component |

## In the fork

| Change | Used here for |
|---|---|
| Replies are kept whole, by who gave them (`PutativeEvent`). Before, "I tell Bob: hello" was cut at "Bob:", and its mask and timer were lost | every choice |
| `judge_fn` on `InterruptResolution`: an action is only attempted until a judge says what occurs | not used: the host judges a whole turn, so `Settling` overrides `resolve_reply`, which the same work made a method of its own |
| `audience_fn` on `EntityScheduler`: whom an event reaches beyond its tag | hearing, whispers, sight, own body |
| `reaction_fn` on `EntityScheduler`: noticing sets a new timer in place of the old one, instead of polling at once | reaction times, and the one rule for turns |
| `InterruptTerminate`: the run ends when nothing is left, where it raised an error; `max_ticks` works | "done" |
| `SimulationPaused`: an entity can leave the loop for an answer from outside, where its error was logged and the step went on without it | questions to the player and the host |
| Entities are polled in a fixed order, not in that of a set | the same run every time |

## Ours

Used as they are: `Simultaneous` (the engine and its loop),
`InterruptNextActing` (earliest of timers and events, moves time, picks who
acts), `InterruptMakeObservation`, `InterruptTerminate`, `SwitchAct`,
`FixedActionSpec`, `EntityAgent`, `NumericTimeModel`. The memory and embedders
are not used: a prompt is built from the registry every time.

Adapted, because it knows the registry:

- **Scheduler** (an `EntityScheduler`): who takes part can change during a run,
  ties are broken by rule, and when a timer fires it writes the clock, or
  stops for `advance_until`.
- **Choice** (an act component): `character.choose`, one for everyone.
- **Settling** (an `InterruptResolution`): asks the host to resolve and plan
  (or `quiet.py` settles plain talk by rule), turns `continue:` lines into
  timers, and only then turns the rows that were written into events.

## Every action is judged

A reply is only an attempt. Concordia hands it over whole, the host settles
what came of it, and what others notice is the rows that were written, not the
reply. Actions still take time and end as events. Concordia's memory bank,
which turns line breaks into spaces, is not used.

## The one rule for turns

Whoever notices something gets a turn after their reaction time, and it
replaces the turn they had. Players, gods and enemies alike; whoever sits out
is not an entity. If the replaced turn was asked for (`continue: X in 5 s`),
the new one says so (`instead_of`), so it can be asked for again. Whoever is
already reacting to something keeps the sooner time: a stream of things to
notice would put their turn off for ever. A turn asked for by somebody else
does not push away a reaction that comes sooner either.

`attention_mask` on a character narrows what gives it a turn: tag prefixes
separated by spaces, e.g. `speech.whisper contact`, or `none`. No row means
everything. Tags: `speech.<chat|whisper|shout>.<speaker>`, `contact.<other>`,
`sight.entered.<who>`, `sight.left.<who>`, `ended.<event>`, and for enemies
`moved.<who>`, `began.<event>`. A line of speech is noticed when its speaker is done with it, not when it
starts, unless `STORY_SIM_INSTANT_SPEECH=yes` (default `no`) has lines delivered
whole at once. What is masked is still perceived at the next
turn, and a turn that was asked for always comes.

The cap on turns woken only by other gods' speech stays. Concordia has
nothing like it: reaction times stop a loop within an instant, but two
characters could still talk for ever without the player getting a move.

## Pauses, restarts and rewinds

An answer can take minutes and a restart may come between, so an engine run
does not wait for it. The run is dropped at the question, and the next call
builds the engine anew and replays the answers given so far (`TurnReplay`, as
before). What that needs is all in the registry, so a rewind takes it back:

- timers are the planned check-in and event rows, which the host, the viewer
  and `status.py` read too;
- masks are `attention_mask` rows;
- the rest is one `turn_state` row on `simulation_clock`: events not yet
  delivered, who was in whose sight, and the last write-log entry taken in.

A save without that row starts with everything up to now taken in.

## Known flaws in Concordia, not fixed in the fork

- Open, low priority: it hands the reason of everybody's timer to all others,
  among the events they missed. Here the scheduler keeps no missed events and
  prompts come from the registry, so nothing leaks today. It would again if
  missed events were ever used.
- Its default time model reads "30s" as an hour. Ours has one unit, seconds.
- A reply that sets no timer makes its entity act again at the same instant.
  Here a turn is only ever given by something noticed or asked for.
- The event queue is copied at every step, which is slow past about 100,000
  events waiting. Ours holds only what lies ahead.

## Removed

From `core.py`: `pop_event`, `is_event_valid`, `advance_clock`,
`schedule_next_check_in`, `schedule_untimed_check_ins`,
`drop_sat_out_check_ins`, `schedule_news_check_ins`, `check_in_timing`,
`process_event`, `_run_event_loop`. From `character.py`: the rules on what is
news and when a model is called (`news`, `last_choice`, `next_heard`,
`wants_call`, `_waking_speech`, `_calls_for` and helpers). Their tests go too.

## Still ours, and why

- Perception and prompts: Concordia has no notion of space or earshot.
- The seeded draw: a reaction time must follow from the registry alone.
- The write batching: one registry update takes over a second.
- Resolve, plan and the rule for quiet turns: the host is the judge here.
- Rebuilding a paused run from the registry and replaying its answers, so that
  a restart or a rewind needs nothing but the save.
