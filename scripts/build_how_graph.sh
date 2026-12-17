#!/usr/bin/env bash
# Build the joined how graph of emc2p, iacs and story-simulator. Expects the
# three repos as sibling checkouts; uses emc2p's own env (and current code).
# Usage: scripts/build_how_graph.sh [OUT]                (OUT.html: viewer; OUT.json: the tree. Default how_graph.html)
#        scripts/build_how_graph.sh --audit              (check the how rules and that every tracked line has a place; exits 1 on a gap)
#        scripts/build_how_graph.sh --at WHEN OUT.json   (the graph as it was at WHEN on each repo's origin/main)
#        scripts/build_how_graph.sh --changes [OUT]      (the default change view: each repo's origin/main overlaid on the checkouts now)
#        scripts/build_how_graph.sh --since WHEN [OUT]   (what changed since WHEN: the graph then overlaid on the checkouts now)
# WHEN is "main" (each repo's origin/main) or anything `git rev-list --before`
# takes, e.g. "2026-12-12 23:20" or "3 days ago".
set -euo pipefail
base=$(cd "$(dirname "$0")/../.." && pwd)
for r in emc2p iacs story-simulator; do
  [[ -d $base/$r ]] || { echo "missing sibling checkout: $r" >&2; exit 1; }
done
apps=$base/emc2p/apps/entity_graph

# build CHECKOUTS_DIR SCRIPT [ARGS...]: run SCRIPT over the load list, relative to CHECKOUTS_DIR.
build() {
  local dir=$1; shift
  (cd "$dir" && uv run --project "$base/emc2p" python "$@" \
    story_sim_mission,iacs_mission,emc2p_mission \
    emc2p/docs/how_graph py:emc2p/emc2p py:emc2p/apps py:emc2p/scripts py:emc2p/tests \
    iacs/docs/how_graph iacs/docs/how_graph_joins iacs/iacs/builtins/components.yaml \
    py:iacs/iacs py:iacs/scripts py:iacs/tests py:iacs/docs iacs/app.py \
    story-simulator/docs/how_graph story-simulator/docs/how_graph_joins \
    story-simulator/manifest/builtins.yaml story-simulator/story_simulator \
    py:story-simulator/tests py:story-simulator/scripts)
}

# build_at WHEN OUT.json: check each repo out as of WHEN into a scratch dir and build there.
build_at() {
  local when=$1 out=$2 tmp
  tmp=$(mktemp -d)
  for r in emc2p iacs story-simulator; do
    git -C "$base/$r" fetch -q origin main
    local c
    if [[ $when == main ]]; then
      c=$(git -C "$base/$r" rev-parse origin/main)
    else
      c=$(git -C "$base/$r" rev-list -1 --before="$when" origin/main)
    fi
    [[ -n $c ]] || { echo "$r has no commit before $when" >&2; exit 1; }
    git -C "$base/$r" worktree add -q --detach "$tmp/$r" "$c"
  done
  build "$tmp" "$apps/build_how_tree.py" "$out" || true
  for r in emc2p iacs story-simulator; do git -C "$base/$r" worktree remove --force "$tmp/$r"; done
  rm -rf "$tmp"
  [[ -s $out ]] || { echo "build at $when failed" >&2; exit 1; }
}

case ${1:-} in
  --audit)
    build "$base" "$apps/audit_how.py" --repo emc2p --repo iacs --repo story-simulator ;;
  --at)
    build_at "$2" "$(realpath -m "$3")" ;;
  --since|--changes)
    if [[ $1 == --changes ]]; then when=main; out=${2:-}; else when=$2; out=${3:-}; fi
    out=$(realpath -m "${out:-how_graph_changes.html}")
    tmp=$(mktemp -d)
    build_at "$when" "$tmp/old.json"
    build "$base" "$apps/build_how_tree.py" "$tmp/new.json"
    uv run --project "$base/emc2p" python "$apps/diff_trees.py" "$out" "$tmp/old.json" "$tmp/new.json" "How graph changes since $when" \
      --repo "$base/emc2p" --repo "$base/iacs" --repo "$base/story-simulator"
    rm -rf "$tmp" ;;
  *)
    build "$base" "$apps/build_how_tree.py" "$(realpath -m "${1:-how_graph.html}")" ;;
esac
