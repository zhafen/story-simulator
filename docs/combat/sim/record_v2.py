"""Replay the v2 decisions and record a 5 ms trajectory + events as JSON for the UI.
Usage: python record_v2.py > ../ui/v2_record.json"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from sim_v2 import advance, act, new_state
from run_v2 import player_policy
ROUNDS = [  # TDTFB decisions at t = 0, 0.1, 0.2, 0.3, 0.4 (from the agents)
    {"TDTFB-1": ["step", [-1, 0], 200], "TDTFB-2": ["step", [-0.767, -0.643], 200], "TDTFB-3": ["step", [-0.766, 0.643], 200]},
    {"TDTFB-1": ["continue"], "TDTFB-2": ["step", [-0.42, -0.91], 200], "TDTFB-3": ["step", [-0.42, 0.91], 250]},
    {"TDTFB-1": ["continue"], "TDTFB-2": ["continue"], "TDTFB-3": ["step", [0.15, 1.0], 200]},
    {"TDTFB-1": ["continue"], "TDTFB-2": ["continue"], "TDTFB-3": ["step", [0.0, 1.0], 300]},
    {"TDTFB-1": ["strike", "player", 300, "punch"], "TDTFB-2": ["step", [0.05, -1], 300], "TDTFB-3": ["step", [0.2, 1.0], 300]},
]
DT_REC = 0.005
S = new_state(); frames, events, log = [], [], []

def snap():
    frames.append({"t": round(S["t"], 4), "e": {n: [round(e["pos"][0], 4), round(e["pos"][1], 4), round(e["vel"][0], 3), round(e["vel"][1], 3),
                                                    round(e["store"], 1), round(e["absorbed"], 1)] for n, e in S["ents"].items()}})

def note_new_strikes(before):
    for n, e in S["ents"].items():
        st = e.get("strike")
        if st and not before.get(n):
            events.append({"t": round(S["t"], 4), "type": "release", "who": n, "target": st["target"], "kind": st["kind"],
                           "E": round(st["E"]), "land": round(st["land"], 4), "pos": [round(v, 4) for v in e["pos"]],
                           "vf": [round(v, 3) for v in st["vf"]]})

def run_to(t_end):
    nlog = len(log)
    while S["t"] < t_end - 1e-9:
        advance(S, min(t_end, round(S["t"] + DT_REC, 6)), log); snap()
    for line in log[nlog:]:
        t = float(line.split(":")[0][2:])
        kind = "hit" if " HITS " in line else "miss" if " MISSES " in line else "collision" if "COLLISION" in line else "note"
        events.append({"t": t, "type": kind, "text": line.split(": ", 1)[1]})

snap()
for k, r in enumerate(ROUNDS):
    t0 = k * 0.1
    for n, a in r.items():
        if a[0] != "continue":
            before = {m: S["ents"][m].get("strike") for m in S["ents"]}
            act(S, n, tuple(a)); note_new_strikes(before)
            events.append({"t": round(t0, 4), "type": "decision", "who": n, "text": f"{n}: {a[0]} {a[1:] if len(a) > 1 else ''}"})
    for tp in (t0, t0 + 0.05):
        run_to(tp)
        before = {m: S["ents"][m].get("strike") for m in S["ents"]}
        plog = len(log); player_policy(S, log); note_new_strikes(before)
        for line in log[plog:]:
            events.append({"t": round(tp, 4), "type": "decision", "who": "player", "text": line.split(": ", 1)[1]})
        del log[plog:]
    run_to(t0 + 0.1)
params = {n: {"label": n, "m": e["m"], "P": e["P"], "cap": e["cap"], "H": e["H"], "tr": 0.05 if n == "player" else 0.1,
              "radius": 0.225, "step_L": 0.8, "step_E": 1000 if n == "player" else 300} for n, e in S["ents"].items()}
print(json.dumps({"focus": "player", "dt": DT_REC, "limb_m": 4.0,
                  "strikes": {"punch": {"D": 0.7, "reach": 0.8}, "kick": {"D": 1.0, "reach": 1.0}},
                  "params": params, "frames": frames, "events": sorted(events, key=lambda x: x["t"])}, separators=(",", ":")))
