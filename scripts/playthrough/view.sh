HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); : "${SP:?set SP to the scratchpad directory}"; export SP
eval "$(python3 $HERE/which.py)"; : "${OUR:?}"  # the save, its port and where its files go
cd "$HERE/../.."; A=apps/world_viewer/art; ARGS=
[ $STORY_SAVE != data/allsides ] || { ARGS="--towers $SP/commons/tower.html --art relere_commons=$A/commons.png@24,48"
for p in owzek_counting_house anhes_room dolris_room instes_room; do ARGS="$ARGS --art $p=$A/$p.png@24,48"; done; }
uv run --no-sync python scripts/build_world_viewer.py $STORY_SAVE ${OUR}viewer.html $ARGS 2>&1 | tail -1
