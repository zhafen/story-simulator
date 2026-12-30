# Combat rules (draft v0)

Energy-based combat, worked out by playing player vs. TDTFB by hand.
Reference data: `docs/research/aggregated_table.md`.

## Where each rule is in code

Tools a game master calls (story_simulator/combat_tools.py): `plan_action`,
`spend_energy`, `walk`, `settle_contest`, `resolve_collision`, `judge_by_eye`.
Behind them, in story_simulator/:

| Rule | Code |
|---|---|
| Every number: materials, masses, reaches, P, E, H, magic's factors | `combat_values.py`; one character's own E, P and H in their `energy_limits` row |
| Strikes, limbs, the least energy for a deadline, a swing's energy so far | `combat.strike`, `least_energy`, `built_up` |
| Thrown weapons | `combat.throw`, `least_throw_energy` |
| Steps and dodges from a standing or moving start | `combat.step`, `least_step_energy` |
| Reaction time by store cap | `combat.reaction_time` (not used in play: check-ins draw their own) |
| Collisions (spring model), parries | `combat.collide`, `parrying` |
| Blocks, grabs and any uncertain outcome; holding still; judging by eye | `contest.attempt`, `hold_time`, `estimate` |
| Mover, teleporter, preserver, constructor | `specialties.push` and `stop_energy`, `teleport_time`, `freeze_time`, `beam`, each with its least energy |
| Walking (docs/combat/jumping_movement.md) | `movement.walk` |
| Paying from the store, refilling, wounds, changing course on the way | `exertion.spend`, `changed`, `set_off` |
| How long a line keeps its speaker busy | `speech.py` |

Left to the game master: who is in reach or in sight, what a cast shows, breaking a
cast off, spots that are taken, and writing a knockback's new velocity.

## Entity parameters

| Symbol | Meaning | Default (professional, 75 kg) |
|---|---|---|
| P | Power supply: rate energy is gathered | 900 W (was 600 W, briefly 1100 W; set 2026-12-23 so hopping with the whole store forward reaches sprint speeds, see docs/combat/jumping_movement.md) |
| E | Energy capacity: max stored energy (and so max single release) | 300 J; 600 J for the player and Anhes since their bout (2026-12-26) |
| H | Binding energy: total absorbed impact energy that defeats the entity | 1500 J (= 5 × E) |
| t_r | Reaction time = polling period | 0.20 s |
| m | Body mass; body parts use actual segment masses | 75 kg |

Segment masses (75 kg body): hand+forearm 1.65 kg, whole arm 3.75 kg,
foot+shin 4.3 kg, whole leg 12 kg, head 6 kg, whole body 75 kg.

## Power and storage
- P **never drives motion directly**. It only fills the energy store, at P,
  continuously (including while moving), up to the cap E.
- Every action is paid for from the store.
- An entity idle at rest before its first poll has an empty store (as of v0).
- One action per turn; actions cannot be queued for later turns.

## Offense
- An entity releases stored energy into a body part, which moves at
  v = √(2·energy/mass) using the part's **actual** mass (no effective-mass factor).
- Charging time for a release = energy / P.

## Movement
- A release of energy E_r into whole-body motion adds a velocity change of
  magnitude Δv = √(2·E_r/m) in any chosen direction (vector addition to the
  current velocity). Pushing forward gains more than E_r of KE; slowing down or
  reversing costs effort (backward Δv removes KE). From rest this is just
  KE = E_r.
- Reachable region after one step Δt: a disk centred on the coasting position,
  radius Δv·Δt (full release on the edge, partial releases inside).
- No friction or drag: a moving body keeps its velocity until it spends
  energy again. No speed cap (deliberately unrealistic over long distances;
  revisit if it matters).

## Defense
- Every impact is **clean** (no glancing blows / missed fraction).
- The attacker takes no damage from its own strikes (v0 simplification).
- Split of impact energy between damage and target KE: pending (see open questions).
- Absorbed energy accumulates; when it exceeds H the entity is defeated.
- Dodging/blocking costs energy and power like any other action.

## Time and perception
- Each entity polls its surroundings once every t_r and may act on that poll.
- Entities have unlimited real time to decide (simulation time is frozen while deciding).
- Two entities with equal t_r are offset by t_r/2, so turns alternate every t_r/2 = 0.1 s.
- An entity sees others' positions and velocities, not their stored energy.

## Open questions
- Collision resolution: fraction of impact energy deposited as damage vs
  converted to the target's KE (literature review in progress:
  `docs/research/collision_energy_partition.md`).
- Does the 0.5 s pre-launch charge (300 J: 0.5 s at the old 600 W, 0.33 s at 900 W) count, and is it visible?

## Working assumptions (v1, used from the 1-vs-3 encounter onward)
- Strike timing: power-law profile x = D·(t/T)^n with n ≈ 5, so T = 5·D/v.
  D = 0.6 m (punch), 1.0 m (kick). Limb mass: whole arm 3.75 kg; kick uses
  ⅓ of the 12 kg leg (swing correction) = 4 kg.
- Collision (tentative): damage = ½·μ·v_rel²·(1 − e²), μ = m_limb·M/(m_limb+M),
  e = 0.2; target knockback Δv = (1+e)·m_limb·v_rel/(m_limb+M).
- Movement releases are delivered at constant power P (duration E_r/P),
  not instantaneously; the store keeps refilling during the movement. With a
  store saved over one turn, this gives continuous constant-power motion with
  a one-turn lag.
- Entities whose polls coincide decide simultaneously, without seeing each
  other's choices for that instant.

## Working assumptions (v2, fresh 1-vs-3 encounter)
- Reaction times: TDTFB t_r = 0.1 s, player t_r = 0.05 s (all poll together at t = 0).
- Reaction time scales with the store's cap like every other time here (set by
  the player, 2026-12-27): t = t_0·√(E_0/E), at the same mass, with t_0 the
  usual draw, 0.15 to 0.25 s, at the normal cap E_0 = 600 J. The player at
  6000 J reacts in 0.047 to 0.079 s, 0.063 s on average. Those at the normal cap
  keep the usual draw; a specialty's tenfold is not a cap and doesn't count.
- Stores start full (player 3000 J, TDTFB 300 J); refill at P as before.
- Steps: constant force over a step of L = 0.8 m. A step spends a chosen energy
  E_s from the store; starting at speed v0 along the step direction, it ends at
  v1 = √(v0² + 2E_s/m) and lasts T = 2L/(v0 + v1). From rest, 200 J → 0.74 s,
  1000 J → 0.33 s.
- Strikes: constant force from rest over limb travel D (punch 0.7 m, kick 1.0 m),
  limb mass 4 kg: contact speed v = √(2E/4), time T = 2D/v (200 J: punch 0.14 s,
  kick 0.20 s). Damage/knockback as in v1 (e = 0.2).
- Any limb movement (blocks, checks, guards), not only punches and kicks, uses
  the same strike rule with an estimated effective limb mass and travel D
  (2026-12-23; e.g. a shin check: 4 kg, D ≈ 0.3 m, plus lifting against gravity).
- The character acting states the energy each movement uses (2026-12-23).
- Collision restitution and stiffness are properties of each body's
  material (the `material` component, named by `made_of`), not of the body
  part struck (2026-12-25; replaces the per-part e table of 2026-12-23).
  Damage is not tracked per part: the materials set how much energy each
  body absorbs, and that comes off the body as a whole.
  - Human body (uniform, every part): e = 0.3, k = 5×10⁴ N/m.
  - Weapon materials (a property of the material, not of each weapon):

    | Material | e | k (N/m) |
    |---|---|---|
    | steel | 0.85 | 5×10⁶ |
    | bronze | 0.8 | 4×10⁶ |
    | stone | 0.75 | 3×10⁶ |
    | hardwood | 0.65 | 1×10⁶ |
    | bone | 0.6 | 1×10⁶ |
    | leather/rawhide | 0.4 | 2×10⁵ |
- Collision target mass: the effective mass of the body part struck, when it
  isn't braced (e.g. a lifted leg, ⅓ of 12 kg = 4 kg), not the whole body
  (2026-12-23).
- Collision damage, spring model (2026-12-25; replaces the 2026-12-23 split
  in proportion to 1 − e). Each body's contact is a spring of stiffness k_i
  with its own energetic restitution e_i. At impact the energy
  W_c = ½·μ·v_rel² is stored in proportion to compliance,
  φ_i = (1/k_i) / (1/k_1 + 1/k_2). Body i returns e_i² of what it stored and
  absorbs D_i = φ_i·(1 − e_i²)·W_c as damage. The collision's overall
  restitution is e = √(φ_1·e_1² + φ_2·e_2²). E.g. steel on a body: the body
  stores φ ≈ 0.99 of W_c and absorbs ≈ 0.90·W_c; the steel absorbs ≈ 0.003·W_c.
- Weapon strikes use the same strike rule, with moving mass = whole arm (3.75 kg)
  + weapon. A strike's travel D is its reach: distance and reach are always the
  same number, never separate (2026-12-26). For a held weapon, D = arm length
  (0.75 m, shoulder to grip) + the weapon's length past the grip. E.g. a solid
  steel cane 3 cm across, 0.33 m (0.285 m past a 4.5 cm grip), 1.83 kg: D =
  1.035 m, and a 300 J swing lands in T ≈ 0.1996 s, just under one poll.
- A thrown weapon is a swing of it, let go at the end of the reach (set by the
  player, 2026-12-28): it leaves the hand after T = D·√(2m/E), with m arm +
  weapon, at the swing's end speed v = √(2E/m) on top of the thrower's own
  velocity, and flies on straight. It hits with the weapon's mass alone, so the
  arm's share of E is not delivered, and the thrower no longer holds it.
- Reach counts from the striker's middle to the middle of the target's body
  (set by the player, 2026-12-28).
- Turning around is free: it takes no time or energy, as part of any action
  (set by the player, 2026-12-28).
- A weapon's shape doesn't matter: sharp, pointed or blunt weapons of the same
  material, mass and speed deal the same damage (2026-12-26). The spring model
  has no contact-area, edge or penetration term, and damage comes off the body
  as a whole, so only mass, speed and material count.
- Braking happens only at a ground contact; a brake costing more than the store can spend there takes what it can (keeping enough for the next hop) and the body hops on and brakes again at the next contact (2026-12-23).
- A parry (a limb moved to meet an incoming strike) raises the collision's
  restitution by half: e_parry = min(0.9, 1.5·e). Since 2026-12-25 it applies
  to the uniform body e: a bare-limb parry raises the body's 0.3 to 0.45. Parry limb effective mass: a third of the whole arm (1.25 kg),
  like the kick's swing correction (2026-12-24).
- A message arrives at once, but keeps its speaker busy for as long as saying it
  would take, about 4.5 syllables/s, text chat included (2026-12-27). Nobody
  starts a line while still busy with another; the body stays free to act, and a
  hit doesn't cut a line off, since it has already arrived. The player follows the
  same rule. In code: story_simulator/speech.py.
- The player and Anhes each have a 600 J store in their bout (2026-12-26),
  starting full; P stays 900 W and H stays 1500 J (H is not rescaled to 5 E).
  A full 600 J release: the cane (D 1.035 m) lands in T ≈ 0.141 s, Anhes's
  cord (D ≈ 3.445 m) in T ≈ 0.399 s.
- A character choosing how much energy to use is told what acting in time
  needs: for each option at hand, the least energy that gets there before
  the deadline (E = 2·m·D²/T² for a limb or weapon moved D in time T)
  (2026-12-26). Not chosen: a best guess, or being encouraged to calculate.
- Items are infinitely durable: what a weapon or shield absorbs in a hit is
  not tracked, and nothing breaks (2026-12-26). Not chosen: a binding energy
  for items.
- An action with no rule of its own (a grab, a push, a trip) is settled in two
  parts (2026-12-27, story_simulator/contest.py). Time: T = D·√(2m/E); past its
  deadline it fails, a sharp cutoff. Energy: in time, it succeeds with chance
  w·E / (w·E + w_opposing·E_opposing), where E_opposing is what the other side
  spends on resisting it; unresisted, it succeeds.
- **The general formula for any uncertain outcome** is that one (2026-12-27):
  P(1) = w_1·E_1 / (w_1·E_1 + w_2·E_2), E_i the energy behind outcome i and w_i its
  weight, an unnormalized probability: how likely it is at equal energies. Only
  the ratio of the weights counts. In a strike the weight is the material's
  stiffness; where nothing favours either side (a grab, a push, a magic contest)
  both are 1. For any other event the weights are at the world soul's
  discretion, so that the odds reflect what is likely and not only the energies.
  They are set before the draw and written in the event's outcome.
- Grabbing a limb that is already swinging: E_opposing is the energy the
  swing has built up when the hand arrives, E·(t/T)²; if the grab wins, the
  swing stops, otherwise it goes on.
- Blocks, parries and dodges use that same rule (2026-12-27; before, a guard in
  time always held). E is the energy put into the guard and E_opposing the
  strike's. Block and parry are one act: much energy makes it a block, little a
  parry. A dodge is the time check alone, since it is really moving out of the
  way. Each energy's weight is its material's stiffness k (N/m, the table
  above): chance = k_g·E_g / (k_g·E_g + k_s·E_s), g the guard and s the strike.
  A steel shield with 50 J stops a 400 J rawhide cord 76% of the time; a bare
  forearm almost never stops steel.
- Energy put into holding something still (a raised shield) backs it for
  t = √(2E/m)/g, the time a launch with that energy rises against gravity
  (2026-12-27, `contest.hold_time`): 50 J in the shield and its arm (7.05 kg)
  lasts 0.38 s. Up to then all of it counts, afterwards none, until more is
  spent (settled 2026-12-27: it doesn't fade along the way).
- Another's action is judged by eye, not known (2026-12-27,
  `contest.estimate`). An observer sees at once that it has started, whose it is
  and roughly what it aims at; its energy E and the time left t come as
  estimates with a give-or-take. The error is lognormal about the truth, with
  spread s = E / (E + E_obs), E_obs the observer's binding cap plus store cap
  (caps, not what is left). One draw z per action and observer:
  E·e^(s·z) and t·e^(−s·z/2), since T goes as 1/√E. A 2100 J fighter reads a
  300 J strike with s = 0.125 (0.38 s left reads as 0.34–0.43 s, 95%) and a
  600 J one with s = 0.22. A sensor's E_obs counts ten times. Nobody is told
  another's store. One's own actions are known exactly. The same for the player
  and the gods, from the strike after `anhes_cord_swing_4` on.

## Magic (2026-12-27)
- **A character's specialty (their `magic_archetype`) does ten times the work of
  the energy they spend on it.** E spent from the store acts as 10·E in what the
  magic does. In a contest only the energy actually spent counts, not 10·E.
  Magic applied directly to somebody else's body does only five times the work
  (5·E), whatever the specialty.
  Not chosen: another force profile. At a fixed final energy, a force growing
  with time is slower (T = 3D/v against 2D/v), and no profile beats D/v.
- **Casting shows** (set by the player, 2026-12-27; before that a charge was
  hidden). From the start of a spell that takes time until it takes effect or
  breaks, everybody in sight, the enemies included, sees a glow about the caster:
  that they are casting, not which spell, where to or with how much energy.
  Channeling shows the same glow: a mover's push has no cast, since the thing
  moves at once, but the mover glows from the push until the thing reaches the
  point it was sent to, or hits something first. Once it coasts, the glow stops.
- **A cast can be broken off** (set by the player, 2026-12-27). A caster can't act
  alongside a cast, but at a check-in may break it off. The energy put into it is
  lost, nothing of it comes back; the glow ends, and they can act at once with
  what the store holds by then. A caster still has check-ins: as at any other
  time, something new they can perceive gives them one, after their reaction time.
- **Teleporter: something vanishes and appears elsewhere.**
  - Time: T = D·√(2m/(10·E)), the strike rule with the specialty's factor; m is
    the mass of everything that goes. There is no longest distance. The caster
    with cane and shield (80 kg) at 600 J: 1 m in 0.16 s, 2 m in 0.33 s, 6 m in
    0.98 s, 10 m in 1.63 s.
  - E is spent at the start, and the store refills meanwhile. Until T is up it
    stays where it is and can be hit, and the caster can do nothing else but break
    it off (above); then it is there at once, crossing nothing in between.
  - The fastest that is fully refilled on arrival spends E = P·T, so
    T = (2·m·D²/(10·P))^(1/3). The player's standing choice (2026-12-27): with
    80 kg and 9000 W, 1 m in 0.12 s at 1090 J, 3.5 m in 0.28 s at 2510 J, 7 m in
    0.44 s at 3990 J; past 12.9 m it is held at the 6000 J store.
  - The charge shows, as every spell being cast does (above).
  - What: the caster with all they hold, or one whole object they touch. Never
    part of a body or of an object.
  - Another's body, or something another holds: a pure-energy contest,
    E / (E + E_opposing).
  - Where: an empty spot the caster can see. If it is occupied on arrival,
    nothing moves and the energy is lost.
  - Velocity is kept, in speed and direction. Going up also costs m·g·h of work.
  - Hit while still leaving: a pure-energy contest against that hit's energy
    decides whether the teleport goes through.
- **Preserver: something is frozen as it is**, unharmed, whole and in place.
  - How long: t = √(2·(10·E)/m)/g, the hold rule with the specialty's factor; m
    is the mass of what is frozen. A 75 kg body: 0.53 s at 100 J, 0.91 s at
    300 J, 1.29 s at 600 J. It starts at once.
  - What: any one thing, the caster's own body and an opponent included. The
    caster has to touch it, directly or through something they hold, such as a
    cord; seeing it is not enough.
  - Freezing another person, or something another holds, does only five times
    the work: 5·E in place of 10·E. An 80 kg opponent with their gear: 0.36 s at
    100 J, 0.62 s at 300 J, 0.88 s at 600 J.
  - Whatever would change it in that time (a hit, a push, a teleport, its own
    effort to move) faces a pure-energy contest, E / (E + E_change), without
    materials, on the energy actually spent. If the freeze wins, there is no
    damage and no movement; if not, the change happens in full.
  - It can't undo what has already happened, and it doesn't help a strike
    through a guard.
- **Constructor: a beam rises out of the ground** (set by the player,
  2026-12-27).
  - Time until it appears: as for a teleport of the caster to that spot,
    T = D·√(2m/(10·E)), m the caster's mass and D the distance to the spot. A
    75 kg caster at 600 J: 1 m in 0.16 s, 3.5 m in 0.55 s, 7 m in 1.11 s.
  - Then it grows to at most 2 m, for now. It moves as one body with its own
    mass, pushed evenly from rest: T = L·√(2m/(10·E)), L its full length. Its
    mass comes from its material: hardwood, 700 kg/m³, 5 cm by 5 cm, so 3.5 kg
    at 2 m (the density and thickness are the world soul's estimates). At 600 J: 0.068 s, ending at 58.6 m/s.
  - It hits with the energy it is moving with: 10·E·x/L once it is x long, by
    the spring model, with hardwood's e and k and its own mass. A free 75 kg
    body absorbs about 4970 J from a 600 J beam at its full 2 m, and 2480 J at
    1 m. Fully grown, it stands still and hits nobody.
  - E is spent once, at the start, and covers both parts.
  - Provisional: the spot is one the caster can see, the wait shows as
    any casting does, and the caster does nothing else until it appears, unless they
    break it off (all from the teleport). It
    stays, solid, until the caster takes it down.
- **Mover: something floats and flies where the caster sends it** (the world
  soul's reading of telekinesis, 2026-12-27; provisional).
  - Time: T = D·√(2m/(10·E)), pushed evenly from rest, ending at
    v = √(2·10·E/m); m is the thing's mass, D the distance it is pushed. A 1 kg
    stone at 600 J: 3 m in 0.055 s, ending at 110 m/s.
  - What: any loose thing the caster can see, or the caster's own body. The push
    can be seen: the thing starts to move at once.
  - It hits with the energy it is moving with, by the spring model: 10·E·x/D
    once it has gone x of its D.
  - Another's body, or something another holds: 5·E, and first a pure-energy
    contest, E / (E + E_opposing).
  - E is spent once, at the start. The caster may walk and use their hands
    meanwhile, and can move several things at once, each with its own E out of
    the one store.
  - No longest distance, as with a teleport. A thing that hits nothing flies on,
    straight and at the same speed, with the energy it has (set by the player,
    2026-12-27); it doesn't fall. The other option, projectile motion under gravity,
    is recorded in the how graph (story_sim_push_at_a_distance), not selected.
  - Changing that costs energy too, counted tenfold: a full stop takes
    m·v²/2, so the same E that brought it to that speed, over a distance D in
    D·√(2m/(10·E)). Sending it elsewhere is a stop and then a new push, each
    paid for.

## Minimal enemies (set by the player, 2026-12-27)
Enemies have no personality and no history: only their body, what they carry,
their magic, what they see now, and that the player character is in front of them
and is an enemy. They don't talk. Each has a weapon (set by the player, 2026-12-27): for movers, two
steel balls of 1 kg (6.2 cm across; size and steel are the world soul's), which
they move by their magic, at the rate anything of that mass moves, with the
tenfold work of a specialty. From 6 m a ball lands in 0.27 s at 100 J and 0.11 s
at 600 J; at 600 J a free 75 kg body absorbs about 5300 J, at 100 J about 890 J.
An enemy gets a turn when somebody it fights changes course, not while they go on
steadily, and is told their velocity, when its pushes are done and where they will be by
then, and how long a new push, led for their course, would take (set by the player, 2026-12-28).
The gods stand at the edge of the combat ground
and take no turns while the fight lasts. Stray balls pass through them without
touching them (the world soul's ruling, 2026-12-27, for this fight only).

## The bout of many (player and Instes, set by the player 2026-12-27)

- Nothing is won or lost beyond the bout itself: no penalties for losing or
  winning.
- The player starts with ten times their caps and power: store 6000 J,
  binding 15,000 J, P 9000 W.
- Instes and each copy have what Anhes had: store 600 J, binding 1500 J, P 900 W
  (the world soul's default; the player didn't say).
- When Instes's binding energy reaches 0 J she isn't beaten: she is
  duplicated, and both copies are teleported to the edge of the sparring
  ground, ready to fight. The same happens again to any copy that is drained.
- Both new copies come in at once, but the drained body stays lying where it
  fell for 5 s, then vanishes. It is solid and in the way, and does nothing.
- All copies share one mind and one check-in: a single choice moves them all.
- It ends when the player is overwhelmed or it can't go on.
