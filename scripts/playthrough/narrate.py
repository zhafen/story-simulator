"""narrate.py TIME < text: record a passage told to the player, for the viewer's Story tab. Refused with nothing to tell."""
import os,subprocess,sys,tempfile
import yaml
text=sys.stdin.read().strip(); assert text,"nothing to tell"
with tempfile.NamedTemporaryFile("w",suffix=".yaml") as f:
    yaml.safe_dump({"world_soul":[{"narration":{"time":float(sys.argv[1]),"text":text}}]},f,allow_unicode=True,width=10**6); f.flush()
    sys.exit(subprocess.run([sys.executable,__file__.rsplit("/",1)[0]+"/c.py","-","none",f.name]).returncode)
