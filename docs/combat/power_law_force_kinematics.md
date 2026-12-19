# Power-law-in-time force: kinematics from rest

Derivation note for the combat-physics strike model. Pure classical mechanics,
1-D, no stroke length yet (the force law holds for all t >= 0). Every formula
below was checked symbolically with sympy at α ∈ {−1/2, −1/3, 0, 1, 5/2, 3}
(integrals, the work–energy identity, all the inverses, the F(x) equivalence,
and the inversion in §5).

## 0. Setup and scales

Body of mass m = M, at rest at x = 0 at t = 0, driven by

    F(t) = F0 · s^α,    s = t/T,    F0 = M L / T^2,    α > −1

(α > −1 keeps the impulse ∫F dt finite at t = 0). Write **n = α + 2** for the
position exponent. The scales implied by (M, L, T):

| quantity   | scale                    |
|------------|--------------------------|
| length     | L                        |
| velocity   | V0 = L/T                 |
| accel.     | A0 = L/T^2               |
| force      | F0 = M L/T^2             |
| momentum   | p0 = M L/T               |
| energy     | E0 = M L^2/T^2 = M V0^2  |
| power      | P0 = M L^2/T^3 = E0/T    |

Only the combination F0 / T^α = M L / T^(α+2) enters F(t); (L, T) are therefore
one redundant degree of freedom (see §5). For m ≠ M replace M by m in every
kinematic quantity's denominator, i.e. a = F/m, and E0 → M^2 L^2/(m T^2), etc.

## 1. Kinematics

    a(t) = A0 s^α
    v(t) = V0 s^(α+1) / (α+1)                     = V0 s^(n−1)/(n−1)
    x(t) = L  s^(α+2) / ((α+1)(α+2))              = L  s^n /(n(n−1))

So x ∝ t^n with n = α + 2. Useful identities (any power law x ∝ t^n):

    v = n x / t,      a = n(n−1) x / t^2,      v^2 = 2 a x · n/(n−1)

## 2. Momentum, energy, power

    p(t) = ∫0^t F dt' = p0 s^(α+1)/(α+1) = M v(t)
    K(t) = ½ M v^2   = E0 s^(2α+2) / (2(α+1)^2)          (= ∫0^t F v dt', checked)
    P(t) = F v       = P0 s^(2α+1) / (α+1)              (= dK/dt)

Dimensionless prefactors at s = 1 (t = T):

    x(T) = L/((α+1)(α+2)),  v(T) = V0/(α+1),  p(T) = p0/(α+1),
    K(T) = E0/(2(α+1)^2),   P(T) = P0/(α+1),  F(T) = F0.

Energy as a function of distance: K ∝ x^(2(α+1)/(α+2)) = x^(2(n−1)/n).

## 3. Inverses

Time to reach distance D:

    t_D = T · [ (α+1)(α+2) D / L ]^(1/(α+2)) = T · [ n(n−1) D/L ]^(1/n)

Arrival velocity / energy (from v = n x/t):

    v_D = n D / t_D,          K_D = ½ m n^2 D^2 / t_D^2

Time to reach kinetic energy E:

    t_E = T · [ 2(α+1)^2 E / E0 ]^(1/(2α+2))

## 4. Average vs instantaneous (peak/avg ratios)

Over [0, t], P̄ = K(t)/t and F̄ = p(t)/t, giving exactly

    P(t)/P̄ = 2α + 2 = 2(n−1),        F(t)/F̄ = α + 1 = n − 1.

When the quantity is non-decreasing (2α+1 >= 0 for power, α >= 0 for force)
the end-of-interval value is the peak, so these are the peak/average ratios.
When it is decreasing the peak is at t → 0 and is infinite (integrable
singularity); the ratio then only says end-value/average.

## 5. Fitting to a target (m, D, t_D, E)

From §3, v_D = n D / t_D and v_D = sqrt(2E/m), so

    n = v_D t_D / D = (t_D / D) · sqrt(2E/m),         α = n − 2.

Then the force amplitude follows from x(t_D) = D. Because (L, T) only enter
via L/T^n, pick T = t_D (natural choice); then L = n(n−1) D and

    F(t) = m n(n−1) D / t_D^2 · (t/t_D)^(n−2)
    F(t_D) = n(n−1) m D / t_D^2 = (n−1) m v_D / t_D = 2(n−1) E / (n D)

(the distance-averaged force is E/D, so the end force is 2(n−1)/n times it).

Equivalently, with any other T, L = n(n−1) D (T/t_D)^n. Constraints:
n > 1 (α > −1), i.e. E > m D^2 / (2 t_D^2) — the arrival energy must exceed
that of a uniform-velocity traverse (n = 1 is the impulsive limit, all impulse
at t = 0). n = 2 is the constant-force value E = 2 m D^2/t_D^2.

## 6. Special cases (s = t/T; E0 = M L^2/T^2, P0 = M L^2/T^3)

| α    | n   | profile        | x(t)          | v(t)            | K(t)          | P(t)          | P_pk/P̄ | F_pk/F̄ |
|------|-----|----------------|---------------|-----------------|---------------|---------------|---------|---------|
| −1/2 | 3/2 | constant power | (4/3) L s^1.5 | 2 V0 s^0.5      | 2 E0 s        | 2 P0 (const)  | 1       | ∞ at t=0 (F(t)/F̄ = 1/2) |
| 0    | 2   | constant force | L s^2 / 2     | V0 s            | E0 s^2 / 2    | P0 s          | 2       | 1       |
| 1    | 3   | linear ramp    | L s^3 / 6     | V0 s^2 / 2      | E0 s^4 / 8    | P0 s^3 / 2    | 4       | 2       |
| 3    | 5   | fitted punch   | L s^5 / 20    | V0 s^4 / 4      | E0 s^8 / 32   | P0 s^7 / 4    | 8       | 4       |

The punch (n = 5) delivers half its energy in the last 1 − 2^(−1/8) ≈ 8.3 % of
the stroke time, and its end-of-stroke power is 8× the mean — the profile is
strongly back-loaded, which is what makes "arrival" the high-damage instant.

## 7. Relation to a position-dependent force F(x) ∝ x^β

Eliminating t with x ∝ t^n gives F ∝ t^α ∝ x^(α/n):

    β = α / (α + 2) = (n − 2)/n,       n = 2 / (1 − β),     α = 2β/(1 − β)

Explicitly F = k x^β with k = F0 · (n(n−1)/L)^β (checked). Conversely, for
F = k x^β from rest, energy conservation gives ½ m v^2 = k x^(β+1)/(β+1), so
v ∝ x^((β+1)/2) and x ∝ t^(2/(1−β)) — the same n. The map α ∈ (−1, ∞) ↔
β ∈ (−1, 1) is monotone: constant power ↔ β = −1/3, constant force ↔ β = 0,
linear ramp ↔ β = 1/3, punch (α=3) ↔ β = 3/5.

Stored-energy (potential) formulation: F = −dU/dq with

    U(q) = U(0) − k q^(β+1)/(β+1),     K(q) = U(0) − U(q) ∝ q^(2(n−1)/n)

which reproduces §2's K(x). Caveats for the U(q) route:

- For 0 < β < 1 (α > 0) the force vanishes at q = 0 and is non-Lipschitz there:
  the ODE from exact rest has two solutions (stay at 0, or the power-law
  branch). A numerical integrator started at exactly (0, 0) stays put; seed a
  tiny q or v, or start from the analytic solution.
- For −1 < β < 0 (−1 < α < 0) F diverges at q = 0 but U stays finite
  (β + 1 > 0); integrators need care at the first step.
- The two formulations agree only for the trajectory from rest with no other
  forces. Under a load/resistance the F(t) law keeps its time profile (and
  delivers different work), whereas U(q) keeps its energy budget per distance
  (and changes its timing). This is the main design choice between them.
