HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); : "${SP:?set SP to the scratchpad directory}"; export SP
# Runs by itself after every world step: save the world to git, rebuild the viewer. Log: after.log
exec 9>$SP/after.lock; flock -n 9 || exit 0
cd "$HERE/../.."
if [ -n "$(git status --porcelain data/illacc)" ]; then
  { echo "World step"; cat $SP/F; } > $SP/m_after
  # The server holds save.lock while it plays and exports, so what is committed is always one whole export.
  flock $SP/save.lock sh -c 'git add data/illacc && git commit -qF $SP/m_after -- data/illacc' && git push -q origin "$(git branch --show-current)"
fi
bash $HERE/view.sh; python3 $HERE/leak.py $SP/viewer.html; date -u +"%T done"
