#!/bin/bash
# Build + short report (keys must already be exported): bin/build.sh Morning-Local 2026-12-28 local.json
# Two packages: run it once per package, one after the other. Without the 3rd argument it uses edition.json.
J=${3:-edition.json}; L="build_$1.log"; export AMG_WORK="/tmp/amg_work_$1"
# Optional pre-build hook: AMG_INGEST=1 bin/build.sh ... first fetches source media for review (source_ingest.py -> build/sources/).
# It never changes the edition, and a failed fetch never stops the build. AMG_INGEST_SECONDS limits it (default 120).
if [ "${AMG_INGEST:-0}" = 1 ]; then
 ( cd "$(dirname "$0")/.." && python3 source_ingest.py --max-seconds "${AMG_INGEST_SECONDS:-120}" 2>&1 | tail -20 )
fi
# A rebuild first takes back the hosted earlier build and its record: if this build fails, the old edition cannot be posted by mistake.
"$(dirname "$0")/host.sh" --withdraw "$1" "$2" || { echo "rc=1"; echo "BUILD NOT STARTED: the hosted earlier build could not be checked or withdrawn (network?)"; exit 1; }
rm -f "$(dirname "$0")/../AMG $1 ${2}_media.json"
cd "$(dirname "$0")/.." && timeout 590 python3 make_edition.py "$J" "AMG $1 $2.mp4" > "$L" 2>&1; echo "rc=$?"
grep -iE "warning|error|^voice|espeak" "$L" | head -20; ls "AMG $1 $2"*.mp4 "AMG $1 $2_script.txt" 2>/dev/null | wc -l | sed 's/$/ output files/'
