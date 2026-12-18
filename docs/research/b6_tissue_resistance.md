# B6 — Tissue & bone resistance to penetration and fracture

Research notes for a physics-grounded combat model in which an entity's
tissues/bones have an energy budget that impacts deplete. Every number
carries a URL. **Provenance caveat:** in this session direct page fetches
were blocked by the network sandbox (pmc.ncbi.nlm.nih.gov, arxiv.org,
vtechworks.lib.vt.edu, springermedicine.com all failed DNS), so values come
from search-engine extracts of the cited pages (abstracts/snippets), not
full-text reads. Values marked **(secondary)** were reported by a review or
summary rather than the primary paper. Treat all as order-of-magnitude
anchors with large inter-subject scatter (CV 20-60% is typical in cadaver
work).

Abbreviations: QS = quasi-static; PMHS = post-mortem human subject;
3PB = three-point bending; J-int = J-integral.

---

## 1. Sharp penetration (knives, glass, spikes)

| Target | Quantity | Value / range | Units | Method | Source |
|---|---|---|---|---|---|
| Skin vs. deeper tissue (Knight 1975) | Qualitative | Skin is the main resistance; fat/muscle need less; tip sharpness dominates | — | Spring-loaded stab device into cadavers (secondary) | https://link.springer.com/article/10.1007/s00414-017-1702-7 |
| Skin tension effect (Gilchrist & Keenan 2008) | Qualitative | Higher in-plane skin tension -> lower penetration force/energy/displacement | — | Biaxial skin-simulant rig | https://read.qxmd.com/read/18093771/measuring-knife-stab-penetration-into-skin-simulant-using-a-novel-biaxial-tension-device |

*(Other rows of this table are in `data/b6_tissue_resistance.yaml`.)*

### Attacker-side stab energy (for context: what a human can deliver)

| Quantity | Value | Units | Method | Source |
|---|---|---|---|---|
| 95th pct axial force / energy, 20 volunteers, near-max effort (thrust, sweep, overhand) | 1885 N / 69 J | N, J | Instrumented target | https://dspace.lib.cranfield.ac.uk/bitstream/1826/8735/1/Stab%20paper%20Full%20text.pdf |
| Delivered energy is mainly combined KE of knife + attacker's arm | — | — | Horsfall (Cranfield thesis) | https://dspace.lib.cranfield.ac.uk/items/a6d72e14-1102-4c2c-9351-ce21b7f2d3c0/full |

*(Other rows of this table are in `data/b6_tissue_resistance.yaml`.)*

### Stab-armour standards (HOSDB 2007 / CAST)

| Level | E1 energy / max penetration | E2 energy / max penetration | Source |
|---|---|---|---|
| KR1 | 24 J / 7 mm | 36 J / 20 mm | https://www.ppss-group.com/wp-content/uploads/2017/04/PPSS-Stab-Resistant-Vest-Covert-KR1.pdf ; https://www.bodyarmornews.com/wp-content/uploads/2013/10/HOSDB__2007_-_part_3.pdf |
| KR3 | 43 J (E1) | — | same; also https://arxiv.org/pdf/0811.3955 |

*(Other rows of this table are in `data/b6_tissue_resistance.yaml`.)*

Test method: instrumented drop of a weighted knife/spike carrier onto armour
over a backing simulant; 7 mm at E1 is the allowed depth (assumed safe for
organs); spikes must not penetrate at all. 43 J chosen as representative of
what an adult male can deliver with a knife (arXiv 0811.3955).

**Game takeaway:** a sharp blade's *skin* cost is tiny (~0.2-0.6 J, tens of N);
clothing adds tens of N; going *through* a rib costs ~10-16 J; human stabs
deliver ~60-95 J, so energy is rarely the limit — blade geometry/sharpness
and armour are.

---

## 2. Projectile skin perforation

*(Table moved to `data/b6_tissue_resistance.yaml`.)*

Derived (own arithmetic, from DiMaio masses/velocities and calibre area):
.177 pellet KE ~2.7 J over 0.159 cm^2 -> ~17 J/cm^2; .22 pellet ~3.0 J over
0.245 cm^2 -> ~12 J/cm^2; .38 bullet ~12.3 J over 0.73 cm^2 -> ~17 J/cm^2.
So **~10-35 J/cm^2** is a consistent skin-perforation energy-density band
across pellets, bullets and blunt less-lethal rounds (lower for small light
projectiles' velocity framing, higher over bone/thick skin).

---

## 3. Blunt soft-tissue injury: bruising and laceration

*(Table moved to `data/b6_tissue_resistance.yaml`.)*

Gap: no human-PMHS scalp-laceration energy threshold found. Behrens et al.
is credited as the first reliable human bruising experiment, but its numbers
weren't retrievable (see https://pmc.ncbi.nlm.nih.gov/articles/PMC9671306).

---

## 4. Material properties: tensile strength & fracture toughness

| Tissue | Quantity | Value / range | Units | Method | Source |
|---|---|---|---|---|---|
| Soft tissues generally | Note | Specimens often fail at UTS before a crack grows: highly flaw-tolerant; "toughness" often not truly measured | — | Review (Taylor et al. 2012) | https://www.tara.tcd.ie/items/f93b58f1-1bbb-42a0-b787-51952ea30742 |
| Skeletal muscle, stress at max stretch | 0.43 (cross-fibre) to 1.97 (fibre) | MPa | Tension, multiple orientations | https://pubmed.ncbi.nlm.nih.gov/25831858/ |
| Porcine muscle failure stretch | λ ≈ 1.65 (fibre) / 1.15 (cross-fibre) | — | Takaza et al. | https://www.tara.tcd.ie/bitstreams/747d4213-80ce-4774-8cea-7d8c257d254c/download |
| Fat | Fracture toughness | not found | — | — | — |

*(Other rows of this table are in `data/b6_tissue_resistance.yaml`.)*

Toughness ordering (useful for a per-tissue "cut cost per area"):
skin (~2 kJ/m^2 cutting, 15-30 kJ/m^2 tearing) >> cortical bone crack growth
(0.05-0.2 initiation -> ~30 kJ/m^2 grown, transverse) > cartilage (~1 kJ/m^2)
≈ muscle (~0.8 kJ/m^2) > fat (not measured; UTS only ~10 kPa, i.e. ~1000x
weaker than skin). Cutting energy ≈ toughness × cut area: e.g. 2 kJ/m^2 × a
2 cm × 2 mm cut through skin face = 2000 × 4e-5 m^2 = 0.08 J — consistent
with the 0.17-0.56 J knife-entry measurements once friction/indentation are
added.

---

## 5. Whole-bone fracture

### 5a. Skull & face

| Bone / site | Quantity | Value / range | Units | Loading / impactor | Source |
|---|---|---|---|---|---|
| Skull/face (Nahum 1968) | Note | Frontal, temporoparietal, zygomatic tolerances ~independent of pulse duration; female lower | — | SAE 680785 | https://saemobilus.sae.org/content/680785 |

*(Other rows of this table are in `data/b6_tissue_resistance.yaml`.)*

### 5b. Thorax, shoulder, limbs, hand

| Bone | Quantity | Value / range | Units | Loading | Source |
|---|---|---|---|---|---|
| Rib | Kemper 2007: 48 dynamic 3PB + 46 tension tests, 172 mm/s; modulus 18.9-21.0 GPa | — | — | SAE 2007-22-0011 | https://saemobilus.sae.org/content/2007-22-0011 |
| Femur (axial, via knee) | Mean fracture force; impact energy | 10.04 kN; 549 J | kN, J | Longitudinal knee impacts, seated PMHS (SAE 751160) | https://saemobilus.sae.org/content/751160 |
| Embalmed vs fresh bone | Embalmed ~44% weaker | — | — | Note in Funk et al. | https://pmc.ncbi.nlm.nih.gov/articles/PMC3217417 |

*(Other rows of this table are in `data/b6_tissue_resistance.yaml`.)*

---

## 6. Modelling notes for the energy-budget system

1. **Rate dependence is large.** Skull: dynamic force ~1.9x QS force but
   similar energy (28 vs 33.5 J), stiffness ~5x. Leg: +69% dynamic. Use
   impact-rate values for combat.
2. **Impactor area dominates force thresholds.** Temporoparietal: 5 kN at
   5 cm^2 vs 12.5 kN at 52 cm^2 (pressure ~10 MPa vs ~2.4 MPa). Model blunt
   fracture by force/pressure on a contact area, penetration by energy per
   area (J/cm^2), bruising by impulse/energy.
3. **Suggested baseline per-hit energies (50%-ish thresholds):**
   bruise ~3 J; knife through skin <1 J (+clothing tens of N);
   knife through rib 11-16 J; nasal fracture ~53 J (force 0.45-0.85 kN);
   skull fracture ~14-68 J (mean ~30 J), 5-12 kN depending on area;
   skin perforation by projectile ~10-35 J/cm^2; femur axial fracture
   ~550 J / 10 kN; femur bending ~350-450 N·m; tibia ~280-320 N·m,
   ~3.4-4.9 kN; distal radius ~2.3-2.5 kN; mandible ~1.9-3.7 kN.
4. **Variance:** use per-entity multipliers ~0.5-1.5x (cadaver CVs 20-60%),
   reduce with age (rib, skull, cartilage all decline), female ~lower
   (Nahum 1968).
5. **Soft tissue padding** raises bone tolerance (zygoma +40-80% energy).

## 7. Gaps (not found or unverified this session)

- Intact human clavicle, metacarpal (boxer's fracture) and whole-rib
  absolute force/energy means (Kemper 2007, Agnew 2018 tables not retrieved).
- Human scalp laceration threshold (only porcine 4 kN).
- Fat fracture toughness; consistent human muscle UTS.
- Knight 1975 numeric skin force (often quoted ~49 N) unconfirmed.
- Exact HOSDB KR2/KR3 E2 values; DoITPoMS cortical tensile (60-70 MPa) is
  lower than most literature (Kemper rib coupons 124 MPa).
- Full-text verification was impossible (network sandbox blocked fetches);
  re-verify before treating any value as authoritative.
