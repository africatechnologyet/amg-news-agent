#!/bin/bash
# Build + short report: bin/build.sh Evening 2026-12-25   (keys must already be exported)
cd "$(dirname "$0")/.." && timeout 590 python3 make_edition.py edition.json "AMG $1 $2.mp4" > build.log 2>&1; echo "rc=$?"
grep -iE "warning|error|^voice|espeak" build.log | head -20; ls "AMG $1 $2"*.mp4 "AMG $1 $2_script.txt" 2>/dev/null | wc -l | sed 's/$/ output files/'
