HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); : "${SP:?set SP to the scratchpad directory}"; export SP
eval "$(python3 $HERE/which.py)"; : "${OUR:?}"  # the save, its port and where its files go
cd "$HERE/../.."
export GODS=${GODS:-$(cat $SP/gods 2>/dev/null)}  # kept in a file, so a server started again after a restart doesn't fall back to DeepSeek unseen
# The server starts Postgres when it is down (and sets a fresh container's password, so don't start it here).
curl -s --noproxy '*' -m 5 -X POST -d '{}' http://127.0.0.1:$STORY_PORT -o /dev/null && exit 0
rm -f ${OUR}server.log; setsid nohup uv run --no-sync python $HERE/server.py > ${OUR}server.log 2>&1 < /dev/null &
for i in $(seq 100); do grep -q ^ready ${OUR}server.log 2>/dev/null && exit 0; sleep 1; done; echo "driver failed"; exit 1
