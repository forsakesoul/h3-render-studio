#!/usr/bin/env bash
# Shared checks and helpers for the H3 Studio release tools.
#
# Sourced by record-approval.sh, finalize-public.sh, verify-public.sh and the
# regression tests. Callers provide OWNER/NAME/ARCHIVE, GH_BIN and the
# STAGED_API / ARCHIVE_API / STAGED_URL overrides.
#
# The checks below were added for the B2 review:
#   - fsck errors are not treated as "zero unreachable objects"
#   - a failing git log / grep is not treated as "clean"
#   - refs are checked as a whole, not only main
#   - git runs without inherited GIT_* config or credential helpers

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
log() { printf '\n== %s\n' "$*"; }
ok() { printf '  ok   %s\n' "$*"; }

# Keep release-specific personal identifiers outside the public source tree.
privacy_patterns() {
  [ -n "${RELEASE_PRIVATE_PATTERN:-}" ] || { echo "RELEASE_PRIVATE_PATTERN is required" >&2; return 2; }
  identity_pattern="($RELEASE_PRIVATE_PATTERN)|163[.]com"
  content_pattern="$identity_pattern|user[-]attachments|/[U]sers/[[:alnum:]_.-]+"
}

# Run git with every inherited GIT_* variable removed, no system/global config
# and an explicitly empty credential helper list. Used for anonymous clones.
git_anon() {
  env -i PATH="$PATH" HOME=/dev/null GIT_CONFIG_NOSYSTEM=1 \
    GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=/bin/false \
    git -c credential.helper= -c credential.interactive=false "$@"
}

# curl without the user's .curlrc / default config.
curl_anon() {
  env -i PATH="$PATH" HOME=/dev/null curl -q --no-progress-meter "$@"
}

# refs_exactly_main <ls-remote-output> <expected-commit>
# 0 = exactly refs/heads/main at the expected commit
# 1 = valid output but drifted
# 2 = command output missing / malformed
refs_exactly_main() {
  local out="$1" want="$2" n
  if [ -z "$out" ]; then
    echo "ls-remote returned no refs" >&2
    return 2
  fi
  n=$(printf '%s\n' "$out" | wc -l | tr -d ' ')
  if [ "$n" != 1 ]; then
    echo "expected exactly one ref, got $n: $out" >&2
    return 1
  fi
  if [ "$out" != "$want"$'\t'"refs/heads/main" ]; then
    echo "main is not $want: $out" >&2
    return 1
  fi
  return 0
}

# check_fsck_clean <git-dir>
# 0 = fsck succeeded and reported no unreachable objects
# 1 = reachable-but-unreachable-object drift
# 2 = fsck itself failed or reported errors (never silently "clean")
check_fsck_clean() {
  local dir="$1" out err rc
  out=$(mktemp) || return 2
  err=$(mktemp) || { rm -f "$out"; return 2; }
  if git_anon -C "$dir" fsck --full --unreachable --no-reflogs >"$out" 2>"$err"; then
    rc=0
  else
    rc=$?
  fi
  if [ "$rc" -ne 0 ]; then
    echo "git fsck failed (exit $rc): $(tr '\n' ' ' <"$err")" >&2
    rm -f "$out" "$err"
    return 2
  fi
  if [ -s "$out" ]; then
    echo "unreachable objects present: $(head -3 "$out" | tr '\n' ' ')" >&2
    rm -f "$out" "$err"
    return 1
  fi
  if grep -Eq '(^|[^[:alnum:]])(error|fatal)([^[:alnum:]]|$)' "$err"; then
    echo "git fsck reported errors: $(tr '\n' ' ' <"$err")" >&2
    rm -f "$out" "$err"
    return 2
  else
    rc=$?
    if [ "$rc" != 1 ]; then rm -f "$out" "$err"; return 2; fi
  fi
  rm -f "$out" "$err"
  return 0
}

# check_history_clean <git-dir>
# 0 = git log succeeded and commit identities are clean
# 1 = personal email found
# 2 = git log or grep failed (never silently "clean")
check_history_clean() {
  local dir="$1" emails err rc
  err=$(mktemp) || return 2
  if emails=$(git_anon -C "$dir" log --format='%ae %ce' 2>"$err"); then
    rc=0
  else
    rc=$?
  fi
  if [ "$rc" -ne 0 ]; then
    echo "git log failed (exit $rc): $(tr '\n' ' ' <"$err")" >&2
    rm -f "$err"
    return 2
  fi
  if [ -z "$emails" ]; then
    echo "git log returned no commits" >&2
    rm -f "$err"
    return 2
  fi
  privacy_patterns || { rm -f "$err"; return 2; }
  if printf '%s\n' "$emails" | grep -Eq "$identity_pattern"; then
    rc=0
  else
    rc=$?
  fi
  case "$rc" in
    0) echo "personal email found in commit identities" >&2; rm -f "$err"; return 1 ;;
    1) : ;;
    *) echo "grep failed (exit $rc)" >&2; rm -f "$err"; return 2 ;;
  esac
  rm -f "$err"
  return 0
}

# check_tracked_clean <git-dir>
# 0 = git grep succeeded and found nothing
# 1 = sensitive string found
# 2 = git grep itself failed (never silently "clean")
check_tracked_clean() {
  local dir="$1" err rc
  err=$(mktemp) || return 2
  privacy_patterns || { rm -f "$err"; return 2; }
  if git_anon -C "$dir" grep -I -q -E "$content_pattern" HEAD -- . 2>"$err"; then
    rc=0
  else
    rc=$?
  fi
  case "$rc" in
    0) echo "sensitive string found in tracked files" >&2; rm -f "$err"; return 1 ;;
    1) rm -f "$err"; return 0 ;;
    *) echo "git grep failed (exit $rc): $(tr '\n' ' ' <"$err")" >&2; rm -f "$err"; return 2 ;;
  esac
}

# verify_clone <url> <commit> <tree> <object-count|-> <dir> [anon(1)|auth(0)]
# Clone and validate HEAD, tree, commit count, object count, fsck, identities
# and tracked-file contents. 0 = matches, 1 = drift, 2 = command failure.
verify_clone() {
  local url="$1" commit="$2" tree="$3" objects="$4" dir="$5" anon="${6:-1}"
  local head t n objs
  if [ "$anon" = 1 ]; then
    git_anon clone -q "$url" "$dir" || { echo "anonymous clone failed: $url" >&2; return 2; }
  else
    git clone -q "$url" "$dir" || { echo "clone failed: $url" >&2; return 2; }
  fi
  head=$(git_anon -C "$dir" rev-parse HEAD) || return 2
  if [ "$head" != "$commit" ]; then
    echo "HEAD is $head, approved $commit" >&2
    return 1
  fi
  t=$(git_anon -C "$dir" rev-parse 'HEAD^{tree}') || return 2
  if [ "$t" != "$tree" ]; then
    echo "tree is $t, approved $tree" >&2
    return 1
  fi
  n=$(git_anon -C "$dir" rev-list --count HEAD) || return 2
  if [ "$n" != 1 ]; then
    echo "expected a single commit, got $n" >&2
    return 1
  fi
  if [ "$objects" != "-" ]; then
    objs=$(git_anon -C "$dir" rev-list --objects HEAD | wc -l | tr -d ' ') || return 2
    if [ "$objs" != "$objects" ]; then
      echo "object count is $objs, approved $objects" >&2
      return 1
    fi
  fi
  check_fsck_clean "$dir" || return $?
  check_history_clean "$dir" || return $?
  check_tracked_clean "$dir" || return $?
  return 0
}

# This candidate has one successful macos-15 job in the GitHub-hosted group.
hosted_runner() {
  "$GH_BIN" api "$1/actions/runs/$2/jobs" --jq '
    select(.total_count == 1) | .jobs[] |
    select(.runner_group_name == "GitHub Actions" and .labels == ["macos-15"] and .conclusion == "success") |
    .runner_name'
}

# snapshot_fast <staged-api> <archive-api> <staged-url> <run-id> <commit>
# Print the mutable remote state that must not change between the first check
# and the flip. Fails (non-zero) if any command fails or refs are not exactly
# refs/heads/main at <commit>.
snapshot_fast() {
  local sapi="$1" aapi="$2" url="$3" run="$4" commit="$5"
  local repo_id repo_vis archive_id archive_vis refs digest runners sha concl runner
  repo_id=$("$GH_BIN" api "$sapi" --jq .id) || { echo "gh api $sapi failed" >&2; return 2; }
  repo_vis=$("$GH_BIN" api "$sapi" --jq .visibility) || { echo "gh api $sapi visibility failed" >&2; return 2; }
  archive_id=$("$GH_BIN" api "$aapi" --jq .id) || { echo "gh api $aapi failed" >&2; return 2; }
  archive_vis=$("$GH_BIN" api "$aapi" --jq .visibility) || { echo "gh api $aapi visibility failed" >&2; return 2; }
  refs=$(git ls-remote --refs "$url") || { echo "git ls-remote $url failed" >&2; return 2; }
  refs_exactly_main "$refs" "$commit" || return $?
  digest=$(printf '%s\n' "$refs" | shasum -a 256 | cut -d' ' -f1) || return 2
  runners=$("$GH_BIN" api "$sapi/actions/runners" --jq .total_count) || { echo "gh api runners failed" >&2; return 2; }
  sha=$("$GH_BIN" api "$sapi/actions/runs/$run" --jq .head_sha) || { echo "gh api run $run failed" >&2; return 2; }
  concl=$("$GH_BIN" api "$sapi/actions/runs/$run" --jq .conclusion) || { echo "gh api run $run conclusion failed" >&2; return 2; }
  runner=$(hosted_runner "$sapi" "$run") || { echo "gh api run $run jobs failed" >&2; return 2; }
  printf 'repo_id=%s\nrepo_visibility=%s\narchive_id=%s\narchive_visibility=%s\nrefs_digest=%s\nrunner_count=%s\nci_run_id=%s\nci_head_sha=%s\nci_conclusion=%s\nci_runner=%s\n' \
    "$repo_id" "$repo_vis" "$archive_id" "$archive_vis" "$digest" "$runners" "$run" "$sha" "$concl" "$runner"
}

snap_get() { sed -n "s/^$2=//p" "$1"; }
