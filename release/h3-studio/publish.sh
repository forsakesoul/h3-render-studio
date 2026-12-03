#!/usr/bin/env bash
# Stage a clean history for h3-render-studio in a PRIVATE repo.
#
# This script NEVER changes repository visibility. Publishing is a separate,
# explicitly approved step in finalize-public.sh, which requires
# approved-state.json produced by record-approval.sh after an independent review.
#
# Flow:
#   preflight (merged main, clean source, hosted green main CI, names free,
#   push path works)
#   -> rename the private repo to <archive> and point local origin at it
#   -> create <name> as PRIVATE
#   -> push the clean ref as main
#   -> verify remote ref/tree, stop.
#
# Usage:
#   DRY_RUN=1 ./publish.sh     # print the plan, no changes
#   ./publish.sh              # stage

set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/lib.sh"

OWNER="${OWNER:-forsakesoul}"
NAME="${NAME:-h3-render-studio}"
ARCHIVE_NAME="${ARCHIVE_NAME:-h3-render-studio-archive}"
SOURCE_REF="${SOURCE_REF:-public-release-1c}"
WORKDIR="${WORKDIR:-$(git rev-parse --show-toplevel)}"
BASE_REF="${BASE_REF:-origin/main}"
DRY_RUN="${DRY_RUN:-0}"
SKIP_CI_CHECK="${SKIP_CI_CHECK:-0}"
DESC="${DESC:-Turn H3-generated shots into publishable short films with a local macOS workbench.}"

log() { printf '\n== %s\n' "$*"; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
run() { printf '+ %s\n' "$*"; [ "$DRY_RUN" = 1 ] || "$@"; }

[ -d "$WORKDIR/.git" ] || die "not a git repo: $WORKDIR"
cd "$WORKDIR"

log "preflight 1/5: PR merged, source ref sane"
git fetch origin --quiet
PR_HEAD="${PR_HEAD:?Set PR_HEAD to the reviewed source PR commit}"
SRC_TREE=$(git rev-parse "${SOURCE_REF}^{tree}")
SRC_COMMIT=$(git rev-parse "$SOURCE_REF")
BASE_TREE=$(git rev-parse "${BASE_REF}^{tree}")
echo "source: $SOURCE_REF $SRC_COMMIT tree=$SRC_TREE"
echo "base:   $BASE_REF $BASE_TREE"
git merge-base --is-ancestor "$PR_HEAD" "$BASE_REF" || die "PR #8 ($PR_HEAD) is not merged into $BASE_REF"
if [ "$SRC_TREE" = "$BASE_TREE" ]; then
  echo "candidate tree equals main"
else
  echo "note: candidate tree differs from main (expected after the post-review docs fix)"
fi

log "preflight 2/5: source history has no personal data"
privacy_patterns
history=$(git log "$SOURCE_REF" --format='%an %ae %cn %ce')
if grep -Eq "$identity_pattern" <<< "$history"; then
  die "personal email found in commit identities"
else
  [ "$?" = 1 ] || die "identity scan failed"
fi
commits=$(git rev-list "$SOURCE_REF")
for revision in $commits; do
  if git grep -I -q -E "$content_pattern" "$revision" -- .; then
    die "personal data found in commit contents"
  else
    [ "$?" = 1 ] || die "tracked-file scan failed"
  fi
done
echo "clean: no personal email, no attachment links, no absolute home paths"

log "preflight 3/5: main CI green on a hosted runner"
if [ "$SKIP_CI_CHECK" = 1 ]; then
  echo "skipped (SKIP_CI_CHECK=1)"
else
  MAIN_RUN=$(gh run list -R "$OWNER/$NAME" -b main --limit 1 --json databaseId --jq '.[0].databaseId')
  [ -n "$MAIN_RUN" ] || die "no CI run found on main"
  MAIN_CONCL=$(gh api "repos/$OWNER/$NAME/actions/runs/$MAIN_RUN" --jq '.conclusion')
  [ "$MAIN_CONCL" = success ] || die "main CI run $MAIN_RUN is '$MAIN_CONCL', not success"
  MAIN_RUNNER=$(gh api "repos/$OWNER/$NAME/actions/runs/$MAIN_RUN/jobs" --jq '.jobs[0].runner_name')
  case "$MAIN_RUNNER" in
    "GitHub Actions"*) echo "run $MAIN_RUN passed on hosted runner ($MAIN_RUNNER)" ;;
    *) die "main CI ran on '$MAIN_RUNNER'; retire the self-hosted runner after a hosted green run" ;;
  esac
fi

log "preflight 4/5: target names"
if gh repo view "$OWNER/$NAME" >/dev/null 2>&1; then
  TARGET_VIS=$(gh api "repos/$OWNER/$NAME" --jq .visibility)
  TARGET_MAIN=$(git ls-remote "git@github.com:$OWNER/$NAME.git" refs/heads/main | cut -f1)
  if [ "$TARGET_VIS" = private ] && [ "$TARGET_MAIN" = "$SRC_COMMIT" ]; then
    log "already staged: $OWNER/$NAME is private and main == $SRC_COMMIT"
    echo "next: independent review, then ./record-approval.sh with the reviewed inputs, then ./finalize-public.sh"
    exit 0
  fi
  die "$OWNER/$NAME already exists but is not the staged candidate"
fi
if gh repo view "$OWNER/$ARCHIVE_NAME" >/dev/null 2>&1; then
  die "archive name already exists: $OWNER/$ARCHIVE_NAME"
fi
echo "target name free: $OWNER/$NAME (archive: $OWNER/$ARCHIVE_NAME)"

log "preflight 5/5: local push path works (dry run into a bare repo)"
BARE=$(mktemp -d)
git init --bare -q "$BARE/repo.git"
git push -q "$BARE/repo.git" "$SRC_COMMIT:refs/heads/main"
PUSHED_TREE=$(git --git-dir="$BARE/repo.git" rev-parse 'refs/heads/main^{tree}')
rm -rf "$BARE"
[ "$PUSHED_TREE" = "$SRC_TREE" ] || die "push dry-run tree mismatch"
echo "push dry-run ok"

if [ "$DRY_RUN" = 1 ]; then
  log "plan (DRY RUN)"
  cat <<EOF
1. gh repo rename $ARCHIVE_NAME -R $OWNER/$NAME --yes   # private repo keeps its history
2. git remote set-url origin git@github.com:$OWNER/$ARCHIVE_NAME.git
3. gh repo create $OWNER/$NAME --private --description "$DESC" --disable-wiki
4. git push git@github.com:$OWNER/$NAME.git $SOURCE_REF:refs/heads/main
5. verify remote main == $SRC_COMMIT and tree == $SRC_TREE, then stop (still private)
EOF
  exit 0
fi

log "step 1: rename private repo to $ARCHIVE_NAME and rewire origin"
gh repo rename "$ARCHIVE_NAME" -R "$OWNER/$NAME" --yes
git remote set-url origin "git@github.com:$OWNER/$ARCHIVE_NAME.git"
echo "origin -> git@github.com:$OWNER/$ARCHIVE_NAME.git"

log "step 2: create $OWNER/$NAME as private"
gh repo create "$OWNER/$NAME" --private --description "$DESC" --disable-wiki
NEW_URL="git@github.com:$OWNER/$NAME.git"

log "step 3: push clean history"
git push "$NEW_URL" "$SOURCE_REF:refs/heads/main"

REMOTE_COMMIT=$(git ls-remote "$NEW_URL" refs/heads/main | cut -f1)
[ "$REMOTE_COMMIT" = "$SRC_COMMIT" ] || die "remote main $REMOTE_COMMIT != $SRC_COMMIT"
gh api -X PATCH "repos/$OWNER/$NAME" -f default_branch=main >/dev/null
echo "main -> $SRC_COMMIT"

log "staged: private repo ready, NOT public"
echo "repo:   https://github.com/$OWNER/$NAME (private)"
echo "commit: $SRC_COMMIT"
echo "tree:   $SRC_TREE"
echo "next:   independent review -> ./record-approval.sh --commit ... --tree ... --staged-id ... --archive-id ... --run-id ... --verdict PASS --reviewer ... -> ./finalize-public.sh --state approved-state.json"
