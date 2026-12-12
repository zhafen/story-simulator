#!/usr/bin/env bash
# Build the joined how graph of emc2p, iacs and story-simulator as one HTML
# viewer. Expects the three repos as sibling checkouts; uses emc2p's own env.
# Usage: scripts/build_how_graph.sh [OUT.html]   (default: how_graph.html in cwd)
set -euo pipefail
out=$(realpath -m "${1:-how_graph.html}")
cd "$(dirname "$0")/../.."
for r in emc2p iacs story-simulator; do
  [[ -d $r ]] || { echo "missing sibling checkout: $r" >&2; exit 1; }
done
uv run --project emc2p python emc2p/apps/entity_graph/build_how_tree.py "$out" \
  how_chain_mission,iacs_mission,emc2p_mission \
  emc2p/docs/how_graph py:emc2p/emc2p py:emc2p/apps py:emc2p/scripts py:emc2p/tests \
  iacs/docs/how_graph iacs/docs/how_graph_joins iacs/iacs/builtins/components.yaml \
  py:iacs/iacs py:iacs/scripts py:iacs/tests py:iacs/docs iacs/app.py \
  story-simulator/docs/how_chain story-simulator/docs/how_chain_joins \
  story-simulator/manifest/builtins.yaml story-simulator/story_simulator \
  py:story-simulator/tests py:story-simulator/scripts
