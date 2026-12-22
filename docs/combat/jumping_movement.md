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
