"""The event loop as a graph: its steps, and which one can follow which.

Written by hand from `core._run_event_loop`, `core.process_event` and
`character.choose`; keep it in step with them. The world viewer's Workflow
tab draws whatever `graph` returns and lights an event's path through it,
found from the debug log (scripts/world_viewer_debug.py, `event_path`).

Components
----------
- how: How does one turn of the simulation run, step by step?
- how_parent: story_simulator.core._run_event_loop
"""

from __future__ import annotations

# What a step that stops for the host logs: the pause saved, then who is waited for (or a time-budget check-in's reply).
_HOST = ["_save_pending", "host", "subagent", "* (time-budget check-in)"]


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

    Components
    ----------
    - how: Which steps can an event go through, and in what order?
    """
    return {
        "nodes": [
            {"id": "pop", "label": "Next event picked", "how": "What happens next in the world?", "spans": ["pop_event"], "group": "code",
             "note": "The one that ends soonest. Its time includes storing what the event before left to write."},
            {"id": "valid", "label": "Still due?", "how": "Can this event still happen?", "spans": [], "group": "code",
             "note": "A check-in of somebody nobody plays is taken off the schedule here, without moving the clock."},
            {"id": "stop", "label": "Run ends", "how": "When does the simulation stop by itself?", "spans": [], "group": "code",
             "note": "Nothing is scheduled any more, or the time or event the host asked to run to is reached."},
            {"id": "clock", "label": "Clock moved on", "how": "When does this happen?", "spans": ["process_event"], "group": "code",
             "note": "World time becomes the moment the event ends."},
            {"id": "choose", "label": "Check-in opened", "how": "Is there anybody to ask, and any reason to ask them?", "spans": ["choose", "_save_pending"], "group": "code",
             "note": "The player is always asked. A character is asked only if something new has reached them, or the check-in was asked for."},
            {"id": "player", "label": "Player chooses", "how": "What does the player do or say?", "spans": ["human"], "group": "player"},
            {"id": "character", "label": "Character chooses", "how": "What does the character do or say, from what they perceive?",
             "spans": ["character:*", "* (time-budget check-in)"], "group": "character"},
            {"id": "carries_on", "label": "Carries on", "how": "What happens if there is no reason to ask?", "spans": [], "group": "code",
             "note": "Nothing new reached them (or only other characters' talk, past the limit on that), so the event ends here: nobody is asked, nothing is decided."},
            {"id": "resolve", "label": "Outcome decided", "how": "What comes of it in the world?", "spans": ["resolve_event", "keyed_subagent", *_HOST], "group": "host"},
            {"id": "rule", "label": "Settled by rule", "how": "Can it be settled without the host?", "spans": ["settled_by_rule"], "group": "code",
             "note": "Only for a character who just waits, or says a line that isn't for the player."},
            {"id": "plan", "label": "Consequences planned", "how": "Does anything new need to happen because of it?", "spans": ["plan_events", "keyed_subagent", *_HOST], "group": "host",
             "note": "Often answered along with the outcome, and then it takes no time of its own."},
            {"id": "asked", "label": "Asked-for check-ins set", "how": "Who asked to be called again, and when?",
             "spans": ["schedule_next_check_in", "schedule_untimed_check_ins"], "group": "code",
             "note": "From “continue: who” lines in the choice or the plan. The player's next check-in comes only from these."},
            {"id": "news", "label": "Characters woken by news", "how": "Whom has something new reached?", "spans": ["schedule_news_check_ins"], "group": "code",
             "note": "Speech they hear, a contact, somebody coming or going, or something of theirs ending gives a character a check-in at once. Never the player."},
        ],
        "edges": [
            {"from": "pop", "to": "valid"},
            {"from": "pop", "to": "stop", "label": "nothing due"},
            {"from": "valid", "to": "pop", "label": "no, skip it", "back": True},
            {"from": "valid", "to": "clock", "label": "yes"},
            {"from": "clock", "to": "choose", "label": "a check-in"},
            {"from": "clock", "to": "resolve", "label": "any other event"},
            {"from": "choose", "to": "player", "label": "the player"},
            {"from": "choose", "to": "character", "label": "something new"},
            {"from": "choose", "to": "carries_on", "label": "nothing new"},
            {"from": "choose", "to": "resolve", "label": "no one to ask"},
            {"from": "player", "to": "resolve"},
            {"from": "character", "to": "resolve"},
            {"from": "carries_on", "to": "asked"},
            {"from": "resolve", "to": "rule", "label": "only waits or talks"},
            {"from": "resolve", "to": "plan", "label": "once decided"},
            {"from": "rule", "to": "plan"},
            {"from": "plan", "to": "asked"},
            {"from": "asked", "to": "news"},
            {"from": "news", "to": "pop", "label": "next event", "back": True},
        ],
    }
