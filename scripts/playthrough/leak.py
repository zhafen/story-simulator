import re,json,gzip,base64,sys
s=open(sys.argv[1]).read(); d=json.loads(re.search(r"const D=(.*?);\nconst \$",s,re.S)[1])
log=json.loads(gzip.decompress(base64.b64decode(d["log"])))
w=[r for r in log if r[1].startswith("speech") and r[3].get("type")=="whisper"]
print("rows",len(log),"pending",sum(r[1].startswith("pending_resolution") for r in log),"whispers",len(w),"not player's",sum(r[0]!="player" and "player" not in str(r[3].get("heard_by")).split() for r in w),"enemy notes",sum(r[0].startswith("enemy_") and "_check_in_" in r[0] and r[1].startswith("outcome") for r in log),"page text",s.count("pending_resolution")-json.dumps(d["debug"]).count("pending_resolution"))
