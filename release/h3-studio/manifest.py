#!/usr/bin/env python3
"""Validate and read the H3 Studio release approval manifest.

Usage:
  manifest.py validate <file> <owner/repo> <owner/archive>
  manifest.py get <file> <key>

Exit codes: 0 ok, 2 invalid / unreadable.
"""

import json
import re
import sys

HEX40 = re.compile(r"^[0-9a-f]{40}$")
ISO8601 = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

SCHEMA = {
    "schema_version": int,
    "repo": str,
    "staged_repo_id": int,
    "archive": str,
    "archive_repo_id": int,
    "commit": str,
    "tree": str,
    "file_count": int,
    "object_count": int,
    "ci_run_id": int,
    "ci_runner": str,
    "ci_conclusion": str,
    "reviewer": str,
    "verdict": str,
    "approved_at": str,
}


def fail(msg):
    print(f"manifest: {msg}", file=sys.stderr)
    sys.exit(2)


def load(path):
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception as exc:  # noqa: BLE001 - surface any read/parse error
        fail(f"cannot read {path}: {exc}")
    if not isinstance(data, dict):
        fail("root is not a JSON object")
    return data


def validate(data, repo, archive):
    for key, kind in SCHEMA.items():
        if key not in data:
            fail(f"missing key: {key}")
        # bool is a subclass of int; require the exact type.
        if type(data[key]) is not kind:  # noqa: E721 - deliberate strictness
            fail(f"{key} must be {kind.__name__}, got {type(data[key]).__name__}")

    if data["schema_version"] != 1:
        fail(f"schema_version must be 1, got {data['schema_version']}")
    if data["verdict"] != "PASS":
        fail(f"verdict must be PASS, got {data['verdict']!r}")
    if data["repo"] != repo:
        fail(f"repo is {data['repo']!r}, expected {repo!r}")
    if data["archive"] != archive:
        fail(f"archive is {data['archive']!r}, expected {archive!r}")
    if not HEX40.match(data["commit"]):
        fail("commit is not a 40-char lowercase hex SHA")
    if not HEX40.match(data["tree"]):
        fail("tree is not a 40-char lowercase hex SHA")
    if not 0 < data["staged_repo_id"]:
        fail("staged_repo_id must be positive")
    if not 0 < data["archive_repo_id"]:
        fail("archive_repo_id must be positive")
    if data["staged_repo_id"] == data["archive_repo_id"]:
        fail("staged_repo_id and archive_repo_id must differ")
    if not 0 < data["file_count"]:
        fail("file_count must be positive")
    if not 0 < data["object_count"]:
        fail("object_count must be positive")
    if not 0 < data["ci_run_id"]:
        fail("ci_run_id must be positive")
    if not data["ci_runner"].startswith("GitHub Actions"):
        fail(f"ci_runner must be a GitHub-hosted runner, got {data['ci_runner']!r}")
    if data["ci_conclusion"] != "success":
        fail(f"ci_conclusion must be success, got {data['ci_conclusion']!r}")
    if not data["reviewer"].strip():
        fail("reviewer must not be empty")
    if not ISO8601.match(data["approved_at"]):
        fail("approved_at must be an ISO-8601 UTC timestamp like 2026-12-02T00:00:00Z")


def main(argv):
    if len(argv) < 2:
        fail("usage: manifest.py validate <file> <repo> <archive> | get <file> <key>")
    cmd = argv[1]
    if cmd == "validate":
        if len(argv) != 5:
            fail("usage: manifest.py validate <file> <repo> <archive>")
        data = load(argv[2])
        validate(data, argv[3], argv[4])
        print("manifest ok")
        return 0
    if cmd == "get":
        if len(argv) != 4:
            fail("usage: manifest.py get <file> <key>")
        data = load(argv[2])
        if argv[3] not in data:
            fail(f"missing key: {argv[3]}")
        value = data[argv[3]]
        if isinstance(value, bool):
            print("true" if value else "false")
        else:
            print(value)
        return 0
    fail(f"unknown command: {cmd}")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
