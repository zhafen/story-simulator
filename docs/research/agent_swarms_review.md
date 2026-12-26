# Running many LLM agents at once (more than 25): review

Reviewed 2026-12-26. Feeds the open question "How are NPCs simulated en masse?" and touches "How is the infrastructure NPCs need to complete tasks determined?".

**How to read the sources.** `[opened]` means I read the page (through a fetch tool that extracts answers). `[snippet]` means I only saw it in search results: arxiv.org and cursor.com were blocked here, so **every paper below is snippet-only**. Numbers are the project authors' own claims unless marked *independent*.

## Summary

- **Google's project is almost certainly Concordia**, Google DeepMind's "library for generative social simulation". Its design is close to ours: entities made of components, plus a game master that decides what happens. I found no evidence that it runs large crowds.
- **Big agent counts mostly come from not calling the model.** Large simulations wake a small share of agents, share one answer across similar agents, or use very simple tasks. "One million agents" does not mean a million minds thinking all the time.
- **Characters and workers are different problems.** Crowds scale if most members are cheap and quiet; workers scale if tasks are independent and results are checked.
- **Try first:** NPCs that carry out tasks in ordinary code and call a model only when a task ends, fails or is interrupted. Keep our event loop and database; adopt no framework.

## 1. Google's infrastructure for social simulation

**Concordia** ([repository](https://github.com/google-deepmind/concordia) `[opened]`)

- **Structure.** Agents and game masters are both entities, and [an entity's functions are defined by its components](https://arxiv.org/html/2507.08892v1) `[snippet]`. "Prefabs" are ready-made component sets for an entity `[opened]`.
- **Game master.** Players say what they attempt; the game master decides the result. In the [simultaneous engine](https://github.com/google-deepmind/concordia/blob/main/concordia/environment/engines/simultaneous.py) `[opened]`, agents choose concurrently, their actions are joined into one text, and the game master resolves them together.
- **Memory.** An associative memory bank that components read; version 2.0 [simplified how components use it](https://github.com/google-deepmind/concordia/blob/main/CHANGELOG.md) `[opened]`.
- **Scaling.** It has sequential, simultaneous and asynchronous engines. The [asynchronous one](https://github.com/google-deepmind/concordia/blob/main/concordia/environment/engines/asynchronous.py) `[opened]` runs a loop per agent, each in its own thread, and states no worker cap. It requires a thread-safe game master. I found no published maximum agent count or cost figure.
- **State.** Apache-2.0, Python, "not an officially supported Google product" `[opened]`. Latest release [2.4.0, 6 March 2026](https://pypi.org/project/gdm-concordia/) `[opened]`.

**Other Google candidates, less likely**

- [Melting Pot](https://deepmind.google/blog/melting-pot-an-evaluation-suite-for-multi-agent-reinforcement-learning/) `[snippet]`: tests for reinforcement-learning agents in social situations, not LLM characters.
- The Cloud Next 2026 keynote's [city marathon simulation](https://cloud.google.com/blog/topics/google-cloud-next/next26-day-2-recap) `[snippet]`, built with Google's Agent Development Kit: a product demo.
- Smallville (Generative Agents): a Stanford project whose authors, as I recall but did not check, included Google researchers. Its [code](https://github.com/joonspk-research/generative_agents) `[opened]` is not in a Google repository.

## 2. Large social simulations

| Project | Agents | Scheduling | Cost and what broke |
|---|---|---|---|
| Generative Agents (2023) | 25 | Fixed time steps | Two simulated days cost [thousands of dollars and took multiple days](https://dl.acm.org/doi/fullHtml/10.1145/3586183.3606763) `[snippet]` |
| Project Sid (2024) | 50-100 per society, [500-1,000 in total](https://arxiv.org/abs/2411.00114) `[snippet]` | Modules running concurrently inside each agent | Over 1,000 agents [overloaded the Minecraft server and agents stopped responding at times](https://www.researchgate.net/publication/385509909_Project_Sid_Many-agent_simulations_toward_AI_civilization) `[snippet]`. Small hallucinations spread between agents; some groups fell into [endless polite agreement](https://www.sciencefocus.com/future-technology/ai-agents-village) `[snippet]` |
| OASIS (2024) | Up to 1 million | Each agent has an hourly activity chance; one setup used [0.1 for core users, 0.01 for others](https://arxiv.org/pdf/2411.11581v5) `[snippet]` | About [18 hours per time step on 27 A100 GPUs](https://arxiv.org/pdf/2411.11581) `[snippet]`; versions of the paper differ on GPU count |
| AgentSociety (2025) | [10,000](https://arxiv.org/abs/2502.08691); [30,000](https://aclanthology.org/2025.acl-industry.94/) in a follow-up `[snippets]` | Asynchronous groups on Ray | 30,000 ran faster than real time on 24 A800 GPUs. Model calls, not the environment, [dominated the time](https://www.marktechpost.com/2025/07/31/agentsociety-an-open-source-ai-framework-for-simulating-large-scale-societal-interactions-with-llm-agents/) `[snippet]` |
| AgentScope (2024) | [1 million in 12 minutes on four machines](https://arxiv.org/pdf/2407.17789) `[snippet]` | Distributed actors | The task was one number-guessing game, far simpler than living in a world |
| Light Society (2025) | [Over 1 billion](https://arxiv.org/abs/2506.12078v1) `[snippet]` | Timestamped events in a priority queue, similar events batched | Relies on mixed models, a distilled model and caching |

Two scheduling lessons fit us well:

- **Keep the event queue.** Light Society and the 2026 [BotVerse](https://arxiv.org/pdf/2603.29741) `[snippet]` are both event-driven, like our loop.
- **Distant agents need not wait for each other.** [AI Metropolis](https://arxiv.org/abs/2411.03519v1) `[snippet]` lets agents advance separately when they are too far apart to interact, for a 1.3x to 4.15x speedup over stepping everyone together. I found no released code.

## 3. Many working agents

**What has been reported**

- **Cursor, hundreds of coding agents.** Agents sharing a coordination file with locks were a failure: [twenty produced about as much as two or three](https://cursor.com/blog/scaling-agents) `[snippet]`. Agents held locks too long or forgot them. Agents with equal status also avoided hard work. What helped was **planners** that create tasks, **workers** that each finish one without talking to each other, and a **judge** that decides whether to continue.
- ***Independent* check on that result.** The Register found that [recent commits did not compile cleanly and automated checks were failing](https://www.theregister.com/2026/01/26/cursor_opinion/) `[snippet]`; [Software Improvement Group](https://www.softwareimprovementgroup.com/blog/quality-of-fastrender/) `[snippet]` found maintainability problems. Volume of output is not success.
- **Anthropic, 16 agents** (below our threshold, but well documented). They built a C compiler for [about $20,000 over nearly 2,000 sessions](https://www.beri.net/learning/anthropic-building-c-compiler-parallel-claudes) `[snippet]`, claiming tasks through lock files. Claims [did not stop several agents chasing the same underlying bug](https://claude-code-c-compiler-explainer.netlify.app) `[snippet]`. The [README](https://github.com/anthropics/claudes-c-compiler) `[opened]` says the code is unvalidated and advises against using it.
- **Gas Town.** Claims to ["scale comfortably to 20-30 agents"](https://github.com/gastownhall/gastown) `[opened]`, with a task ledger, health monitors and a merge queue that tests batches. By August 2026 its author reportedly [said his own workflow had failed](https://ai.engineer/orgs/gas-town) and moved to a private tool `[snippet; accounts differ on details]`.

**Do more agents help?**

- *For:* MacNet reports collaboration among [over a thousand agents](https://arxiv.org/abs/2406.07155) `[snippet]`, but quality levels off along an S-curve.
- *Against:* A [Google Research study of 180 setups](https://research.google/blog/towards-a-science-of-scaling-agent-systems-when-and-why-agent-systems-work/) `[snippet]` found +81% on a parallel finance task and -70% on a step-by-step planning task. Uncoordinated agents amplified errors 17.2x, against 4.4x with a coordinator. It suggests a [limit of 3-4 agents under a fixed budget](https://arxiv.org/pdf/2512.08296v3) `[snippet]`, but tested only up to nine, so its view of larger teams is extrapolation.
- *Failure types:* [MAST](https://arxiv.org/abs/2503.13657v2) `[snippet]` groups 14 failure modes under poor system design, agents misaligned with each other, and weak checking.

I found no controlled study showing that more than 25 agents beat a smaller team on one shared task.

## 4. Making many agents affordable

1. **Wake on events only.** We already do this for gods: `character.py` calls the model only on news or a requested wake.
2. **Decide rarely, act in code.** [Lyfe Agents](https://arxiv.org/abs/2310.02172v1) `[snippet]` choose an option and stay with it, and claim 10-100x lower cost.
3. **Reuse earlier plans.** [Affordable Generative Agents](https://arxiv.org/abs/2402.02053v2) stores plans for familiar situations. Tokens reportedly fell to [31% of the original with 3 agents and 43% with 25](https://www.emergentmind.com/topics/affordable-generative-agents-aga) `[snippet]`.
4. **One answer for similar agents.** [AgentTorch's archetypes](https://arxiv.org/abs/2409.10568v2) `[snippet]` ask the model once per type and sample individual variation. Used for 8.4 million simulated New Yorkers; individuals lose expressiveness.
5. **Prompt caching.** DeepSeek, our default provider, [caches repeated prompt beginnings automatically](https://api-docs.deepseek.com/news/news0802) `[snippet]`. Listed prices for V4-Flash are [$0.0028 per million cached input tokens against $0.14 uncached](https://api-docs.deepseek.com/quick_start/pricing) `[snippet]`. Shared rules should come first in the prompt, and changing perception last.
6. **Level of detail.** Full model use near the player, simple routines far away. [CASCADE](https://arxiv.org/abs/2604.03091) `[snippet]` layers a game world this way, but is only a prototype.

**Our own numbers** (local usage log; only 10 priced calls, so indicative): a god's choice averages about $0.001 and 1.5 seconds. That excludes the resolve and plan steps, which the log does not contain and which may well cost more. At the default 0.15-0.25 s between check-ins, 100 polling NPCs would create about 500 check-ins per simulated second. Our loop handles events one at a time. **So check-in frequency and the resolve and plan steps are likely to limit us before the NPCs' own choices do.**

## 5. Repositories

All pages opened unless noted. They showed few commit dates, so activity is partly unknown. Stars are approximate.

| Repository | What it does | Language | Licence | Activity | Agents shown | Fit with our loop and database |
|---|---|---|---|---|---|---|
| [Concordia](https://github.com/google-deepmind/concordia) | Social simulation with a game master | Python | Apache-2.0 | 2.4.0, Mar 2026; 2k stars | None stated | Best source of ideas; its engine would replace ours |
| [OASIS](https://github.com/camel-ai/oasis) | Social media simulation | Python | Apache-2.0 | News Aug 2026; 5.6k stars | 1 million claimed | Copy activity probabilities; the setting is wrong for us |
| [AgentSociety](https://github.com/tsinghua-fib-lab/AgentSociety) | City simulation; v2 is a research platform | Python | Apache-2.0, except a commercial folder | v2 current; 1.5k stars | 10,000-30,000 (papers) | Heavy; Ray only matters at far larger scale |
| [AgentScope](https://github.com/agentscope-ai/agentscope) | General agent framework | Python | Apache-2.0 | News Oct 2026; 38k stars | 1 million (2024 paper) | Would duplicate our loop |
| [AgentTorch](https://github.com/AgentTorch/AgentTorch) | Population models | Python | **AGPL-3.0**; commercial use needs a separate licence | Dates not shown; 667 stars | 8.4 million (paper) | Copy the archetype idea, not the code |
| [AI Town](https://github.com/a16z-infra/ai-town) | Small town of characters | TypeScript | MIT | Dates not shown; 11k stars | None stated | Excellent pattern: [model calls run outside the loop and return as inputs](https://github.com/a16z-infra/ai-town/blob/main/ARCHITECTURE.md) |
| [Generative Agents](https://github.com/joonspk-research/generative_agents) | Original Smallville | Python | Apache-2.0 | 31 commits; 22.5k stars | 25 | Reference only |
| [Affordable Generative Agents](https://github.com/AffordableGenerativeAgents/Affordable-Generative-Agents) | Plan reuse | Python (inferred) | Apache-2.0 | 7 commits; 58 stars | 25 | Reference only |
| [Beads](https://github.com/gastownhall/beads) | Task ledger with blockers and atomic claims | Go (inferred) | MIT | Dates not shown; 30k stars | None stated | Copy its "ready" and "claim" ideas into our tables |
| [Gas Town](https://github.com/gastownhall/gastown) | Coding-agent orchestrator | Go | MIT | Future uncertain; 19k stars | 20-30 claimed | Only for agents that write code |

[Project Sid's repository](https://github.com/altera-al/project-sid) `[opened]` holds only the report, not code.

## 6. Recommendation (my judgement)

**A. Task-driven NPCs with rare model calls (try first).** A task is an entity with a goal, prerequisites, an assignee and a check for completion. Code picks ready tasks, assigns them, and carries out routine steps. The model is called when a task finishes, fails or is interrupted, or when someone speaks to the NPC.
- *Pros:* extends the current wake rules; cost follows events, not population.
- *Cons:* needs a library of coded actions; NPCs can look mechanical.

**B. Archetypes for the background crowd.** One model answer guides a group, with seeded variation; an NPC gets its own mind when the player engages it.
- *Pros:* cheapest route to hundreds.
- *Cons:* individuals are shallow, and promotion must invent a consistent past.

**C. Concurrent choices for separated groups.** Let distant NPCs choose at the same time, then apply results in time order.
- *Pros:* less waiting; keeps individual minds.
- *Cons:* no cheaper; results must not depend on which reply arrives first.

**D. Separate planner, worker and judge pipeline for NPCs that build the code engine.** Run it outside the game loop, with isolated copies, tests and human approval of merges. Start with 3-5 workers.
- *Pros:* matches the best-reported structure.
- *Cons:* expensive; checking is the bottleneck.

Order: A, then B for scale; C only if waiting is the problem.

**What this says about NPC infrastructure.** Let failed tasks reveal the need, starting with a minimum:
- *Assignment:* a task record with prerequisites and one owner. While the loop handles one event at a time, code can assign tasks with no locking.
- *Allocation:* a budget of model calls, given first to NPCs near the player or stuck.
- *Memory:* the task history, plus a short summary per NPC. Add search only if NPCs fail for lack of it.

### A small experiment

Use a throwaway world with 30 NPCs and 60 simple tasks (fetch, carry, build), some depending on others. Run the same seed for ten simulated minutes in two ways:

1. **Baseline:** the model chooses at every check-in, on a slower interval such as 10 seconds, with a spending cap.
2. **Approach A:** the model is called only at task boundaries and interruptions.

Measure model calls and cost **for choose, resolve and plan separately**, real time per simulated minute, tasks verified complete, duplicated or stuck tasks, and a blind reader's rating of believability. Suggested pass mark: A uses at least 10x fewer calls, completes at least 90% as many tasks, and is not rated clearly worse. Then repeat A with 100 NPCs.

## Gaps

- No paper was read in full; check any figure before relying on it.
- Concordia's practical agent limit is unknown; I did not test it.
- Direct cost figures are scarce, and most scale claims lack independent replication.
