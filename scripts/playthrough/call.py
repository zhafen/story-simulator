"""call.py method '{json kwargs}'"""
import sys,json,urllib.request
sys.path.insert(0,__file__.rsplit('/',1)[0])
import which
o=urllib.request.build_opener(urllib.request.ProxyHandler({}))
print(o.open("http://127.0.0.1:"+which.PORT,json.dumps({"call":sys.argv[1],"kw":json.loads(sys.argv[2])}).encode(),timeout=280).read().decode())
