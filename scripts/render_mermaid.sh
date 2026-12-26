#!/usr/bin/env bash
# Draw one mermaid diagram of a Markdown file as a self-contained SVG, for an `image` component.
# Usage: scripts/render_mermaid.sh FILE.md TEXT OUT.svg   (TEXT: any text found only in that diagram)
# docs/how_graph/event_loop.svg is made by:
#   scripts/render_mermaid.sh docs/architecture.md "Sedgewick & Wayne" docs/how_graph/event_loop.svg
# Needs node; draws with $PUPPETEER_EXECUTABLE_PATH, else the Chromium of a cloud session, else mermaid-cli's own.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
chrome=/opt/pw-browsers/chromium
if [[ -z ${PUPPETEER_EXECUTABLE_PATH:-} && -x $chrome ]]; then export PUPPETEER_EXECUTABLE_PATH=$chrome; fi
if [[ -n ${PUPPETEER_EXECUTABLE_PATH:-} ]]; then export PUPPETEER_SKIP_DOWNLOAD=1; fi
awk -v text="$2" -v out="$tmp/in.mmd" '
  /^```mermaid/ { on = 1; body = ""; next }
  /^```/ { if (on && index(body, text)) { printf "%s", body > out; n++ } on = 0; next }
  on { body = body $0 "\n" }
  END { if (n != 1) { print n + 0 " diagrams hold that text, not one" > "/dev/stderr"; exit 1 } }' "$1"
# Plain SVG text (no HTML labels) in a common font, at a fixed size: what an <img> can show anywhere.
echo '{"theme": "default", "htmlLabels": false, "fontFamily": "Arial, sans-serif", "themeVariables": {"fontFamily": "Arial, sans-serif"},
  "flowchart": {"htmlLabels": false, "useMaxWidth": false}}' > "$tmp/config.json"
echo '{"args": ["--no-sandbox"]}' > "$tmp/browser.json"
npx -y @mermaid-js/mermaid-cli@12.2.0 -q -b white -c "$tmp/config.json" -p "$tmp/browser.json" -i "$tmp/in.mmd" -o "$3"
