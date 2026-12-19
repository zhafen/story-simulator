# Gait "step" parameters across speeds: walk, run, sprint

Reference numbers for a physics-based movement model. All values come
from peer-reviewed sources or large normative datasets where possible.

**How these numbers were gathered.** The session network blocked full
text from pubmed.ncbi.nlm.nih.gov and pmc.ncbi.nlm.nih.gov. Every number
below therefore comes from an abstract or a search-engine snippet of the
cited page, not from reading the paper's tables directly. Values marked
**[derived]** are my own arithmetic on the cited numbers, for example
step length = speed / step frequency, or KE = ½mv². Values marked
**[gap]** are things I looked for and could not find in an accessible
source.

**Terminology.** A *step* runs from one foot's contact to the next
contact of the other foot. A *stride* is two steps. Cadence is given in
steps/min. Several sources say "stride" loosely, and this is flagged
wherever it happens.

---

## 1. Walking

### 1a. Speed

| Quantity | Value / range | Units | n / population | Method | Source |
|---|---|---|---|---|---|
| Comfortable speed, women 20–29 | 1.34 | m/s | same | same | same as above |

*(Other rows of this table are in `data/gait_step_parameters.yaml`.)*

### 1b. Step length, cadence and step time

*(Table moved to `data/gait_step_parameters.yaml`.)*

Both derived step lengths (0.674 m and 0.814 m) agree with the GAITRite
measurements (0.68 m and 0.81 m) to within 1 cm.

### 1c. Froude number

*(Table moved to `data/gait_step_parameters.yaml`.)*

### 1d. Energetics

| Quantity | Value / range | Units | n / population | Method | Source |
|---|---|---|---|---|---|
| Within-step KE/PE fluctuation (J) or CoM vertical excursion (cm) | not found [gap]; ΔPE = M·g·Sv, where Sv is the CoM vertical displacement per step | — | — | — | https://pmc.ncbi.nlm.nih.gov/articles/PMC2270143 |

*(Other rows of this table are in `data/gait_step_parameters.yaml`.)*

### 1e. Ground reaction forces

| Quantity | Value / range | Units | n / population | Method | Source |
|---|---|---|---|---|---|
| Impulse per step | not found [gap] | — | — | — | — |

*(Other rows of this table are in `data/gait_step_parameters.yaml`.)*

---

## 2. Walk–run transition

| Quantity | Value / range | Units | n / population | Method | Source |
|---|---|---|---|---|---|
| GRF change across the transition | peak vertical force rises, while vertical and A–P impulses fall | — | 12 men | force plate | https://pubmed.ncbi.nlm.nih.gov/2782094/ |

*(Other rows of this table are in `data/gait_step_parameters.yaml`.)*

---

## 3. Jogging and running (submaximal)

| Quantity | Value / range | Units | n / population | Method | Source |
|---|---|---|---|---|---|
| Direction of change with speed | duty factor falls; step frequency rises; contact time falls | — | review | — | https://pmc.ncbi.nlm.nih.gov/articles/PMC11571469/ |
| External work, running | increases linearly with speed from a positive intercept | — | same | same | same |

*(Other rows of this table are in `data/gait_step_parameters.yaml`.)*

The two contact-time estimates at about 3.5 m/s differ: about 0.31 s from
the duty factor and about 0.26 s from the Hoyt formula. Use roughly
0.25–0.30 s.

---

## 4. Sprinting

### 4a. Acceleration phase (start to about 30 m)

| Quantity | Value / range | Units | n / population | Method | Source |
|---|---|---|---|---|---|
| Elite 10 m split, including reaction time | 1.89 (reaction time 0.146; 20 m 2.88) | s | Bolt, 9.58 WR, Berlin 2009 | official splits (secondary copy) | https://forum.finanzen.net/forum/Weiss_einer-t331974?page=11 ; reaction time: https://worldathletics.org/competitions/world-athletics-championships/12th-iaaf-world-championships-in-athletics-6998524/results/men/100-metres/final/result |
| F0/V0/Pmax by sport, 553 athletes | values not retrievable [gap] | — | 333 M, 220 F, 14 sports | — | https://peerj.com/articles/5937 |
| First step | longer first stance contact and shorter block-exit flight in better sprinters; absolute first-step length and time not retrieved [gap] | — | 20 elite and world-class sprinters (10 M, 10 F) | competition video | https://stars.library.ucf.edu/scopus2015/5184 |

*(Other rows of this table are in `data/gait_step_parameters.yaml`.)*

### 4b. Maximum-velocity phase

| Quantity | Value / range | Units | n / population | Method | Source |
|---|---|---|---|---|---|
| Bolt maximum velocity | 12.34 (60–80 m split mean 12.19 ± 0.26) | m/s | 1 athlete, Berlin 2009 | laser/split analysis | https://hrcak.srce.hr/ojs/index.php/kinesiology/article/view/5579 ; https://www.thieme-connect.com/products/ejournals/html/10.1055/s-0032-1306283 |
| Bolt step length (race average) and step rate | 2.44 m; 4.28 steps/s (source says "stride", but 2.44 × 4.28 = 10.44 m/s = 100 m ÷ 9.58 s, so these are steps) | m; Hz | 1 athlete | race analysis | https://casopisi.junis.ni.ac.rs/index.php/FUPhysEdSport/article/download/4984/3002 |
| Top-speed mechanism | faster runners apply more force; minimum swing time is about the same across abilities | — | 33 runners (Weyand 2000) | force treadmill | https://pubmed.ncbi.nlm.nih.gov/11053354/ |

*(Other rows of this table are in `data/gait_step_parameters.yaml`.)*

---

## 5. How step length and step time scale with speed

- **Walking, step length ∝ v^0.42.** This is Grieve and Gear's result (13
  adults, filmed), reported in a secondary source
  (https://arxiv.org/pdf/1608.03583; original
  https://pubmed.ncbi.nlm.nih.gov/5976536). Since cadence ∝ v / step
  length, cadence ∝ v^0.58 [derived]. The arXiv modelling paper's own
  fits gave exponents of 0.55–0.77. Up to about preferred speed, raising
  cadence is the main way people walk faster
  (https://link.springer.com/article/10.1186/s12966-019-0769-6).
- **Check against the Murtagh data:** going from 1.31 to 1.72 m/s
  (×1.31), cadence rises ×1.087 and step length ×1.21. That gives local
  exponents of about 0.31 for cadence and 0.69 for step length [derived].
  Above preferred speed, step length therefore takes over more of the
  increase.
- **Slow walking (0.82 m/s), applying v^0.42 from 0.68 m at 1.31 m/s:**
  step length ≈0.56 m and cadence ≈88 steps/min [derived, model].
- **Running up to about 7 m/s:** speed rises mainly through longer steps,
  driven by greater support force from the ankle plantarflexors.
- **Running above about 7 m/s:** speed rises mainly through higher step
  frequency, driven by faster hip and knee swing (Dorn, Schache & Pandy
  2012, https://pubmed.ncbi.nlm.nih.gov/22573774/).
- **Contact time:** t_c ∝ v^−0.87 · L^0.84 (Hoyt et al., above). Contact
  time falls roughly as 1/v, so the distance the body travels during
  contact grows only slowly with speed.
- **Stance vs swing at top speed:** minimum swing time is about the same
  across sprinters of different ability. Top speed is set by how much
  force is applied during the brief contact (Weyand 2000/2010).
- **Walk–run transition:** Fr ≈ 0.5, which gives ≈2.1 m/s for a 0.9 m
  leg. Measured PTS is 1.8–2.26 m/s. Preferred walking speed is
  Fr ≈ 0.2–0.25.

## 6. Sex and age

- **Speed:** comfortable speed is about the same for both sexes in the
  20s (men 1.36, women 1.34 m/s). It falls after the 60s (men 1.26 m/s in
  the 70s, 0.97 m/s at 80–99; women 80–99 0.94 m/s)
  (https://www.physicaltherapy.utoronto.ca/sites/default/files/assets/files/11walking-speed-age-and-sex-specific-normative-values-final.pdf).
- **Cadence and step length:** women take shorter steps and use a higher
  cadence. Most of the step-length difference disappears after
  normalising for height; the cadence difference mostly remains
  (https://www.pubmed.gov/25702092/). Women's higher cadence partly
  explains their higher net metabolic cost of walking
  (https://pubmed.ncbi.nlm.nih.gov/38545662/).
- **Walk–run transition:** about 0.1 m/s lower in women.
- **Sprinting:** 10 m times are about 8% slower in women in elite soccer
  (2.17 vs 2.01 s).

## 7. Body size reference

- US adults aged 20+, 2021–2023: men 68.9 in (175.0 cm) and 199.0 lb
  (90.3 kg); women 63.5 in (161.3 cm) and 171.8 lb (77.9 kg)
  (https://www.cdc.gov/nchs/fastats/body-measurements.htm).
- Full percentile tables (2015–2018, n = 18,061) are at
  https://stacks.cdc.gov/view/cdc/100478. I could not read percentiles
  from them [gap].
- The sex-averaged mass used below is 84.1 kg [derived].
- Athletes: see the Norwegian Olympic centre masses in §4a.

---

## 8. Summary table

How to read it:

- **Median** is the best single central value from the sources above.
- **Range** is roughly an interquartile range. It is built from the
  reported SD, from stratum means, or from sex means (US women's mean to
  men's mean). It is not a true percentile from a single dataset.
- **Mass:** walk, jog and run use the general US adult means; sprint uses
  the elite-athlete database (pooled mean 74.7 kg [derived]; range
  65 kg = women's mean to 92 kg = men's mean + 1 SD).
- **KE** = ½mv² [derived]. The low end pairs low mass with low speed and
  the high end pairs high mass with high speed, so the KE range is wider
  than a true IQR.

*(Table moved to `data/gait_step_parameters.yaml`.)*

Footnotes:

1. Walking step time is derived from the cadence values (116.65 and
   126.75 steps/min). The range assumes about ±3 steps/min, which is an
   assumption, not a reported SD [gap].
2. Jog step length assumes the 2.67 Hz self-selected step frequency at
   2.78 m/s. That is an assumption: at slow running speeds, step
   frequency changes little with speed.
3. Sprint step length = v / f, with f = 4.2–4.64 Hz.

Source for each summary speed:

- Walk speeds: Murtagh SR/MA, with the walk range from Bohannon's
  decade means for men aged 20–79.
- Jog speeds: the 9–11 km/h treadmill conditions.
- Run speed: Hope et al. self-selected speed, with the range taken from
  the 11 km/h treadmill condition (3.06 m/s) to 4.5 m/s, the
  illustrative speed in the Hanley paper.
- Sprint speed: the Dorn et al. sprint condition (>8 m/s; one subject
  9.38 m/s). The elite figure is Bolt's 12.34 m/s.

## Main gaps

These were blocked or not found:

- Absolute first-step length and time out of the blocks.
- Per-sport F0/V0/Pmax tables.
- Within-step KE/PE fluctuation amplitudes and CoM excursion in cm.
- Horizontal GRF and impulse per step in BW·s.
- Population percentiles of mass and height.

With PubMed/PMC access, these primary papers would fill them:

- Ciacci et al. 2017, doi 10.1080/02640414.2016.1221519.
- Jiménez-Reyes et al. 2018 (PeerJ 5937).
- Willems, Cavagna & Heglund 1995 (J Exp Biol).
- Hollman et al. 2011 (PMC3104090).
- Fryar et al. 2021 (NCHS Series 3 No. 46).
