#!/usr/bin/env bash
# Build the joined how graph of emc2p, iacs and story-simulator. Expects the
# three repos as sibling checkouts; uses emc2p's own env (and current code).
# Usage: scripts/build_how_graph.sh [OUT]                (OUT.html: viewer; OUT.json: the tree. Default how_graph.html)
#        scripts/build_how_graph.sh --audit              (check the how rules and that every tracked line has a place; exits 1 on a gap)
#        scripts/build_how_graph.sh --at WHEN OUT.json   (the graph as it was at WHEN on each repo's origin/main)
#        scripts/build_how_graph.sh --changes [OUT]      (the default change view: each repo's origin/main overlaid on the checkouts now)
#        scripts/build_how_graph.sh --since WHEN [OUT]   (what changed since WHEN: the graph then overlaid on the checkouts now)
#        scripts/build_how_graph.sh --branch NAME [OUT]  (what the branch NAME on origin itself changed: from where it left the
#                                                        branch checked out here, or origin/main when that is later; a repo without it shows no change)
#        scripts/build_how_graph.sh --branch NAME OUT main  (all that NAME changed since it left origin/main; a repo without it
#                                                        shows its checked-out branch's commits instead, since they left origin/main)
# WHEN is "main" (each repo's origin/main) or anything `git rev-list --before`
# takes, e.g. "2026-12-12 23:20" or "3 days ago".
set -euo pipefail
base=$(cd "$(dirname "$0")/../.." && pwd)
repos=(emc2p iacs story-simulator)
for r in "${repos[@]}"; do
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
    py:story-simulator/apps py:story-simulator/tests py:story-simulator/scripts)
}

# fetch REPO REF...: from origin, trying once more, since builds run side by side can lock each other out.
fetch() { git -C "$base/$1" fetch -q origin "${@:2}" 2>/dev/null || { sleep 2; git -C "$base/$1" fetch -q origin "${@:2}"; }; }

# build_commits OUT.json EMC2P IACS STORY_SIMULATOR: check each repo out at its commit into a scratch dir and build there,
# with that emc2p's own built-in component types.
build_commits() {
  local out=$1 tmp r
  shift
  tmp=$(mktemp -d)
  for r in "${repos[@]}"; do git -C "$base/$r" worktree add -q --detach "$tmp/$r" "$1"; shift; done
  build "$tmp" "$apps/build_how_tree.py" "$out" --builtins emc2p/emc2p/builtins || true
  for r in "${repos[@]}"; do git -C "$base/$r" worktree remove --force "$tmp/$r"; done
  rm -rf "$tmp"
  [[ -s $out ]] || { echo "build of $out failed" >&2; return 1; }
}

# build_at WHEN OUT.json: the graph as each repo's origin/main was at WHEN.
build_at() {
  local when=$1 c r commits=()
  for r in "${repos[@]}"; do
    fetch "$r" main
    if [[ $when == main ]]; then
      c=$(git -C "$base/$r" rev-parse origin/main)
    else
      c=$(git -C "$base/$r" rev-list -1 --before="$when" origin/main)
    fi
    [[ -n $c ]] || { echo "$r has no commit before $when" >&2; exit 1; }
    commits+=("$c")
  done
  build_commits "$2" "${commits[@]}"
}

# overlay OUT TITLE: $tmp/old.json and $tmp/new.json as one tree of changes. The inline diffs are between the
# commits the two were built from.
overlay() {
  uv run --project "$base/emc2p" python "$apps/diff_trees.py" "$1" "$tmp/old.json" "$tmp/new.json" "$2" \
    --repo "$base/emc2p" --repo "$base/iacs" --repo "$base/story-simulator"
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
    build_at "$when" "$tmp/old.json" & old=$!
    build "$base" "$apps/build_how_tree.py" "$tmp/new.json"
    wait $old
    overlay "$out" "How graph changes since $when"
    rm -rf "$tmp" ;;
  --branch)
    branch=$2 out=$(realpath -m "${3:-how_graph_changes.html}") since=${4:-} from=() to=() found=
    [[ -z $since || $since == main ]] || { echo "--branch can only start from main, not $since" >&2; exit 1; }
    for r in "${repos[@]}"; do
      here=$(git -C "$base/$r" rev-parse HEAD) head=$(git -C "$base/$r" ls-remote origin "refs/heads/$branch" | cut -f1)
      if [[ -n $head ]]; then
        found=1
        fetch "$r" main "+refs/heads/$branch:refs/remotes/origin/$branch"
      else
        head=$here
        fetch "$r" main
      fi
      start=$(git -C "$base/$r" merge-base "$head" origin/main)
      if [[ -z $since ]]; then
        left=$(git -C "$base/$r" merge-base "$head" "$here")
        if git -C "$base/$r" merge-base --is-ancestor "$start" "$left"; then start=$left; fi
      fi
      from+=("$start") to+=("$head")
    done
    [[ -n $found ]] || { echo "no repository has a branch $branch on origin" >&2; exit 1; }
    tmp=$(mktemp -d)
    build_commits "$tmp/old.json" "${from[@]}" & old=$!
    build_commits "$tmp/new.json" "${to[@]}"
    wait $old
    overlay "$out" "How graph changes on $branch"
    rm -rf "$tmp" ;;
  *)
    build "$base" "$apps/build_how_tree.py" "$(realpath -m "${1:-how_graph.html}")" ;;
esac
