#!/bin/sh
# Deterministic replay of the v2 encounter decisions to t = 0.5 s.
cd "$(dirname "$0")"
python3 run_v2.py init '{"TDTFB-1":["step",[-1,0],200],"TDTFB-2":["step",[-0.767,-0.643],200],"TDTFB-3":["step",[-0.766,0.643],200]}' >/dev/null
python3 run_v2.py step '{"TDTFB-1":["continue"],"TDTFB-2":["step",[-0.42,-0.91],200],"TDTFB-3":["step",[-0.42,0.91],250]}' >/dev/null
python3 run_v2.py step '{"TDTFB-1":["continue"],"TDTFB-2":["continue"],"TDTFB-3":["step",[0.15,1.0],200]}' >/dev/null
python3 run_v2.py step '{"TDTFB-1":["continue"],"TDTFB-2":["continue"],"TDTFB-3":["step",[0.0,1.0],300]}' >/dev/null
python3 run_v2.py step '{"TDTFB-1":["strike","player",300,"punch"],"TDTFB-2":["step",[0.05,-1],300],"TDTFB-3":["step",[0.2,1.0],300]}'
