#!/usr/bin/env python3
"""Item claims: one running session per item (SKILL.md step 2, "Check that no one else owns it").

  claim.py claim ITEM [ITEM ...] --title TITLE [--note TEXT] [--take-over --said "<user's words>"]
  claim.py check ITEM [ITEM ...]
  claim.py release (ITEM [ITEM ...] | --all) [--said "<user's words>"]
  claim.py who [ITEM ...] [--json]
  Common: [--repo DIR] (default: the current folder)

A session claims an item (a ledger row such as A886, a review item such as A415-impl) before its
first commit for it. The claim names the session, its title, its worktree and branch. Another
session asking for the same item is refused while the holder is still running, and told who holds it.

Where claims live: one file shared by every worktree of the repository,
`<git common dir>/crew-chief-claims.jsonl` (append-only, under a lock). It is inside `.git`, so it is
never committed and needs no config: any session in any worktree of the repo finds the same file.

Who is running: a claim records the Claude Code process (`CLAUDE_PID`) and that process's start
time. The holder counts as running while a process with that id and that start time exists, so a
reused process id never keeps a claim alive. A claim made outside Claude Code (no `CLAUDE_PID`, no
`--pid`) has no process to watch and counts as running until it is released.

An item and its parts are one item: a claim on A415 blocks A415-impl and the reverse, because they
are the same ledger row. Items compare without regard to case.

  claim    exit 0: every item is now this session's (refreshed if it already was). Exit 1: at least
           one is held by another running session; nothing is written, and each holder is named.
           A holder that has stopped does not block, but its branch is named: its work may be
           there, unlanded, so look before redoing it.
           --take-over takes an item from a running holder, only on the user's own words (--said),
           which are recorded.
  check    exit 0 when every item is free, this session's, or held by a stopped session; exit 1
           when any is held by another running session. Writes nothing. For other skills' gates.
  release  ends this session's claims on the items (or all of them). Releasing another session's
           claim needs --said. A session that ends without releasing leaves a stopped claim.
  who      lists the current claims and whether each holder is running.

Exit 2: usage, or no session identity (run it from a Claude Code session, or pass --session).
*Why:* on 12/13/2026 a coordinator started a side session on three ledger rows that a session
outside its family already held, with 19 commits and three review rounds. The coordinator's
ownership check read session titles and branch names, and neither named the rows. The second
session replayed the same commits onto main, and the first nearly rebased its own copy too.
"""
import argparse
import datetime
import fcntl
import json
import os
import re
import subprocess
import sys

FILE_NAME = "crew-chief-claims.jsonl"
LOCK_NAME = "crew-chief-claims.lock"


class ClaimError(Exception):
    pass


def _git(repo, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, env=env)
    if r.returncode != 0:
        raise ClaimError(f"git {' '.join(args)} failed in {repo}: {r.stderr.strip()}")
    return r.stdout.strip()


def claims_paths(repo):
    common = _git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return os.path.join(common, FILE_NAME), os.path.join(common, LOCK_NAME)


def base_id(item):
    """The ledger row an item belongs to: 'A415-impl' -> 'A415', 'MI-08' -> 'MI-08', 'A48a' -> 'A48A'."""
    s = item.strip().upper()
    m = re.match(r"^([A-Z]+-?\d+[A-Z]?)(?![0-9])", s)
    return m.group(1) if m else s


def process_start(pid):
    """The process's start time as `ps` prints it, or None when no such process exists."""
    try:
        r = subprocess.run(["ps", "-o", "lstart=", "-p", str(int(pid))], capture_output=True, text=True)
    except (ValueError, OSError):
        return None
    out = r.stdout.strip()
    return out if r.returncode == 0 and out else None


def holder_state(rec):
    """'running', 'stopped' or 'unknown' (no process recorded: counts as running)."""
    pid = rec.get("pid")
    if pid is None:
        return "unknown"
    start = process_start(pid)
    return "running" if start is not None and start == rec.get("pid_start") else "stopped"


def blocks(rec):
    return holder_state(rec) in ("running", "unknown")


def identity(a):
    session = a.session or os.environ.get("CLAUDE_CODE_HOST_SESSION_ID") or os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not session:
        raise ClaimError("no session identity: run this from a Claude Code session, or pass --session")
    pid = a.pid if a.pid is not None else os.environ.get("CLAUDE_PID")
    pid = int(pid) if pid not in (None, "") else None
    return session, pid, (process_start(pid) if pid is not None else None)


def read_records(path):
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise ClaimError(f"{path} line {n} is not JSON ({e}); fix or remove that line")
    return out


def current(records):
    """The live claim per item key (the latest record for the key, when it is a claim)."""
    latest = {}
    for r in records:
        latest[r["key"]] = r
    return {k: r for k, r in latest.items() if r.get("op") == "claim"}


def conflicts(claims, item, session):
    """Claims on the same ledger row held by another session."""
    b = base_id(item)
    return [r for r in claims.values() if base_id(r["key"]) == b and r["session"] != session]


def describe(r):
    who = f"'{r.get('title') or '(no title)'}' ({r['session']})"
    where = f"branch {r.get('branch') or '(none)'}, worktree {r.get('worktree') or '(unknown)'}"
    return f"{r['item']} held by {who}, {where}, since {r['ts']}, holder {holder_state(r)}"


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def where(repo):
    top = _git(repo, "rev-parse", "--show-toplevel")
    try:
        branch = _git(repo, "branch", "--show-current") or None
    except ClaimError:
        branch = None
    return top, branch


def cmd_claim(a, path, lock):
    session, pid, pid_start = identity(a)
    if a.take_over and not a.said:
        raise ClaimError("--take-over needs --said with the user's own words")
    worktree, branch = where(a.repo)
    with open(lock, "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        claims = current(read_records(path))
        refused, notes, taken = [], [], []
        for item in a.items:
            for r in conflicts(claims, item, session):
                if blocks(r):
                    (taken if a.take_over else refused).append(r)
                else:
                    notes.append(f"NOTE: {describe(r)}; its work may still be on that branch, unlanded: look before redoing it")
        if refused:
            for r in refused:
                print(f"REFUSED: {describe(r)}")
            print("Nothing claimed. Ask the user which session continues; only their words may take it over "
                  "(claim --take-over --said \"...\").")
            return 1
        stamp = now()
        new = []
        for item in a.items:
            rec = {"op": "claim", "key": item.strip().upper(), "item": item.strip(), "session": session,
                   "title": a.title, "pid": pid, "pid_start": pid_start, "worktree": worktree,
                   "branch": branch, "ts": stamp}
            if a.note:
                rec["note"] = a.note
            took = [r for r in taken if base_id(r["key"]) == base_id(item)]
            if took:
                rec["took_from"] = [r["session"] for r in took]
                rec["said"] = a.said
            new.append(rec)
        # a stopped or taken-over claim on another key of the same row is ended, so one row has one holder
        ends = [{"op": "release", "key": r["key"], "item": r["item"], "session": session, "ts": stamp,
                 "ended_claim_of": r["session"], **({"said": a.said} if a.take_over else {})}
                for item in a.items for r in conflicts(claims, item, session) if r["key"] != item.strip().upper()]
        with open(path, "a", encoding="utf-8") as f:
            for rec in ends + new:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    for n in notes:
        print(n)
    for rec in new:
        extra = f", taken over from {', '.join(rec['took_from'])} on the user's words" if rec.get("took_from") else ""
        print(f"CLAIMED {rec['item']} for '{a.title}' ({session}), branch {branch or '(none)'}{extra}")
    if pid is None:
        print("NOTE: no CLAUDE_PID: this claim cannot tell when its session stops; release it when done")
    return 0


def cmd_check(a, path, lock):
    session = a.session or os.environ.get("CLAUDE_CODE_HOST_SESSION_ID") or os.environ.get("CLAUDE_CODE_SESSION_ID")
    claims = current(read_records(path))
    held = False
    for item in a.items:
        rows = [r for r in claims.values() if base_id(r["key"]) == base_id(item)]
        others = [r for r in rows if r["session"] != session]
        if any(blocks(r) for r in others):
            held = True
            for r in others:
                if blocks(r):
                    print(f"HELD: {describe(r)}")
        elif others:
            for r in others:
                print(f"STOPPED HOLDER: {describe(r)}; look at that branch before redoing its work")
        elif rows:
            print(f"MINE: {item} is held by this session")
        else:
            print(f"FREE: {item}")
    return 1 if held else 0


def cmd_release(a, path, lock):
    session = a.session or os.environ.get("CLAUDE_CODE_HOST_SESSION_ID") or os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not session and not a.said:
        raise ClaimError("no session identity: run this from a Claude Code session, or pass --session")
    with open(lock, "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        claims = current(read_records(path))
        if a.all:
            targets = [r for r in claims.values() if r["session"] == session]
        else:
            wanted = {base_id(i) for i in a.items}
            targets = [r for r in claims.values() if base_id(r["key"]) in wanted]
        foreign = [r for r in targets if r["session"] != session]
        if foreign and not a.said:
            for r in foreign:
                print(f"REFUSED: {describe(r)}; releasing another session's claim needs --said with the user's words")
            return 1
        stamp = now()
        with open(path, "a", encoding="utf-8") as f:
            for r in targets:
                rec = {"op": "release", "key": r["key"], "item": r["item"], "session": session, "ts": stamp}
                if r["session"] != session:
                    rec.update(ended_claim_of=r["session"], said=a.said)
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    for r in targets:
        print(f"RELEASED {r['item']} (was held by {r['session']})")
    if not targets:
        print("Nothing to release.")
    return 0


def cmd_who(a, path, lock):
    claims = current(read_records(path))
    rows = list(claims.values())
    if a.items:
        wanted = {base_id(i) for i in a.items}
        rows = [r for r in rows if base_id(r["key"]) in wanted]
    rows.sort(key=lambda r: r["ts"])
    if a.json:
        print(json.dumps([dict(r, holder=holder_state(r)) for r in rows], ensure_ascii=False, indent=1))
    elif not rows:
        print("No claims." if not a.items else "No claims on " + ", ".join(a.items) + ".")
    else:
        for r in rows:
            print(describe(r))
    return 0


def main(argv):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo", default=os.getcwd())
    p.add_argument("--session", help="the session id; default: CLAUDE_CODE_HOST_SESSION_ID, then CLAUDE_CODE_SESSION_ID")
    p.add_argument("--pid", type=int, help="the session's process id; default: CLAUDE_PID")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("claim")
    c.add_argument("items", nargs="+")
    c.add_argument("--title", required=True)
    c.add_argument("--note")
    c.add_argument("--take-over", action="store_true")
    c.add_argument("--said")
    k = sub.add_parser("check")
    k.add_argument("items", nargs="+")
    r = sub.add_parser("release")
    r.add_argument("items", nargs="*")
    r.add_argument("--all", action="store_true")
    r.add_argument("--said")
    w = sub.add_parser("who")
    w.add_argument("items", nargs="*")
    w.add_argument("--json", action="store_true")
    a = p.parse_args(argv[1:])
    if a.cmd == "release" and not a.items and not a.all:
        p.error("release needs ITEM ... or --all")
    try:
        path, lock = claims_paths(a.repo)
        return {"claim": cmd_claim, "check": cmd_check, "release": cmd_release, "who": cmd_who}[a.cmd](a, path, lock)
    except ClaimError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
