#!/bin/bash
# Push "<OUT> IG.mp4" to the orphan media branch: bin/host.sh Evening 2026-12-25  -> prints raw URL
E=$1; DT=$2; R=$(cd "$(dirname "$0")/.." && pwd); N="AMG_${E}_${DT}.mp4"; W=$(mktemp -d)
cd "$R" && git fetch -q --depth 1 origin media:media 2>/dev/null; git worktree add -q "$W" media || exit 1
mkdir -p "$W/editions" && cp "$R/AMG $E $DT IG.mp4" "$W/editions/$N" && cd "$W" && git add "editions/$N" &&
git -c user.name="AMG agent" -c user.email="noreply@anthropic.com" commit -qm "$E edition $DT" && git push -q origin media &&
cd "$R" && git worktree remove --force "$W"
U="https://raw.githubusercontent.com/africatechnologyet/amg-news-agent/media/editions/$N"; curl -sI "$U" | grep -q " 200" && echo "$U" || echo "NOT REACHABLE: $U"
