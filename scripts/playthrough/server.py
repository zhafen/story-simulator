import asyncio, contextlib, fcntl, gzip, json, os, sys, traceback
from http.server import BaseHTTPRequestHandler, HTTPServer
from story_simulator import config, core, debug_log, keyed_subagent, quiet
from story_simulator.live_status import Watcher
import which
class S: pass
SAVE,PORT=sys.argv[1:] or (which.SAVE,which.PORT)
s=S(); loop=asyncio.new_event_loop()
SP=os.environ.get("SP"); GODS="session" if os.environ.get("GODS")=="session" else config.character_model()
watch=Watcher((which.files(SAVE) if SP else "/dev/null")+"status.json",SAVE,loop,GODS)
if SP: watch.start()  # before the world opens, which is slow: scripts/playthrough/status.py shows it
with watch.during("opening the world"): core.start_world(s,SAVE)
core.character.configure(s,["owzek","anhes","dolris","instes"] if SAVE=="data/allsides" else [],None)  # elsewhere `played_by` rows alone say who
async def ask_agent(prompt,session,origin,who):
    """GODS=session: the choice is put to the session's own agent playing `who`, who answers through god.sh."""
    debug_log.Span.current().note(answerer="session agent")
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
answer_as=ask_agent if GODS=="session" else keyed_subagent._answer_as_character
async def answer_on_record(prompt,session,origin,who):
    """Ask `who` as before, noting who is meant to answer ($SP/gods, which outlives this server) and keeping the prompt in $SP, which the log only has a hash of."""
    if SP:
        try:
            with open(SP+"/gods") as f: meant=f.read().strip()
        except OSError: meant=""
        debug_log.Span.current().note(expected=GODS if not meant else "session" if meant=="session" else config.character_model())
        kept=which.files(SAVE)+"prompts"; os.makedirs(kept,exist_ok=True)
        with gzip.open(f"{kept}/{debug_log.fingerprint(prompt)}.txt.gz","wt") as f: f.write(prompt)
    return await answer_as(prompt,session,origin,who)
keyed_subagent._answer_as_character=answer_on_record
def described(q):
    """What a request asks of the server, in a few words with none of its text."""
    return " and ".join(w for w in [q.get("call") and f"call {q['call']}",q.get("yaml") and "write the host's rows",
        q.get("advance") and (f"take the answer for {q['token']}" if q.get("token") else "advance")] if w)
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
            with (watch.during(described(q)) if q else contextlib.nullcontext()),(files() if q else contextlib.nullcontext()):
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
