"""c.py token|- answer|- [yamlfile]"""
import sys,json,urllib.request
sys.path.insert(0,__file__.rsplit('/',1)[0])
t,a=sys.argv[1:3]; y=open(sys.argv[3]).read() if len(sys.argv)>3 else None
if y: import guard; guard.check(y)
q={"yaml":y,"advance":a!="none","token":None if t=="-" else t,"answer":None if a in("-","none") else a}
o=urllib.request.build_opener(urllib.request.ProxyHandler({}))
print(o.open("http://127.0.0.1:8799",json.dumps(q).encode(),timeout=280).read().decode())
