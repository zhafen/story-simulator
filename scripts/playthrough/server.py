import asyncio, contextlib, fcntl, json, os, sys, traceback
from http.server import BaseHTTPRequestHandler, HTTPServer
from story_simulator import core, keyed_subagent, quiet
import which
class S: pass
SAVE,PORT=sys.argv[1:] or (which.SAVE,which.PORT)
s=S(); core.start_world(s,SAVE); loop=asyncio.new_event_loop()
core.character.configure(s,["owzek","anhes","dolris","instes"] if SAVE=="data/allsides" else [],None)  # elsewhere `played_by` rows alone say who
async def ask_agent(prompt,session,origin,who):
    """GODS=session: the choice is put to the session's own agent playing `who`, who answers through god.sh."""
    a=os.path.join(os.environ["SP"],"ask",who); os.makedirs(os.path.dirname(a),exist_ok=True)
    if os.path.exists(a+".answer"): os.remove(a+".answer")
    with open(a+".new","w") as f: f.write(prompt)
    os.replace(a+".new",a+".prompt")
    for _ in range(1000):
        if os.path.exists(a+".answer"):
            with open(a+".answer") as f: return f.read().strip()
        await asyncio.sleep(.2)
    if os.path.exists(a+".prompt"): os.remove(a+".prompt")
    raise TimeoutError(f"{who}'s agent did not answer")
if os.environ.get("GODS")=="session": keyed_subagent._answer_as_character=ask_agent
@contextlib.contextmanager
def files():
    """The save's files are written once per request, at its end, and never while after.sh is committing them."""
    with open(which.files(SAVE)+"save.lock" if os.environ.get("SP") else os.devnull,"w") as f:
        if os.environ.get("SP"): fcntl.flock(f,fcntl.LOCK_EX)
        with core.registrar_sessions.one_export(): yield
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        q=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        o=""
        try:
            with files() if q else contextlib.nullcontext():
                if q.get("call"): o+=str(getattr(core.registrar_sessions,q["call"])(s,**q.get("kw",{})))+"\n"
                if q.get("yaml"): o+="UPDATE: "+str(core.registrar_sessions.update_registry(s,q["yaml"]))[:1500]+"\n"
                if q.get("advance"):
                    r=loop.run_until_complete(core.advance_simulation(s,q.get("token"),q.get("answer"),q.get("then")))
                    if q.get("quiet"):
                        r,told=loop.run_until_complete(quiet.play_on(s,r))
                        o+="".join(f"SETTLED (for the host only) {t}\n" for t in told)
                    o+=json.dumps(r,indent=1,default=str).replace("\\n","\n")
        except Exception: o+=traceback.format_exc()
        self.send_response(200); self.end_headers(); self.wfile.write(o.encode())
    def log_message(self,*a): pass
print("ready",flush=True); HTTPServer(("127.0.0.1",int(PORT)),H).serve_forever()
