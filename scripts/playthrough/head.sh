# Sourced by every step script: `s2 TOKEN ANSWER [FILE.yaml]` answers one step and prints what comes next.
cd "$SP"
s2() { a=$(date +%s); out=$(python3 "$HERE/c.py" "$@" 2>&1); echo "took $(($(date +%s)-a))"; echo "$out" | grep -E '"event"|"step"|UPDATE|Error|REFUSED'; echo "$out" | sed -n '/own choice for this/,$p' | sed 's/.*own choice for this/CHOICE/'; }
