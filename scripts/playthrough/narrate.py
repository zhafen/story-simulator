"""narrate.py TIME < text: record a passage told to the player, for the viewer's Story tab; for a time already told, an edit of it."""
import os,subprocess,sys,tempfile
import yaml
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import which
text,t=sys.stdin.read().strip(),round(float(sys.argv[1]),4); assert text,"nothing to tell"
save=yaml.load(open(f"{os.path.dirname(os.path.abspath(__file__))}/../../{which.SAVE}/world_history/session.yaml"),Loader=yaml.CSafeLoader)
told=[c["narration"] for c in save.get("world_soul",[]) if isinstance(c,dict) and "narration" in c and abs(float(c["narration"]["time"])-t)<1e-3]
row={"time":float(told[0]["time"]) if told else t,"text":text,**({"revision":1+max(int(n.get("revision") or 0) for n in told)} if told else {})}
with tempfile.NamedTemporaryFile("w",suffix=".yaml") as f:
    yaml.safe_dump({"world_soul":[{"narration":row}]},f,allow_unicode=True,width=10**6); f.flush()
    print("edit" if told else "new passage",row["time"],row.get("revision",""))
    sys.exit(subprocess.run([sys.executable,os.path.dirname(os.path.abspath(__file__))+"/c.py","-","none",f.name]).returncode)
