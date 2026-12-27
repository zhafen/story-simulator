# Combat design notes

Exploratory design direction (not settled rules). Rules in force: `rules.md`.

## 1. Calibrate for a casual game: one strong vs many weak
- The game is casual: it should not have the tension of always fighting
  someone at your own level.
- Calibrate around the player fighting **a number of significantly weaker
  combatants**, not two evenly matched professionals (the player-vs-TDTFB
  walkthrough so far assumed equal stats).

## 2. Canonical units (dimensional-analysis style)
- Express everything in canonical units per entity:
  - canonical **distance**
  - canonical **time**
  - canonical **energy**
  - canonical **mass**
  - possibly other canonical quantities later.
- The canonical **time scale** is shared by movement, reflexes (polling /
  reaction time) and other actions.
- **Energy** sets durability, together with the coefficient of restitution
  (since 2026-12-25 the restitution and stiffness of the body's and the
  weapon's materials; see `rules.md`).

## 3. The exponent n acts as a second time scale
- With the power-law profile x = D·(t/T)^n, distance and time can be set
  independently of energy: n = (T/D)·√(2E/m) absorbs the mismatch.
- Interpretation: n effectively introduces a secondary time scale, the time
  over which most of the energy is actually acquired.
  - Note (worked out after the fact): kinetic energy grows as (t/T)^(2(n−1)), so
    half the final energy is gained in the last fraction 1 − 0.5^(1/(2(n−1)))
    of T. For the punch (n ≈ 5, T = 0.32 s), that is the last ~8%, ≈ 0.027 s.
- Consequences unknown. Keep in mind.

## 4. Character growth: decouple stats from their side effects
- If a character puts points into **speed**, energy rises too (E = ½mv²),
  so speed gains would also buy power for free.
- Possible fix: penalise by the energy that the speed gain would add, using
  the partial derivative ∂E/∂v = m·v, i.e. subtract ΔE ≈ m·v·Δv.
- Same idea for other coupled quantities.

## 5. Materials: soft bodies, hard weapons (2026-12-25)
- The human body has one uniform material (e = 0.3, k = 5×10⁴ N/m); weapons
  take their material's e and k, much more elastic and much stiffer than the
  body. In the spring model nearly all of a weapon-on-body contact's energy
  is stored, and absorbed, by the body. Values are in `rules.md`.
- Damage stays whole-body: the materials set how much energy a body
  absorbs, not where.
- Future (with magic, not built yet): someone who specialises in
  hand-to-hand will be able to reinforce their body's stiffness and
  restitution, so a bare body can meet a weapon on closer terms.

## 6. Magic: an energy blast (future, not implemented; 2026-12-26)

The first magic should reuse the physical rules rather than add new ones.
Recommended approach, for later:

- Release: the caster spends E from the store into a packet of fixed blast
  mass m_b, launched at v = √(2E/m_b), the limb rule.
- Travel: the packet crosses distance D in T = D/v. Distance sets time, as a
  weapon's reach does.
- Impact: an ordinary spring-model collision. "Blast energy" is a material
  with its own e and k; a shield or weapon in the way takes the hit.
- The risk is the gun problem: a light, fast packet at full energy beats melee
  at every range. Candidate checks (pick at least one): a heavy m_b (1 kg
  gives 24.5 m/s at 300 J, so 6 m in 0.24 s, about one cane swing); energy lost
  per metre travelled; a casting time before release.
- Suggested starting values: m_b = 1 kg, a soft material like the human body
  (e 0.3, k 5×10⁴ N/m), so the blast isn't armour-piercing.

## Working decisions from the profile exploration
- Strikes: power-law profile with n ≈ 5 (punch-calibrated) plus the leg
  swing correction (rigid rod pivoting at the hip: KE = ⅙·m·v_tip², i.e. ⅓ of leg mass).
- Whole-body movement: constant power (n = 1.5); one n does not carry over
  from strikes to steps.

## 7. Teleporter and preserver (draft, awaiting approval; 2026-12-27)

Both reuse the existing time, contest and hold rules, so neither adds a new
constant. Both are paid from the store, one action at a time, like any action.

**Teleporter: vanish something and have it appear elsewhere.**

- Time: T = D·√(2m/E), the strike rule, with m everything that goes. Until T is
  up it stays where it is and can be hit; then it is at the destination at once,
  crossing nothing in between. The caster with cane and shield (80 kg) goes 1 m
  in 0.52 s and 2 m in 1.03 s at 600 J; the cane alone (1.83 kg) goes 3 m in
  0.33 s at 300 J.
- What: the caster with all they hold, or one whole object they touch. Never
  part of a body or of an object.
- Another's body, or something another holds: a pure-energy contest,
  E / (E + E_opposing).
- Where: a spot the caster can see. If it is occupied on arrival, nothing moves
  and the energy is lost.
- Velocity is kept, in speed and direction. Going up also costs m·g·h.
- Hit while still leaving: a pure-energy contest against that hit's energy
  decides whether the teleport goes through.
- Balance: from rest a 600 J hop covers twice the distance in the same time, so
  teleporting is the poorer dodge; its worth is passing what is in the way.

**Preserver: keep something as it is.**

- What: the caster's own body, or one thing they touch, directly or through
  something they hold (such as a cord). It is kept unharmed, whole and in place.
- How long: t = √(2E/m)/g, the hold rule. A 75 kg body is kept 0.17 s with
  100 J, 0.29 s with 300 J and 0.41 s with 600 J.
- Whatever would change it in that time (a hit, a push, a teleport) faces a
  pure-energy contest, E / (E + E_change), without materials. If the keeping
  wins, there is no damage and no movement; if not, the change happens in full.
  300 J against a 600 J hit holds 33% of the time, and against 300 J 50%.
- Used on an opponent, it holds them in place: their energy spent on moving is
  E_change.
- It can't undo what has already happened, and it doesn't help a strike through
  a guard: 100 J on the cord would beat a 50 J shield 67% of the time.
