"""call.py method '{json kwargs}'"""
import sys,json,urllib.request
o=urllib.request.build_opener(urllib.request.ProxyHandler({}))
print(o.open("http://127.0.0.1:8799",json.dumps({"call":sys.argv[1],"kw":json.loads(sys.argv[2])}).encode(),timeout=280).read().decode())
