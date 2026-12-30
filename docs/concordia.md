# Concordia as the simulation core

The event loop is Concordia's (github.com/google-deepmind/concordia, pinned
to a commit, since its interrupt-driven game master is not in a release
yet). Concordia decides what happens next and who acts. This project keeps
the world (the registry), what a character perceives, the prompts, and the
pauses for outside answers. The adapters are in `story_simulator/turns.py`.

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

## Used as they are

`Simultaneous` (the engine and its loop), `InterruptNextActing` (earliest of
timers and events, moves time, picks who acts), `InterruptMakeObservation`,
`SwitchAct`, `FixedActionSpec`, `NeverTerminate`, `EntityAgent`,
`NumericTimeModel`. Nothing in Concordia is copied or changed. Its memory and
embedders are not used: a prompt is built from the registry every time.

## The adapters

- **Scheduler** (an `EntityScheduler`). Concordia polls whoever an event
  matches at the event's own instant. Here noticing sets that entity's timer
  to the event's time plus its drawn reaction time, and nobody is polled yet.
  As an entity has one timer, this replaces any turn it had. It also narrows a
  match to those the event reaches (hearing, whispers, sight, own body), and
  when a timer fires it writes the clock, or stops for `advance_until`. It
  keeps no missed events: Concordia would hand everyone the reasons of others'
  timers and whispers not meant for them. What was missed is in the registry.
- **Next turn** (an `InterruptNextActing`) says "done" when nothing is left,
  where the engine would raise an error.
- **Choice** (an act component): `character.choose`, one for everyone.
- **Settling** (the resolution component), in place of `InterruptResolution`.
  It asks the host to resolve and plan (or `quiet.py` settles plain talk by
  rule), turns `continue:` lines into timers, and only then turns the rows
  that were written into events.

## Every action is judged

Concordia's `InterruptResolution` lets every action succeed: what a reply says
becomes the event. Here a reply is only an attempt. The host settles what
came of it, and what is noticed by others is the rows that were written, not
the reply. Actions still take time and end as events.

The engine also joins all replies into one "Name: ..." text, which
`InterruptResolution` cuts apart again by name, so "I tell Bob: hello" loses
its end. Settling never reads that text. It takes the reply whole, as it was
given by whoever has the turn. Concordia's memory bank, which turns line
breaks into spaces, is not used either.

## The one rule for turns

Whoever notices something gets a turn after their reaction time, and it
replaces the turn they had. Players, gods and enemies alike; whoever sits out
is not an entity. If the replaced turn was asked for (`continue: X in 5 s`),
the new one says so (`instead_of`), so it can be asked for again. A turn asked
for by somebody else does not push away a reaction that comes sooner.

`attention_mask` on a character narrows what gives it a turn: tag prefixes
separated by spaces, e.g. `speech.whisper contact`, or `none`. No row means
everything. Tags: `speech.<chat|whisper|shout>.<speaker>`, `contact.<other>`,
`sight.entered.<who>`, `sight.left.<who>`, `ended.<event>`, and for enemies
`moved.<who>`, `began.<event>`. What is masked is still perceived at the next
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

## Known flaws in Concordia to keep in mind

- Open, low priority: it hands the reason of everybody's timer, and any event
  one did not notice, to all others as missed events. Here the scheduler keeps
  no missed events and prompts come from the registry, so nothing leaks today.
  It would again if missed events were ever used.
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
