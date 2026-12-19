"""Print the per-TDTFB decision prompt for the current state."""
import json, math, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
S = json.load(open(os.path.join(HERE, "state_v2.json")))
me = sys.argv[1]
RULES = """RULES (apply to everyone)
- Entities: mass 85 kg, body radius ~0.225 m. Power P refills an energy store continuously up to a cap; every action is paid from the store. Binding energy H: absorbed impact energy above H defeats an entity. Each entity polls once per reaction time t_r and may then choose ONE action (it replaces the current one); no queued actions. Simultaneous polls decide without seeing each other's choices. Unlimited real time to decide.
- Step: constant force F = E_s/0.8 m along a chosen direction until the work done reaches E_s (drawn from the store as it is done). From rest 200 J covers 0.8 m in 0.74 s ending at 2.17 m/s. No friction: you keep your velocity until you spend energy again; slowing or turning costs energy (push against your motion).
- Strikes: limb 4 kg released from rest; contact speed v = sqrt(2E/4); lands after T = 2D/v (D = 0.7 m punch, 1.0 m kick). Hits if at landing the target's centre is within 1.025 m (punch) / 1.225 m (kick) of yours. Energy paid at release. Damage to target ≈ 0.9 × ½·(4M/(4+M))·v_rel² where v_rel = limb speed + closing speed of the bodies; knockback small. E.g. 300 J punch lands in 0.11 s, kick 0.16 s.
- Bodies colliding (centres closer than 0.45 m): bouncy-ish collision (e = 0.2); the energy lost is split as damage to both.
- You see positions and velocities of everyone, not their stores or stats."""
def fmt(n, e):
    sp = math.hypot(*e["vel"])
    return f"{n}: pos ({e['pos'][0]:+.2f}, {e['pos'][1]:+.2f}) m, velocity ({e['vel'][0]:+.2f}, {e['vel'][1]:+.2f}) m/s (speed {sp:.2f})"
E = S["ents"][me]
others = "\n".join("- " + fmt(n, e) for n, e in S["ents"].items() if n != me)
print(f"""You are {me}, one of three identical combatants (TDTFB-1, -2, -3) in a physics-based, turn-structured combat simulation against a single opponent (the player). Play the character and decide this turn. Do not use any tools; just reply. You cannot coordinate with the other TDTFBs except by observing them.

{RULES}

YOUR STATS: P = 600 W, cap 300 J, H = 1500 J, t_r = 0.1 s.
YOUR STATE at t = {S['t']:.2f} s: {fmt(me, E)}; store {E['store']:.0f} J; damage absorbed {E['absorbed']:.0f}/1500 J; current action {E['action']} (work done so far {E['work']:.0f} J){' ; a strike of yours is in flight' if E.get('strike') else ''}.
WHAT YOU SEE:
{others}
Your next poll is at t = {S['t']+0.1:.2f} s.

Reply with one or two sentences of rationale, then a final line that is ONLY a JSON array, one of:
["continue"]  (keep your current action)
["idle"]  (stop spending energy; coast)
["step", [dx, dy], E_s]  (direction vector and energy in J)
["strike", "player", E, "punch"]  or  ["strike", "player", E, "kick"]""")
