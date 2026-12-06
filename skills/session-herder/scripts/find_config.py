#!/usr/bin/env python3
"""Find the project config: print its path, or exit 1 with a reason.

Walks up from --start (default: the working directory), never above the home folder when it starts
inside it. In each folder it tries, in order: .claude/session-herder.json, .session-herder.json, and
the names used before the 1.0.2 rename, .claude/orchestrator.json and .orchestrator.json. The nearest
folder holding any of them wins, so a project keeps working under its old config name. When an old
name is the one found, a second line says so; renaming the file is the user's choice.

Exit 0: found (first line is the absolute path). Exit 1: none found. Exit 2: bad arguments.
"""
import argparse
import os
import sys

NAMES = (".claude/session-herder.json", ".session-herder.json")
OLD_NAMES = (".claude/orchestrator.json", ".orchestrator.json")


def find(start, home=None):
    """(path, is_old_name) for the nearest config, or (None, False)."""
    folder = os.path.realpath(start)
    home = os.path.realpath(home or os.path.expanduser("~"))
    inside_home = folder == home or folder.startswith(home + os.sep)
    while True:
        for name in NAMES + OLD_NAMES:
            path = os.path.join(folder, name)
            if os.path.isfile(path):
                return path, name in OLD_NAMES
        parent = os.path.dirname(folder)
        if parent == folder or (inside_home and folder == home):
            return None, False
        folder = parent


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--start", default=os.getcwd(), help="folder to start from (default: cwd)")
    a = ap.parse_args(argv)
    path, old = find(a.start)
    if not path:
        print(f"no config: none of {', '.join(NAMES + OLD_NAMES)} in {a.start} or above")
        return 1
    print(path)
    if old:
        print(f"note: found under the name used before 1.0.2; {NAMES[0]} is the current name")
    return 0


if __name__ == "__main__":
    sys.exit(main())
