"""c.py token|- answer|- [yamlfile|- [next answers...]]: one request; the rows, this answer and the ones that follow it.

Quiet turns after it are settled by rule (story_simulator/quiet.py) unless QUIET=0."""
import sys,json,os,urllib.request
sys.path.insert(0,__file__.rsplit('/',1)[0])
t,a=sys.argv[1:3]; y=open(sys.argv[3]).read() if len(sys.argv)>3 and sys.argv[3]!="-" else None
if y: import guard; guard.check(y)
q={"yaml":y,"advance":a!="none","token":None if t=="-" else t,"answer":None if a in("-","none") else a,"then":sys.argv[4:],"quiet":os.environ.get("QUIET")!="0"}
o=urllib.request.build_opener(urllib.request.ProxyHandler({}))
print(o.open("http://127.0.0.1:"+os.environ.get("STORY_PORT","8799"),json.dumps(q).encode(),timeout=280).read().decode())
