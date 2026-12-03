#!/usr/bin/env bash
# Anonymous acceptance checks for the public repo.
#
#   ./verify-public.sh <owner/repo> <expected-tree> <expected-commit> [object-count]
#
# Runs like an anonymous visitor: no GitHub token, no credential helper, no
# inherited GIT_* configuration, no user curl config, full (not shallow) clone.
# Checks HEAD against the approved commit even when the tree matches.
#
# BASE / RAW / CLONE_URL / EXPECTED_OBJECTS can be overridden for an isolated
# rehearsal against a local HTTP server and a local bare repo.

set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
# shellcheck source=lib.sh
. "$HERE/lib.sh"

REPO="${1:-}"
TREE="${2:-}"
COMMIT="${3:-}"
OBJECTS="${4:-${EXPECTED_OBJECTS:--}}"
[ -n "$REPO" ] || die "usage: $0 <owner/repo> <tree> <commit> [objects]"
[ -n "$TREE" ] || die "expected tree is required"
[ -n "$COMMIT" ] || die "expected commit is required"

OWNER="${REPO%%/*}"
NAME="${REPO##*/}"
BASE="${BASE:-https://github.com/$OWNER/$NAME}"
RAW="${RAW:-https://raw.githubusercontent.com/$OWNER/$NAME/main}"
CLONE_URL="${CLONE_URL:-$BASE.git}"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
cd "$TMP"

fail=0
check() { # name expected actual
  if [ "$2" = "$3" ]; then
    printf '  ok   %-38s %s\n' "$1" "$3"
  else
    printf '  FAIL %-38s %s (want %s)\n' "$1" "$3" "$2"
    fail=1
  fi
}
fail_msg() {
  printf '  FAIL %s\n' "$*"
  fail=1
}

http() {
  local code=000 i
  for i in 1 2 3; do
    code=$(curl_anon -sL -o /dev/null -w '%{http_code}' --max-time 30 "$1") || code=000
    [ "$code" = 200 ] && break
    sleep 2
  done
  printf '%s' "$code"
}

echo "== anonymous HTTP checks"
check "repo page"              200 "$(http "$BASE")"
check "raw README.md"          200 "$(http "$RAW/README.md")"
check "raw README.zh-CN.md"    200 "$(http "$RAW/README.zh-CN.md")"
check "raw LICENSE"            200 "$(http "$RAW/LICENSE")"
check "raw demo.py"            200 "$(http "$RAW/demo.py")"

check "English intro video"    200 "$(http "$RAW/docs/h3-studio-intro-en.mp4")"
check "English cover"          200 "$(http "$RAW/docs/h3-studio-intro-en.png")"
check "English subtitles"      200 "$(http "$RAW/docs/h3-studio-intro-en.srt")"

echo "== Mandarin intro video download (anonymous, follows redirects)"
if curl_anon -sfL --retry 3 --retry-delay 2 --max-time 120 -o "$TMP/intro.mp4" \
     "$BASE/raw/main/docs/h3-studio-intro.mp4"; then
  check "intro mp4 size (bytes)" 4163528 "$(wc -c < "$TMP/intro.mp4" | tr -d ' ')"
  if command -v ffprobe >/dev/null; then
    STREAMS=$(ffprobe -v error -show_entries stream=codec_type -of csv=p=0 "$TMP/intro.mp4" 2>/dev/null \
      | LC_ALL=C sort | paste -sd, -) || STREAMS="unreadable"
    check "intro mp4 streams" "audio,video" "$STREAMS"
  fi
else
  fail_msg "intro mp4 not downloadable"
fi

echo "== anonymous refs"
REFS=$(git_anon ls-remote --refs "$CLONE_URL" 2>"$TMP/refs.err") \
  || fail_msg "anonymous ls-remote failed: $(tr '\n' ' ' <"$TMP/refs.err")"
if [ -z "${REFS:-}" ]; then
  fail_msg "anonymous ls-remote returned no refs"
else
  if ! MSG=$(refs_exactly_main "$REFS" "$COMMIT" 2>&1); then
    fail_msg "refs: $MSG"
  else
    printf '  ok   %-38s %s\n' "only ref is main at approved commit" "refs/heads/main"
  fi
fi

echo "== anonymous full clone (no credentials, no inherited git config)"
if MSG=$(verify_clone "$CLONE_URL" "$COMMIT" "$TREE" "$OBJECTS" "$TMP/clone" 1 2>&1); then
  printf '  ok   %-38s %s\n' "clone HEAD/tree/objects/fsck/identities" "match approved"
else
  fail_msg "$MSG"
fi

echo
echo "Manual (private/incognito window):"
echo "  1. $BASE renders the English README and the intro cover image"
echo "  2. click the English cover: the video plays with English narration and captions"
echo "  3. follow English MP4 and English subtitles; verify both downloads"
echo "  4. switch to 简体中文: the inline player plays the 44.5 s Mandarin film with audio"

[ "$fail" = 0 ] || { echo; echo "SOME CHECKS FAILED"; exit 1; }
echo
echo "all anonymous checks passed"
