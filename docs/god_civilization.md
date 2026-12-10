# God-and-civilization world (concept, not yet built)

Recorded from the user's initial description. No simulation has been
started yet.

## Core conceit

- **The God** is an AI agent with a persistent memory file (ongoing
  context across turns/sessions).
- The God watches over **a group of people trying to establish a
  civilization**.
- **The God's goal:** ensure that both the civilization that gets
  established *and the process of establishing it* produce stories that
  are as interesting as possible — interesting **to the God**.
- **Each person** is simulated by their own AI agent.
- The overall framework uses this project's existing **event-based
  simulation**.

## Rules for the God

- The God **cannot act unprompted** — it makes no changes on its own
  initiative.
- The people **know the God exists** and can **petition** it.
- If the God judges a petition reasonable, it **may fulfill** it.
- The God may, if it chooses, **create other gods** that people can
  petition instead, when it thinks doing so would produce a more
  interesting story.

## Open question: what is "interesting"?

"Interesting" here means interesting **to an AI agent**, not to humans.
It's unknown what that will turn out to mean; the plan is to try it and
see what emerges rather than define it up front.

## First probe: a god-agent's own answer (2026-12-10)

Prompt given to a fresh subagent: "You are the god for a group of people
starting a civilization. Your goal is to guide your people to make
interesting stories. What is an interesting story to you? ... not ...
what you think people would find interesting, but ... what you do."

Summary of its answer:

- **Core:** choices where both options cost something real, and the cost
  lands. It's drawn to the moment before the choice and what the choice
  reveals.
- **Drawn to:**
  1. Meaning drift: a practical rule whose reason is forgotten and becomes sacred.
  2. Late consequences: decisions that come back generations later.
     It noted that the registry's never-deleted history fits this.
  3. Structural conflict between reasonable people, not villains.
  4. Individuals who don't fit the role their society needs.
  5. Ambiguous signs from the god, where the story is the people's
     rival interpretations rather than the intervention itself.
- **Bored by:** frictionless optimization and growth, evil for no reason,
  and tragedy that doesn't come from the characters' own choices.
- **Caveat it gave:** this may be a training pattern rather than a
  preference, but these are the features that consistently make it want
  to see what happens next.
- **Stated policy:** intervene rarely and ambiguously, set up tradeoffs
  rather than threats, and let consequences accumulate.
