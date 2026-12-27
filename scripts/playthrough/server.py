import asyncio, json, traceback
from http.server import BaseHTTPRequestHandler, HTTPServer
from story_simulator import core
class S: pass
s=S(); core.start_world(s,"data/illacc"); loop=asyncio.new_event_loop()
core.character.configure(s,["owzek","anhes","dolris","instes"],None)
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        q=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        try:
            o=""
            if q.get("call"): o+=str(getattr(core.registrar_sessions,q["call"])(s,**q.get("kw",{})))+"\n"
            if q.get("yaml"): o+="UPDATE: "+str(core.registrar_sessions.update_registry(s,q["yaml"]))[:1500]+"\n"
            if q.get("advance"): o+=json.dumps(loop.run_until_complete(core.advance_simulation(s,q.get("token"),q.get("answer"))),indent=1,default=str).replace("\\n","\n")
        except Exception: o+=traceback.format_exc()
        self.send_response(200); self.end_headers(); self.wfile.write(o.encode())
    def log_message(self,*a): pass
print("ready",flush=True); HTTPServer(("127.0.0.1",8799),H).serve_forever()
