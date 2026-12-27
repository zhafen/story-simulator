HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); : "${SP:?set SP to the scratchpad directory}"; export SP
# say.sh N ALIAS TIME "doing" "speech or empty" "plan answer"  -> yN.yaml, tN.sh, runs, prints oN
cd $SP
python3 - "$@" <<'P'
import sys,yaml,shlex,re
n,a,t,do,sp,plan=sys.argv[1:7]; t=float(t); who=a.split('_check_in_')[0]
v=f"World {t} s: {do}"+(f' Starts saying in the main thread (proximity text chat, 20 m): "{sp}" Everyone nearby gets it when the line is done.' if sp else ' Nothing is sent.')
y={a:[{'outcome':{'progress':'complete','value':v}},{'event_state':{'value':'complete'}}]}
if sp: y[who]=[{'speech':{'start_time':t,'text':sp,'heard_by':'player owzek anhes dolris instes','thread':'main','type':'chat'}}]
if len(sys.argv)>7:
    for k,r in yaml.safe_load(open(sys.argv[7])).items(): y.setdefault(k,[]).extend(r)
yaml.safe_dump(y,open(f'y{n}.yaml','w'),sort_keys=False,allow_unicode=True,width=10**6)
open(f't{n}.sh','w').write(f's2 {a} "resolved; rows written." y{n}.yaml\ns2 {a} {shlex.quote(plan)}\n')
P
rm -f o$1; (bash $HERE/turn.sh $SP/o$1 < t$1.sh) >/dev/null 2>&1 &
for i in $(seq 80); do grep -q ^END $SP/o$1 2>/dev/null && break; sleep 1; done; cut -c1-1500 $SP/o$1
