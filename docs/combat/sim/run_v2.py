"""Driver: advance the v2 encounter to the next TDTFB poll, applying the player's plan
(move toward TDTFB-1, punch when in range) at every player poll (every 0.05 s).
Usage: python run_v2.py init | step '<json of TDTFB actions>'
State: state_v2.json; log: log_v2.txt (both next to this file)."""
import json, math, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from sim_v2 import advance, act, summary, new_state, unit, REACH, LIMB_M
HERE = os.path.dirname(os.path.abspath(__file__))
SF, LF = os.path.join(HERE, "state_v2.json"), os.path.join(HERE, "log_v2.txt")
TR_P, TR_D, STEP_E = 0.05, 0.1, 1000.0

def player_policy(S, log):
    p, tg = S["ents"]["player"], S["ents"]["TDTFB-1"]
    if p.get("strike") or p["absorbed"] > p["H"]: return
    dx, dy = tg["pos"][0] - p["pos"][0], tg["pos"][1] - p["pos"][1]
    dist = math.hypot(dx, dy); n = unit((dx, dy))
    closing = (p["vel"][0] - tg["vel"][0]) * n[0] + (p["vel"][1] - tg["vel"][1]) * n[1]
    E = p["store"]; mr = p["m"] - LIMB_M
    u = math.sqrt(2 * E / (LIMB_M * mr / p["m"])); T = 2 * REACH["punch"][0] / u
    closing_after = closing - LIMB_M / p["m"] * u  # own body recoils when the fist is thrown
    if dist - closing_after * T <= REACH["punch"][1] + 0.225 - 0.05:  # 5 cm safety margin
        act(S, "player", ("strike", "TDTFB-1", E, "punch"))
        log.append(f"t={S['t']:.3f}: player PUNCHES TDTFB-1 with {E:.0f} J (lands in {T*1000:.0f} ms; distance {dist:.2f} m)")
    else:
        act(S, "player", ("step", n, STEP_E))
        log.append(f"t={S['t']:.3f}: player steps toward TDTFB-1 ({STEP_E:.0f} J, dir {n[0]:+.2f},{n[1]:+.2f}; distance {dist:.2f} m)")

def main():
    log = []
    if sys.argv[1] == "init":
        S = new_state(); open(LF, "w").close()
    else:
        S = json.load(open(SF))
    # apply TDTFB actions decided at this (TDTFB) poll
    if len(sys.argv) > 2:
        for name, a in json.loads(sys.argv[2]).items():
            if a[0] == "continue": log.append(f"t={S['t']:.3f}: {name} continues {S['ents'][name]['action']}"); continue
            act(S, name, tuple(a)); log.append(f"t={S['t']:.3f}: {name} action {a}")
    # player polls at this instant and at t + 0.05, then stop at next TDTFB poll
    t0 = S["t"]
    player_policy(S, log)
    advance(S, t0 + TR_P, log); player_policy(S, log)
    advance(S, t0 + TR_D, log)
    json.dump(S, open(SF, "w"), indent=1)
    with open(LF, "a") as f: f.write("\n".join(log) + "\n" + summary(S) + "\n\n")
    print("\n".join(log)); print(summary(S))

if __name__ == "__main__":
    main()
