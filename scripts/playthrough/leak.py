"""leak.py PAGE.html [SAVE]: what a page made for the player holds that it shouldn't. Given the SAVE, PAGE is a turn record.

Components
----------
- how: How is a page checked for secrets before the player gets the link?
- how_parent: playthrough.turn_record
"""
import re,json,gzip,base64,sys
def viewer(s):
    """The counts of a World Viewer page's hidden kinds of rows."""
    d=json.loads(re.search(r"const D=(.*?);\nconst \$",s,re.S)[1])
    log=json.loads(gzip.decompress(base64.b64decode(d["log"])))
    w=[r for r in log if r[1].startswith("speech") and r[3].get("type")=="whisper"]
    print("rows",len(log),"pending",sum(r[1].startswith("pending_resolution") for r in log),"whispers",len(w),"not player's",sum(r[0]!="player" and "player" not in str(r[3].get("heard_by")).split() for r in w),"thoughts",sum(r[0]!="player" and (r[1].startswith("thought") or r[1].startswith("memory") and r[2] is not None) for r in log+[k for s in (d["debug"] or {}).get("steps",[]) for k in s.get("kept",[])]),"enemy notes",sum(r[0].startswith("enemy_") and "_check_in_" in r[0] and r[1].startswith("outcome") for r in log),"page text",s.count("pending_resolution")-json.dumps(d["debug"]).count("pending_resolution"))
def secrets(history):
    """Every sentence of others' choices, outcomes and lines that the player didn't hear, read straight from the save rather than from the page's own rules.

    Components
    ----------
    - how: How are the words that must not show gathered?
    """
    said=lambda r:isinstance(r.get("speech"),dict) and str(r["speech"].get("text"))
    known=" ".join(t for a,rs in history.items() for r in rs if (t:=said(r)) and (a=="player" or "player" in str(r["speech"].get("heard_by")).split()))
    known+=" ".join(json.loads(r["pending_resolution"].get("answers") or "[]")[0] for a,rs in history.items() if a.startswith("player_check_in_") for r in rs if isinstance(r.get("pending_resolution"),dict) and len(r["pending_resolution"].get("answers") or "")>2)
    texts=[]
    for a,rs in history.items():
        if a.startswith("player"): continue
        for r in rs:
            if t:=said(r): texts.append(t)
            if isinstance(r.get("pending_resolution"),dict): texts+=json.loads(r["pending_resolution"].get("answers") or "[]")[:1]
            if isinstance(r.get("thought"),dict): texts.append(str(r["thought"].get("text")))
            if isinstance(r.get("memory"),dict) and r["memory"].get("time") is not None: texts.append(str(r["memory"].get("content")))
            if isinstance(r.get("outcome"),dict): texts.append(str(r["outcome"].get("value")))
    parts={p.strip(' "“”') for t in texts for p in re.split(r'(?<=[.!?])\s+|\n+|["“”]',t)}
    return {p for p in parts if len(p)>=20 and p not in known}
def turns(s,save):
    """The hidden sentences found in a turn record, and any prompt."""
    import yaml
    from pathlib import Path
    data=re.search(r"const D=(.*?);\nconst \$",s,re.S)[1]; d=json.loads(data)
    history={}
    for f in Path(save,"world_history").glob("*.yaml"):
        for a,rs in yaml.load(f.read_text(),Loader=yaml.CSafeLoader).items(): history[a]=[r for r in rs if isinstance(r,dict)]
    page=json.dumps(d,ensure_ascii=False); hidden=secrets(history)
    found=[p for p in hidden if json.dumps(p,ensure_ascii=False)[1:-1] in page]+["a prompt"]*("Stay in character" in page)+["the host's build"]*bool(d["host"])
    print("turns",len(d["turns"]),"hidden sentences checked",len(hidden),"LEAKED" if found else "leaked",len(found)); return found
if __name__=="__main__":
    page=open(sys.argv[1]).read()
    if len(sys.argv)>2: sys.exit(bool(turns(page,sys.argv[2])))
    viewer(page)
