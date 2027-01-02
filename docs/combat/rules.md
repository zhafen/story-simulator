# Combat rules

The rules in force, stated once. How each came about, with its date and what it
replaced (the v0, v1 and v2 drafts that the encounter logs name), is in this file
as of commit 035d9b06. Not decided yet: see [Open points](#open-points).

## 1. A fighter

| Symbol | Meaning | Normal |
|---|---|---|
| E | Store cap: the most energy held, and so the most one action can use | 600 J |
| P | Power: refills the store, up to its cap, also during actions | 900 W |
| H | Binding energy: what hits take away; at 0 the fighter is beaten | 1500 J |
| m | Body mass | 75 kg |

- Every action is paid from the store, once, at its start, whether or not it works.
- P only fills the store; it never moves anything directly.
- The store starts full.
- The one acting chooses how much energy to use, and is told the least that is in time.
- One action per turn; none are queued.
- A character stronger than usual has an `energy_limits` row.

## 2. Time: one formula for strikes, guards and pushes

Strikes, blocks, parries, grabs and magic pushes (not travel: section 6) all move a mass m over a distance
D, pushed evenly from rest with energy E:

- Time: **T = D·√(2m/E)**
- End speed: **v = √(2E/m)**
- Least energy to be done by T: **E = 2·m·D²/T²**
- Energy built up after t of T: **E·(t/T)²**

## 3. Attacks

- **D is the reach**, never a separate number. Reach counts from the striker's
  middle to the middle of the target's body.
- **Bare strike:** 4 kg moves. Punch and kick are one kind of attack; the record
  says which it was. (Reach: see open point 1.)
- **Held weapon:** arm (3.75 kg) + weapon moves; D = 0.75 m + the weapon's length
  past the grip. A thrust and a swing take the same time.
- **Thrown weapon:** a swing let go at the end of the reach. It leaves at the
  swing's end speed plus the thrower's own velocity, flies straight, and hits with
  its own mass alone, without the arm's share of E.
- **Contact speed** includes the speed at which the two bodies near each other.
- A weapon's shape makes no difference; only mass, speed and material do.
- Turning around is free.

Example: a 1.83 kg steel cane, D = 1.035 m, lands in 0.20 s at 300 J and 0.14 s at 600 J.

## 4. Damage: the spring model

Two bodies of mass m₁, m₂ meet at speed v. Each has a material with restitution e
and stiffness k.

1. Impact energy: **W = ½·μ·v²**, μ = m₁·m₂/(m₁ + m₂)
2. Share stored in body 1: **φ₁ = k₂/(k₁ + k₂)**, and φ₂ = 1 − φ₁
3. Damage to body i: **Dᵢ = φᵢ·(1 − eᵢ²)·W**
4. Impulse: J = (1 + e)·μ·v, with e = √(φ₁e₁² + φ₂e₂²). The target's speed changes
   by J over its whole mass.

| Material | e | k (N/m) |
|---|---|---|
| human body, every part | 0.3 | 5×10⁴ |
| steel | 0.85 | 5×10⁶ |
| bronze | 0.8 | 4×10⁶ |
| stone | 0.75 | 3×10⁶ |
| hardwood | 0.65 | 1×10⁶ |
| bone | 0.6 | 1×10⁶ |
| leather, rawhide | 0.4 | 2×10⁵ |

- Damage comes off the body as a whole, not a part.
- The mass struck is the whole body, or the part alone if it isn't braced (a lifted
  leg: 4 kg).
- Who strikes bare-handed takes their own share of the damage. Who strikes with a
  weapon takes none.
- Items never break; what they absorb isn't tracked.
- Every hit is clean: no glancing blows.

Example: the 600 J cane swing takes about 500 J from a free body, so three beat a
normal fighter. A 600 J bare strike takes about 260 J from each side.

## 5. Uncertain outcomes: contests

1. **In time?** Past its deadline an action fails, always.
2. **Strong enough?** In time, it succeeds with chance

   **w₁·E₁ / (w₁·E₁ + w₂·E₂)**

   E₁ is the energy behind it, E₂ the energy against it, and w how likely each
   outcome is at equal energies. Unresisted, it succeeds.

| Action | Energy against it | Weights |
|---|---|---|
| Block, parry | the strike's | stiffness k of guard and of strike |
| Grab, push, trip | what is spent resisting | 1 and 1 |
| Grab of a swinging limb | what the swing has built up, E·(t/T)² | 1 and 1 |
| Magic on another, or against a hit | the other side's, as spent | 1 and 1 |
| Dodge | none: only the time check | |
| Anything else | as fits | the world soul's, set before the draw and recorded |

Guards:
- Block and parry are one act: much energy makes it a block, little a parry.
- **If the guard holds**, the blow meets the guard instead. An item absorbs the
  target's share. A bare limb still takes damage, but with its e raised by half
  (0.3 → 0.45, at most 0.9) and 1.25 kg struck, or the whole body if braced.
- **If it fails**, the blow lands in full.
- Energy put into holding a guard still backs it in full for √(2E/m)/g seconds,
  then not at all.

Example: a steel shield with 50 J stops a 400 J rawhide cord 76% of the time; held
still (7.05 kg with the arm), those 50 J last 0.38 s.

## 6. Movement

**Going somewhere** is a series of hops ([jumping_movement.md](jumping_movement.md)):
- Each hop is at least 0.15 s in the air. Keeping up any pace costs about 270 W at 75 kg.
- Speeding up, braking and turning cost the kinetic energy changed, braking at full
  weight. A full stop costs ½mv².
- Braking happens only at a ground contact. If the store can't pay for the stop, the
  body brakes as far as it can and hops on.
- There is no top speed in the hop model, only what the store can pay.

**How long a trip takes** isn't the formula of section 2, since the store refills on the
way and speed already gained is kept:
- Of P, m·v_z²/T_hop goes into keeping up the hops (T_hop = 0.15 s, v_z = g·T_hop/2):
  271 W. That leaves P' = 629 W for speed.
- **Whole store forward** (a sprint): the first hop spends the store, the later ones what
  has refilled, so **v(t) ≈ √(2(E + P'·t)/m)**. The time to cover D is then about
  **T ≈ ((E^1.5 + 1.5·P'·D·√(m/2))^(2/3) − E)/P'**. Counted in whole hops, it is somewhat longer.
- **A steady pace** v, which the code's `walk` uses: **T = D/v**. The pace is reached at
  once for ½mv² and stopped at the end for the same; it is lowered until the store can
  pay both. From rest with 600 J, that is 4 m/s at most. (See open point 4.)

From rest with 600 J: 10 m takes 1.85 s in sprinting hops, without a stop, and 2.55 s with `walk`.
Compare the modes in [the jump explorer](ui/jump_explorer.html).

**A single step or dodge** over distance L, already going v₀ that way:
v₁ = √(v₀² + 2E/m), T = 2L/(v₀ + v₁). From rest this is
the formula of section 2 (1 m at 600 J: 0.5 s).

## 7. Perception and talk

- **Reaction time:** 0.15 to 0.25 s, drawn each time, times √(600 J / store cap).
  (See open point 2.)
- Choices made at the same moment are made without seeing each other's.
- Others' positions and velocities are seen. Their stores are never known.
- **Another's action is judged by eye.** That it began, whose it is and roughly what
  it aims at are seen at once; its energy and time left are estimates, E·e^(s·z) and
  t·e^(−s·z/2), with one normal draw z per action and observer. The spread is
  s = E/(E + E_obs), E_obs the observer's binding cap plus store cap (ten times that
  for a sensor).
- **Talk:** a message arrives at once but keeps its speaker from starting another for
  as long as saying it takes, about 4.5 syllables/s. The body stays free to act.

## 8. Magic

- **A specialty does ten times the work of the energy spent: 10·E.** On another's
  body, or something another holds, five times: 5·E. In a contest only the E spent counts.
- **Casting shows** as a glow about the caster, until the spell takes effect or
  breaks; a mover glows until the thing arrives or hits. Neither the spell nor its
  energy shows.
- **A cast can be broken off** at a check-in. Its energy is lost. Otherwise a caster
  does nothing else until it is done; movers are the exception.

| Specialty | What it does | Time |
|---|---|---|
| Teleporter | vanishes and appears elsewhere | T = D·√(2m/(10E)), then there at once |
| Mover | pushes a thing through the air | T = D·√(2m/(10E)) |
| Constructor | raises a beam from the ground | the caster's teleport time to the spot, then L·√(2m_beam/(10E)) to grow |
| Preserver | freezes a thing as it is | starts at once, lasts √(2·10E/m)/g |

**Teleporter**
- Takes the caster with all they hold, or one whole object they touch; never a part.
- Goes to an empty spot the caster can see, at any distance. If it is taken on
  arrival, nothing moves and the energy is lost.
- Until T is up the caster stays and can be hit. Any hit, even bumping into
  something limp, is a contest against the teleport.
- Velocity is kept. Going up also costs m·g·h of work.
- The fastest that is refilled on arrival spends E = P·T: T = (2mD²/(10P))^(1/3).
- Example: 80 kg at 600 J goes 2 m in 0.33 s, 10 m in 1.63 s.

**Mover** (provisional)
- Moves any loose thing in sight, or the caster's own body; several at once, each
  with its own E. The caster may walk and use their hands meanwhile.
- It hits with 10·E·x/D after x of its D. Having hit nothing, it flies on straight
  at the same speed and doesn't fall.
- Stopping it takes m·v²/2 of work. A new course is a stop and then a new push from rest.
- Example: 1 kg at 600 J goes 3 m in 0.055 s, ending at 110 m/s.

**Constructor** (provisional)
- The beam is hardwood, 5 cm by 5 cm, at most 2 m long (3.5 kg), and rises at a spot
  the caster can see. One E pays for both parts.
- It hits with 10·E·x/L when x long. Fully grown, it stands still, solid, until the
  caster takes it down.
- Example: at 600 J, 3.5 m away, it appears in 0.55 s and grows in 0.068 s.

**Preserver**
- Freezes any one thing the caster touches, directly or through what they hold,
  themselves and opponents included.
- Whatever would change it meanwhile faces a contest. If the freeze wins, there is no
  damage and no movement; if not, the change happens in full.
- It can't undo what has happened, or help a strike through a guard.
- Example: a 75 kg body at 600 J, 1.29 s; an 80 kg opponent, 0.88 s.

## 9. Special cases

**Minimal enemies** have no personality or history and don't talk. They know their
body, what they carry, their magic, what they see, and that the player is an enemy.
- Each has a weapon; movers have two 1 kg steel balls.
- They get a turn when somebody they fight changes course, not during a steady glide.
- They are told that fighter's velocity, when their own pushes are done and where the
  fighter will be by then, and how long a new, led push would take.

**The bout of many** (the player against Instes)
- The player has ten times the normal: E 6000 J, P 9000 W, H 15,000 J. Instes and
  each copy have the normal values.
- A copy drained to 0 J becomes two, which appear at the edge of the ground at once.
  The drained body lies there, solid, for 5 s.
- All copies share one mind and one check-in.
- It ends when the player is overwhelmed or it can't go on. Nothing is won or lost beyond it.
- The gods watch from the edge and take no turns; stray balls pass through them.

## Open points

1. **Bare reach.** Decided: one fixed reach per character. The code still gives a
   punch 0.7 m and a kick or unnamed strike 1.0 m.
2. **Reaction scaling.** Decided: reactions scale with the store cap. Play doesn't
   use it yet; check-ins draw their own times.
3. **Friction.** A gliding thing never slows down. Suggested: energy decaying over
   about 0.25 s for what slides on the ground, none for what flies.
4. **Travel.** The agreed hop model speeds up over the trip; `walk` holds one pace, so it
   is slower over longer distances and never passes 4 m/s from rest at 600 J.

## Where each rule is in code

A game master calls six tools (story_simulator/combat_tools.py): `plan_action`,
`spend_energy`, `walk`, `settle_contest`, `resolve_collision`, `judge_by_eye`.

| Rules | Code, in story_simulator/ |
|---|---|
| Every number | `combat_values.py` |
| 1. Paying, refilling, wounds | `exertion.py` |
| 2, 3. Strikes and throws | `combat.strike`, `least_energy`, `built_up`, `throw`, `least_throw_energy` |
| 4. Damage, a bare guard's e | `combat.collide`, `parrying` |
| 5. Contests, held guards | `contest.attempt`, `hold_time` |
| 6. Hops; steps and dodges | `movement.walk`; `combat.step`, `least_step_energy` |
| 7. Judging by eye, talk, reactions | `contest.estimate`; `speech.py`; `combat.reaction_time` |
| 8. Magic | `specialties.py` |

Left to the game master: who is in reach or in sight, what a cast shows, breaking a
cast off, spots that are taken, and writing a knockback's new velocity.
