#!/bin/bash
# One tiled sheet of 6 stills across the video: bin/stills.sh "OUT.mp4" SHEET.png
F=$1; O=$2; T=$(mktemp -d); D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$F")
for k in 0 1 2 3 4 5; do t=$(python3 -c "print(3+($D-6)*$k/5)"); ffmpeg -v error -y -ss $t -i "$F" -frames:v 1 -vf scale=270:-1 $T/f$k.png; done
ffmpeg -v error -y -i $T/f%d.png -vf tile=6x1 "$O"; echo "duration ${D}s · sheet $O"
