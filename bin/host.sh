#!/bin/bash
# Push "<OUT> IG.mp4" to the orphan media branch: bin/host.sh Morning-Local 2026-12-28 local.json (3rd argument default edition.json) -> prints raw URL
E=$1; DT=$2; J=${3:-edition.json}; R=$(cd "$(dirname "$0")/.." && pwd); N="AMG_${E}_${DT}.mp4"; W=$(mktemp -d)
cd "$R" && git fetch -q --depth 1 origin media:media 2>/dev/null; git worktree add -q "$W" media || exit 1
mkdir -p "$W/editions" && cp "$R/AMG $E $DT IG.mp4" "$W/editions/$N" && python3 "$R/bin/caption.py" "$R/$J" > "$W/editions/${N%.mp4}.txt" &&
cd "$W" && git add "editions/$N" "editions/${N%.mp4}.txt" &&
git -c user.name="AMG agent" -c user.email="noreply@anthropic.com" commit -qm "$E edition $DT" && git push -q origin media
cd "$R" && git worktree remove --force "$W"
U="https://raw.githubusercontent.com/africatechnologyet/amg-news-agent/media/editions/$N"; curl -sI "$U" | grep -q " 200" && echo "$U" || echo "NOT REACHABLE: $U"
# record this edition's clips/photos so validate.py refuses them in later editions
python3 - "$R/$J" > /tmp/used_new.txt <<'PY'
import json,sys
sys.path.insert(0,sys.argv[1].rsplit("/",1)[0]); from validate import media_key
for s in json.load(open(sys.argv[1]))["stories"]:
    for k in ("video","photo"):
        if s.get(k): print(k+" "+media_key(s[k]))
PY
W=$(mktemp -d); cd "$R" && git worktree prune && git worktree add -q "$W" media && cd "$W" && cat /tmp/used_new.txt >> editions/used_media.txt && sort -u -o editions/used_media.txt editions/used_media.txt &&
git add editions/used_media.txt && git -c user.name="AMG agent" -c user.email="noreply@anthropic.com" commit -qm "used media $E $DT" &&
git push -q origin media; cd "$R" && git worktree remove --force "$W"; echo "used_media.txt updated"
