"""The event loop as a graph: its steps, Concordia's and ours, and which one can follow which.

Written by hand from Concordia's `Simultaneous.run_loop` and
`InterruptNextActing`, and from `turns.Game` and `character.choose` here;
keep it in step with them. The world viewer's Workflow
tab draws whatever `graph` returns and lights an event's path through it,
found from the debug log (scripts/world_viewer_debug.py, `event_path`).

Components
----------
- how: How does one turn of the simulation run, step by step?
- how_parent: story_simulator.turns.Game.play
"""

from __future__ import annotations

# What a step that stops for the host logs: the run and the pause saved, then who is waited for (or a time-budget check-in's reply).
_HOST = ["save", "_save_pending", "host", "subagent", "* (time-budget check-in)"]


def graph() -> dict:
    """Return the loop as ``{"nodes": [...], "edges": [...]}``.

    A node has an ``id``, a ``label``, its question as ``how``, and as
    ``spans`` the debug log's names for work done there (``*`` stands for
    any ending or start). A name in several nodes belongs to the one the
    event is at. A node with no spans leaves nothing in the log: it is
    passed when the only way between two logged nodes leads through it.
    ``group`` (optional) says who does the work, ``note`` (optional) what
    is easily missed. An edge has ``from``, ``to``, an optional ``label``
    saying when it is taken, and ``back`` when it returns to an earlier step.

    ``schedule_*`` are names from before Concordia, for the logs of older turns.

    Components
    ----------
    - how: Which steps can an event go through, and in what order?
    """
    return {
        "nodes": [
            {"id": "pop", "label": "Earliest picked", "how": "What happens next in the world?", "spans": ["pop_event", "load"], "group": "Concordia",
             "note": "Of everybody's next turn, the next event to end and what is still to be noticed, whatever comes first. Its time includes reading the world and storing what the turn before left to write."},
            {"id": "notice", "label": "Somebody notices", "how": "Who notices what happened, and when do they react?", "spans": [], "group": "Concordia",
             "note": "Whoever it reaches (by earshot, sight or touch) and who pays attention to such things gets a turn after their reaction time, in place of the one they had. One rule for the player, characters and enemies."},
            {"id": "stop", "label": "Run ends or pauses", "how": "When does the simulation stop?", "spans": ["save"], "group": "code",
             "note": "Nothing is left to happen, the time or event the host asked to run to is reached, or an answer is needed. What the next call goes on from is stored with the world."},
            {"id": "clock", "label": "A turn begins", "how": "When does this happen?", "spans": ["process_event"], "group": "code",
             "note": "World time becomes the moment the turn comes or the event ends."},
            {"id": "act", "label": "Its owner acts", "how": "Whose turn is it?", "spans": [], "group": "Concordia",
             "note": "Concordia's engine asks the one whose timer ran out. The end of an event is the world's own turn, and the world chooses nothing."},
            {"id": "choose", "label": "Choice asked for", "how": "Is there anybody to ask?", "spans": ["choose", "save", "_save_pending"], "group": "code",
             "note": "The prompt is made of what they perceive, from the world's data."},
            {"id": "player", "label": "Player chooses", "how": "What does the player do or say?", "spans": ["human"], "group": "player"},
            {"id": "character", "label": "Character chooses", "how": "What does the character do or say, from what they perceive?",
             "spans": ["character:*", "* (time-budget check-in)"], "group": "character"},
            {"id": "resolve", "label": "Attempt judged", "how": "What comes of it in the world?", "spans": ["resolve_event", "keyed_subagent", *_HOST], "group": "host",
             "note": "Concordia hands over the whole reply. It is only an attempt: nothing succeeds because it was said."},
            {"id": "rule", "label": "Settled by rule", "how": "Can it be settled without the host?", "spans": ["settled_by_rule"], "group": "code",
             "note": "Only for a character who just waits, or says a line that isn't for the player."},
            {"id": "plan", "label": "Consequences planned", "how": "Does anything new need to happen because of it?", "spans": ["plan_events", "keyed_subagent", *_HOST], "group": "host",
             "note": "Often answered along with the outcome, and then it takes no time of its own."},
            {"id": "asked", "label": "Asked-for turns set", "how": "Who asked to be called again, and when?",
             "spans": ["sync", "schedule_next_check_in", "schedule_untimed_check_ins"], "group": "code",
             "note": "From “continue: who” lines in the choice or the plan, and check-ins the host wrote."},
            {"id": "news", "label": "What is new becomes events", "how": "What was there to notice?", "spans": ["take_in", "schedule_news_check_ins"], "group": "code",
             "note": "Speech, a contact, somebody coming into or leaving sight, an event ending: each is queued with whom it reaches."},
        ],
        "edges": [
            {"from": "pop", "to": "notice", "label": "something happened"},
            {"from": "notice", "to": "pop", "label": "next", "back": True},
            {"from": "pop", "to": "clock", "label": "a turn, or an event's end"},
            {"from": "pop", "to": "stop", "label": "nothing left"},
            {"from": "clock", "to": "act"},
            {"from": "act", "to": "choose", "label": "somebody's turn"},
            {"from": "act", "to": "resolve", "label": "an event's end"},
            {"from": "choose", "to": "player", "label": "the player"},
            {"from": "choose", "to": "character", "label": "a character"},
            {"from": "choose", "to": "resolve", "label": "the host plays them"},
            {"from": "player", "to": "resolve"},
            {"from": "character", "to": "resolve"},
            {"from": "resolve", "to": "rule", "label": "only waits or talks"},
            {"from": "resolve", "to": "plan", "label": "once decided"},
            {"from": "rule", "to": "plan"},
            {"from": "plan", "to": "asked"},
            {"from": "asked", "to": "news"},
            {"from": "news", "to": "pop", "label": "next", "back": True},
        ],
    }
