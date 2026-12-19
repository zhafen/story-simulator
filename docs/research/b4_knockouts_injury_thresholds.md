# B4 — Knockouts, concussion thresholds, strike counts, and torso injury thresholds

Research notes for a physics-grounded combat/damage model. Every number carries a
source URL. **Verification level:** in this session direct page fetching
(PubMed/PMC/publisher sites) was blocked by the network sandbox, so values were
taken from search-engine abstract/snippet text of the cited pages, not from a
full-text read. Rows marked **[unverified]** are values commonly quoted in the
literature that could *not* be confirmed against an abstract here — treat them
as placeholders to re-check before relying on them.

Units: g = 9.81 m/s²; rad/s² = rotational (angular) acceleration; rad/s =
rotational velocity; AIS = Abbreviated Injury Scale (1 minor … 6 unsurvivable);
HIC = Head Injury Criterion (dimensionless, from linear accel. over a 15 or 36 ms
window); ATD = crash dummy (Hybrid III); PMHS = cadaver.

---

## 1. What physical quantity best predicts a knockout / concussion?

Short answer: **no single accepted threshold exists**; rotational kinematics
(angular velocity / acceleration, and the brain strain they produce) are the
mechanistically favoured predictors for loss of consciousness, while peak
**linear** acceleration and HIC remain empirically as good or better at
*classifying* helmeted football concussions. For a game, use a combined metric
(linear + rotational), and treat rotational velocity as the main driver of
"KO" (loss of consciousness) specifically.

| Finding | Detail | Method | Source |
|---|---|---|---|
| Rotation central to KO / unconsciousness | Classic Ommaya/Gennarelli work produced unconsciousness with rotational but not pure translational loading; 2020 review argues KO = tissue stretch from rotational acceleration, site still debated (brainstem ARAS vs cortex/thalamocortical) | Primate inertial loading; narrative review | https://www.frontiersin.org/journals/neurology/articles/10.3389/fneur.2020.570566/full ; https://practicalneurology.com/articles/2015-apr/helmets-sensors-and-more-a-review |
| FE modelling: KO blows strain cortex more than brainstem | Higher tissue strain in cerebral cortex than lower regions | Finite-element, cited in review | https://frontiersin.org/journals/neurology/articles/10.3389/fneur.2020.570566/full |
| Rotation / brain strain best in 6-DOF mouthguard data | Corpus-callosum peak principal strain strongest predictor, then peak rotational accel. and Head Impact Power; small n (2 concussions in >500 impacts; one with LOC) | Instrumented mouthguard + FE | https://web.stanford.edu/group/camlab/cgi-bin/wordpress/wp-content/uploads/Hernandez2015_Article_SixDegree-of-FreedomMeasuremen.pdf ; https://news.stanford.edu/2015/01/06/measure-concussion-forces-010615/ |
| Rotational velocity > rotational acceleration | Reviews cite Zhang 2004 et al. as showing rotational velocity a better metric than peak rotational accel. | Review characterisation | https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9351374/ (search snippet) |

*(Other rows of this table are in `data/b4_knockouts_injury_thresholds.yaml`.)*

### 1a. Concussion thresholds (risk curves)

| Quantity | Value / range | Units | Method | Source |
|---|---|---|---|---|
| Facemask impacts concuss at lower accel. | 78 ± 18 vs 107–117 other quadrants | g | Pellman Part 2 | https://pubmed.ncbi.nlm.nih.gov/14519212/ (search summary) |
| 50% / 75% concussion, linear (as cited from Rowson-Duma line of work) | 65.1 / 88.5 | g | secondary citation — confirm | https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3624001/ (search summary) |
| CP logistic model form | P = 1/(1+e^−(β0+β1·a+β2·α+β3·a·α)), a in g, α in rad/s² | — | Rowson & Duma 2013 | https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3624001/ ; coefficients **[unverified]**: β0 ≈ −10.2, β1 ≈ 0.0433, β2 ≈ 0.000873, β3 ≈ −9.2e−7 |
| Zhang/Yang/King 2004 mTBI 25/50/80 % | linear 66/82/106 g; rotational 4600/5900/7900 rad/s²; HIC 151/240/369 | g; rad/s²; — | FE + NFL reconstructions | **[unverified]** — paper exists (J Biomech Eng 126(2):226) https://bvbvf1.bib-bvb.de/vufind/PrimoRecord/cdi_proquest_miscellaneous_71986764 |
| 10 % MTBI risk (2007 football study) | 165 g; HIC 400; 9000 rad/s² | g; —; rad/s² | Logistic regression of NFL data | https://vtechworks.lib.vt.edu/bitstream/10919/23819/1/Young.pdf (search snippet) |

*(Other rows of this table are in `data/b4_knockouts_injury_thresholds.yaml`.)*

**Game takeaway:** concussion/KO 50 %-risk ≈ **80–100 g linear** or
**~5000–6500 rad/s² with ~25–30 rad/s** rotational velocity (helmeted football
calibration). Unhelmeted punches reach these levels with less linear
acceleration (see §2).

---

## 2. Head acceleration produced by punches

| Quantity | Value / range | Units | Method | Source |
|---|---|---|---|---|
| Olympic straight punch force | 3427 ± 811 | N | 7 Olympic boxers, 5 weight classes, 18 straight punches into Hybrid III frangible face (Walilko 2005) | https://pubmed.ncbi.nlm.nih.gov/16183766/ (abstract via search) |
| Head rotational accel. (straight) | 6343 ± 1789 (SD **[unverified]**) | rad/s² | same | same; https://www.mjssm.me/clanci/MJSSM_March_2021_Boroushak_31-35.pdf |
| Interpretation | Hook levels "consistent with those causing concussion in NFL impacts"; punches have proportionally more rotation vs translation than football hits | — | same | https://pubmed.ncbi.nlm.nih.gov/16331164/ |
| MMA concussion vs no injury | max angular accel. +24.7 %; Head Impact Power 20.6 vs 7.15 kW (+189 %) | %; kW | same; 451 impacts, 5 concussions in competition | https://arrow.tudublin.ie/creaart/11/ ; https://arrow.tudublin.ie/creaart/9/ |
| Throws/takedowns | Rotational accel. mostly below injury thresholds; direct strikes higher | — | Systematic review, 22 studies | https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9351374/ |

*(Other rows of this table are in `data/b4_knockouts_injury_thresholds.yaml`.)*

**Game takeaway:** an elite power punch ≈ 3–5 kN, ~9 m/s fist, ~3 kg effective
mass, yielding ~60–70 g and 6000–9000 rad/s² at the dummy head — i.e. a
single clean hook already sits at roughly the 50 % concussion level. Real
in-fight average punches are ~1 kN (glancing, partially blocked), so most
landed strikes are sub-threshold.

---

## 3. Strike counts, fight outcomes, "chin"

| Quantity | Value / range | Units | Method | Source |
|---|---|---|---|---|
| UFC fights ending by KO (true LOC) | 12.7 % of matches; 6.4 / 100 athlete-exposures | % | Video review, UFC 2006–2012, 844 events (Hutchison 2014, AJSM) | https://read.qxmd.com/read/24658345 ; https://combatsportslaw.com/2014/03/27/university-of-toronto-study-finds-rates-of-kos-and-tkos-in-mma-are-higher-than-previously-reported/ |
| UFC outcome mix (all-time) | KO/TKO ~32 %, Sub ~19–20 %, Dec ~47–48 % | % | Non-peer-reviewed aggregations, ~8,000–8,600 bouts | https://agentmma.com/mma-lab/ufc-decision-rate ; https://joaogouveia89.github.io/ufc_report.html |
| Most common UFC fight-ending punch | rear straight 29.2 %, lead hook 26.9 %, rear hook 23.9 % (n=271); hooks 50.8 % of 264 | % | Video coding of "critical punch" | https://lida.sport-iat.de/dbv/Record/4090466?lng=en ; https://agentmma.com/mma-lab/most-common-ufc-knockout-punch |
| Pro boxing KO predictors | Heavyweights, males, debutants higher KO/TKO | — | BoxRec, Physician & Sportsmed 2024 | https://pubmed.ncbi.nlm.nih.gov/37990916/ |
| CompuBox punches landed / round | ~13 (LHW) – 19 (LW) avg; elite outliers 40 | punches/round | CompuBox operator counts (not peer-reviewed) | https://www.boxingscene.com/articles/compubox-inside-numbers-sho-wars-gradovich ; https://ringmagazine.com/news/2Awk13nWfZQNDd1piXl8iX |

*(Other rows of this table are in `data/b4_knockouts_injury_thresholds.yaml`.)*

### Chin variance / cumulative effects

| Finding | Value | Method | Source |
|---|---|---|---|
| Prior KO/TKO predicts next KO/TKO | OR 1.13 (95 % CI 1.02–1.25) per prior KO; 22.7 % of 705 KO'd fighters lost next bout by KO/TKO; head strikes absorbed *not* independently significant | Retrospective UFC 2015–2023 | https://www.tandfonline.com/doi/full/10.1080/00913847.2026.2631369 ; https://agentmma.com/mma-lab/ufc-knockout-loss-repeat-risk |
| Contrary evidence | Earlier study found no increase of future KO probability with number of KOs received | Retrospective | https://revistas.unileon.es/index.php/artesmarciales/article/download/7477/6135/37296 |

*(Other rows of this table are in `data/b4_knockouts_injury_thresholds.yaml`.)*

**Game takeaway:** model a per-fighter KO threshold as a distribution
(≈ lognormal, CV ≈ 0.3), lower it modestly with prior KOs (≈ ×1.13 odds each)
and within-fight accumulated damage, raise it with neck strength. In MMA,
~1 in 8 fights ends in true LOC, usually from one critical punch (jaw, hook or
rear straight), followed by ~2–3 extra strikes before the referee stops it;
TKOs instead follow a barrage (~18 strikes in 30 s).

---

## 4. Body-shot KOs (liver / solar plexus)

Evidence base is thin and mostly non-peer-reviewed; no controlled study of
"liver shot" force thresholds was found.

| Item | Value / description | Method | Source |
|---|---|---|---|
| Proposed liver-shot mechanism | Liver compression → vagal reflex → sudden hypotension/bradycardia (vasovagal-like); fighter typically stays conscious but cannot stand; pain ~30–60 s | Coaching/sports-medicine commentary, not controlled studies | https://www.wikipedia.com/wiki/Liver_shot ; https://dsps.wi.gov/Credentialing/BoxingMMA/2022-ABC-THE-ANATOMY-OF-THE-KNOcKOUT-FINAL.pdf |
| Force limiting does not prevent liver injury | Peak pressure cut to ~⅓, liver injury unchanged — compression *rate* matters | PMHS lateral abdominal impact (Rouhana 1986) | https://saemobilus.sae.org/content/861879 |
| Commotio cordis (precordial blow → VF) | VF 7 % at 25 mph (11 m/s), 68 % at 40 mph (18 m/s), lower ≥ 50 mph; ≥ ~50 J energy; vulnerable window ~40 ms of cardiac cycle | Juvenile swine 8–25 kg, baseball impacts (Link 2003) | https://www.qxmd.com/r/12570951 ; https://en.wikipedia.com/wiki/Commotio_cordis |
| Solar plexus / "winded" | No peer-reviewed quantitative source found | — | — |

*(Other rows of this table are in `data/b4_knockouts_injury_thresholds.yaml`.)*

**Game takeaway:** treat body shots as a separate "incapacitation" channel
(temporary inability to continue, consciousness intact, ~10–60 s), driven by
compression rate × depth over the liver (right lower ribs), not as a brain KO.

---

## 5. Thoracic / rib / abdominal thresholds

| Quantity | Value / range | Units | Method | Source |
|---|---|---|---|---|
| Lateral VC | VCmax 1.5 m/s ≈ 25 % serious injury | m/s | Pendulum study citing Viano | (same search; secondary) https://aip.brightspotcdn.com/PTO.v42.i3.26_1.online.pdf |
| Rib structural variability | Age & sex alone insufficient to predict rib response | — | Dynamic A-P whole-rib bending | https://ibrc.osu.edu/wp-content/uploads/2017/03/Misicka-Poster-Injury-Biomechanics-Symposium-2017.compressed.pdf |

*(Other rows of this table are in `data/b4_knockouts_injury_thresholds.yaml`.)*

Note the force mismatch: a 3–5 kN punch is in the same range as the whole-chest
force for multiple rib fractures (~6 kN) but delivered over a fist-sized area,
so localised single-rib fractures (especially floating ribs 11–12) are
plausible from elite punches/kicks; whole-chest crush criteria (C, VC) assume a
broad impactor and are better suited to falls/blunt objects.

---

## 6. Suggested game parameters (derived, not sourced)

*(Table moved to `data/b4_knockouts_injury_thresholds.yaml`.)*

## Gaps / to re-verify with full text
- Zhang 2004 25/50/80 % values and Rowson–Duma 2013 CP coefficients (marked unverified).
- SDs on Walilko 2005 head accelerations.
- Peer-reviewed liver-shot / solar-plexus mechanism data (none found).
- Network sandbox blocked PubMed/PMC/publisher fetches; allow
  `pubmed.ncbi.nlm.nih.gov` / `pmc.ncbi.nlm.nih.gov` to verify against full text.
