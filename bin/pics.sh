#!/bin/bash
# Contact sheets for all non-conflict stories in one call: bin/pics.sh OUTDIR "query 1" "query 2" ...
# Prints only sources with results + sheet paths. Add --photo as the first query to search photos.
D=$1; shift; i=0; for q in "$@"; do i=$((i+1)); [ "$q" = --photo ] && { P=--photo; continue; }
 timeout 240 python3 "$(dirname "$0")/../stock.py" "$q" "$D/s$i" -n 4 $P 2>&1 | grep -v ": 0 result" | grep -E "^== |contact sheet" ; done
