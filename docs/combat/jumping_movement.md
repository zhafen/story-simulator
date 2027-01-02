# Jumping movement (user's scanned notes, 2026-12-22)

Scan: `scans/jumping_movement_2026-12-22.jpg`. Transcribed as written;
checks and the finished 2c solution follow. Code: `jump_angles.py`.

## Diagram

A kick adds velocity v_k at angle θ_k above the ground, on top of the
forward velocity v_0 already carried.

## Questions

1. How is landing handled?
   a. Energy must be spent to absorb impact
   b. Past threshold, energy must be spent
   c. Bounce w/ coeff of restitution
   d. No energy spent
2. How is launch angle decided?
   a. Fixed kick angle
   b. Maximize distance
   c. Target distance
3. How is energy spent decided?
   a. All available
   b. All available, up to lower cap

## Flight

    t = 2 v_k sin θ_k / g
    d = (v_k cos θ_k + v_0) t
    d = (2/g) v_k sin θ_k (v_k cos θ_k + v_0)

## 2b. Max distance

First attempt (crossed out in the notes: "Dimensions don't look right.
Restarting"): the v_0 term came out as v_0 g / (2 v_k²), which is not
dimensionless; the error was in dividing through.

Restart:

    d'(θ_k) = (2v_k²/g) cos²θ_k + (2 v_k v_0/g) cos θ_k − (2v_k²/g) sin²θ_k = 0
    0 = cos²θ_k + (v_0/v_k) cos θ_k − sin²θ_k
    0 = 2cos²θ_k + (v_0/v_k) cos θ_k − 1
    cos θ_k = (−v_0/v_k ± √(v_0²/v_k² + 8)) / 2        (as written)
            = −v_0/(2v_k) ± √(v_0²/(4v_k²) + 2)       (as written)
    check v_0 = 0: cos θ_k = (0 ± √8)/2 = √2  ✓       (as written)

**Check.** Everything through `0 = 2cos²θ_k + (v_0/v_k) cos θ_k − 1` is
right. The quadratic formula's denominator should be 2a = 4, not 2 (a = 2):

    cos θ_k = (−v_0/v_k + √(v_0²/v_k² + 8)) / 4
            = −v_0/(4v_k) + √(v_0²/(16v_k²) + 1/2)

taking the + root (the − root is negative, so θ_k > 90°). The v_0 = 0 check
then gives cos θ_k = √8/4 = √2/2, i.e. 45° — the notes' "√2 ✓" is the sign
of the slip, since a cosine can't be √2. Verified numerically against a
brute-force maximum over 3000 random (v_k, v_0): all agree.

Example: v_k = 2.83 m/s (300 J), v_0 = 2.0 m/s → θ_k = 56.5°, d = 1.71 m.
As v_0 grows the best angle rises toward 90°: with forward speed already
carried, the kick is best spent on airtime.

## 2c. Target distance

As written:

    0 = (2v_k²/g) sin θ_k cos θ_k + (2 v_k v_0/g) sin θ_k − d
    [Solve, probably using e^{iθ} = cos θ + i sin θ]

**Finished.** Write A = 2v_k²/g, B = 2v_k v_0/g, s = sin θ_k,
c = cos θ_k. Then A s c = d − B s; squaring and using c² = 1 − s²:

    A² s² (1 − s²) = (d − B s)²
    s⁴ + p s² + q s + r = 0,   p = β² − 1,  q = −2βδ,  r = δ²
    with β = v_0/v_k,  δ = d/A = d g / (2 v_k²)

The quartic has no cubic term, so Ferrari's method applies directly: take
the positive root m of the resolvent cubic

    8m³ + 8p m² + (2p² − 8r) m − q² = 0

and then

    s = ( ±₁√(2m) ±₂ √( −(2p + 2m ±₁ √2 q/√m) ) ) / 2

Keep roots with 0 < s ≤ 1 and c = (d − B s)/(A s) ≥ 0 (squaring adds
spurious roots with c < 0); θ_k = atan2(s, c). The e^{iθ} route
(z = e^{iθ}) leads to a quartic in z too, so it doesn't simplify further.

- v_0 = 0 (q = 0): s² = (1 ± √(1 − 4δ²))/2, i.e. sin 2θ_k = d g / v_k²,
  the textbook result, with a low and a high angle.
- v_0 > 0: one angle while d is short of the distance a 90° kick gives
  (2 v_k v_0/g), two angles (low and high) between that and the 2b
  maximum, none beyond it.

Verified numerically: over 3000 random (v_k, v_0, d), every returned angle
lands within 1e-6 m of d, and the number of angles matches a brute-force
scan.

Example: v_k = 2.83, v_0 = 2.0: d = 0.5 → 10.5°; d = 1.0 → 22.0°;
d = 1.5 → 37.9° or 76.1°.

## jump_move loop (second scan)

Scan: `scans/jump_move_2026-12-22.jpg`. As written:

    def jump_move(char: Character, angle_appr: str, energy_appr: str,
                  land_appr: str, d_target: float):
        # Initial jump
        e = allocate_energy(char, energy_appr)
        pm: ProjectileMotion = choose_launch_angle(e, angle_appr)
        d_travelled = pm.distance
        e_avail = land_jump(pm, char, land_appr)
        if d_travelled <= d_target:
            e = allocate_energy(char, energy_appr, e_avail)
            pm = choose_launch_angle(e, angle_appr)
            d_travelled += pm.distance
            e_avail = land_jump(pm, char, land_appr)

Intent (user, 2026-12-22): a loop that continues while the distance
travelled is short of the target; the available energy belongs on the
character; choose_launch_angle defines a ProjectileMotion (distance,
landing time, how hard the landing is); land_jump uses it and the landing
approach to set the energy for the next jump. Implemented in
`jump_travel.py` as a `while` loop with the energy on `Character`; the
whole-trip goal (`d_goal`) is kept apart from the per-jump target distance
of the 'target' angle approach.

## Agreed model (2026-12-23)

Agreed with the user; how-graph record: `docs/how_graph/jumping_movement.yaml`.

1. **Series of jumps.** Movement is a series of hops. Between leaving and
   touching the ground the body follows simple projectile motion.
2. **Ground contact, two phases.**
   - *Landing:* the leg nullifies the downward speed, costing ½ m v_z²;
     forward speed is kept (no braking). Landing rule: absorb vertical.
   - *Launch:* foot + Earth, as one mass, push the body with v_k (body
     frame) at θ_k, costing ½ m v_k² + m v_0 v_k cos θ_k ("ground push",
     the change in ground-frame KE), with v_0 the forward speed kept after
     landing and v_k including the next hop's vertical part. The
     particle-frame cost ½ m v_k² stays only as a comparison. Negative
     work (braking, stopping, turning, e.g. θ_k = 180°) is charged at its
     magnitude, at full weight (no discount for braking); otherwise a backward push would
     gain energy.
3. **The fighter chooses** each jump's energy and angle. Minimum air time
   t_jump_min = 0.15 s (configurable) prevents gliding: v_z ≥ v_jump_min =
   ½ g t_jump_min ≈ 0.74 m/s, vertical energy ≥ ½ m v_jump_min². Small hops
   pay: smoother power use without hitting the store cap mid-flight, more
   control over direction, and cheaper per second (kick + landing cost
   m v_z² per hop, an average drain of m g v_z / 2).
4. **Three approaches** (all selected), spanning full sprint to cautious:
   - *First (full sprint):* minimum-air-time hops; everything left in the
     store after the vertical part goes forward ("fixed air time, whole
     store forward"). A head start from the initial 300 J, then about the
     same per-hop gain as the second; the store runs near empty.
   - *Second:* the same hops, but the forward part uses only the hop's
     spare energy, P t − m v_z², so the store stays near full ("fixed air
     time, spare energy forward").
   - *Third (cautious):* the second until a cruise speed (default 2 m/s),
     then no more forward energy; each hop still pays the minimum vertical
     hop (~20 J kick + 20 J landing at 75 kg).
   - The 2026-12-22 picks (max-distance angle, all available energy) are
     superseded: under ground push they top out at v ≈ √(g h_cap) whatever
     the power, and with a fixed air time "max distance" reduces to putting
     the spare energy forward.
5. **Fit.** The first seconds' acceleration matches a run at ~700 W (spare
   energy forward) and a sprint at 900 W (whole store forward: 6.3 m/s at
   2 s, 8.5 at 4 s, 11.9 at 8 s). There is no top speed, so a cruise speed
   must cap it. The explorer's run/sprint reference curves were rough
   estimates, not data (research notes: recreational run 3.53 m/s, trained
   sprint ~9 m/s, elite ~12 m/s).
6. **Power** P = 900 W (`rules.md`); store cap 300 J unchanged.
7. **Reusable phases:** projectile motion (e.g. throwing), landing (fall
   damage: whatever the store cannot absorb goes to binding energy H), launch (one-off jumps
   as well as runs).
8. **Forward braking** at landing (for stopping and turning) uses the same
   calculation, charging the magnitude m v_0 Δv − ½ m Δv², so braking
   costs more the faster you go and a full stop costs ½ m v_0².

## One polynomial force compared with the hops (2027-01-02; the hops stay the travel rule)

A single smooth push that moves about as the sprinting hops do. Fit:
`polynomial_force_fit.py`; compare in `ui/jump_explorer.html`.

    F(t) = F0 (t/T)^gamma                     gamma > -1
    x(t) = D (t/T)^(gamma+2)
    v(t) = (gamma+2) (D/T) (t/T)^(gamma+1)

Averaged over the distance, a force is the energy it spends over D. Fed by the
power alone that is P T / D, so F0 = 2 (gamma+1)/(gamma+2) P T / D and

    T = ( (gamma+2)^2 m D^2 / (2 P) )^(1/3)

Fitted to the hops' speed over goals of 2, 5, 10 and 20 m (75 kg, 600 J, 900 W):

| Energy spent | gamma | T at 2, 5, 10, 20 m | Speed error |
|---|---|---|---|
| hops | | 0.47, 1.05, 1.85, 3.19 s | |
| P T | -0.83 | 0.61, 1.13, 1.79, 2.84 s | 26, 10, 7, 18 % |
| E + P' T, P' = 629 W | -0.79 | 0.49, 1.04, 1.78, 2.97 s | 12, 8, 8, 11 % |

With P T alone the best gamma drifts from -0.99 at 2 m to -0.66 at 20 m, since it
leaves out the store the hops start with. With the store counted, T has no such
short form: (gamma+2)^2 m D^2 / (2 T^2) = E + P' T. Both spend faster than the
store can pay for a while on longer trips: 9 J short at 10 m and 366 J at 20 m with
P T, 127 J and 336 J with the store counted.

## Constant power, from first principles (2027-01-02, in the explorer; not a rule)

**Key takeaway:** three numbers and one rule describe movement: an energy cap (600 J), a power
refill rate (900 W), a maximum power spend rate (1500 W, fitted below), and energy spent at
constant power.

Energy can only go into motion at some rate. At a constant power P:

    dE/dt = P   ->   E = E0 + P t   ->   v = sqrt(2 (E0 + P t) / m)
    x(t) = (2 / (3 P)) sqrt(2/m) [ (E0 + P t)^(3/2) - E0^(3/2) ]

    T = ( [ E0^(3/2) + (3/2) P D sqrt(m/2) ]^(2/3) - E0 ) / P
    from rest, E0 = 0:   T = ( 9 m D^2 / (8 P) )^(1/3),   so P ~ m D^2 / T^3

E0 is what is put in at once at the start. With a spend rate S above P, the store pays
the difference until it is empty at E/(S - P); after that the rate is P. It is never
overdrawn. (Energy grows exponentially only if the rate is proportional to E; not used.)

75 kg, 900 W, 600 J store, seconds to cover:

| | 2 m | 5 m | 10 m | 20 m |
|---|---|---|---|---|
| hops, whole store forward | 0.47 | 1.05 | 1.85 | 3.19 |
| constant power from rest, store untouched | 0.72 | 1.33 | 2.11 | 3.35 |
| whole store at once, then constant power | 0.44 | 0.96 | 1.68 | 2.88 |
| the same with 629 W, the hops' upkeep taken off | 0.45 | 1.02 | 1.81 | 3.13 |
| one even push of 600 J (the general rule) | 1.00 | 2.50 | 5.00 | 10.00 |

### Strikes, teleports and flight at constant power

The same formula with each action's own mass and distance. A specialty's tenfold work
moves m as m/10 would be moved. 600 J store, 900 W; J are spent, not worked:

| | Now: 600 J, even push | 900 W, refill only | spend rate 3000 W | store at once, then 900 W |
|---|---|---|---|---|
| bare strike, 4 kg, 1 m | 0.115 s, 600 J | 0.171 s, 154 J | 0.114 s, 343 J | 0.057 s, 651 J |
| cane, 5.58 kg, 1.035 m | 0.141 s, 600 J | 0.195 s, 176 J | 0.131 s, 393 J | 0.069 s, 662 J |
| teleport or flight, 80 kg, 10 m | 1.63 s, 600 J | 1.00 s, 900 J | 0.73 s, 1257 J | 0.67 s, 1202 J |

At a fixed rate S a strike's energy is S T = (9 m D^2 S^2 / 8)^(1/3): set by mass and
reach, no longer chosen. Choosing E instead takes S = E/T with T = D sqrt(9m/(8E)),
three quarters of today's time. 3000 W was a trial value; see the fit below.

Direction (2027-01-02): constant power will probably become the default for movement,
with the hops kept as the simulation of how it works underneath. `rules.md` and the
code still use the hops.

### The spend rate fitted to the reference data: about 1500 W

`spend_rate_fit.py`, 75 kg, 900 W, 600 J store:

| From | Spend rate |
|---|---|
| strike speeds, S = m v^3 / (3 D), 10 values | median 1340 W, geometric mean 1100 W, x/÷ 3.8 |
| sprint times, 10 and 20 m, 5 values | 1540 W, 6.5% off on average; a shallow best (1250 W: 7.6%, 3000 W: 7.8%) |
| measured sprint and cycling peak power | 1210 to 2250 W |
| jump and single-movement peak power | 3800 to 4500 W |
| strike durations, S = 9 m D^2 / (8 T^3), 5 values | 26 to 220 W |

- **Durations don't fit.** At 1500 W a 2.9 kg fist crosses 0.6 m in 0.09 s and lands at
  9.8 m/s; measured speed is 9.1 m/s, but a punch lasts 0.22 to 0.36 s. The rest is windup,
  where the fist hardly moves. Constant power covers the drive only.
- **Weak inputs:** no source measured how far a strike travels (0.6 m punch, 1 m kick
  assumed), nor a kick's moving mass (3.5 kg assumed). 0.5 to 0.7 m of travel puts the
  Olympic straight at 1480 to 1050 W. Speeds are cubed, so strikers differ widely.
- **At 1500 W:** bare strike 0.144 s, 216 J; cane 0.165 s, 247 J; 10 m sprint 1.82 s.
- **No windup is added, and the refill helps pay for a strike as it does for travel**
  (decided 2027-01-02): what limits a strike is the spend rate. A bare strike's 216 J takes
  87 J from the store, the rest refills meanwhile. With an empty store it runs at 900 W:
  0.171 s, 154 J. Measured punches last longer (0.22 to 0.36 s); that isn't modelled.
