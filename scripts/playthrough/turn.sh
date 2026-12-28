HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); : "${SP:?set SP to the scratchpad directory}"; export SP
eval "$(python3 $HERE/which.py)"; : "${OUR:?}"  # the save, its port and where its files go
# turn.sh OUT ; reads commands on stdin, runs them, marks END
bash $HERE/up.sh && { cat $HERE/head.sh; cat; } | HERE=$HERE SP=$SP bash -s > $1 2>&1; echo END >> $1
(bash $HERE/after.sh >> ${OUR}after.log 2>&1 &)
