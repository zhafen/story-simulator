#!/bin/sh
# Rebuild replay.html: record the simulation, inline the JSON into the template.
cd "$(dirname "$0")"
python3 ../sim/record_v2.py > v2_record.json
python3 -c "import sys; t=open('replay_template.html').read(); d=open('v2_record.json').read(); open('replay.html','w').write(t.replace('/*DATA*/', d))"
