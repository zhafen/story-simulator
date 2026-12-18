# B1/B2 — Human reaction time, strike timing, and mechanical power output

Research notes for a physics-grounded combat system. Every number has a source URL.

**How this was gathered, and its limits.** Full-text page fetching was blocked by
the session's network policy (ncbi.nlm.nih.gov, pmc.ncbi.nlm.nih.gov, core.ac.uk,
clok.uclan.ac.uk all failed to resolve). All values come from **abstracts and
search-result excerpts** of the cited papers, not tables read from the full text.
Values marked **(verify)** looked suspicious or came from a secondary summary.
Values marked **[derived]** are my own arithmetic from cited inputs, not
published figures.

Abbreviations: RT = reaction time; SRT/CRT = simple/choice RT; MT = movement
time; PP = peak power; MP = mean power; BM = body mass; WAnT = Wingate anaerobic test.

---

## B1. Reaction time

### B1.1 Simple and choice RT (lab, button-press style)

*(Table moved to `data/b1_b2_human_performance.yaml`.)*

Notes:
- Expertise mostly shows up in **choice RT** with sport-specific stimuli, not in
  simple RT. Mori, Ohtani & Imanaka (2002, *Hum Mov Sci* 21:213–230; n = 6
  experts, 7 novices) found expert–novice CRT differences but no SRT
  difference ([KAKEN record](https://kaken.nii.ac.jp/en/grant/KAKENHI-PROJECT-13610095);
  [PeerJ 2023 discussion](https://peerj.com/articles/14764)). The PeerJ paper
  calls the karate expert-RT literature "contradictory".
- Measured RT depends a lot on the response: a key press is shorter than "first
  wrist movement", which is shorter than "foot leaves force plate". The
  ~290–330 ms karate/student values include more motor delay than the
  ~165–195 ms athlete values.

### B1.2 Sprint-start reaction and the 0.100 s false-start rule

*(Table moved to `data/b1_b2_human_performance.yaml`.)*

**Takeaway:** a rested, cued elite athlete's auditory reaction floor is about
**85–120 ms**. The official threshold is 100 ms. Typical race RTs are
**130–190 ms**.

### B1.3 Reacting to incoming strikes and projectiles: anticipation

| Quantity | Value / range | Units | Method | Population | Source |
|---|---|---|---|---|---|
| GK must commit before ball-flight info is usable | qualitative | — | Review / simulation | GKs | same |
| Hits with vision occluded at ball release | ~60% of balls hit | % | Temporal occlusion | elite cricket batsmen | [PMC4626325](https://pmc.ncbi.nlm.nih.gov/articles/PMC4626325); Müller & Abernethy 2012 review |
| Expert boxers' perception of attack postures | experts' responses map to their own counter-action; novices' to a defensive pattern | — | Simon-like key-press task | expert / beginner / non-boxers | [Unibo postprint](https://cris.unibo.it/retrieve/038a2f93-7184-4e88-8b9a-52aaba65cec9/What%20boxing-related%20stimuli%20reveal%20about%20response%20behaviour_postprint.pdf) |

*(Other rows of this table are in `data/b1_b2_human_performance.yaml`.)*

**Takeaway for combat.** A jab takes about 0.2–0.4 s to arrive (see B1.4). A
purely reactive defense needs about 0.2 s of CRT plus about 0.1–0.2 s of
movement, so it is marginal against a straight punch. Experts close that gap
by **anticipating** from preparatory cues such as stance, shoulder, and run-up,
not by having faster raw RT. This is the same mechanism penalty keepers and
cricket batsmen rely on.

### B1.4 Strike movement time (initiation → contact)

| Quantity | Value / range | Units | Method | Population | Source |
|---|---|---|---|---|---|
| Ordering | jab, cross < hook (delivery time); hooks have higher contact speed | — | same | same | [PubMed 21560747](https://pubmed.ncbi.nlm.nih.gov/21560747/) |

*(Other rows of this table are in `data/b1_b2_human_performance.yaml`.)*

Practical game numbers [derived summary]:
- Jab ≈ 0.20–0.40 s
- Cross ≈ 0.25–0.40 s
- Hook ≈ 0.35–0.50 s
- Roundhouse kick contact phase ≈ 0.25–0.35 s from foot-off (about 1 s or more
  for the full chamber-and-return cycle)

Combination follow-ups are faster than lead punches (cross about 0.13 s
in-sync).

---

## B2. Mechanical power output

### B2.0 Mechanical vs metabolic power, and efficiency

- **Mechanical (external) power** is the rate of work done on the
  environment, such as pedals, the ground reaction × centre-of-mass velocity,
  or a barbell. **Metabolic power** is the rate of chemical energy use
  (from VO₂/VCO₂). Efficiency = mechanical / metabolic.
- Heat = metabolic − mechanical. At about 20% efficiency, a 300 W cyclist
  is spending about 1.5 kW metabolically and dumping about 1.2 kW as heat
  [derived].

| Quantity | Value / range | Units | Method | Population | Source |
|---|---|---|---|---|---|
| Efficiency vs fibre type | higher % type I fibres → higher efficiency | — | Muscle biopsy + GE/DE | trained cyclists | Coyle et al. 1992, MSSE 24:782 (cited in [PMC1805795](https://pmc.ncbi.nlm.nih.gov/articles/PMC1805795)) |

*(Other rows of this table are in `data/b1_b2_human_performance.yaml`.)*

Use **GE ≈ 18–23%** for whole-body cycling and **≈ 25%** for delta/muscle
efficiency. Running's apparent delta efficiency above 40% comes from elastic
energy return; it does not mean the muscles are more efficient.

### B2.1 Peak instantaneous power (< 1 s)

*(Table moved to `data/b1_b2_human_performance.yaml`.)*

### B2.2 Short burst (≈ 5–30 s): Wingate

| Quantity | Value / range | Units | Method | Population | Source |
|---|---|---|---|---|---|
| WAnT peak power | 1084 ± 137 W; 12.9 ± 1.5 W/kg | W, W/kg | 30 s WAnT, 0.085 kp/kg | NCAA D-IA male power athletes (football, T&F) | [Coppin et al. 2012](https://digitalcommons.usu.edu/hper_facpub/164) |
| WAnT mean power (30 s) | 777 ± 81 W; 9.3 ± 0.9 W/kg | W, W/kg | same | same | same |

*(Other rows of this table are in `data/b1_b2_human_performance.yaml`.)*

### B2.3 Sustained power (~1 h, FTP)

*(Table moved to `data/b1_b2_human_performance.yaml`.)*

### B2.4 Single punch and kick: force, energy, "power"

| Quantity | Value / range | Units | Method | Population | Source |
|---|---|---|---|---|---|
| Work/power in karate reverse punch | differs between 4 karate styles | — | Kinematics | karateka | Stull & Barham (cited in [Konstanz CPA](https://ojs.ub.uni-konstanz.de/cpa/article/view/1806/1679)) |

*(Other rows of this table are in `data/b1_b2_human_performance.yaml`.)*

Interpreting "punch power":
- Device "impact power" in watts is usually force × velocity during contact, or
  a proprietary metric. It is **not** comparable to the metabolic or ergometer
  watts above.
- For game physics, model a strike by **effective mass × impact velocity**
  (momentum ≈ 26 kg·m/s, energy ≈ 120 J for an Olympic straight punch).
- Kicks have about 2× the foot speed (≈ 18 m/s) and a larger effective
  mass. The resulting forces are about 2–3× a punch's, but the kick is
  slower to deliver.

---

## Suggested game parameters [derived from the above]

*(Table moved to `data/b1_b2_human_performance.yaml`.)*
