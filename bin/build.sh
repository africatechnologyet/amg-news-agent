#!/bin/bash
# Build + short report (keys must already be exported): bin/build.sh Morning-Local 2026-12-28 local.json
# Two packages: run it once per package, one after the other. Without the 3rd argument it uses edition.json.
J=${3:-edition.json}; L="build_$1.log"; export AMG_WORK="/tmp/amg_work_$1"
cd "$(dirname "$0")/.." && timeout 590 python3 make_edition.py "$J" "AMG $1 $2.mp4" > "$L" 2>&1; echo "rc=$?"
grep -iE "warning|error|^voice|espeak" "$L" | head -20; ls "AMG $1 $2"*.mp4 "AMG $1 $2_script.txt" 2>/dev/null | wc -l | sed 's/$/ output files/'
