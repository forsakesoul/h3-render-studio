#!/usr/bin/env bash
# Isolated regression tests for the B2 release-tool checks.
# Everything runs against local bare repos and a fake `gh`; no network, no
# GitHub API calls, no pushes, no visibility changes, no real approval.
#
# Run: ./tests/run-tests.sh

set -uo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/.." && pwd)
# shellcheck source=../lib.sh
. "$ROOT/lib.sh"

FAKE="$HERE/fake-gh"

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

export GIT_CONFIG_GLOBAL="$TMP/gitconfig"
export GIT_CONFIG_NOSYSTEM=1
git config --global init.defaultBranch main
git config --global url."file://$TMP/bareA".insteadOf git@github.com:testowner/testrepo.git
export GIT_ALLOW_PROTOCOL=file
export GH_BIN="$FAKE"
export OWNER=testowner
export NAME=testrepo
export ARCHIVE=testarchive
export RELEASE_PRIVATE_PATTERN='fixture-private-id'
export FAKE_REPO="$OWNER/$NAME"
export FAKE_ARCHIVE="$OWNER/$ARCHIVE"
export STAGED_API="repos/$OWNER/$NAME"
export ARCHIVE_API="repos/$OWNER/$ARCHIVE"

pass=0
fail=0
pass_t() { pass=$((pass + 1)); printf 'PASS  %s\n' "$1"; }
fail_t() { fail=$((fail + 1)); printf 'FAIL  %s\n' "$1"; }
expect_ok() { local d=$1; shift; if "$@" >/dev/null 2>&1; then pass_t "$d"; else fail_t "$d"; fi; }
expect_fail() { local d=$1; shift; if "$@" >/dev/null 2>&1; then fail_t "$d (unexpectedly succeeded)"; else pass_t "$d"; fi; }
expect_msg() {
  local d=$1 pat=$2 out rc
  shift 2
  out=$("$@" 2>&1)
  rc=$?
  if [ "$rc" -eq 0 ]; then
    fail_t "$d (succeeded)"
  elif printf '%s' "$out" | grep -q "$pat"; then
    pass_t "$d"
  else
    fail_t "$d (got: $out)"
  fi
}

# ---------------------------------------------------------------- fixtures
GIT_ENV=(GIT_AUTHOR_NAME=tester GIT_AUTHOR_EMAIL=tester@example.com GIT_COMMITTER_NAME=tester GIT_COMMITTER_EMAIL=tester@example.com)

git init -q "$TMP/src"
git -C "$TMP/src" config user.name tester
git -C "$TMP/src" config user.email tester@example.com
echo hello > "$TMP/src/a.txt"
git -C "$TMP/src" add -A
git -C "$TMP/src" commit -qm initial
A=$(git -C "$TMP/src" rev-parse HEAD)
T=$(git -C "$TMP/src" rev-parse 'HEAD^{tree}')
OBJS=$(git -C "$TMP/src" rev-list --objects HEAD | wc -l | tr -d ' ')
B=$(env "${GIT_ENV[@]}" git -C "$TMP/src" commit-tree "$T" -m "same tree, different commit")

git init -q --bare "$TMP/bareA"
git -C "$TMP/src" push -q "$TMP/bareA" HEAD:refs/heads/main
git init -q --bare "$TMP/bareB"
git -C "$TMP/src" push -q "$TMP/bareB" "$B:refs/heads/main"
git init -q --bare "$TMP/bareExtra"
git -C "$TMP/src" push -q "$TMP/bareExtra" HEAD:refs/heads/main
git --git-dir="$TMP/bareExtra" update-ref refs/heads/extra "$A"

mk_manifest() { # <file> <commit> <tree>
  cat > "$1" <<JSON
{
  "schema_version": 1,
  "repo": "$OWNER/$NAME",
  "staged_repo_id": 111,
  "archive": "$OWNER/$ARCHIVE",
  "archive_repo_id": 222,
  "commit": "$2",
  "tree": "$3",
  "file_count": 1,
  "object_count": $OBJS,
  "ci_run_id": 999,
  "ci_runner": "GitHub Actions 1",
  "ci_conclusion": "success",
  "reviewer": "reviewer",
  "verdict": "PASS",
  "approved_at": "2026-12-02T00:00:00Z"
}
JSON
}

fake_state() { # <dir> [staged-vis] [archive-vis] [runners]
  local d=$1
  mkdir -p "$d/staged" "$d/archive"
  echo 111 > "$d/staged/id"
  echo "${2:-private}" > "$d/staged/visibility"
  echo 222 > "$d/archive/id"
  echo "${3:-private}" > "$d/archive/visibility"
  echo "${4:-0}" > "$d/runner_count"
  echo 999 > "$d/run_id"
  echo "$A" > "$d/run_sha"
  echo success > "$d/run_conclusion"
  echo "GitHub Actions 1" > "$d/run_runner"
}

fin() { # <state-dir> <manifest> [args...]  (uses bareA)
  local st=$1 m=$2
  shift 2
  FAKE_GH_STATE="$st" "$ROOT/finalize-public.sh" --state "$m" "$@"
}
rec() { # <state-dir> [args...]  (uses bareA)
  local st=$1
  shift
  FAKE_GH_STATE="$st" "$ROOT/record-approval.sh" "$@"
}

mk_manifest "$TMP/good.json" "$A" "$T"
mk_manifest "$TMP/badcommit.json" "$B" "$T"

# ------------------------------------------------------- refs / fsck / grep
expect_ok "refs: exactly main at the approved commit" \
  refs_exactly_main "$A"$'\t'"refs/heads/main" "$A"
expect_fail "refs: an extra branch is rejected" \
  refs_exactly_main "$A"$'\t'"refs/heads/main"$'\n'"$B"$'\t'"refs/heads/extra" "$A"
expect_fail "refs: a different main is rejected" \
  refs_exactly_main "$B"$'\t'"refs/heads/main" "$A"
expect_fail "refs: empty ls-remote output is rejected" \
  refs_exactly_main "" "$A"

git clone -q "file://$TMP/bareA" "$TMP/clean"
expect_ok "fsck: clean clone" check_fsck_clean "$TMP/clean"
cp -R "$TMP/src" "$TMP/broken"
BROKEN_OBJ=$(find "$TMP/broken/.git/objects" -type f -path '*/objects/??/*' | head -1)
chmod u+w "$BROKEN_OBJ"
: > "$BROKEN_OBJ"
LINES=$(git -C "$TMP/broken" fsck --full --unreachable --no-reflogs 2>/dev/null | wc -l | tr -d ' ')
expect_msg "fsck: corrupt object fails even with $LINES stdout lines" "fsck" \
  check_fsck_clean "$TMP/broken"

git clone -q "file://$TMP/bareA" "$TMP/sensitive"
printf 'see https://github.com/%s-%s/assets/1/a.png\n' user attachments > "$TMP/sensitive/b.txt"
git -C "$TMP/sensitive" add b.txt
git -C "$TMP/sensitive" -c user.name=t -c user.email=t@example.com commit -qm sensitive
expect_msg "tracked: attachment URL is detected" "sensitive string" check_tracked_clean "$TMP/sensitive"
expect_ok "tracked: clean clone" check_tracked_clean "$TMP/clean"
expect_fail "tracked: missing private scan pattern fails closed" \
  env -u RELEASE_PRIVATE_PATTERN bash -c 'source "$1/lib.sh"; check_tracked_clean "$2"' _ "$ROOT" "$TMP/clean"
printf '/%s/%s/Documents\n' Users fictional > "$TMP/sensitive/b.txt"
git -C "$TMP/sensitive" -c user.name=t -c user.email=t@example.com commit -qam home-path
expect_msg "tracked: absolute home path detected" "sensitive string" check_tracked_clean "$TMP/sensitive"
mkdir -p "$TMP/notrepo"
expect_msg "tracked: a failing git grep is not 'clean'" "git grep failed" check_tracked_clean "$TMP/notrepo"

git clone -q "file://$TMP/bareA" "$TMP/email"
echo more >> "$TMP/email/a.txt"
git -C "$TMP/email" add a.txt
GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=fixture-private-id@example.invalid GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=fixture-private-id@example.invalid \
  git -C "$TMP/email" commit -qm email
expect_msg "history: personal email is detected" "personal email" check_history_clean "$TMP/email"
expect_ok "history: clean clone" check_history_clean "$TMP/clean"
expect_msg "history: a failing git log is not 'clean'" "git log failed" check_history_clean "$TMP/notrepo"

expect_ok "set -e: clean tracked check does not abort" \
  bash -ec 'source "$1/lib.sh"; check_tracked_clean "$2"' _ "$ROOT" "$TMP/clean"
expect_ok "set -e: clean history check does not abort" \
  bash -ec 'source "$1/lib.sh"; check_history_clean "$2"' _ "$ROOT" "$TMP/clean"
expect_ok "set -e: clean fsck check does not abort" \
  bash -ec 'source "$1/lib.sh"; check_fsck_clean "$2"' _ "$ROOT" "$TMP/clean"
expect_msg "set -e: corrupt fsck exits non-zero" "fsck" \
  bash -ec 'source "$1/lib.sh"; check_fsck_clean "$2"' _ "$ROOT" "$TMP/broken"

# ------------------------------------------------------------ clone checks
expect_ok "clone: approved commit and tree" verify_clone "file://$TMP/bareA" "$A" "$T" "-" "$TMP/c1" 1
expect_msg "clone: same tree but a different HEAD commit is rejected" "HEAD is" \
  verify_clone "file://$TMP/bareB" "$A" "$T" "-" "$TMP/c2" 1
expect_msg "clone: wrong tree is rejected" "tree is" \
  verify_clone "file://$TMP/bareA" "$A" "$B" "-" "$TMP/c3" 1
expect_ok "clone: object count matches" verify_clone "file://$TMP/bareA" "$A" "$T" "$OBJS" "$TMP/c4" 1
expect_msg "clone: object count mismatch is rejected" "object count" \
  verify_clone "file://$TMP/bareA" "$A" "$T" "$((OBJS + 1))" "$TMP/c5" 1

# --------------------------------------------------- git/curl environment
expect_fail "git_anon: inherited GIT_CONFIG_COUNT is stripped" \
  env GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=evil.setting GIT_CONFIG_VALUE_0=1 \
  bash -ec 'source "$1/lib.sh"; git_anon config --get evil.setting' _ "$ROOT"
HELPERS=$(env GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=credential.helper GIT_CONFIG_VALUE_0=osxkeychain \
  bash -ec 'source "$1/lib.sh"; git_anon config --get-all credential.helper' _ "$ROOT" 2>/dev/null)
if [ -z "$HELPERS" ]; then
  pass_t "git_anon: inherited credential helpers are gone"
else
  fail_t "git_anon: inherited credential helpers are gone"
fi
mkdir -p "$TMP/curlhome"
echo 'thisisnotavalidoption' > "$TMP/curlhome/.curlrc"
expect_ok "curl_anon: ignores the user .curlrc" \
  env HOME="$TMP/curlhome" bash -ec 'source "$1/lib.sh"; curl_anon --version >/dev/null' _ "$ROOT"

# -------------------------------------------------------------- manifest
expect_ok "manifest: valid" python3 "$ROOT/manifest.py" validate "$TMP/good.json" "$OWNER/$NAME" "$OWNER/$ARCHIVE"
bad_manifest() { # <name> <python-snippet>
  python3 - "$TMP/good.json" "$TMP/$1.json" "$2" <<'PY'
import json, sys
src, dst, snippet = sys.argv[1], sys.argv[2], sys.argv[3]
data = json.load(open(src))
exec(snippet)
json.dump(data, open(dst, "w"))
PY
  expect_fail "manifest: $1 rejected" python3 "$ROOT/manifest.py" validate "$TMP/$1.json" "$OWNER/$NAME" "$OWNER/$ARCHIVE"
}
bad_manifest "verdict" "data['verdict']='FAIL'"
bad_manifest "repo" "data['repo']='someone/else'"
bad_manifest "archive" "data['archive']='someone/else'"
bad_manifest "missing-key" "data.pop('commit')"
bad_manifest "string-id" "data['staged_repo_id']='111'"
bad_manifest "runner" "data['ci_runner']='mac-studio-h3-studio'"
bad_manifest "conclusion" "data['ci_conclusion']='failure'"
bad_manifest "timestamp" "data['approved_at']='yesterday'"

# --------------------------------------------------------- snapshot drift
fake_state "$TMP/s1"
snap1() { FAKE_GH_STATE="$TMP/s1" snapshot_fast "$STAGED_API" "$ARCHIVE_API" "file://$TMP/bareA" 999 "$A"; }
if snap1 > "$TMP/snap1"; then pass_t "snapshot: initial state"; else fail_t "snapshot: initial state"; fi
git --git-dir="$TMP/bareExtra" update-ref refs/heads/extra2 "$A"
FAKE_GH_STATE="$TMP/s1" snapshot_fast "$STAGED_API" "$ARCHIVE_API" "file://$TMP/bareExtra" 999 "$A" > "$TMP/snap_refdrift" 2>/dev/null
if [ -s "$TMP/snap_refdrift" ]; then fail_t "snapshot: extra ref should abort"; else pass_t "snapshot: extra ref aborts the snapshot"; fi

echo 1 > "$TMP/s1/runner_count"
if snap1 > "$TMP/snap_runner" 2>/dev/null && ! cmp -s "$TMP/snap1" "$TMP/snap_runner"; then
  pass_t "snapshot: runner-count drift changes the snapshot"
else
  fail_t "snapshot: runner-count drift changes the snapshot"
fi
echo 0 > "$TMP/s1/runner_count"
echo public > "$TMP/s1/archive/visibility"
if snap1 > "$TMP/snap_vis" 2>/dev/null && ! cmp -s "$TMP/snap1" "$TMP/snap_vis"; then
  pass_t "snapshot: archive-visibility drift changes the snapshot"
else
  fail_t "snapshot: archive-visibility drift changes the snapshot"
fi
echo private > "$TMP/s1/archive/visibility"
echo 333 > "$TMP/s1/staged/id"
if snap1 > "$TMP/snap_id" 2>/dev/null && ! cmp -s "$TMP/snap1" "$TMP/snap_id"; then
  pass_t "snapshot: repo-id drift changes the snapshot"
else
  fail_t "snapshot: repo-id drift changes the snapshot"
fi
echo 111 > "$TMP/s1/staged/id"

FAKE_GH_STATE="$TMP/s1" snapshot_fast "$STAGED_API" "$ARCHIVE_API" "file://$TMP/bareB" 999 "$A" >/dev/null 2>&1
if [ $? -ne 0 ]; then pass_t "snapshot: moved main is rejected"; else fail_t "snapshot: moved main is rejected"; fi

# ------------------------------------------------------ record-approval
fake_state "$TMP/r1"
expect_ok "record: explicit reviewed inputs accepted" \
  rec "$TMP/r1" --commit "$A" --tree "$T" --staged-id 111 --archive-id 222 --run-id 999 \
      --verdict PASS --reviewer reviewer --out "$TMP/r1/approved.json"
expect_ok "record: written manifest validates" \
  python3 "$ROOT/manifest.py" validate "$TMP/r1/approved.json" "$OWNER/$NAME" "$OWNER/$ARCHIVE"

fake_state "$TMP/r2"
expect_msg "record: wrong commit is rejected" "refs" \
  rec "$TMP/r2" --commit "$B" --tree "$T" --staged-id 111 --archive-id 222 --run-id 999 \
      --verdict PASS --reviewer reviewer --out "$TMP/r2/approved.json"

fake_state "$TMP/r3"
expect_msg "record: wrong staged id is rejected" "staged repo id" \
  rec "$TMP/r3" --commit "$A" --tree "$T" --staged-id 999 --archive-id 222 --run-id 999 \
      --verdict PASS --reviewer reviewer --out "$TMP/r3/approved.json"

fake_state "$TMP/r4"
expect_msg "record: unknown run id is rejected" "not found" \
  rec "$TMP/r4" --commit "$A" --tree "$T" --staged-id 111 --archive-id 222 --run-id 1000 \
      --verdict PASS --reviewer reviewer --out "$TMP/r4/approved.json"

fake_state "$TMP/r5"
expect_msg "record: missing --tree is rejected" "required" \
  rec "$TMP/r5" --commit "$A" --tree "" --staged-id 111 --archive-id 222 --run-id 999 \
      --verdict PASS --reviewer reviewer --out "$TMP/r5/approved.json"

# ----------------------------------------------- finalize integration
fake_state "$TMP/f1"
if fin "$TMP/f1" "$TMP/good.json" --dry-run >/dev/null 2>&1; then
  pass_t "finalize: valid manifest + live state passes dry run"
else
  fail_t "finalize: valid manifest + live state passes dry run"
fi
[ ! -e "$TMP/f1/flipped" ] && pass_t "finalize: dry run does not flip" || fail_t "finalize: dry run does not flip"

expect_ok "legacy DRY_RUN=1 stops before publication" env DRY_RUN=1 FAKE_GH_STATE="$TMP/f1" "$ROOT/finalize-public.sh" --state "$TMP/good.json"
expect_ok "legacy dry run leaves repository private" test ! -e "$TMP/f1/flipped"
expect_ok "record: quoted reviewer name" rec "$TMP/r1" --commit "$A" --tree "$T" --staged-id 111 --archive-id 222 --run-id 999 --verdict PASS --reviewer 'A "B"' --out "$TMP/r1/quoted.json"
expect_ok "anonymous checks ignore a conflicting GIT_DIR" env GIT_DIR="$TMP/bareB" bash -c 'source "$1/lib.sh"; verify_clone "$2" "$3" "$4" - "$5" 1' _ "$ROOT" "file://$TMP/bareA" "$A" "$T" "$TMP/isolated"

fake_state "$TMP/f2"
expect_msg "finalize: wrong approved commit is rejected" "refs" \
  fin "$TMP/f2" "$TMP/badcommit.json" --dry-run
[ ! -e "$TMP/f2/flipped" ] && pass_t "finalize: wrong commit does not flip" || fail_t "finalize: wrong commit does not flip"

fake_state "$TMP/not-hosted"
echo 'Local runners' > "$TMP/not-hosted/run_group"
expect_msg "record: a hosted-looking name in a different group is rejected" "GitHub-hosted runner" \
  rec "$TMP/not-hosted" --commit "$A" --tree "$T" --staged-id 111 --archive-id 222 --run-id 999 --verdict PASS --reviewer reviewer --out "$TMP/not-hosted/state.json"

fake_state "$TMP/f3"
python3 - "$TMP/good.json" "$TMP/f3/bad.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1])); d["verdict"] = "FAIL"; json.dump(d, open(sys.argv[2], "w"))
PY
expect_msg "finalize: invalid manifest is rejected before any remote read" "manifest" \
  fin "$TMP/f3" "$TMP/f3/bad.json" --dry-run
[ ! -e "$TMP/f3/flipped" ] && pass_t "finalize: invalid manifest does not flip" || fail_t "finalize: invalid manifest does not flip"

fake_state "$TMP/f4"
echo 1 > "$TMP/f4/runner_count"
expect_msg "finalize: runner drift is rejected" "runner_count" \
  fin "$TMP/f4" "$TMP/good.json" --dry-run
[ ! -e "$TMP/f4/flipped" ] && pass_t "finalize: runner drift does not flip" || fail_t "finalize: runner drift does not flip"

fake_state "$TMP/f5"
touch "$TMP/f5/drift_runner_second"
echo 0 > "$TMP/f5/runner_hits"
expect_msg "finalize: drift between snapshots aborts before the flip" "remote state changed" \
  fin "$TMP/f5" "$TMP/good.json" --dry-run
[ ! -e "$TMP/f5/flipped" ] && pass_t "finalize: snapshot drift does not flip" || fail_t "finalize: snapshot drift does not flip"

fake_state "$TMP/f6"
git config --global --unset-all url."file://$TMP/bareA".insteadOf
FAKE_GH_STATE="$TMP/f6" GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0="url.file://$TMP/bareExtra.insteadOf" GIT_CONFIG_VALUE_0="git@github.com:testowner/testrepo.git" "$ROOT/finalize-public.sh" --state "$TMP/good.json" --dry-run >/dev/null 2>&1
if [ $? -ne 0 ]; then pass_t "finalize: extra ref on the staged repo is rejected"; else fail_t "finalize: extra ref on the staged repo is rejected"; fi
[ ! -e "$TMP/f6/flipped" ] && pass_t "finalize: extra ref does not flip" || fail_t "finalize: extra ref does not flip"

git config --global url."file://$TMP/bareA".insteadOf git@github.com:testowner/testrepo.git
fake_state "$TMP/f8"
python3 - "$TMP/good.json" "$TMP/f8/files.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1])); d["file_count"] = 2; json.dump(d, open(sys.argv[2], "w"))
PY
expect_msg "finalize: file-count mismatch is rejected" "file count" \
  fin "$TMP/f8" "$TMP/f8/files.json" --dry-run

fake_state "$TMP/f9"
python3 - "$TMP/good.json" "$TMP/f9/objects.json" "$OBJS" <<'PY'
import json, sys
d = json.load(open(sys.argv[1])); d["object_count"] = int(sys.argv[3]) + 1; json.dump(d, open(sys.argv[2], "w"))
PY
expect_msg "finalize: object-count mismatch is rejected" "object count" \
  fin "$TMP/f9" "$TMP/f9/objects.json" --dry-run

fake_state "$TMP/f7" private public
expect_msg "finalize: public archive is rejected" "archive_visibility" \
  fin "$TMP/f7" "$TMP/good.json" --dry-run

# ----------------------------------------------------------------- summary
echo
echo "passed: $pass  failed: $fail"
[ "$fail" -eq 0 ]
