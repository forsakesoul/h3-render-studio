# H3 Studio release tooling

## 1. B2 review items → fixes

1. **Approval derived from a mutable ref / latest run**
   - `record-approval.sh` now requires explicit inputs and compares them with live values:
     `--commit`, `--tree`, `--staged-id`, `--archive-id`, `--run-id`, `--verdict PASS`, `--reviewer`.
   - The run ID is not "the latest": the script fetches that exact run and requires `head_sha == --commit`, `conclusion == success`, hosted runner.
   - The refs are checked as a whole: exactly one `refs/heads/main` at `--commit`.
   - `finalize-public.sh` validates the manifest through `manifest.py`: schema keys/types, `schema_version`, `verdict == PASS`, repo name, archive name, ids, SHA shape, counts, hosted runner, `success`, timestamp.

2. **Only ID/visibility rechecked after the slow clone**
   - `finalize-public.sh` takes a full snapshot before the slow clone and a second snapshot immediately before the flip. The snapshot covers repo id, repo visibility, archive id, archive visibility, refs digest (refs must be exactly `main` at the approved commit), runner count, run id, run head SHA, conclusion and runner name.
   - The second snapshot must be byte-identical to the first and must still match the manifest; otherwise the script aborts before any mutation.
   - Documented **remote-write freeze**: no push, ref add/delete, settings/visibility change, CI re-run or repo delete/recreate during finalize. The script states explicitly that GitHub has no atomic read-and-flip and that a local lock cannot block remote writes.

3. **fsck/grep errors treated as clean**
   - `lib.sh` checks exit status explicitly:
     - `check_fsck_clean`: non-zero fsck, non-empty unreachable output, or `error`/`fatal` on stderr all fail; a corrupt object with **0 stdout lines** no longer passes.
     - `check_history_clean`: failing `git log` fails; `grep` exit 0/1/other are distinguished.
     - `check_tracked_clean`: `git grep` 0 = found, 1 = clean, anything else = failure.
   - Regression tests cover corrupt-object fsck, failing git log, failing git grep, and `set -e` behavior.

4. **Anonymous verification could inherit Apple Git / curl config**
   - `git_anon` removes every inherited `GIT_*` variable (including `GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_n`, `GIT_CONFIG_VALUE_n`), sets `GIT_CONFIG_NOSYSTEM=1`, `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_TERMINAL_PROMPT=0`, `GIT_ASKPASS=/bin/false`, and runs git with `-c credential.helper=` and `-c credential.interactive=false`.
   - `curl_anon` uses `curl -q`, ignoring the user's `.curlrc`.
   - `verify-public.sh` does a full (not shallow) clone, compares clone HEAD to the approved commit (so a different commit with the same tree is rejected), and re-checks refs, tree, object count, fsck, identities and tracked files.

## 2. Workflow after a reviewer PASS

Keep the extended regular expression for private identifiers in the local release environment. Include the historical email username and local account name from the private audit. The scan also checks home paths, attachment URLs and the known email domain. Use the staging script only for initial migration, with WORKDIR and PR_HEAD pointing to the reviewed source checkout and merged PR commit.

PR CI verifies the proposed tree. Publication requires a separately reviewed single-root main, a successful run for that exact SHA, and the sole advertised main ref. A normal merge or a retained pull-request ref does not meet those conditions.

```bash
cd "$(git rev-parse --show-toplevel)/release/h3-studio"

# Supply the private identifier pattern from your local review notes.
: "${RELEASE_PRIVATE_PATTERN:?Set the private extended regular expression}"
export RELEASE_PRIVATE_PATTERN

# 1) freeze the exact reviewed candidate (all values are explicit)
./record-approval.sh \
  --commit "$REVIEWED_COMMIT" \
  --tree "$REVIEWED_TREE" \
  --staged-id "$STAGED_ID" \
  --archive-id "$ARCHIVE_ID" \
  --run-id "$REVIEWED_RUN" \
  --verdict PASS \
  --reviewer "<reviewer-name>"

# 2) rehearse every check without flipping
./finalize-public.sh --state approved-state.json --dry-run

# 3) flip + anonymous verification (only after the reviewer's final go)
./finalize-public.sh --state approved-state.json
```

The legacy `DRY_RUN=1` also runs all preflight checks without publishing.

The manifest is `approved-state.json` (schema version 1, includes the reviewed commit/tree, both repo ids, file/object counts, run id/runner/conclusion, reviewer and verdict). `finalize-public.sh` refuses to run without a valid manifest.

### Remote-write freeze (practical)

Before the non-dry run:

1. Stop any other session/agent that could push to either repo, change settings, or re-run CI.
2. Do not run `publish.sh`, `record-approval.sh`, or another `finalize-public.sh` during the window.
3. Keep the machine awake and online; the window is clone + two snapshots + flip, roughly 1–2 minutes.
4. After the flip, `finalize-public.sh` runs `verify-public.sh`; then do the browser checklist.

Residual race: GitHub has no atomic check-and-flip. The script's pre-flip snapshot aborts on drift, but a write that lands after the snapshot is outside any local lock. If post-flip verification fails, flip back immediately with
`gh repo edit forsakesoul/h3-render-studio --visibility private --accept-visibility-change-consequences`
and treat the candidate as unreviewed.

## 3. Regression tests

```bash
./tests/run-tests.sh     # isolated, no network
```

Fixtures are local bare repositories plus `tests/fake-gh` (a state-file gh stand-in); no GitHub API calls, no pushes, no visibility changes. Evidence includes:

- fsck: corrupt object with 0 stdout lines → fails (old logic would pass)
- grep/history: failing command → not clean; sensitive string/email → detected
- refs: extra branch, wrong main, empty output → rejected
- snapshot drift: extra ref, runner count, archive visibility, repo id → snapshot differs/aborts
- finalize: wrong approved commit (same tree), invalid manifest, runner drift, drift between snapshots, extra ref, public archive → abort **and no flip marker**
- record: explicit inputs accepted; wrong commit/staged id/run id and missing input rejected
- env: inherited `GIT_CONFIG_COUNT` stripped, credential helpers gone, `.curlrc` ignored

## macOS connector download

On macOS, run `release/h3-studio/connector/build.sh <release-tag> <new-output-path>` with Node.js and npm available. The runtime and web client come from the supplied Git revision. The app wrapper and dependency checks come from the packaging checkout. CI builds an ad-hoc-signed copy for testing. For distribution, set `SIGN_IDENTITY` to a Developer ID Application identity and `NOTARY_PROFILE` to an authorized notarytool Keychain profile. The script signs, submits, staples and assesses the app before producing the ZIP.

Attach the verified file to its matching release as `H3-Studio-macOS.zip`. The web download button uses that asset name on the latest release. Confirm the public download matches the built ZIP before publishing a new release as latest.
