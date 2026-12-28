"""dedupe.py T OUT EXCEPT: close every god's planned check-ins but the latest per god; writes rows to OUT."""
import sys,yaml
t=float(sys.argv[1]); ex=set(sys.argv[3:])
d=yaml.load(open(__file__.rsplit('/',1)[0]+'/../../data/allsides/world/session.yaml'),Loader=yaml.CSafeLoader); G={}
for k,v in d.items():
    if '_check_in_' in k and not k.startswith('player'):
        g={}
        for c in v:
            if isinstance(c,dict): g.update(c)
        if g.get('event_state',{}).get('value')=='planned' and k not in ex: G.setdefault(k.split('_')[0],[]).append((int(k.split('_')[-1]),k,g['event']['start_time']+g['event']['duration']))
y={}
for w,l in G.items():
    l.sort(); print(w,l)
    for _,k,_ in l[:-1]: y[k]=[{'event_state':{'time':t,'value':'complete'}},{'outcome':{'progress':'complete','value':'Superseded: a later check-in asked for by the same god replaces this one, so nothing happens here.'}}]
yaml.safe_dump(y,open(sys.argv[2],'w'),sort_keys=False,width=10**6)
