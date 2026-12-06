#!/usr/bin/env python3
"""Copy the carry-on skill into this repository from the carry-on repository, at a named commit.

carry-on is edited only in its own repository (https://github.com/Terryc21/carry-on). This bundle
holds a copy, so Session Herder and the carry-on it depends on install together. The copy is
recorded in `carry-on.lock.json` (source commit and a content hash), and `--check` fails if the copy
here no longer matches that hash, which is how an edit made in this repository by mistake is caught.

Usage, from this repository's root:
  python3 tools/sync_carry_on.py --source <carry-on checkout> [--rev main]   # copy, update the lock
  python3 tools/sync_carry_on.py --check                                     # verify the copy

Exit status: 0 on success, 1 when --check finds a mismatch, 2 on a usage or git error.
"""

import argparse
import datetime
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import io
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = "skills/carry-on"
LOCK = "carry-on.lock.json"
SOURCE_URL = "https://github.com/Terryc21/carry-on"
IGNORED_PARTS = {"__pycache__", ".DS_Store"}


def content_hash(folder: Path) -> str:
    """SHA-256 over every file's relative path and bytes, in sorted order; caches are ignored."""
    h = hashlib.sha256()
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        rel = path.relative_to(folder)
        if IGNORED_PARTS.intersection(rel.parts) or path.suffix == ".pyc":
            continue
        h.update(rel.as_posix().encode() + b"\0")
        h.update(path.read_bytes() + b"\0")
    return h.hexdigest()


def git(source: Path, *args: str, binary: bool = False):
    res = subprocess.run(["git", "-C", str(source), *args], capture_output=True)
    if res.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {res.stderr.decode(errors='replace').strip()}")
    return res.stdout if binary else res.stdout.decode().strip()


def sync(root: Path, source: Path, rev: str) -> None:
    commit = git(source, "rev-parse", "--verify", f"{rev}^{{commit}}")
    git(source, "rev-parse", "--verify", f"{commit}:{SKILL}")  # the skill exists at that commit
    archive = git(source, "archive", "--format=tar", commit, SKILL, binary=True)
    dest = root / SKILL
    if dest.exists():
        shutil.rmtree(dest)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(root, filter="data")
    lock = {
        "_about": "carry-on is edited in its own repository; this folder is a copy. "
                  "Re-sync with tools/sync_carry_on.py, never edit it here.",
        "source": SOURCE_URL,
        "commit": commit,
        "synced_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "sha256": content_hash(dest),
    }
    (root / LOCK).write_text(json.dumps(lock, indent=2) + "\n")
    print(f"synced {SKILL} from {commit[:12]}; sha256 {lock['sha256'][:12]}")


def check(root: Path) -> int:
    lock_path, dest = root / LOCK, root / SKILL
    if not lock_path.exists() or not dest.exists():
        print(f"missing {LOCK} or {SKILL}; run a sync first", file=sys.stderr)
        return 1
    lock = json.loads(lock_path.read_text())
    actual = content_hash(dest)
    if actual != lock.get("sha256"):
        print(f"{SKILL} differs from the copy recorded in {LOCK} (commit {lock.get('commit', '?')[:12]}).\n"
              f"Edit carry-on in its own repository and re-sync; do not edit it here.", file=sys.stderr)
        return 1
    print(f"{SKILL} matches {LOCK} (carry-on {lock['commit'][:12]})")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", type=Path, help="a checkout of the carry-on repository")
    ap.add_argument("--rev", default="main", help="the commit or branch to copy (default: main)")
    ap.add_argument("--check", action="store_true", help="verify the copy against the lock file")
    ap.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.check:
        return check(a.root)
    if not a.source:
        ap.error("--source is required unless --check is given")
    sync(a.root, a.source.expanduser().resolve(), a.rev)
    return 0


if __name__ == "__main__":
    sys.exit(main())
