#!/usr/bin/env python3
"""Find the project config: print its path, or exit 1 with a reason.

Walks up from --start (default: the working directory). Inside the home folder it stops at home;
outside it, it stops at the start folder's git root (the nearest folder above holding .git), or
checks the start folder alone when there is no repository, so a file planted higher up (a shared
drive's root, /tmp) is never read. In each folder it tries, in order: .claude/session-herder.json,
.session-herder.json, and the names used before the 1.0.2 rename, .claude/orchestrator.json and
.orchestrator.json. The nearest folder holding one wins, so a project keeps working under its old
config name. The config decides commands the coordinator runs, so a file is used only when the
current user owns it, no one else can write it, and it is not in a folder others can write to;
a file skipped for that is named on its own line.

Exit 0: found (first line is the absolute path). Exit 1: none found. Exit 2: bad arguments.
"""
import argparse
import os
import stat
import sys

NAMES = (".claude/session-herder.json", ".session-herder.json")
OLD_NAMES = (".claude/orchestrator.json", ".orchestrator.json")


def git_root(folder):
    """The nearest folder at or above this one holding .git. For a worktree (.git is a file naming
    <main>/.git/worktrees/<name>), the main checkout, since a desktop app's worktrees sit inside it
    and the project's config is the main checkout's."""
    while True:
        dot_git = os.path.join(folder, ".git")
        if os.path.isfile(dot_git):
            try:
                with open(dot_git, encoding="utf-8") as f:
                    gitdir = f.read().strip().removeprefix("gitdir:").strip()
                gitdir = os.path.realpath(os.path.join(folder, gitdir))
                if os.path.basename(os.path.dirname(gitdir)) == "worktrees":
                    return os.path.dirname(os.path.dirname(os.path.dirname(gitdir)))
            except OSError:
                pass
            return folder
        if os.path.isdir(dot_git):
            return folder
        parent = os.path.dirname(folder)
        if parent == folder:
            return None
        folder = parent


def unsafe(path):
    """Why this file may not be trusted as a config, or None."""
    try:
        st = os.stat(path)
        if st.st_uid != os.getuid():
            return "owned by another user"
        if st.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
            return "writable by others"
        if os.stat(os.path.dirname(path)).st_mode & stat.S_IWOTH:
            return "in a folder anyone can write to"
    except OSError as e:
        return f"unreadable ({e.strerror})"
    return None


def find(start, home=None, skipped=None):
    """(path, is_old_name) for the nearest trusted config, or (None, False). Untrusted files found
    on the way are appended to `skipped` as (path, reason)."""
    folder = os.path.realpath(start)
    home = os.path.realpath(home or os.path.expanduser("~"))
    stop = home if (folder == home or folder.startswith(home + os.sep)) else (git_root(folder) or folder)
    while True:
        for name in NAMES + OLD_NAMES:
            path = os.path.join(folder, name)
            if os.path.isfile(path):
                why = unsafe(path)
                if why is None:
                    return path, name in OLD_NAMES
                if skipped is not None:
                    skipped.append((path, why))
        parent = os.path.dirname(folder)
        if folder == stop or parent == folder:
            return None, False
        folder = parent


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--start", default=os.getcwd(), help="folder to start from (default: cwd)")
    a = ap.parse_args(argv)
    skipped = []
    path, old = find(a.start, skipped=skipped)
    for p, why in skipped:
        print(f"skipped {p}: {why}")
    if not path:
        print(f"no config: none of {', '.join(NAMES + OLD_NAMES)} usable in {a.start} or above")
        return 1
    print(path)
    if old:
        print(f"note: found under the name used before 1.0.2; {NAMES[0]} is the current name")
    return 0


if __name__ == "__main__":
    sys.exit(main())
