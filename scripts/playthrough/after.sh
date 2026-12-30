HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); : "${SP:?set SP to the scratchpad directory}"; export SP
eval "$(python3 $HERE/which.py)"; : "${OUR:?}"  # the save, its port and where its files go
# Runs by itself after every world step: save the world to git, rebuild the viewer. Log: after.log
exec 9>${OUR}after.lock; flock -n 9 || exit 0
at() { echo "$$ $(date +%s) $1" > ${OUR}after.stage; }; trap 'at done' EXIT  # for status.py
at "saving the world to git"
cd "$HERE/../.."
if [ -n "$(git status --porcelain $STORY_SAVE)" ]; then
  { echo "World step"; cat $SP/F; } > ${OUR}m_after
  # The server holds save.lock while it plays and exports, so what is committed is always one whole export.
  # git.lock: two saves are never committed at the same moment.
  flock ${OUR}save.lock flock $SP/git.lock sh -c 'git add $STORY_SAVE && git commit -qF ${OUR}m_after -- $STORY_SAVE' && git push -q origin "$(git branch --show-current)"
fi
at "rebuilding the viewer"; bash $HERE/view.sh; at "rebuilding the turn record"
uv run --no-sync python $HERE/turn_record.py ${OUR}turns.html && python3 $HERE/leak.py ${OUR}turns.html $STORY_SAVE
python3 $HERE/leak.py ${OUR}viewer.html; date -u +"%T done"
