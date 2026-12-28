# Research: LLMs for acting gods, and image models for illustrating Allsides

Compiled 2026-12-23 for story-simulator (an LLM game master whose gods, e.g.
Owzek in `playtests/sparring_council/transcript.md`, are LLM-played personas).

**Method and confidence.** Web search only. Direct page fetches were blocked
in this session (eqbench.com and arena.ai don't resolve from the sandbox), so
**every leaderboard figure below comes from search-result summaries and
third-party aggregators, not from the primary leaderboard pages.** Many of the
aggregators are SEO/vendor blogs that disagree with each other on model
names, versions and prices. Treat the numbers as rough guides and check the
live boards before you commit to anything:
[EQ-Bench Creative Writing](https://eqbench.com/creative_writing.html),
[Arena text-to-image](https://arena.ai/leaderboard/text-to-image).

---

## 1. LLMs for acting, role-play and character consistency

### Leaderboards (snapshots, ~Dec 2026)

| Board | What it measures | Leaders as reported | Source / caveat |
|---|---|---|---|
| EQ-Bench Creative Writing v3 (Elo, LLM-judged) | short creative pieces, incl. character and voice | GPT-6 Astra 2175 · Kimi K3.1 Pro 2170 · Claude Fable 5.1 2151 · Claude Opus 5 2134 · GPT-6 Sol 2120 · Kimi K3 2084 (6 Dec 2026). Claude Opus 5.5 ~2055. Gemini 3 Pro ~1524 | [noometry](https://noometry.com/benchmarks/eqbench-creative-writing), [benchleader](https://www.benchleader.com/benchmarks/eqbench_creative_writing). Aggregators only. Some pages are still on the old ~1700 scale ([llm-stats](https://llm-stats.com/benchmarks/creative-writing-v3)). EQ-Bench shows no as-of date ([digitalapplied, Aug 2026](https://www.digitalapplied.com/blog/which-ai-model-writes-best-leaderboards-disagree)) |
| EQ-Bench Longform writing | long, multi-chapter coherence (the closest proxy for long sessions) | Claude Fable 5.1 (~85.3) and Claude Opus 5 at the top. GPT-6 Astra 6th (82.8) | [benchmarkalmanac](https://www.benchmarkalmanac.com/benchmarks/eqbench-longform-writing/), [mypriors](https://mypriors.com/benchmarks/bh-eqbench-longform-writing-v1.11) |
| rp-benchmark (May 2026, 21 models) | 27 role-play dimensions: character consistency, respect for user agency, lorebook use, prose | Couldn't read the ranking. The authors warn their LLM judges disagree with real users about half the time | [GitHub](https://github.com/LeviTheWeasel/rp-benchmark) |
| Academic RP benchmarks | PingPong (user emulation, 40+ models), RMTBench (80 characters, 8k+ multi-turn rounds) | Mostly 2024–25 models. One 2025 paper found o3 best for English RP | [PingPong](https://arxiv.org/html/2409.06820v4), [RMTBench](https://arxiv.org/html/2507.20352v2), [arXiv 2510.06800](https://arxiv.org/html/2510.06800v1) |

The boards disagree about who is best ([digitalapplied](https://www.digitalapplied.com/blog/which-ai-model-writes-best-leaderboards-disagree)). Short-form creative Elo and long-form coherence rank models differently, and long-form is the one that matters for a god who has to stay in character across a campaign.

### Open-weight and role-play-specific options

| Model | Notes | Source |
|---|---|---|
| Kimi K3 / K3.1 (Moonshot) | Near the top of Creative Writing v3. Reported as open weights, but the licence is unclear and launch prices conflict ($3/$15 vs $6 per M tokens) | [noometry](https://noometry.com/benchmarks/eqbench-creative-writing), [hashnode pricing](https://hashnode.com/blog/llm-api-pricing) |
| GLM-5.2 (Z.ai) | Most-used SillyTavern RP model on OpenRouter, Oct 2026. Measures usage, not quality | [roborhythms](https://www.roborhythms.com/sillytavern-best-models/), [arcanumrpgs](https://arcanumrpgs.com/blog/best-llm-for-roleplay/) |
| DeepSeek V4.1 Flash | Largest RP usage share in one OpenRouter-based ranking (18.5%). Very cheap (~$0.30 in / $1.20 out per M) | [modelgrep](https://modelgrep.com/best-models-for/sillytavern), [hashnode](https://hashnode.com/blog/llm-api-pricing) |
| Gemma 4 31B | Described as the favourite open base for local RP and the base of many community fine-tunes | [loreweaverai](https://www.loreweaverai.com/models), [bestllmfor](https://bestllmfor.com/guides/sillytavern-local-llm-setup/) |
| Community RP fine-tunes (Cydonia-24B, Magnum, Lyra-Gutenberg-Nemo-12B, …) | Tuned for prose and staying in character on small GPUs. The guides recommending them are months old and probably superseded | [bestllmfor](https://bestllmfor.com/guides/sillytavern-local-llm-setup/) |

### Indicative API prices (USD per M tokens, input/output; check before budgeting)

Claude Fable 5.1 $10/$50 · Claude Opus 5.5 $4/$20 · Claude Sonnet 5.5 $2/$10 · GPT-6 Astra $10/$50 · GPT-6.1 Sol $2/$10 · Gemini 3.1 Pro $2/$12 · DeepSeek V4 Pro $1.32/$3.96. Source: [hashnode](https://hashnode.com/blog/llm-api-pricing) plus aggregator summaries. These conflict on promotions and dates. Use the vendors' own pricing pages (for Claude, `/claude-api` or Anthropic's pricing page).

### Techniques with evidence behind them

- **Personas drift back to the default assistant over long dialogues.** In dialogues of 100+ rounds, persona fidelity declined, most of all in goal-oriented talk, and the decline was a reversion to no-persona behaviour ([Persistent Personas?, EACL 2026](https://aclanthology.org/2026.eacl-long.246)). Observer ratings showed persona expression fading even while the models' self-reports stayed stable ([arXiv 2601.22812](https://arxiv.org/abs/2601.22812v1)). Instruction drift can start within about 8 rounds ([arXiv 2609.24532](https://arxiv.org/pdf/2609.24532), which compares the timing of re-prompting interventions. I couldn't read its results). Takeaway: **re-inject the god's persona card on every turn** rather than relying on a long transcript.
- **Characters collapse into one generic voice in multi-character systems** ([arXiv 2512.07474](https://arxiv.org/pdf/2512.07474v1)). Giving each agent its own distinct persona increases variety compared with a single model voicing everyone ([polito 2026](https://iris.polito.it/retrieve/handle/11583/3010468/996855)). Takeaway: **run one agent call per god, each with its own system prompt**, not one GM call voicing all the gods.
- **Personality and interpersonal-style traits drive role-play quality more than fame or knowledge** ([arXiv 2601.04716](https://arxiv.org/html/2601.04716v3)). Character cards should spell out temperament, speech patterns and how the god relates to others, not just lore.
- **Treat persona knowledge as memory to retrieve.** MREval diagnoses role-play failures as memory-retrieval failures ([Findings of ACL 2026](https://aclanthology.org/2026.findings-acl.1175.pdf)). This supports pulling each god's relevant registry facts into its prompt per turn, which story-simulator's registry already makes possible.

### Recommendation (Q1)

- **Gods:** a top long-form model, one call per god, with a fixed persona card (temperament, diction, values, sample lines) re-sent every turn plus retrieved registry memory. Claude Opus 5.5 (cheaper) or Claude Fable 5.1 (top of Longform) fit the existing stack. GPT-6 Astra and Kimi K3.x are the strongest alternatives on creative Elo.
- **Many cheap NPC or minor-god turns:** DeepSeek V4.1 Flash or GLM-5.2. Gemma 4 fine-tunes if you want local.
- **Mixing vendors per god** (e.g. one god on Claude, one on Kimi) is a cheap way to keep the voices distinct, since it attacks the generic-voice collapse directly. Before committing, run a small in-house eval: about 50 turns per god, with a judge checking for drift back to the default voice.

---

## 2. Image generation models

### Leaders (~Nov–Dec 2026, aggregator-reported)

| Model | Type | Strengths reported | Price (approx.) | Source |
|---|---|---|---|---|
| GPT-Image 2.5 / 2.6 (OpenAI) | closed API | #1 on Arena text-to-image overall (~1430), including the cartoon/anime category (~1458, a narrow lead). Strong prompt adherence and text rendering. Up to 16 reference images | ~$0.04–0.05/img at medium quality. ~$0.21/img at max | [Arena (via search)](https://arena.ai/leaderboard/text-to-image), [iotdigitaltwinplm](https://iotdigitaltwinplm.com/image-generation-model-leaderboard-december-2026-nano-banana-3-gpt-image-flux-seedream-compared-elo-editing-benchmarks/), [revana](https://revana.si/blog/best-ai-image-generation-api-2026) |
| Nano Banana Pro / 2.1 / 3 (Google Gemini image) | closed API | Best multi-reference identity in academic tests. Up to 14 reference images. Near the top of Arena's multi-image-edit board. (Version naming is inconsistent across sources) | ~$0.034 at 1K, ~$0.11 at 4K | [MultiBanana](https://arxiv.org/html/2511.22989), [teamday](https://www.teamday.ai/blog/best-ai-image-models-2026), [revana](https://revana.si/blog/best-ai-image-generation-api-2026) |
| FLUX 3 / FLUX.1 Kontext (Black Forest Labs) | open weights (Klein / dev) + API | Favoured for illustration. Kontext-dev ranked #1 for multi-turn editing consistency (EdiVal, ICLR 2026). Fine-tunable with LoRA | Klein ~$0.009/img. Free commercial use under $5M revenue | [EdiVal-Agent](https://arxiv.org/pdf/2509.13399), [agentpedia](https://agentpedia.codes/blog/best-ai-image-generators-2026), [imagine.art](https://www.imagine.art/insights/best-ai-image-generators) |
| Seedream 5.x (ByteDance) | closed API | Good all-rounder. Up to 10 reference images | ~$0.02/img | [agentpedia](https://agentpedia.codes/blog/best-ai-image-generators-2026), [wavespeed](https://wavespeed.ai/blog/posts/seedream-5-0-vs-nano-banana-pro-gpt-image-flux-klein-qwen-image-comparison-2026/) |
| Qwen-Image 2.1 / 3.0 + Qwen-Image-Edit (Alibaba) | open weights (2.x) + API | Top open-weight model on Arena (Qwen-Image 2.1). Edits change only what was asked. Weaker on identity consistency in academic tests. Up to 3 reference images | ~$0.04 at 1K (3.0 Pro API) | [Arena (via search)](https://arena.ai/leaderboard/text-to-image), [EdiVal](https://arxiv.org/pdf/2509.13399), [teamday](https://www.teamday.ai/blog/best-ai-image-models-2026) |

### Anime and pixel-art specialists

- **Anime (local, open):** the Illustrious XL / NoobAI-XL SDXL family. Prompted with Danbooru tags, and has the largest LoRA ecosystem. NoobAI is trained on roughly 13M Danbooru and e621 images ([Illustrious paper](https://arxiv.org/html/2409.19946v1), [Civitai ecosystem](https://civitai.com/ecosystems/illustrious), [insiderllm guide](https://insiderllm.com/guides/best-anime-stylized-checkpoints-local-image-generation/)). Booru tags give precise control over features such as `no_mouth` (an established Danbooru tag), unlike natural-language negation.
- **Pixel art:** **Retro Diffusion** models are trained on a true pixel grid and include `rd-animation` for spritesheets. Available on Replicate, the web, or as an Aseprite extension ($20 Lite / $65 full) ([Replicate blog](https://replicate.com/blog/retro-diffusions-pixel-art-models-are-now-on-replicate), [itch.io](https://astropulse.itch.io/retrodiffusionai)). **PixelLab** (~$12/mo) does 4- and 8-direction character rotation and skeleton-rigged animation, which makes it the best fit for keeping one character consistent across views ([cinevva comparison](https://app.cinevva.com/guides/ai-pixel-art-generators)). General-purpose models produce blurry off-grid "pixel art" unless downscaled and quantized (same source).

### Tools for consistent characters

| Approach | How | Evidence / notes |
|---|---|---|
| Multi-reference prompting (closed APIs) | Send a character sheet (front, 3/4 and side views) as reference images with every scene request | Nano Banana leads on reference consistency, on par with GPT-Image at small reference counts ([MultiBanana](https://arxiv.org/html/2511.22989)) |
| Iterative editing | Generate a base scene, then edit it (Kontext, Nano Banana, Qwen-Edit) | Kontext-dev was best for multi-turn consistency ([EdiVal](https://arxiv.org/pdf/2509.13399)) |
| Character LoRA (open models) | Train on 15–30 images of each character. A few MB per character | Still the standard for strict identity. Some of what used to need a LoRA now works at inference time from a single reference ([dev.to](https://dev.to/sm1ck/character-consistency-in-ai-image-generation-where-prompts-break-down-and-lora-helps-320b)) |
| IP-Adapter-style / VibeTransfer conditioning | Condition on image embeddings without any training | Hosted versions exist, e.g. OpenArt ([openart](https://openart.ai/blog/best-ai-image-generators-for-anime/)) |

**Warning about "no mouths":** text-to-image models are bad at negation. One benchmark found 60–90% failure rates across six state-of-the-art models ([ASU FURI 2025](https://forge.engineering.asu.edu/furiproject/text-to-image-models-do-not-know-how-to-interpret-no/)), and failing to suppress the negated concept is the dominant failure mode ([arXiv 2611.09304](https://arxiv.org/pdf/2611.09304), [NegT2IBench](https://arxiv.org/pdf/2610.03084)). So don't write "no mouth" in a prompt. Instead:
1. Describe the face positively ("smooth blank lower face, only two eyes").
2. Supply mouthless reference images, which carry the trait more reliably than words.
3. Use the Danbooru tag `no_mouth` on Illustrious/NoobAI, or a LoRA trained on the mouthless designs.
4. Fix leftovers with an inpainting/edit pass.

### Recommendation (Q2)

- **Fastest path (API):** **Nano Banana (Gemini image)** with a per-character reference sheet (3/4 view, mouthless) attached to every scene. It is the strongest on multi-reference identity and costs ~$0.03–0.04/img. Use **GPT-Image 2.5/2.6** when prompt adherence or in-image text matters most.
- **Strictest consistency and full style control (open):** Illustrious/NoobAI for anime, or FLUX/Qwen-Image for general illustration, with **one LoRA per god/character** trained on an approved character sheet. Run it in ComfyUI with a 3/4-view pose reference plus an edit pass. This is also the most reliable way to get "no mouth".
- **Pixel art:** **PixelLab** for directional, consistent character sprites. **Retro Diffusion** for scenes and tiles.
- In every case, design each character once, approve a canonical sheet, and always condition on that sheet. Never regenerate a character from text alone.
