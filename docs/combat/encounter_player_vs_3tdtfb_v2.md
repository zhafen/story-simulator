# Encounter log: player vs. 3 × TDTFB (v2, fresh start)

Rules: `rules.md` (v2 working assumptions). Coordinates in metres.

## Setup

| Entity | P | E (cap) | H | t_r | Mass | Start store |
|---|---|---|---|---|---|---|
| Player | 6000 W | 3000 J | 15000 J | 0.05 s | 85 kg | 3000 J |
| TDTFB-1, -2, -3 | 600 W | 300 J | 1500 J | 0.1 s | 85 kg | 300 J |

Start positions: player (0, 0); TDTFB-1 (3.00, 0); TDTFB-2 (2.30, 1.93);
TDTFB-3 (2.30, −1.93). All at rest; everyone polls at t = 0 and decides
simultaneously. TDTFBs played by independent agents.

## History

Simulated with `sim/sim_v2.py` / `sim/run_v2.py` (1 ms steps). Player plan (from
the user): move toward TDTFB-1 (middle) and punch when in range; implemented as a
1000 J step re-aimed at TDTFB-1 every player poll, then a punch with the whole store
once the fist would land within reach. Each TDTFB poll was decided by a fresh
independent agent given only what that TDTFB can see.

### Event log (decisions and events, with state at each TDTFB poll)

```
t=0.000: TDTFB-1 action ['step', [-1, 0], 200]
t=0.000: TDTFB-2 action ['step', [-0.767, -0.643], 200]
t=0.000: TDTFB-3 action ['step', [-0.766, 0.643], 200]
t=0.000: player steps toward TDTFB-1 (1000 J, dir +1.00,+0.00; distance 3.00 m)
t=0.050: player steps toward TDTFB-1 (1000 J, dir +1.00,+0.00; distance 2.98 m)
t = 0.100 s
  player   pos (+0.07, +0.00)  vel (+1.47, +0.00) |v| 1.47  KE 92 J  store 3000/3000  absorbed 0/15000  action ['step', (1.0, 0.0), 1000.0]
  TDTFB-1  pos (+2.99, +0.00)  vel (-0.29, +0.00) |v| 0.29  KE 4 J  store 300/300  absorbed 0/1500  action ['step', [-1, 0], 200]
  TDTFB-2  pos (+2.29, +1.92)  vel (-0.23, -0.19) |v| 0.29  KE 4 J  store 300/300  absorbed 0/1500  action ['step', [-0.767, -0.643], 200]
  TDTFB-3  pos (+2.29, -1.92)  vel (-0.23, +0.19) |v| 0.29  KE 4 J  store 300/300  absorbed 0/1500  action ['step', [-0.766, 0.643], 200]

t=0.100: TDTFB-1 continues ['step', [-1, 0], 200]
t=0.100: TDTFB-2 action ['step', [-0.42, -0.91], 200]
t=0.100: TDTFB-3 action ['step', [-0.42, 0.91], 250]
t=0.100: player steps toward TDTFB-1 (1000 J, dir +1.00,+0.00; distance 2.91 m)
t=0.150: player steps toward TDTFB-1 (1000 J, dir +1.00,+0.00; distance 2.80 m)
t = 0.200 s
  player   pos (+0.30, +0.00)  vel (+2.94, +0.00) |v| 2.94  KE 368 J  store 3000/3000  absorbed 0/15000  action ['step', (1.0, 0.0), 1000.0]
  TDTFB-1  pos (+2.94, +0.00)  vel (-0.59, +0.00) |v| 0.59  KE 15 J  store 300/300  absorbed 0/1500  action ['step', [-1, 0], 200]
  TDTFB-2  pos (+2.26, +1.89)  vel (-0.35, -0.46) |v| 0.57  KE 14 J  store 300/300  absorbed 0/1500  action ['step', [-0.42, -0.91], 200]
  TDTFB-3  pos (+2.26, -1.88)  vel (-0.38, +0.52) |v| 0.65  KE 18 J  store 300/300  absorbed 0/1500  action ['step', [-0.42, 0.91], 250]

t=0.200: TDTFB-1 continues ['step', [-1, 0], 200]
t=0.200: TDTFB-2 continues ['step', [-0.42, -0.91], 200]
t=0.200: TDTFB-3 action ['step', [0.15, 1.0], 200]
t=0.200: player steps toward TDTFB-1 (1000 J, dir +1.00,+0.00; distance 2.65 m)
t=0.250: player steps toward TDTFB-1 (1000 J, dir +1.00,+0.00; distance 2.45 m)
t = 0.300 s
  player   pos (+0.66, +0.00)  vel (+4.41, +0.00) |v| 4.41  KE 827 J  store 3000/3000  absorbed 0/15000  action ['step', (1.0, 0.0), 1000.0]
  TDTFB-1  pos (+2.87, +0.00)  vel (-0.88, +0.00) |v| 0.88  KE 33 J  store 300/300  absorbed 0/1500  action ['step', [-1, 0], 200]
  TDTFB-2  pos (+2.22, +1.83)  vel (-0.47, -0.72) |v| 0.86  KE 32 J  store 300/300  absorbed 0/1500  action ['step', [-0.42, -0.91], 200]
  TDTFB-3  pos (+2.22, -1.82)  vel (-0.34, +0.81) |v| 0.88  KE 33 J  store 300/300  absorbed 0/1500  action ['step', [0.15, 1.0], 200]

t=0.300: TDTFB-1 continues ['step', [-1, 0], 200]
t=0.300: TDTFB-2 continues ['step', [-0.42, -0.91], 200]
t=0.300: TDTFB-3 action ['step', [0.0, 1.0], 300]
t=0.300: player steps toward TDTFB-1 (1000 J, dir +1.00,+0.00; distance 2.20 m)
t=0.350: player steps toward TDTFB-1 (1000 J, dir +1.00,+0.00; distance 1.92 m)
t = 0.400 s
  player   pos (+1.18, +0.00)  vel (+5.88, +0.00) |v| 5.88  KE 1471 J  store 2950/3000  absorbed 0/15000  action ['step', (1.0, 0.0), 1000.0]
  TDTFB-1  pos (+2.76, +0.00)  vel (-1.18, +0.00) |v| 1.18  KE 59 J  store 300/300  absorbed 0/1500  action ['step', [-1, 0], 200]
  TDTFB-2  pos (+2.17, +1.74)  vel (-0.60, -0.99) |v| 1.16  KE 57 J  store 300/300  absorbed 0/1500  action ['step', [-0.42, -0.91], 200]
  TDTFB-3  pos (+2.19, -1.71)  vel (-0.34, +1.25) |v| 1.30  KE 72 J  store 300/300  absorbed 0/1500  action ['step', [0.0, 1.0], 300]

t=0.400: TDTFB-1 action ['strike', 'player', 300, 'punch']
t=0.400: TDTFB-2 action ['step', [0.05, -1], 300]
t=0.400: TDTFB-3 action ['step', [0.2, 1.0], 300]
t=0.400: player steps toward TDTFB-1 (1000 J, dir +1.00,+0.00; distance 1.58 m)
t=0.450: player steps toward TDTFB-1 (1000 J, dir +1.00,+0.00; distance 1.24 m)
t = 0.500 s
  player   pos (+1.84, +0.00)  vel (+7.35, +0.00) |v| 7.35  KE 2298 J  store 2723/3000  absorbed 0/15000  action ['step', (1.0, 0.0), 1000.0]
  TDTFB-1  pos (+2.71, +0.00)  vel (-0.59, +0.00) |v| 0.59  KE 15 J  store 60/300  absorbed 0/1500  action ['idle']  strike pending
  TDTFB-2  pos (+2.11, +1.62)  vel (-0.57, -1.43) |v| 1.54  KE 101 J  store 300/300  absorbed 0/1500  action ['step', [0.05, -1], 300]
  TDTFB-3  pos (+2.16, -1.57)  vel (-0.25, +1.69) |v| 1.71  KE 124 J  store 300/300  absorbed 0/1500  action ['step', [0.2, 1.0], 300]

```

### Outcome so far (t = 0.50 s) — after the strike-momentum fix
Replayed (`sim/replay_v2.sh`) with the corrected strike physics: the fist's release
recoils the thrower's body, the fist–target collision (e = 0.2) sets damage = energy
lost, and the fist then merges back into the thrower (energy lost there is absorbed
by the thrower's arm). Braking/turning now also costs step energy.
- With the recoil included, the punch the player threw at 0.45 s in the earlier run
  would have missed (1.04 m > 1.025 m), so the player's punch rule now accounts for
  its own recoil and did not fire at 0.45 s. TDTFB-1 is not defeated.
- t = 0.50 s: player at (1.84, 0), 7.35 m/s toward TDTFB-1, store 2723 J, 0.87 m
  from TDTFB-1 (bodies touch in ~0.05 s at this speed). TDTFB-1's 300 J punch,
  thrown at 0.40 s, lands at ~0.51 s. Player's t = 0.50 s decision pending.
- Reach plot: `frames/v2_reach_t0.50.png` (`sim/reach_v2.py`).
