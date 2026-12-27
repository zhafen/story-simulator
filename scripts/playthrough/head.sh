# Sourced by every step script: `s2 TOKEN ANSWER [FILE.yaml|- [NEXT ANSWER...]]` answers a step, and the event's next ones in the same go,
# and prints what comes next. SETTLED lines are quiet turns played by rule: what somebody did there is for the host, not the player.
cd "$SP"
s2() { a=$(date +%s); out=$(python3 "$HERE/c.py" "$@" 2>&1); echo "took $(($(date +%s)-a))"; echo "$out" | grep -E '^SETTLED|"event"|"step"|UPDATE|Error|REFUSED'; echo "$out" | sed -n '/own choice for this/,$p' | sed 's/.*own choice for this/CHOICE/'; }
