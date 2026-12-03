#!/usr/bin/env bash
# Freeze the independently reviewed candidate into approved-state.json.
#
# Every value that identifies the reviewed candidate is an explicit input and
# is compared with the live repository. Nothing is derived from a mutable ref
# or from "the latest" CI run.
#
# Run ONLY after the independent reviewer returned PASS.
#
# Usage:
#   ./record-approval.sh \
#     --commit <reviewed-sha> --tree <reviewed-tree> \
#     --staged-id <id> --archive-id <id> --run-id <run-id> \
#     --verdict PASS --reviewer <name>
#
# Overrides (tests / isolated runs):
#   GH_BIN, OUT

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
OUT="${OUT:-$HERE/approved-state.json}"
PYTHON="${PYTHON:-python3}"

COMMIT=""
TREE=""
STAGED_ID=""
ARCHIVE_ID=""
RUN_ID=""
VERDICT=""
REVIEWER=""

usage() {
  cat <<EOF
Usage: $0 --commit SHA --tree SHA --staged-id ID --archive-id ID --run-id ID \\
          --verdict PASS --reviewer NAME [--out FILE]
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --commit) COMMIT="${2:-}"; shift 2 ;;
    --tree) TREE="${2:-}"; shift 2 ;;
    --staged-id) STAGED_ID="${2:-}"; shift 2 ;;
    --archive-id) ARCHIVE_ID="${2:-}"; shift 2 ;;
    --run-id) RUN_ID="${2:-}"; shift 2 ;;
    --verdict) VERDICT="${2:-}"; shift 2 ;;
    --reviewer) REVIEWER="${2:-}"; shift 2 ;;
    --out) OUT="${2:-}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown argument: $1 (see --help)" ;;
  esac
done

[ -n "$COMMIT" ] || { usage; die "--commit is required"; }
[ -n "$TREE" ] || { usage; die "--tree is required"; }
[ -n "$STAGED_ID" ] || { usage; die "--staged-id is required"; }
[ -n "$ARCHIVE_ID" ] || { usage; die "--archive-id is required"; }
[ -n "$RUN_ID" ] || { usage; die "--run-id is required"; }
[ -n "$REVIEWER" ] || { usage; die "--reviewer is required"; }
[ "$VERDICT" = PASS ] || die "--verdict must be PASS (got '${VERDICT:-}')"

log "check reviewed identity against live repository"
REPO_ID=$("$GH_BIN" api "$STAGED_API" --jq .id) || die "cannot read staged repo"
REPO_VIS=$("$GH_BIN" api "$STAGED_API" --jq .visibility) || die "cannot read staged visibility"
ARCHIVE_LIVE_ID=$("$GH_BIN" api "$ARCHIVE_API" --jq .id) || die "cannot read archive repo"
ARCHIVE_VIS=$("$GH_BIN" api "$ARCHIVE_API" --jq .visibility) || die "cannot read archive visibility"
[ "$REPO_ID" = "$STAGED_ID" ] || die "staged repo id is $REPO_ID, reviewed $STAGED_ID"
[ "$ARCHIVE_LIVE_ID" = "$ARCHIVE_ID" ] || die "archive repo id is $ARCHIVE_LIVE_ID, reviewed $ARCHIVE_ID"
[ "$REPO_ID" != "$ARCHIVE_LIVE_ID" ] || die "staged repo and archive are the same repository"
[ "$REPO_VIS" = private ] || die "staged repo is '$REPO_VIS', expected private"
[ "$ARCHIVE_VIS" = private ] || die "archive repo is '$ARCHIVE_VIS', expected private"
echo "staged id=$REPO_ID private; archive id=$ARCHIVE_LIVE_ID private"

log "check refs and expected commit"
REFS=$(git ls-remote --refs "$STAGED_URL") || die "git ls-remote failed: $STAGED_URL"
if ! MSG=$(refs_exactly_main "$REFS" "$COMMIT" 2>&1); then
  die "refs: $MSG"
fi
echo "only ref: refs/heads/main -> $COMMIT"

log "check runner count"
RUNNERS=$("$GH_BIN" api "$STAGED_API/actions/runners" --jq .total_count) || die "cannot read runners"
[ "$RUNNERS" = 0 ] || die "runner count is $RUNNERS, expected 0"

log "check the exact hosted CI run"
RUN_SHA=$("$GH_BIN" api "$STAGED_API/actions/runs/$RUN_ID" --jq .head_sha) || die "run $RUN_ID not found"
RUN_CONCL=$("$GH_BIN" api "$STAGED_API/actions/runs/$RUN_ID" --jq .conclusion) || die "cannot read run $RUN_ID"
[ "$RUN_SHA" = "$COMMIT" ] || die "run $RUN_ID is for $RUN_SHA, reviewed $COMMIT"
[ "$RUN_CONCL" = success ] || die "run $RUN_ID conclusion is '$RUN_CONCL', expected success"
RUNNER=$(hosted_runner "$STAGED_API" "$RUN_ID") || die "cannot read run $RUN_ID jobs"
case "$RUNNER" in
  "GitHub Actions"*) ;;
  *) die "run $RUN_ID used '$RUNNER', not a GitHub-hosted runner" ;;
esac
echo "run $RUN_ID: success on $RUNNER"

log "check a full clone of the reviewed commit"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
git clone -q "$STAGED_URL" "$TMP/repo" || die "clone failed: $STAGED_URL"
HEAD_SHA=$(git_anon -C "$TMP/repo" rev-parse HEAD) || die "cannot read clone HEAD"
[ "$HEAD_SHA" = "$COMMIT" ] || die "clone HEAD is $HEAD_SHA, reviewed $COMMIT"
CLONE_TREE=$(git_anon -C "$TMP/repo" rev-parse 'HEAD^{tree}') || die "cannot read clone tree"
[ "$CLONE_TREE" = "$TREE" ] || die "clone tree is $CLONE_TREE, reviewed $TREE"
[ "$(git_anon -C "$TMP/repo" rev-list --count HEAD)" = 1 ] || die "clone is not a single root commit"
FILE_COUNT=$(git_anon -C "$TMP/repo" ls-tree -r --name-only HEAD | wc -l | tr -d ' ')
OBJECT_COUNT=$(git_anon -C "$TMP/repo" rev-list --objects HEAD | wc -l | tr -d ' ')
check_fsck_clean "$TMP/repo" || die "git fsck check failed"
check_history_clean "$TMP/repo" || die "commit identity check failed"
check_tracked_clean "$TMP/repo" || die "tracked-file check failed"
echo "clone: 1 commit, $FILE_COUNT files, $OBJECT_COUNT objects, fsck clean, identities clean"

log "write manifest"
umask 077
PENDING=$(mktemp "$OUT.XXXXXX")
trap 'rm -rf "$TMP"; rm -f "$PENDING"' EXIT
"$PYTHON" - "$PENDING" "$OWNER/$NAME" "$OWNER/$ARCHIVE" "$REPO_ID" "$ARCHIVE_LIVE_ID" \
  "$COMMIT" "$TREE" "$FILE_COUNT" "$OBJECT_COUNT" "$RUN_ID" "$RUNNER" "$REVIEWER" <<'PYJSON'
import datetime
import json
import sys

(path, repo, archive, staged_id, archive_id, commit, tree, files, objects,
 run_id, runner, reviewer) = sys.argv[1:]
with open(path, "w", encoding="utf-8") as output:
    json.dump(dict(schema_version=1, repo=repo, archive=archive,
                   staged_repo_id=int(staged_id), archive_repo_id=int(archive_id),
                   commit=commit, tree=tree, file_count=int(files), object_count=int(objects),
                   ci_run_id=int(run_id), ci_runner=runner, reviewer=reviewer,
                   ci_conclusion="success", verdict="PASS",
                   approved_at=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")),
              output, ensure_ascii=False, indent=2)
    output.write("\n")
PYJSON
"$PYTHON" "$HERE/manifest.py" validate "$PENDING" "$OWNER/$NAME" "$OWNER/$ARCHIVE" || die "manifest failed validation"
mv -f "$PENDING" "$OUT"

log "approved state written: $OUT"
cat "$OUT"
