#!/usr/bin/env bash
# FINAL step: make the staged repo public.
#
# Requires approved-state.json, validates its schema, verdict and repo name,
# checks the live repository against every reviewed value, re-snapshots the
# mutable remote state immediately before the flip, and aborts on any drift.
# The public flip is the only mutation in this script.
#
# Usage:
#   ./finalize-public.sh --state approved-state.json --dry-run
#   ./finalize-public.sh --state approved-state.json
#
# Overrides (tests / isolated runs):
#   GH_BIN, OWNER, NAME, ARCHIVE
#
# Remote-write freeze: while this runs, do not push, add/delete refs, change
# repository settings or visibility, re-run CI, or delete/recreate a repo.
# GitHub has no atomic read-and-flip; the second snapshot below narrows the
# window and aborts on drift, but no local lock can block remote writes.

set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
# shellcheck source=lib.sh
. "$HERE/lib.sh"

OWNER="${OWNER:-forsakesoul}"
NAME="${NAME:-h3-render-studio}"
ARCHIVE="${ARCHIVE:-h3-render-studio-archive}"
GH_BIN="${GH_BIN:-gh}"
STAGED_API="repos/$OWNER/$NAME"
ARCHIVE_API="repos/$OWNER/$ARCHIVE"
STAGED_URL="git@github.com:$OWNER/$NAME.git"
export GH_HOST=github.com
STATE="${STATE:-$HERE/approved-state.json}"
TOPICS="${TOPICS:-ai-video,ffmpeg,hyperframes,macos,react,video-editing}"
DRY_RUN="${DRY_RUN-0}"
case "$DRY_RUN" in 0|1) ;; *) die "DRY_RUN must be 0 or 1" ;; esac
PYTHON="${PYTHON:-python3}"

usage() {
  cat <<EOF
Usage: $0 --state FILE [--dry-run]
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --state) STATE="${2:-}"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown argument: $1 (see --help)" ;;
  esac
done

[ -f "$STATE" ] || die "missing manifest: $STATE"

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
cp "$STATE" "$TMP/approved.json"
STATE="$TMP/approved.json"
log "validate manifest"
"$PYTHON" "$HERE/manifest.py" validate "$STATE" "$OWNER/$NAME" "$OWNER/$ARCHIVE" || die "manifest rejected"

get() { "$PYTHON" "$HERE/manifest.py" get "$STATE" "$1" || die "manifest key $1"; }

STAGED_ID=$(get staged_repo_id)
ARCHIVE_ID=$(get archive_repo_id)
COMMIT=$(get commit)
TREE=$(get tree)
FILES=$(get file_count)
OBJECTS=$(get object_count)
RUN_ID=$(get ci_run_id)
CI_RUNNER=$(get ci_runner)
echo "approved: commit=$COMMIT tree=$TREE files=$FILES objects=$OBJECTS"
echo "approved: staged_id=$STAGED_ID archive_id=$ARCHIVE_ID run=$RUN_ID ($CI_RUNNER)"

assert_snap() {
  local file="$1" key="$2" want="$3" got
  got=$(snap_get "$file" "$key")
  if [ "$got" != "$want" ]; then
    die "$key drifted: got '$got', expected '$want'"
  fi
}

assert_manifest_state() {
  local file="$1"
  assert_snap "$file" repo_id "$STAGED_ID"
  assert_snap "$file" repo_visibility private
  assert_snap "$file" archive_id "$ARCHIVE_ID"
  assert_snap "$file" archive_visibility private
  assert_snap "$file" runner_count 0
  assert_snap "$file" ci_run_id "$RUN_ID"
  assert_snap "$file" ci_head_sha "$COMMIT"
  assert_snap "$file" ci_conclusion success
  assert_snap "$file" ci_runner "$CI_RUNNER"
}


log "snapshot and check live state"
snapshot_fast "$STAGED_API" "$ARCHIVE_API" "$STAGED_URL" "$RUN_ID" "$COMMIT" > "$TMP/before" \
  || die "cannot snapshot live state"
assert_manifest_state "$TMP/before"
echo "repo ids, visibility, refs, runner count and CI run match the manifest"

log "check a full clone"
if ! MSG=$(verify_clone "$STAGED_URL" "$COMMIT" "$TREE" "$OBJECTS" "$TMP/repo" 0 2>&1); then
  die "clone check failed: $MSG"
fi
CLONE_FILES=$(git_anon -C "$TMP/repo" ls-tree -r --name-only HEAD | wc -l | tr -d ' ')
[ "$CLONE_FILES" = "$FILES" ] || die "file count is $CLONE_FILES, approved $FILES"
echo "clone matches: 1 commit, $FILES files, $OBJECTS objects, fsck/identities/tracked files clean"

log "remote-write freeze"
cat <<'EOF'
During finalize do not push, add/delete refs, change settings or visibility,
re-run CI, or delete/recreate either repository. GitHub has no atomic
read-and-flip; the snapshot below is taken immediately before the flip and any
drift aborts. A local lock cannot block remote writes from other clients.
EOF

log "re-snapshot immediately before the flip"
snapshot_fast "$STAGED_API" "$ARCHIVE_API" "$STAGED_URL" "$RUN_ID" "$COMMIT" > "$TMP/preflip" \
  || die "cannot re-snapshot live state"
if ! cmp -s "$TMP/before" "$TMP/preflip"; then
  diff -u "$TMP/before" "$TMP/preflip" >&2 || true
  die "remote state changed between the two snapshots"
fi
assert_manifest_state "$TMP/preflip"
echo "no drift: refs, runner count, repo identities, visibility and CI run are unchanged"

if [ "$DRY_RUN" = 1 ]; then
  log "DRY RUN: all checks passed, not flipping"
  exit 0
fi

log "flip to public"
"$GH_BIN" repo edit "$OWNER/$NAME" --visibility public --accept-visibility-change-consequences


POST_ID=$("$GH_BIN" api "$STAGED_API" --jq .id) || die "cannot read repo id after the flip"
[ "$POST_ID" = "$STAGED_ID" ] || die "repo id changed during the flip: $POST_ID != $STAGED_ID"

log "anonymous verification"
BASE= RAW= CLONE_URL= "$HERE/verify-public.sh" "$OWNER/$NAME" "$TREE" "$COMMIT" "$OBJECTS"

"$GH_BIN" repo edit "$OWNER/$NAME" --add-topic "$TOPICS"
log "published: https://github.com/$OWNER/$NAME"
