# How abilities grow with training, and a growth model for the game

Written 2027-01-02. Numbers come from [`training_growth.py`](training_growth.py). Nothing here is in force:
no rule, code or world data was changed.

## The model in plain words

**Every ability sits on its own curve between an untrained value and a human ceiling.** Training pushes you along
it, and each push is smaller than the last. This is your starting idea, and the evidence supports it. Three things
are added to it, each because real training can't be described without it:

1. **Two parts instead of one.** *Form* comes in weeks and fades in months. *Foundation* takes years and hardly fades.
   Together they give quick early gains, slow gains for a decade, loss when you stop, and a
   quicker way back for someone who was once good.
2. **Fatigue.** A hard session leaves you tired for a few days. Tired, you perform a little worse and gain
   less from the next session, so rest matters and grinding doesn't pay.
3. **Kind of training.** Endurance work mostly raises refilling, strength work the energy cap, sparring reactions
   and dexterity.

A character needs two numbers per ability and one fatigue number. Reaction time uses the same curve, going down.

**Magic is a second track on top, with no ceiling.** It is one number per character, the magical depth, which
multiplies the energies and powers. It grows with magical practice, and each tenfold takes twice as long as the
one before. Somebody without magic has depth 0 and is exactly the human model.

| Energy cap | Untrained | 1 month | 1 year | 10 years |
|---|---|---|---|---|
| Human, four hours a week | 370 J | 411 J | 489 J | 557 J |
| Magical, the same plus three hours of magic | 370 J | 412 J | 650 J | 5,227 J |

Today's ordinary fighter has 600 J and the player in the bout of many had 6,000 J.

![Energy cap over ten years for a human, a human who stops for two years, and a magical character](training_growth.png)

---

## 1. What the game has now

From `story_simulator/combat_values.py`, the `energy_limits` component in `manifest/builtins.yaml` and
`docs/combat/rules.md`:

| Quantity | Symbol | Ordinary fighter | Player, bout of many | Where |
|---|---|---|---|---|
| Refilling power | P | 900 W | 9,000 W | `energy_limits.power` |
| Energy cap | E | 600 J | 6,000 J | `energy_limits.store` |
| Durability (binding energy) | H | 1,500 J | 15,000 J | `energy_limits.binding` |
| Reaction time | t | drawn from 0.15 to 0.25 s, 0.20 s on average | 0.047 to 0.079 s | `combat.reaction_time`: t = t₀·√(600 J / E) |
| Spending power | S | **not limited** | | a strike of energy E takes T = D·√(2m/E), so E/T is whatever E makes it |
| Dexterity | w | **doesn't exist**; the contest formula has a weight w per side, which could carry it | | `contest.attempt` |

The rules call the ordinary fighter a professional of 75 kg. So these values are taken here as a *trained* person's,
with the untrained below and the human ceiling a little above.

**The game's store is not a human's energy reserve.** In people the closest match is the critical power model
(section 5.4): about 230 W that can be kept up, and a reserve of about 17,000 J that takes many minutes to refill
([Vanhatalo 2008](https://doi.org/10.1249/mss.0b013e318177871a)). The game refills 600 J in 0.67 s. Its store is more like
the energy of a single movement. So this model borrows *relative* gains and times from the literature, never absolute watts or joules.

## 2. The recommended model

### State

| Stored | Range | Per |
|---|---|---|
| form f, foundation s | 0 to 1 | ability |
| fatigue F | 0 to 1 | character |
| magical depth m, in tenfolds | 0 and up | character |
| time of the last update | s | character |

With six abilities that is 15 numbers.

### Value of an ability

    g = 0.5·f + 0.5·s                         how far along the curve, 0 to 1
    human value = L·(C/L)^g                   L untrained, C human ceiling

Equal steps in g are equal *percentages*. The same line serves reaction time, where C is below L: it falls toward
a floor it never reaches.

### A training session

The load u is in **hard hours**: hours × effort out of 10 / 10. One hour at effort 7 is 0.7.

    dose  d = (1 − F)·U·(1 − e^(−u/U))                     U = 0.5 hard hours
    for each ability a, with share T from the table below:
        f ← f + (1 − f)·(1 − e^(−T·d/U_f))                 U_f = 5 h (durability 12 h)
        s ← s + (1 − s)·(1 − e^(−T·d/U_s))                 U_s = 300 h
    F ← F + (1 − F)·(1 − e^(−u/U))

Splitting one session into two back to back gives the same dose, so there is nothing to exploit there.

### Time without training

    f ← f·2^(−Δt/h_f)      h_f = 2 months refilling, 6 energy cap and spending, 9 dexterity, 12 durability and reactions
    s ← s·2^(−Δt/h_s)      h_s = 15 years
    F ← F·e^(−Δt/τ)        τ = 2 days

These are exact for any Δt, so nothing has to be simulated between sessions: a character is brought up to date when looked at.

In a fight, P, E and S count as their value × (1 − 0.3·F).

### Parameters (defaults, for one untrained adult)

| Ability | Untrained L | Professional (today's value) | Human ceiling C |
|---|---|---|---|
| Refilling power P | 550 W | 900 W | 1,061 W |
| Energy cap E | 370 J | 600 J | 705 J |
| Spending power S | 4,500 W | 7,400 W | 8,735 W |
| Durability H | 1,150 J | 1,500 J | 1,639 J |
| Reaction time t | 0.25 s | 0.20 s | 0.186 s |
| Dexterity w | 0.5 | 1.0 | 1.26 |

The professional is placed at g = 0.75, which fixes C. The untrained values are **my design choices**, set so that
early gains resemble the studies in section 6.

- **Spending power** would be a new limit: a movement's energy over its time can't pass S, so
  E ≤ (S·D·√(2m))^(2/3). 7,400 W just allows today's full-store punch (600 J, 4 kg, 0.7 m, 0.081 s), so adding it at that
  value changes no present move by an ordinary fighter. It starts to matter when somebody's cap outgrows it.
- **Dexterity** would multiply the weight w in the contest formula: at equal energies, a professional beats an
  untrained person 2 to 1.

| Session | P | E | S | H | t | w |
|---|---|---|---|---|---|---|
| Endurance | 1 | 0.2 | | 0.3 | | |
| Strength | 0.1 | 1 | 0.5 | 0.5 | | |
| Explosive | 0.1 | 0.5 | 1 | 0.5 | 0.1 | 0.1 |
| Sparring | 0.4 | 0.3 | 0.3 | 0.5 | 1 | 1 |

The pattern follows the evidence (strength work raises the reserve and not critical power; endurance work
the reverse). The exact shares are mine. A new ability needs one row of parameters and one column here.

### How it behaves

- Three sessions a week give 0.84 effective hours, seven give 1.22, fourteen 1.44. More helps, less and less.
- Right after a hard hour the energy cap is at 77% of its rested value, then 86%, 92% and 95% after 1, 2 and 3 days.
- Three years of training, then two off: the cap falls from 511 to 400 J. Three months back gives 488 J,
  a level a beginner needs a year for.
- After 16 weeks of three sessions a week, one a week for 32 weeks loses only 2%; none loses 14%.
- **A fight is tiny as training.** If fighting flat out counts as effort 10, a minute is 0.017 hard hours. Growth happens in
  daily life, or through rewards (decision 4).

## 3. Magic (design, not science)

| Option | What it does to play | Consistent with the human case? |
|---|---|---|
| A. Raise the ceiling (C × 10) | Simple. But at the same pace it makes magical people about three times stronger within months, and growth still ends | Yes, without magic C is unchanged |
| B. Remove the ceiling | Never ends; the strongest run away from everybody, and humans need a different equation | No |
| C. Energy passed through the body is the load | Casting trains you, in proportion to your own power, so a great mage needs great feats | Yes, for everybody |
| D. **A second, slower track on a log scale** | Human growth first, then tenfolds, each dearer than the last. No end, but no runaway | Yes: depth 0 is the human model exactly |

**Recommended: D, with C as how its load is measured.**

    M = 10^m                                  multiplies P, E, S and H
    t = (human t)/√M                          dexterity isn't multiplied
    m ← log₂(2^m + d·ln 2/U_m)                U_m = 190 effective hours, d the dose of a magic session

This is growth in the logarithm of practice, the form that fits long records of human strength
(section 5.2), but applied to tenfolds.

- On three magic hours a week, M = 10 takes 10 years, 100 takes 30 and 1,000 takes 70.
- Load in energy: u = energy spent / (P × 3,600 s). Spending everything you refill for an hour is one hard hour at any
  level, so a mage at M = 10 needs ten times the joules for the same load.
- **It keeps your reaction rule.** You set t = t₀·√(600/E), so 6,000 J reacts in 0.063 s. Here t₀ is trained and the √
  follows M only. At M = 10 and professional level it gives the same 0.063 s. Applied to *all* of E, the
  rule would make a fully trained human react more than a quarter faster through strength alone, on top of reaction training; nothing I found supports that.
- Fights at the same M look like ordinary ones sped up by √M. One side effect: refilling 600 J at 900 W and 6,000 J at
  9,000 W takes the same 0.67 s while everything else is √10 faster, so strong fighters refill less between moves.
- Depth doesn't fade by default.

## 4. Worked example

Both start untrained. The human does four one-hour sessions a week at effort 7: endurance, strength, explosive, sparring.
The magical character adds three hours of magic at effort 7. Values are rested.

**Human**

| Quantity | Untrained | 1 month | 1 year | 10 years | Ceiling |
|---|---|---|---|---|---|
| Refilling power P (W) | 550 | 602 | 661 | 734 | 1,061 |
| Energy cap E (J) | 370 | 411 | 489 | 557 | 705 |
| Spending power S (W) | 4,500 | 4,957 | 5,945 | 6,747 | 8,735 |
| Durability H (J) | 1,150 | 1,180 | 1,312 | 1,414 | 1,639 |
| Reaction time t (s) | 0.250 | 0.244 | 0.223 | 0.215 | 0.186 |
| Dexterity w | 0.50 | 0.54 | 0.69 | 0.78 | 1.26 |

**Magical character**

| Quantity | Untrained | 1 month | 1 year | 10 years |
|---|---|---|---|---|
| Multiplier M | 1 | 1.03 | 1.37 | 9.92 |
| Refilling power P (W) | 550 | 608 | 878 | 6,905 |
| Energy cap E (J) | 370 | 412 | 650 | 5,227 |
| Spending power S (W) | 4,500 | 4,967 | 7,890 | 63,205 |
| Durability H (J) | 1,150 | 1,205 | 1,761 | 13,634 |
| Reaction time t (s) | 0.250 | 0.241 | 0.192 | 0.069 |
| Dexterity w | 0.50 | 0.53 | 0.68 | 0.76 |

The present player (6,000 J, 9,000 W, 15,000 J, 0.063 s) is exactly a professional with M = 10.

---

## 5. The review

Marks: **[S]** well supported, **[C]** contested, **[I]** my inference.

### 5.1 Dose and response

Banister's model takes a daily load w (arbitrary units) and adds two fading memories of it, fitness and fatigue
([Morton 1990](https://doi.org/10.1152/jappl.1990.69.3.1171); equations as given by [Ceddia 2025](https://arxiv.org/abs/2505.20859)):

    p(n) = p₀ + k₁·Σ w(i)·e^(−(n−i)/τ₁) − k₂·Σ w(i)·e^(−(n−i)/τ₂)

One fitted set is τ₁ = 38 days, τ₂ = 1.9 days, k₁ = 0.048, k₂ = 0.117 (quoted in Ceddia 2025). In nine elite swimmers τ₁ was 38 days and τ₂
19, with 95% intervals of 17–59 and 6–32 ([Hellard 2006](https://doi.org/10.1080/02640410500244697)).

- It explains why performance dips after training and peaks after a rest. **[S]**
- It has no ceiling: twice the load gives twice the gain. With one published parameter set, optimising the load predicts a rise
  from 105 to 6,125 units in four weeks, where people gained 33 in fourteen (Ceddia 2025). **[S]**
- Busso let fatigue per unit of load grow with recent load, k₂(n) = k₃·Σ w(i)·e^(−(n−i)/τ₃). It fitted six
  beginners better and gives an inverted U: too much training lowers performance ([Busso 2003](https://doi.org/10.1249/01.mss.0000074465.13621.37)). Example values: τ₁ = 30.8, τ₂ = 16.8, τ₃ = 2.3 days (quoted in Ceddia 2025).
- Turner made both decays nonlinear, f′ = k₁w − f^α/τ₁ and u′ = k₂w − u^β/τ₂, which adds saturation and overtraining. Fitted
  values for cycling power were α = 1.3, β = 0.91, τ₁ = 77 and τ₂ = 6.5 ([Turner 2017](https://doi.org/10.1515/bhk-2017-0013)).
- **Its parameters can't be trusted one by one. [S]** They are strongly correlated (Hellard 2006), depend on starting
  guesses and load measure ([Vermeire 2022](https://doi.org/10.1123/ijspp.2021-0494)), and the fatigue part did
  not significantly improve prediction in two datasets ([Marchal 2024, preprint](https://doi.org/10.21203/rs.3.rs-4827266/v1)). **[C]**

For the game: keep the idea of two memories, add saturation, and treat fatigue as a design choice that makes rest matter,
not as a measured law. Overtraining is real, but hard to define even clinically ([Meeusen 2013](https://doi.org/10.1249/mss.0b013e318279a10a)).

Dose per week also saturates: across 67 studies, strength gains rose with weekly sets with marked diminishing returns
([Pelland 2026](https://doi.org/10.1007/s40279-025-02344-w)). **[S]**

### 5.2 Long-term growth and ceilings

Candidate curves for performance p after training time t, with start L, ceiling C:

| Curve | Equation |
|---|---|
| Exponential approach | p = C − (C − L)·e^(−t/τ) |
| Logistic | p = C/(1 + e^(−(t − t₀)/τ)) |
| Gompertz | p = C·e^(−b·e^(−t/τ)) |
| Logarithmic | p = L + k·ln(1 + t/t₀) |

- **Strength follows the logarithm of time. [S for the shape]** In 14,690 people training once a week, strength rose about 30–50% in the first year and
  stood about 50–60% above the start after six; most had nearly levelled off by 1–2 years ([Steele 2023](https://doi.org/10.1080/02701367.2022.2070592)).
  A summary says competitive powerlifters' records follow the same shape
  ([Stronger by Science](https://www.strongerbyscience.com/research-spotlight-modeling-strength/)).
- Is there a ceiling at all? **[C]** A logarithm has none. That summary argues progress only slows until injury or age ends it.
  A form with two exponentials, as used here, looks like a logarithm over a decade and still ends somewhere. **[I]**
- The stronger gain slower: 0.10 kg a day for the strongest male powerlifters, 0.21 for the weakest ([Latella 2020](https://doi.org/10.1519/jsc.0000000000003657)). **[S]**
- World records creep toward limits. Exponential steps put them at 99% of their limits
  ([Berthelot 2008](https://doi.org/10.1371/journal.pone.0001552)); logistic curves put men's running records within 1–3% ([Nevill & Whyte 2005](https://doi.org/10.1249/01.mss.0000181676.62054.79)). These describe a population, not a person. **[S]**
- People differ enormously. Twelve weeks of arm training changed maximum lifted weight by 0 to +250%
  ([Hubal 2005](https://pubmed.ncbi.nlm.nih.gov/15947721/)). Up to 47% of the variation in aerobic gains ran in families
  ([Bouchard 1999](https://doi.org/10.1152/jappl.1999.87.3.1003)). Part of such spread is measurement noise. **[S that it is large, C how large]**
- Age: a growth and a decline process, both exponential, fit athletes' careers with 92% of the variance and peak at
  about 26 (chess: 31) ([Berthelot 2012](https://doi.org/10.1007/s11357-011-9274-9)). **[S]**

### 5.3 Skill and dexterity

- The **power law of practice**, T = A + B·N^(−α), was long the standard. Individual learning curves are fitted better by an
  **exponential**, T = A + B·e^(−αN); averaging many people's curves makes a false power law. This held in every unaveraged dataset of 40 sets from 475 people
  ([Heathcote 2000](https://doi.org/10.3758/bf03212979)). **[S, still debated]**
- Several timescales at once can look like either ([Newell 2001](https://doi.org/10.1037/0033-295x.108.1.57)). **[S]**
- The **two-state model** of motor adaptation has a fast and a slow memory, both driven by the same error e:
  x_f ← A_f·x_f + B_f·e and x_s ← A_s·x_s + B_s·e, net = x_f + x_s. Fitted per trial: retention 0.59 fast and 0.992 slow, learning 0.21 and 0.02. It explains
  savings, i.e. faster relearning ([Smith 2006](https://doi.org/10.1371/journal.pbio.0040179)). **[S, over minutes]**
  Form and foundation are this structure stretched to months and years. **[I]**
- **Fitts's law**: movement time MT = a + b·log₂(D/W + 1), D the distance and W the target's width; a mouse gives
  about 4–5 bits/s ([MacKenzie 2018](https://www.yorku.ca/mack/hhci2018.html)). Practice moves the whole speed-accuracy curve, mostly by making movements less
  variable ([Shmuelof 2012](https://doi.org/10.1152/jn.00856.2011), a wrist task). I found no good long-term data on how a and b themselves change.

### 5.4 Speed, power and the energy store

- **Critical power**: power P can be held for t = W′/(P − CP). CP is the rate that can be sustained and W′ a finite store above it ([Poole 2016](https://doi.org/10.1249/mss.0000000000000939)). This is the game's P and E in form. **[S]**
- **Refill**: the store comes back exponentially, W′bal = W′ − ∫ W′exp·e^(−(t−u)/τ) du, with τ = 546·e^(−0.01·D) + 316 s and D the watts below CP
  ([Skiba 2012](https://doi.org/10.1249/mss.0b013e3182517a80), formula from the review of [Chorley & Lamb 2020](https://doi.org/10.3390/sports8090123)). Recovery after
  exhaustion has a fast and a slow phase and is better in the fitter ([Caen 2021](https://doi.org/10.1249/mss.0000000000002673)). The game refills at a constant rate instead. **[S for the shape, C for τ]**
- **The two parts train separately. [S, small studies]**

| Training | CP (refilling) | W′ (store) | Source |
|---|---|---|---|
| 6 weeks, steady or intervals | +13%, +15% | no change | [Gaesser & Wilson 1988](https://doi.org/10.1055/s-2007-1025043) |
| 8 weeks at CP | +31% | not read | [Jenkins & Quigley 1992](https://doi.org/10.1249/00005768-199211000-00014) |
| 4 weeks of intervals | 230 → 255 W | no change | [Vanhatalo 2008](https://doi.org/10.1249/mss.0b013e318177871a) |
| 6 weeks of strength | no change | +35% | [Bishop & Jenkins 1996](https://pubmed.ncbi.nlm.nih.gov/9040899/) |
| 8 weeks of strength | no change | +5.8 to +10.0 kJ | [Sawyer 2014](https://doi.org/10.1519/jsc.0b013e31829e113b) |

- **Force and velocity** (Hill, textbook form): (F + a)(v + b) = (F₀ + a)·b. Muscle gives its most power at middling force and speed, so spending power is its own
  limit. Training aimed at a jumper's weaker side, force or speed, improved jumps more than the same programme for all
  ([Jiménez-Reyes 2016](https://doi.org/10.3389/fphys.2016.00677)). High power needs strength first ([Cormie 2011](https://doi.org/10.2165/11538500-000000000-00000)). **[S]**

### 5.5 Reaction time

- Drift diffusion: evidence gathers at rate v until it reaches a boundary a. Without bias the mean time is
  RT = T_er + (a/2v)·tanh(a·v/2) (standard form, unit noise), where T_er is the time for seeing and moving. Practice acts on all of these:
  the rate of gathering, caution and T_er ([Dutilh 2009](https://doi.org/10.3758/16.6.1026)). **[S]**
- **Simple reactions barely train; choices do.** Two years of batting practice sped up go/no-go decisions and left simple reaction time
  unchanged ([Kida 2005](https://doi.org/10.1016/j.cogbrainres.2004.09.003)). Three weeks of daily drill did shorten simple reactions in one small study
  (Ando 2002, seen only as [an abstract listing](https://data.zhenzhi.com/details/1/869558683)). **[mostly S]**
- Floor: simple reactions average 213 ms by eye, and slow by 0.55 ms a year of age ([Woods 2015](https://doi.org/10.3389/fnhum.2015.00131)). Sprinters' reactions to a
  sound can fall under 85 ms of nerve and muscle time ([Pain & Hibbs 2007](https://doi.org/10.1080/02640410600718004)). **[S]**

So the reaction range is the narrowest in the model, 0.25 down to 0.186 s.

### 5.6 Durability

- The **mechanostat**: bone adds strength when strain passes a threshold and loses it when strain is too low ([Frost 2003](https://doi.org/10.1002/ar.a.10119)). The flat
  zone between is **contested**: in mice the response was a straight line from disuse to high strain ([Sugiyama 2012](https://doi.org/10.1002/jbmr.1599)).
- Bone answers to dynamic load, needs only short bouts, and gets used to routine ([Turner 1998](https://doi.org/10.1016/s8756-3282(98)00118-5)). That is why the
  dose here saturates within a session. **[S]**
- How far: pitching nearly doubled the upper arm bone's strength, and a third of that lasted for life after stopping
  ([Warden 2014](https://doi.org/10.1073/pnas.1321605111)). That is one bone loaded from youth. Tendons stiffen too, mostly with heavy loads
  ([Bohm 2015](https://doi.org/10.1186/s40798-015-0009-9)). **[S]** No study measures whole-body tolerance to blows in joules, so the game's 1.3-fold range is mine. **[I]**
- Injury can be modelled as material fatigue: damage builds with load cycles and is repaired with rest ([Edwards 2018](https://doi.org/10.1249/jes.0000000000000163)). The popular
  "acute to chronic workload" ratio ([Gabbett 2016](https://doi.org/10.1136/bjsports-2015-095788)) is **contested**: no causal link to injury is shown
  ([Impellizzeri 2020](https://doi.org/10.1123/ijspp.2019-0864)). Injury is left out.

### 5.7 Loss, retention, regaining, transfer

- Endurance goes first: aerobic capacity fell 7% in 21 days and 16% in 56, then held above untrained people's ([Coyle 1984](https://doi.org/10.1152/jappl.1984.57.6.1857)). **[S]**
- Strength lasts: largely kept over 32 weeks without training, and a third of the dose kept young people's muscle
  ([Bickel 2011](https://doi.org/10.1249/mss.0b013e318207c15d)). **[S]**
- Skills: half the gains are gone after about 6.5 months for accuracy, 13 for speed and 11 for mixed measures, over 457 reports
  ([Tatel & Ackerman 2025](https://doi.org/10.1037/bul0000481)). **[S]**
- Regaining is faster. After ten weeks off, people caught up with those who never paused ([Halonen 2024](https://doi.org/10.1111/sms.14739)).
  The cellular reason is **contested**: extra muscle nuclei stay, without a clear benefit ([Cumming 2024](https://doi.org/10.1113/jp285675)).
- Training is specific. Strength combined with endurance work gains less strength and power on average than strength alone ([Wilson 2012](https://doi.org/10.1519/jsc.0b013e31823a3e2d)). **[S]** The model has this only through shared fatigue.

### 5.8 Games

- RuneScape has geometric costs: experience per level doubles about every 7 levels ([wiki](https://oldschool.runescape.wiki/w/Experience)). So level
  grows as the logarithm of experience, the same shape as the magic track.
- Dwarf Fortress lets unused skills gather rust (seen only in search results of [its wiki](https://dwarffortresswiki.org/index.php/Rust)).

## 6. Candidates compared

| Model | Equation | State per ability | Parameters | Captures | Misses | Cost |
|---|---|---|---|---|---|---|
| One saturating curve | g ← g + (1 − g)(1 − e^(−u/U)) | 1 | 1 | diminishing returns, ceiling | loss, rest, fast-then-slow | trivial |
| The same with decay | plus g·e^(−Δt/τ) | 1 | 2 | loss; level depends on routine | lasting gains, quick regaining | trivial |
| Logarithm of practice | g = k·ln(1 + N/N₀) | 1 | 2 | years of strength data | loss, ceiling | trivial |
| Power law of practice | T = A + B·N^(−α) | 1 | 3 | group learning curves | individuals, loss | trivial |
| Banister | section 5.1 | 2 | 5 | rest, peaking | ceiling; parameters not identifiable | trivial |
| Busso | section 5.1 | 3 | 6 | too much training | ceiling; harder to fit | trivial |
| Turner | section 5.1 | 2 | 7 | saturation and overtraining | lasting gains; needs small time steps | small |
| Critical power | t = W′/(P − CP) | 1 | 2–3 | a fight's spending and refilling | growth | per action |
| Drift diffusion | section 5.5 | 0 | 3 | reaction time with errors | growth, needs a layer on top | per choice |
| **Recommended** | section 2 | **2**, plus 1 fatigue | 5, mostly shared | returns, ceiling, loss, regaining, rest, specificity | injury, age, talent, overtraining damage | trivial, exact for any time step |

### The model against the studies

| Case | Study | Model |
|---|---|---|
| Refilling (CP), 3 sessions a week | +11% in 4 weeks; +13 to 15% in 6; +31% in 8 | +15%, +19%, +22% |
| Strength, 3 to 4 a week, 6 weeks | W′ +35%, leg press +29% (Bishop 1996) | energy cap +22% at 3 a week |
| One short session a week | +30–50% in 1 year, +50–60% in 6 | **+25%, +32%: too low** |
| Endurance, stopping | −7% after 21 days, −16% after 56 (aerobic capacity) | P −5%, −10%: too slow |
| Strength, stopping 32 weeks | largely kept | −14%: too fast |
| A third of the sessions for 32 weeks | muscle size kept in the young | −2% |

These compare unlike quantities (a lifted weight is not a store of joules), so they check the shape and rough size only. The constants were chosen by hand with these studies in view, so this is not an independent test.

## 7. The how questions, and workouts

- **story_sim_power_progression** (How does the player grow stronger?): this is a candidate answer, by training, with magic as the long road.
  It also answers `design_notes.md` section 4, where speed gains would buy energy for free: each ability has its own curve, and links between them are
  explicit, in the table of shares.
- **story_sim_incentives** (How is the player rewarded?): partly. Growth from training is slow, so an adventure of days adds almost
  nothing unless rewards also give doses (decision 4).
- **story_sim_equipment_upgrades** sits under power progression. Gear never touches a curve here, which supports the
  suggestion in `combat_and_daily_timescales` to move it directly under rewards. No conflict otherwise.
- **story_sim_pace** and the combat mode: the model fits both. Training happens in daily time, a fight reads the values and is almost no load.

**Real workouts.** For the gamified exercise idea, the model needs only a *kind* and a *load* in hard hours. Kind picks the row of shares. Load is duration ×
effort out of 10 / 10, the same as the usual session rating (minutes × rating) divided by 600; the rating was reliable for strength work too
([Day 2004](https://doi.org/10.1519/r-13113.1)). With heart rate instead, effort can come from the share of heart rate reserve,
(HR − rest)/(max − rest), weighted upward for hard work, as Banister's training impulse does. That suits endurance but not
lifting, where sets, repetitions and weight are better. Because load is relative to the person, a beginner and an athlete earn the same for
the same effort.

## 8. Open decisions

1. **Adopt form, foundation and fatigue?** Recommended: yes. If that is too much, drop fatigue first.
2. **Add spending power and dexterity, which the rules don't have?** Recommended: dexterity now, as a contest weight; spending power once somebody's cap outgrows 600 J.
3. **Let the √ in the reaction rule follow magic only?** Recommended: yes. It changes nothing for the present player.
4. **How do adventures make you stronger?** Recommended: a feat gives a set dose, e.g. 5 effective hours of magic for a major one. From M = 1 that is about +6%; 55 such feats make a tenfold.
5. **Does game time count one to one?** Recommended: yes, with a pace multiplier the world can set if play covers only weeks.
6. **How fast should magic grow?** Recommended: ten years to the first tenfold on three hours a week, each next one twice as long. U_m sets the first, the base 2 the second.
7. **Who has magic, and do gods follow the same track?** Recommended: everyone has the track, and a gift is a multiplier on its dose, 0 for most. Gods simply start deep.
8. **Talent and age?** Recommended: leave both out now. Later, talent as one multiplier on dose, and age only if play covers decades.

## 9. Sources: how they were read

- **Full text, in part**: Smith 2006, Berthelot 2012, Latella 2020, Chorley & Lamb 2020, Turner 2017, Bohm 2015, Ceddia 2025, MacKenzie 2018.
  Berthelot 2012's equation was missing from the text I could open, so it is only described.
- **Abstract only**: all others linked by DOI or PubMed above, Steele 2023, Heathcote 2000, Busso 2003 and the critical power studies included.
- **Not opened**: Banister's 1975 original, Newell & Rosenbloom 1981, Hill 1938 and Fitts 1954. Their equations are the standard textbook forms. The
  curves in section 5.2 and the diffusion mean time are standard forms too, not taken from a cited page.
- **Not verified**: the constants in Banister's heart rate formula (so none are given), and the training rules of Kenshi and Dwarf Fortress attributes.
