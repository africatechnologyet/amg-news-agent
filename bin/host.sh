#!/bin/bash
# Push "<OUT> IG.mp4" to the orphan media branch: bin/host.sh Morning-Local 2026-12-28 local.json (3rd argument default edition.json)
#   -> prints the raw URL and "BUILD=<id>", which the posting cells need (docs/POSTING.md).
# Video, caption, used-media list and build marker (release.py) go out in ONE commit: all are published or none (exit code 1).
# bin/host.sh --withdraw Morning-Local 2026-12-28   takes a hosted edition back, so it cannot be posted (bin/build.sh, before a rebuild)
[ "$1" = --withdraw ] && { WD=1; shift; }
E=$1; DT=$2; J=${3:-edition.json}; R=$(cd "$(dirname "$0")/.." && pwd); T=$(mktemp -d); W="$T/media"; REC="$R/AMG $E ${DT}_media.json"; IG="$R/AMG $E $DT IG.mp4"
trap 'cd "$R"; git worktree remove --force "$W" 2>/dev/null; rm -rf "$T"; git worktree prune' EXIT
DONE=PUBLISHED; [ -n "$WD" ] && DONE=WITHDRAWN
fail() { echo "NOT $DONE: $1. The media branch and used_media.txt are unchanged." >&2; exit 1; }
g() { git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=60 "$@"; }  # a stalled connection fails instead of hanging
# always on top of the published branch, without a local media branch: a failed push leaves nothing behind
fetch() { cd "$R" && g fetch -q --depth 1 origin media || fail "could not read the media branch"; }
send() {
 cd "$W" && git add -A editions && { git diff --cached --quiet || git -c user.name="AMG agent" -c user.email="noreply@anthropic.com" commit -qm "$1"; } || fail "commit failed"
 g push -q origin HEAD:refs/heads/media || [ "$(g ls-remote origin refs/heads/media | cut -f1)" = "$(git rev-parse HEAD)" ] || fail "push to the media branch failed"
}
if [ -n "$WD" ]; then
 fetch; git cat-file -e "FETCH_HEAD:editions/AMG_${E}_${DT}.json" 2>/dev/null || exit 0  # nothing postable is hosted
 git worktree add -q --detach "$W" FETCH_HEAD && python3 "$R/release.py" withdraw "$W" "$E" "$DT" || fail "could not prepare the files"
 send "withdraw $E edition $DT"; echo "withdrawn: earlier build of $E $DT"; exit 0
fi
# 1. prepare and check everything before touching the media branch
[ -s "$IG" ] || fail "video 'AMG $E $DT IG.mp4' is missing or empty"
B=$(python3 "$R/release.py" verify "$REC" "$IG" "$R/$J" "$DT" 2>"$T/why") || fail "$(tail -1 "$T/why")"
cd "$R" && python3 "$R/bin/caption.py" "$R/$J" "$REC" > "$T/caption.txt" || fail "caption failed (bin/caption.py)"
head -1 "$T/caption.txt" | grep -q '[^[:space:]]' || fail "caption has no first line (\"hook\" in $J is empty)"
# media rights: warning only, it never stops publication (on stderr, so stdout stays the raw URL)
python3 "$R/bin/rights_check.py" "$REC" "$T/caption.txt" >&2 || echo "WARNING: media rights check failed, statuses unknown. Publication continues." >&2
# 2. one commit, one push
fetch; git worktree add -q --detach "$W" FETCH_HEAD && python3 "$R/release.py" stage "$W" "$E" "$DT" "$REC" "$IG" "$T/caption.txt" || fail "could not prepare the files"
send "$E edition $DT"
U="https://raw.githubusercontent.com/africatechnologyet/amg-news-agent/media/editions/AMG_${E}_${DT}.mp4"; curl -sI "$U" | grep -q " 200" && echo "$U" || echo "NOT REACHABLE: $U"
echo "BUILD=$B"; echo "used_media.txt updated"
