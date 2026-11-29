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
| Normal (comfortable) speed, range of stratum means | 1.434 (men 40–49) down to 0.943 (women 80–99) | m/s | 23,111 healthy adults, 41 studies | meta-analysis, 3–30 m walkways | https://pubmed.ncbi.nlm.nih.gov/21820535/ |
| Comfortable speed by decade, men | 20s 1.36; 30s 1.43; 40s 1.43; 50s 1.43; 60s 1.34; 70s 1.26; 80–99 0.97 | m/s | same (Bohannon & Andrews 2011) | same | https://www.physicaltherapy.utoronto.ca/sites/default/files/assets/files/11walking-speed-age-and-sex-specific-normative-values-final.pdf |
| Comfortable speed, women 20–29 | 1.34 | m/s | same | same | same as above |
| Outdoor slow pace | 0.82 (95% CI 0.77–0.86) | m/s | healthy adults; SR/MA (Murtagh et al. 2021) | outdoor meta-analysis | https://pubmed.ncbi.nlm.nih.gov/33030707/ |
| Outdoor usual pace | 1.31 (1.27–1.35) | m/s | same | same | same |
| Outdoor medium pace | 1.47 (1.44–1.49) | m/s | same | same | same |
| Outdoor fast pace | 1.72 (1.64–1.81) | m/s | same | same | same |
| Outdoor maximal pace | 1.62 (1.45–1.79) | m/s | same (fewer studies, so lower than "fast") | same | same |

### 1b. Step length, cadence and step time

| Quantity | Value / range | Units | n / population | Method | Source |
|---|---|---|---|---|---|
| Cadence, usual pace | 116.65 | steps/min | Murtagh SR/MA | outdoor | https://pubmed.ncbi.nlm.nih.gov/33030707/ |
| Cadence, fast pace | 126.75 | steps/min | same | same | same |
| Step time, usual pace | 0.514 | s | — | [derived] 60/116.65 | — |
| Step time, fast pace | 0.473 | s | — | [derived] 60/126.75 | — |
| Step length, preferred speed (1.3 m/s) | 0.68 ± 0.09 | m | GAITRite normative database (ISB 2009 abstract) | instrumented walkway | https://media.isbweb.org/images/conf/2009/data/pdf/287.pdf |
| Step length, fast speed | 0.81 ± 0.12 | m | same | same | same |
| Step length, self-selected speed ("typical adult") | 0.68–0.85 | m | review table, population not stated | review | https://pmc.ncbi.nlm.nih.gov/articles/PMC8217618/table/T3 |
| Cadence, fast walking ("typical adult") | 113–118 | steps/min | same | same | same |
| Step length, usual pace | 0.674 | m | — | [derived] 1.31 m/s ÷ (116.65/60) | — |
| Step length, fast pace | 0.814 | m | — | [derived] 1.72 ÷ (126.75/60) | — |
| Step length ÷ height | ≈0.41–0.45 | — | rule of thumb | educational | https://www.scientificamerican.com/article/bring-science-home-estimating-height-walk/ |
| Step length ÷ height, male commuters | ≈0.458 | — | commuter study | field | https://pmc.ncbi.nlm.nih.gov/articles/PMC9635924/table/T6 |
| Older adults: cadence, women vs men | ≈113 vs 110 | steps/min | older adults, covariate-adjusted | lab | https://pmc.ncbi.nlm.nih.gov/articles/PMC3124580 |
| Older adults: stride (2 steps), women vs men | ≈1.19 vs 1.23 | m (stride) | same | same | same |
| Older-adult normative reference | 189 adults, age 69.5 ± 7.6 y; table values not retrievable [gap] | — | GAITRite, 2-min walk | instrumented walkway | https://pubmed.ncbi.nlm.nih.gov/21531139/ |
| Cadence ≥100 steps/min | ≈3 METs (moderate); onset ≈2.7 mph (≈1.2 m/s) | — | CADENCE-Adults, 21–40 y | treadmill | https://link.springer.com/article/10.1186/s12966-019-0769-6 |
| Cadence ≥130 steps/min | ≈6 METs (vigorous); each +10 steps/min above 100 ≈ +1 MET | — | same | same | same |

Both derived step lengths (0.674 m and 0.814 m) agree with the GAITRite
measurements (0.68 m and 0.81 m) to within 1 cm.

### 1c. Froude number

| Quantity | Value / range | Units | n / population | Method | Source |
|---|---|---|---|---|---|
| Typical adult leg length (hip height) | ≈0.9 | m | Alexander (1984) | — | https://cs.cmu.edu/%7Ehgeyer/Teaching/R16-899B/Papers/Alexander84AmericanScientist.pdf |
| Optimal / preferred Froude number v²/(gL) | ≈0.25 (stilts ≈0.17) | — | cross-species and stilt study | — | https://pubmed.ncbi.nlm.nih.gov/21653821/ |
| Froude number at 1.31 m/s, L = 0.9 m | 0.19 | — | — | [derived] | — |
| Froude number at 1.72 m/s, L = 0.9 m | 0.34 | — | — | [derived] | — |

### 1d. Energetics

| Quantity | Value / range | Units | n / population | Method | Source |
|---|---|---|---|---|---|
| Pendular energy recovery (KE ↔ PE exchange), maximum | ≈65%, at intermediate speeds (≈4 km/h) | % | Cavagna, Thys & Zamboni 1976 | force platform | https://pmc.ncbi.nlm.nih.gov/articles/PMC1307665 |
| External work per metre, minimum | 0.3 at ≈4.5 km/h (1.25 m/s) | J/kg/m | adults (Cavagna, Willems & Heglund) | force platform | https://pmc.ncbi.nlm.nih.gov/articles/PMC2270143 |
| External work per step at that minimum | ≈0.20 J/kg; ≈17 J for 84 kg | J | — | [derived] 0.3 × 0.68 m | — |
| Net metabolic cost of transport, minimum | ≈2 at 1.1–1.4 m/s | J/kg/m | review | indirect calorimetry | https://dial.uclouvain.be/pr/boreal/object/boreal%3A267878/datastream/PDF_01/view |
| Gross metabolic cost of transport, minimum | ≈3.3 at 1–1.5 m/s | J/kg/m | encyclopedic summary | — | https://en.wikipedia.org/wiki/Cost_of_transport |
| Step-to-step transition work | ≈2/3 of net metabolic cost at moderate speed; collision work ∝ step length⁴ | — | Kuo/Donelan model and data | — | https://www.sfu.ca/locomotionlab/assets/soo-gait-posture-2011.pdf |
| Within-step KE/PE fluctuation (J) or CoM vertical excursion (cm) | not found [gap]; ΔPE = M·g·Sv, where Sv is the CoM vertical displacement per step | — | — | — | https://pmc.ncbi.nlm.nih.gov/articles/PMC2270143 |

### 1e. Ground reaction forces

| Quantity | Value / range | Units | n / population | Method | Source |
|---|---|---|---|---|---|
| Peak vertical GRF, 1.0 → 3.0 m/s | ≈1.0 → 1.5 | BW | 12 men (Nilsson & Thorstensson 1989) | force plate | https://pubmed.ncbi.nlm.nih.gov/2782094/ |
| Peak anterior–posterior GRF | about 1/10 of vertical; roughly doubles across the speed range | BW | same | same | same |
| Peak vertical GRF, walking at 1.5 m/s | ≈1.2 | BW | 13 men, 10 women, recreational athletes (Keller 1996) | force plate | https://pubmed.ncbi.nlm.nih.gov/11415629/ |
| Weight-acceptance peak, maximal walking speed | 1.28 ± 0.13 (range 1.10–1.50) | BW | normal-weight adults | force plate | https://pmc.ncbi.nlm.nih.gov/articles/PMC2972539/table/tbl2 |
| Push-off peak, maximal walking speed | 1.08 | BW | same | same | same |
| Impulse per step | not found [gap] | — | — | — | — |

---

## 2. Walk–run transition

| Quantity | Value / range | Units | n / population | Method | Source |
|---|---|---|---|---|---|
| Preferred transition speed (PTS), general | ≈2.0 (≈7.2 km/h) | m/s | review | — | https://en.wikipedia.org/wiki/Transition_from_walking_to_running |
| PTS, women vs men | 1.8 ± 0.2 vs 1.9 ± 0.1 | m/s | 37 adults (19 F) | treadmill | https://salford-repository.worktribe.com/OutputFile/1503288 |
| PTS range in the literature, men | 2.05–2.26 | m/s | literature summary in the same paper | — | same |
| PTS range in the literature, women | 1.99–2.04 | m/s | same | — | same |
| PTS, recent treadmill study | best fit 1.9–2.0 (literature ≈2.1) | m/s | 28 adults, mean age 36.6 y | treadmill | https://www.pubmed.gov/37336086/ |
| Froude number at transition | ≈0.5 (also holds roughly in reduced gravity; above 0.5 in lunar gravity) | — | Alexander; Hreljac 1995; Kram et al. 1997 | — | https://cob.silverchair.com/jeb/article/200/4/821/7425/Effect-of-reduced-gravity-on-the-preferred-walk |
| Speed implied by Fr = 0.5, L = 0.9 m | 2.10 | m/s | — | [derived] √(0.5·g·L) | — |
| GRF change across the transition | peak vertical force rises, while vertical and A–P impulses fall | — | 12 men | force plate | https://pubmed.ncbi.nlm.nih.gov/2782094/ |

---

## 3. Jogging and running (submaximal)

| Quantity | Value / range | Units | n / population | Method | Source |
|---|---|---|---|---|---|
| Typical test speeds, recreational runners | 9, 11, 13 km/h (2.50, 3.06, 3.61) | m/s | 115 recreational runners (87 M, 28 F) | treadmill | https://pmc.ncbi.nlm.nih.gov/articles/PMC9760857 |
| Self-selected running speed | ≈12.7 km/h (3.53) | m/s | Hope et al. | treadmill | https://pmc.ncbi.nlm.nih.gov/articles/PMC1180038 |
| Step frequency at self-selected speed | 2.67 ± 0.15 (160 ± 9 steps/min) | Hz | same | same | same |
| Step length at self-selected speed | 1.32 (1.25–1.40) | m | — | [derived] 3.53 / 2.67 (±1 SD of frequency) | — |
| Step time at self-selected speed | 0.375 (0.355–0.397) | s | — | [derived] 1/f | — |
| Duty factor (contact time ÷ stride time) | ≈0.41 group mean (range ≈0.36–0.47) | — | recreational runners | treadmill | https://pmc.ncbi.nlm.nih.gov/articles/PMC11571469/ |
| Contact time at 3.53 m/s | ≈0.31 | s | — | [derived] DF 0.41 × stride time 0.75 s | — |
| Flight time per step at 3.53 m/s | ≈0.07 | s | — | [derived] step time − contact time | — |
| Direction of change with speed | duty factor falls; step frequency rises; contact time falls | — | review | — | https://pmc.ncbi.nlm.nih.gov/articles/PMC11571469/ |
| Worked example (speed = step length × cadence) | 1.50 m × 3.00 Hz = 4.5 m/s | — | illustrative | — | https://eprints.leedsbeckett.ac.uk/id/eprint/7491/6/TheBiomechanicsOfDistanceRunningAM-HANLEY.pdf |
| Peak vertical GRF, running 1.5 → 6.0 m/s | ≈2.0 → 2.9 | BW | 12 men | force plate | https://pubmed.ncbi.nlm.nih.gov/2782094/ |
| Peak vertical GRF, rising linearly to 6 m/s | to ≈2.5 at 6 m/s, then roughly constant in sprinting | BW | 23 recreational athletes | force plate | https://pubmed.ncbi.nlm.nih.gov/11415629/ |
| Slow jogging (≈2–3 m/s) vs walking or fast running | peak force and loading rate >50% higher | — | same | same | same |
| Vertical loading rate | 8–30 across 1.5–6 m/s | BW/s | same | same | same |
| Pendular energy recovery | 0–4%, independent of speed (a bouncing gait, not a pendulum) | % | Cavagna et al. 1976 | force platform | https://pmc.ncbi.nlm.nih.gov/articles/PMC1307665 |
| External work, running | increases linearly with speed from a positive intercept | — | same | same | same |
| Net metabolic cost of transport | ≈3.9–4 (≈1 kcal/kg/km), nearly independent of speed between ≈1 and 3.5 m/s | J/kg/m | encyclopedic summary of the literature | indirect calorimetry | https://www.wikipedia.org/wiki/Running_energetics |
| Contact time scaling across species | t_c ≈ 0.80·L^0.84 / v^0.87 (r² = 0.97) | s (L in m, v in m/s) | 12 species of birds and mammals | regression | https://cob.silverchair.com/jeb/article-pdf/203/2/221/3287987/jexbio_203_2_221.pdf |
| Contact time at 3.5 m/s, L = 0.9 m | ≈0.26 | s | — | [derived] from the Hoyt formula | — |

The two contact-time estimates at about 3.5 m/s differ: about 0.31 s from
the duty factor and about 0.26 s from the Hoyt formula. Use roughly
0.25–0.30 s.

---

## 4. Sprinting

### 4a. Acceleration phase (start to about 30 m)

| Quantity | Value / range | Units | n / population | Method | Source |
|---|---|---|---|---|---|
| Elite 10 m split, including reaction time | 1.89 (reaction time 0.146; 20 m 2.88) | s | Bolt, 9.58 WR, Berlin 2009 | official splits (secondary copy) | https://forum.finanzen.net/forum/Weiss_einer-t331974?page=11 ; reaction time: https://worldathletics.org/competitions/world-athletics-championships/12th-iaaf-world-championships-in-athletics-6998524/results/men/100-metres/final/result |
| 10 m sprint, national-team soccer | men 2.01 ± 0.05; women ≈2.17 | s | Norwegian Olympic centre database (n = 666 across sports) | timing gates | https://pmc.ncbi.nlm.nih.gov/articles/PMC6655540/table/pone.0215551.t001 |
| 10 m sprint, rugby league (pre-training) | 1.84 | s | professional players | timing gates | https://e-space.mmu.ac.uk/628517/3/Sprint%20mechanical%20properties%20of%20professional%20rugby%20league%20.pdf |
| 10 m sprint, physical-education students | 1.75 | s | recreationally active | timing gates | https://eprints.leedsbeckett.ac.uk/id/eprint/2503/8/Reliability%20and%20Usefulness%20of%20Linear%20Sprint%20Testing%20in%20Adolescent%20Rugby%20Union%20and%20League%20Players.pdf |
| Athlete body mass (Norwegian database) | women 65 ± 7; men 80 ± 12 (ages 23 ± 5 and 23 ± 4 y) | kg | 235 F, 431 M, 23 sports | — | https://pubmed.ncbi.nlm.nih.gov/31339890/ |
| F0, elite sprinters (best trials) | ≈10.2 | N/kg | elite sprinters (Bayne) | radar/split-time F-v model | https://sprinz.aut.ac.nz/__data/assets/pdf_file/0016/202930/054_1470_Bayne.pdf |
| Pmax, elite sprinters | ≈27.4 | W/kg | same | same | same |
| Pmax, Bolt WR (modelled) | ≈30, reached after ≈1 s | W/kg | 1 athlete | speed–time model | https://www.euskadi.eus/contenidos/noticia/testing_2018/es_def/adjuntos/MORIN_UPV.pdf |
| Single-athlete example (column alignment uncertain) | F0 8.88 N/kg; V0 6.98 m/s; Pmax 16.1 W/kg; height 1.87 m | — | 1 athlete | same | same |
| F-v model definitions | F0 and V0 are the intercepts of the linear F–v relation; Pmax is the apex of the P–v curve (= F0·V0/4) | — | Morin/Samozino | — | https://www.nsca.com/contentassets/4064d19b6e6f48c8b6ac8d602c24a05d/morin-jb.pdf |
| F0/V0/Pmax by sport, 553 athletes | values not retrievable [gap] | — | 333 M, 220 F, 14 sports | — | https://peerj.com/articles/5937 |
| First step | longer first stance contact and shorter block-exit flight in better sprinters; absolute first-step length and time not retrieved [gap] | — | 20 elite and world-class sprinters (10 M, 10 F) | competition video | https://stars.library.ucf.edu/scopus2015/5184 |
| Phase structure of acceleration | 3 sections; abrupt change in step frequency, support time and impulses around step 5 | — | male and female sprinters (Nagahara) | 50–54 force plates | https://ojs.ub.uni-konstanz.de/cpa/article/view/6932 |
| Horizontal vs vertical force, 80% → 100% of top speed | peak horizontal force +24.3%; peak vertical force +2.0% | — | 16 semi-professional Australian football players | non-motorised force treadmill | https://ro.ecu.edu.au/ecuworks2011/459 |

### 4b. Maximum-velocity phase

| Quantity | Value / range | Units | n / population | Method | Source |
|---|---|---|---|---|---|
| Bolt maximum velocity | 12.34 (60–80 m split mean 12.19 ± 0.26) | m/s | 1 athlete, Berlin 2009 | laser/split analysis | https://hrcak.srce.hr/ojs/index.php/kinesiology/article/view/5579 ; https://www.thieme-connect.com/products/ejournals/html/10.1055/s-0032-1306283 |
| Bolt step length (race average) and step rate | 2.44 m; 4.28 steps/s (source says "stride", but 2.44 × 4.28 = 10.44 m/s = 100 m ÷ 9.58 s, so these are steps) | m; Hz | 1 athlete | race analysis | https://casopisi.junis.ni.ac.rs/index.php/FUPhysEdSport/article/download/4984/3002 |
| Bolt contact time (modelled) and step frequency | 0.091 s; 4.49 Hz | — | 1 athlete | sine-wave model, not measured | https://www.thieme-connect.com/products/ejournals/html/10.1055/s-0032-1306283 |
| Elite sprinters at top speed | step rate 4.64 Hz; contact ≈0.090 s; flight ≈0.126 s | — | elite sprinters (2001 study) | video | https://hrcak.srce.hr/file/44647 |
| Contact time at top speed, general | 0.09–0.12 | s | review | — | https://link.springer.com/article/10.2165/00007256-199213060-00002 |
| Top speed (Weyand 2010): contact time | 0.108 ± 0.004 | s | 7 athletes | force treadmill | https://pubmed.ncbi.nlm.nih.gov/20093666/ |
| Top speed (Weyand 2010): vertical force | mean ≈2.08 BW over contact; peak ≈3.62 BW | BW | same | same | same |
| Top-speed mechanism | faster runners apply more force; minimum swing time is about the same across abilities | — | 33 runners (Weyand 2000) | force treadmill | https://pubmed.ncbi.nlm.nih.gov/11053354/ |
| Sprint-condition speed, one subject | 9.38 (study conditions 3.5 / 5.0 / 7.0 / >8.0) | m/s | 9 subjects (Dorn et al. 2012) | motion capture | https://cob.silverchair.com/jeb/article-pdf/215/11/1944/1445059/1944.pdf |
| Step time at 4.64 Hz | 0.216 | s | — | [derived] | — |
| Kinetic energy per kg at 12.34 m/s | 76.1 | J/kg | — | [derived] ½v² | — |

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

| Gait | Mass, kg | Step length, m | Step time, s | Speed, m/s | Whole-body KE, J [derived] |
|---|---|---|---|---|---|
| Walk (preferred) | 84 (78–90) | 0.68 (0.59–0.77) | 0.51 (0.50–0.53)¹ | 1.31 (1.26–1.43) | 72 (62–92) |
| Fast walk | 84 (78–90) | 0.81 (0.69–0.93) | 0.47 (0.46–0.49)¹ | 1.72 (1.64–1.81) | 124 (105–148) |
| Jog | 84 (78–90) | ≈1.04 (0.94–1.15)² | ≈0.375 (0.355–0.40) | 2.78 (2.50–3.06) | 325 (243–423) |
| Run (self-selected, recreational) | 84 (78–90) | 1.32 (1.25–1.40) | 0.375 (0.355–0.397) | 3.53 (3.06–4.5) | 524 (365–914) |
| Sprint, max velocity (trained) | 75 (65–92) | ≈2.05 (1.8–2.3)³ | ≈0.22 (0.21–0.24) | 9.0 (8–10; elite 12.3) | 3025 (2080–4600); elite ≈76 J/kg |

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
