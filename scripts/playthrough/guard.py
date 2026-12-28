"""Refuse hand-timed check-ins, and a second planned check-in for someone who already has one."""
import re,sys,yaml
import which
W=__file__.rsplit('/',1)[0]+'/../../'+which.SAVE+'/world/session.yaml'
def merged(rows):
    g={}
    for c in rows:
        if isinstance(c,dict): g.update(c)
    return g
def check(text,world=None):
    y=yaml.safe_load(text) or {}
    new={k:merged(v) for k,v in y.items() if re.fullmatch(r'.+_check_in_\d+',k)}
    for k,g in new.items():
        if 'event' in g: sys.exit(f'REFUSED: {k} is timed by hand; describe the check-in the game queued, or leave its time out')
    if world is None: world=yaml.load(open(W),Loader=yaml.CSafeLoader)
    who=lambda k:k.rsplit('_check_in_',1)[0]; done=lambda g:g.get('event_state',{}).get('value') not in (None,'planned')
    for k,g in new.items():
        if k in world or done(g): continue
        for q,v in world.items():
            if re.fullmatch(r'.+_check_in_\d+',q) and who(q)==who(k) and not done(merged(v)) and not done(new.get(q,{})):
                sys.exit(f'REFUSED: {who(k)} already has {q} queued; describe that one')
