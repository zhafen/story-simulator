HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); : "${SP:?set SP to the scratchpad directory}"; export SP
cd "$HERE/../.."
service postgresql status | grep -q online || { service postgresql start >/dev/null; sleep 2; }
curl -s --noproxy '*' -m 5 -X POST -d '{}' http://127.0.0.1:8799 -o /dev/null && exit 0
rm -f $SP/server.log; setsid nohup uv run --no-sync python $HERE/server.py > $SP/server.log 2>&1 < /dev/null &
for i in $(seq 80); do grep -q ^ready $SP/server.log 2>/dev/null && exit 0; sleep 1; done; echo "driver failed"; exit 1
