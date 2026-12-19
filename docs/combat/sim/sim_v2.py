"""Minimal 2-D simulator for the v2 1-vs-3 encounter (rules.md, v2 working assumptions).

Entities hold position, velocity, energy store (refills at P, capped), absorbed damage
and one current action:
  ("idle",)
  ("step", (dx, dy), E_s): constant force F = E_s / 0.8 m along the unit direction,
      applied until the work done reaches E_s (work is drawn from the store as it is
      done; force stops if the store is empty). A new action replaces the old one.
  ("strike", target, E, kind): limb (4 kg) released at the decision time; lands after
      T = 2D/v (v = sqrt(2E/4), D = 0.7 punch / 1.0 kick) if the target's centre is then
      within reach + 0.225 m body radius (punch 1.025 m, kick 1.225 m). Energy is paid
      at release: E becomes relative KE between fist (4 kg) and the rest of the body,
      so the body recoils as the fist is thrown. At landing the fist (ground velocity
      fixed since release) collides with the target, e = 0.2: damage = energy lost
      = ½·μ·v_rel²·(1−e²), μ = 4M/(4+M); the fist then merges back into the attacker
      (energy lost there is absorbed by the attacker's arm, no damage). Momentum is
      conserved throughout.
Steps: pushing against current motion (braking/turning) costs energy too (|F·v|).
Body–body contact (centres < 0.45 m, approaching): 1-D collision along the line of
centres with e = 0.2; the dissipated energy is split equally as damage to both.
"""
import json, math, sys

DT, STEP_L, LIMB_M, E_REST, R_BODY = 0.001, 0.8, 4.0, 0.2, 0.225
REACH = {"punch": (0.7, 0.8), "kick": (1.0, 1.0)}  # (limb travel D, reach from centre)

def unit(v):
    n = math.hypot(*v); return (v[0] / n, v[1] / n) if n else (0.0, 0.0)

def advance(S, t_end, log):
    E = S["ents"]
    while S["t"] < t_end - 1e-9:
        dt = min(DT, t_end - S["t"])
        for e in E.values():
            if e["absorbed"] > e["H"]: e["action"] = ["idle"]; continue
            a = e["action"]
            if a[0] == "step" and e["store"] > 0 and e["work"] < a[2]:
                F = a[2] / STEP_L; d = unit(a[1])
                vd = e["vel"][0] * d[0] + e["vel"][1] * d[1]
                ax_, ay_ = F / e["m"] * d[0], F / e["m"] * d[1]
                w = abs(F * (vd + .5 * F / e["m"] * dt) * dt)  # pushing against motion (braking/turning) also costs
                w = min(w, e["store"], a[2] - e["work"])
                e["store"] -= w; e["work"] += w
                e["vel"] = [e["vel"][0] + ax_ * dt, e["vel"][1] + ay_ * dt]
            e["pos"] = [e["pos"][0] + e["vel"][0] * dt, e["pos"][1] + e["vel"][1] * dt]
            e["store"] = min(e["cap"], e["store"] + e["P"] * dt)
        S["t"] += dt
        # pending strikes
        for name, e in E.items():
            st = e.get("strike")
            if st and S["t"] >= st["land"] - 1e-9:
                tg = E[st["target"]]; D, reach = REACH[st["kind"]]
                dx, dy = tg["pos"][0] - e["pos"][0], tg["pos"][1] - e["pos"][1]
                dist = math.hypot(dx, dy); n = unit((dx, dy))
                closing = (e["vel"][0] - tg["vel"][0]) * n[0] + (e["vel"][1] - tg["vel"][1]) * n[1]
                if dist <= reach + R_BODY:
                    vf = st["vf"]  # fist ground velocity (fixed since release)
                    vrel = (vf[0] - tg["vel"][0]) * n[0] + (vf[1] - tg["vel"][1]) * n[1]
                    mu = LIMB_M * tg["m"] / (LIMB_M + tg["m"])
                    dmg = .5 * mu * vrel ** 2 * (1 - E_REST ** 2) if vrel > 0 else 0.0
                    J = (1 + E_REST) * mu * max(vrel, 0.0)
                    tg["absorbed"] += dmg; tg["vel"] = [tg["vel"][0] + J / tg["m"] * n[0], tg["vel"][1] + J / tg["m"] * n[1]]
                    vf2 = [vf[0] - J / LIMB_M * n[0], vf[1] - J / LIMB_M * n[1]]
                    mr = e["m"] - LIMB_M  # arm stops the fist relative to the body (absorbed by attacker, no damage)
                    vm = [(mr * e["vel"][k] + LIMB_M * vf2[k]) / e["m"] for k in (0, 1)]
                    arm = .5 * (mr * (e["vel"][0]**2 + e["vel"][1]**2) + LIMB_M * (vf2[0]**2 + vf2[1]**2)) - .5 * e["m"] * (vm[0]**2 + vm[1]**2)
                    e["vel"] = vm
                    log.append(f"t={S['t']:.3f}: {name} {st['kind']} HITS {st['target']} ({st['E']:.0f} J, v_rel {vrel:.1f} m/s): "
                               f"damage {dmg:.0f} J (= collision energy loss, e=0.2), impulse {J:.0f} N·s, target Δv +{J/tg['m']:.2f} m/s, "
                               f"{arm:.0f} J absorbed by attacker's arm; {name} now {math.hypot(*vm):.2f} m/s; "
                               f"{st['target']} absorbed {tg['absorbed']:.0f}/{tg['H']:.0f} J")
                else:
                    mr = e["m"] - LIMB_M; vf = st["vf"]
                    e["vel"] = [(mr * e["vel"][k] + LIMB_M * vf[k]) / e["m"] for k in (0, 1)]  # fist returns, momentum back to body
                    log.append(f"t={S['t']:.3f}: {name} {st['kind']} MISSES {st['target']} (distance {dist:.2f} m)")
                e["strike"] = None
        # body contacts
        names = list(E)
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a, b = E[names[i]], E[names[j]]
                dx, dy = b["pos"][0] - a["pos"][0], b["pos"][1] - a["pos"][1]
                dist = math.hypot(dx, dy)
                if dist < 2 * R_BODY:
                    n = unit((dx, dy)); vn = (a["vel"][0] - b["vel"][0]) * n[0] + (a["vel"][1] - b["vel"][1]) * n[1]
                    if vn > 0:
                        mu = a["m"] * b["m"] / (a["m"] + b["m"]); diss = .5 * mu * vn ** 2 * (1 - E_REST ** 2)
                        J = (1 + E_REST) * mu * vn
                        a["vel"] = [a["vel"][0] - J / a["m"] * n[0], a["vel"][1] - J / a["m"] * n[1]]
                        b["vel"] = [b["vel"][0] + J / b["m"] * n[0], b["vel"][1] + J / b["m"] * n[1]]
                        a["absorbed"] += diss / 2; b["absorbed"] += diss / 2
                        log.append(f"t={S['t']:.3f}: BODY COLLISION {names[i]}–{names[j]} at {vn:.1f} m/s: "
                                   f"{diss:.0f} J dissipated ({diss/2:.0f} J to each)")

def act(S, name, action):
    e = S["ents"][name]
    if action[0] == "strike":
        _, target, E_, kind = action
        E_ = min(E_, e["store"]); e["store"] -= E_
        tg = S["ents"][target]
        d = unit((tg["pos"][0] - e["pos"][0], tg["pos"][1] - e["pos"][1]))
        mr = e["m"] - LIMB_M; mu_fb = LIMB_M * mr / e["m"]
        u = math.sqrt(2 * E_ / mu_fb)  # fist speed relative to the body
        vf = [e["vel"][k] + mr / e["m"] * u * d[k] for k in (0, 1)]
        e["vel"] = [e["vel"][k] - LIMB_M / e["m"] * u * d[k] for k in (0, 1)]  # body recoils as the fist is thrown
        D = REACH[kind][0]
        e["strike"] = dict(target=target, E=E_, kind=kind, v=u, vf=vf, land=S["t"] + 2 * D / u)
        e["action"] = ["idle"]
    else:
        e["action"] = list(action); e["work"] = 0.0

def summary(S):
    rows = [f"t = {S['t']:.3f} s"]
    for n, e in S["ents"].items():
        sp = math.hypot(*e["vel"])
        rows.append(f"  {n:8s} pos ({e['pos'][0]:+.2f}, {e['pos'][1]:+.2f})  vel ({e['vel'][0]:+.2f}, {e['vel'][1]:+.2f}) |v| {sp:.2f}  "
                    f"KE {.5*e['m']*sp*sp:.0f} J  store {e['store']:.0f}/{e['cap']:.0f}  absorbed {e['absorbed']:.0f}/{e['H']:.0f}  "
                    f"action {e['action']}{'  strike pending' if e.get('strike') else ''}")
    return "\n".join(rows)

def new_state():
    ent = lambda pos, P, cap, H: dict(pos=list(pos), vel=[0.0, 0.0], m=85.0, P=P, cap=cap, store=cap, H=H,
                                      absorbed=0.0, action=["idle"], work=0.0, strike=None)
    return dict(t=0.0, ents={"player": ent((0, 0), 6000, 3000, 15000), "TDTFB-1": ent((3.0, 0), 600, 300, 1500),
                             "TDTFB-2": ent((2.30, 1.93), 600, 300, 1500), "TDTFB-3": ent((2.30, -1.93), 600, 300, 1500)})
