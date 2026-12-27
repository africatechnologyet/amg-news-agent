#!/bin/bash
# Contact sheets for all non-conflict stories in one call: bin/pics.sh OUTDIR "query 1" "query 2" ...
# Prints only sources with results + sheet paths. Add --photo before the queries that should search photos.
# Fast (editor, 27 Dec 2026): queries run in parallel; Wikimedia Commons (rate-limits parallel calls) runs in one
# separate serial job capped at 60 s; media used in earlier editions are hidden. Wider search on one query:
# PICS_ALL=1 bin/pics.sh OUTDIR "query"  (every source in stock.py).
D=$1; shift; i=0; P=""; mkdir -p "$D"; H="$(dirname "$0")/.."; Q=()
VS=${PICS_VSRC:-pixabay,coverr,mixkit}; PS=${PICS_PSRC:-pixabay_photo,unsplash}
for q in "$@"; do
 [ "$q" = --photo ] && { P=--photo; continue; }
 i=$((i+1)); S=$VS; [ -n "$P" ] && S=$PS; [ -n "$PICS_ALL" ] && S=""; Q+=("$P|$q")
 ( timeout 120 python3 "$H/stock.py" "$q" "$D/s$i" -n 4 $P ${S:+--src $S} > "$D/s$i.log" 2>&1 ) &
done
[ -z "$PICS_ALL" ] && ( timeout 60 bash -c 'k=0; for x in "$@"; do k=$((k+1)); p=${x%%|*}; q=${x#*|}; c=commons_video; [ -n "$p" ] && c=commons
  python3 "'"$H"'/stock.py" "$q" "'"$D"'/c$k" -n 4 $p --src $c > "'"$D"'/c$k.log" 2>&1; done' _ "${Q[@]}" ) &
wait
for k in $(seq 1 $i); do for f in "$D/s$k.log" "$D/c$k.log"; do [ -f "$f" ] && grep -v ": 0 result" "$f" | grep -E "^== |contact sheet: /"; done; done
exit 0
