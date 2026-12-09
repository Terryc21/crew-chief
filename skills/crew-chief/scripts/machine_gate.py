#!/usr/bin/env python3
"""Measure machine load, and gate a build on it.

  machine_gate.py check [--max-pressure-level N] [--min-cpu-idle PCT] [--no-process NAME]...
                        [--disk PATH:MAX_PCT | --disk PATH:<MIN_FREE_GB>G]...

--disk PATH:90 fails at 90% used; --disk PATH:15G fails under 15 GB free. Disk use is measured
with statvfs, which on macOS sees the whole APFS container: df's figure for "/" is the sealed
system snapshot alone and reads far lower than the space really left.
--no-process NAME fails while a process of exactly that name runs. macOS pgrep never matches the
caller's own ancestors, which is right here (another session's build is never our ancestor).
  machine_gate.py report [--disk PATH]...

check: exit 0 when every given limit holds, 1 when any fails (each failure printed to stdout, one
line each, prefixed "gate:"). A measure this machine cannot take (no sysctl, no top) is reported as
"unmeasured" on stderr and does not fail the gate, so the gate never blocks forever on a platform
it cannot read.

report: one JSON object: memory pressure level, CPU idle percent, disk use per path, booted
simulator count, and counts of a few build processes. For the coordinator's load watch.

  machine_gate.py freeable [--disk PATH]... [--worktree PATH]... [--build-folder PATH]...
                           [--derived-data-root DIR]... [--only-given]

freeable: one JSON object listing space that could be freed, each item with its size and the
command a person would run to free it. Read-only: it measures sizes (du) and lists, and never
deletes, moves or runs any of the commands it prints. For the coordinator's card when a disk is
short (SKILL.md step 4a, "Load watch"; references/builds.md). Items:
  worktree      each --worktree (kept worktrees of archived sessions; the coordinator checks each
                with measure_ready.py discard-check before offering it)
  build-folder  each --build-folder (DerivedData or build output of landed or archived rows)
  derived-data  each folder directly inside a --derived-data-root (e.g. Xcode's DerivedData)
  simulator     simulators Xcode marks unavailable (xcrun simctl), sized from their data folders
  snapshot      Time Machine local snapshots of "/" (tmutil); their size is not reported by macOS
--only-given leaves out the simulator and snapshot readings. A path that is missing is listed as
missing, never an error. Exit 0 always, 2 on a usage error.

Memory pressure is macOS's kernel level (kern.memorystatus_vm_pressure_level): 1 normal,
2 warning, 4 critical. Never use a free-memory percentage or load average instead: both misread
macOS (free memory looks fine while the kernel already reports warning; load average counts
processes waiting on disk).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

BUILD_PROCESSES = ["xcodebuild", "xctest", "swift-build", "swift-frontend", "vitest", "workerd"]


def note(msg):
    print(f"machine_gate: {msg}", file=sys.stderr)


def out(cmd, timeout=10):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None


# sysctl lives in /usr/sbin, which the caller's PATH may lack (11/29/2026, finding 21).
SYSCTL = "/usr/sbin/sysctl" if os.path.exists("/usr/sbin/sysctl") else "sysctl"


def pressure_level():
    s = out([SYSCTL, "-n", "kern.memorystatus_vm_pressure_level"])
    try:
        return int(s.strip())
    except (AttributeError, ValueError):
        return None


def cpu_idle():
    s = out(["top", "-l", "2", "-s", "1", "-n", "0"], timeout=15)
    if s:
        idles = re.findall(r"CPU usage:.*?([\d.]+)% idle", s)
        if len(idles) >= 2:
            return float(idles[1])  # the first sample is since boot; the second is the last second
    try:  # Linux
        def sample():
            with open("/proc/stat") as f:
                v = [int(x) for x in f.readline().split()[1:]]
            return v[3] + v[4], sum(v)
        i1, t1 = sample()
        time.sleep(1)
        i2, t2 = sample()
        return round(100.0 * (i2 - i1) / max(t2 - t1, 1), 1)
    except (OSError, ValueError, IndexError):
        return None


def disk_pct(path):
    try:
        u = shutil.disk_usage(path)
        return round(100.0 * u.used / u.total, 1)
    except OSError:
        return None


def disk_free_gb(path):
    try:
        return round(shutil.disk_usage(path).free / 1e9, 1)
    except OSError:
        return None


def process_count(name):
    s = out(["pgrep", "-x", name])
    return None if s is None else len(s.split())


def booted_simulators():
    s = out(["xcrun", "simctl", "list", "devices", "booted", "-j"], timeout=20)
    try:
        devices = json.loads(s)["devices"]
    except (TypeError, ValueError, KeyError):
        return None
    return [d["name"] for group in devices.values() for d in group if d.get("state") == "Booted"]


def check(a):
    failures = []
    if a.max_pressure_level is not None:
        lvl = pressure_level()
        if lvl is None:
            note("memory pressure unmeasured")
        elif lvl > a.max_pressure_level:
            failures.append(f"memory pressure level {lvl} (limit {a.max_pressure_level})")
    if a.min_cpu_idle is not None:
        idle = cpu_idle()
        if idle is None:
            note("CPU idle unmeasured")
        elif idle < a.min_cpu_idle:
            failures.append(f"CPU idle {idle}% (needs {a.min_cpu_idle}%)")
    for name in a.no_process:
        n = process_count(name)
        if n is None:
            note(f"process count for {name} unmeasured")
        elif n:
            failures.append(f"{n} {name} process(es) already running")
    for spec in a.disk:
        path, _, limit = spec.rpartition(":")
        want_free = limit.upper().endswith("G")
        try:
            limit = float(limit[:-1] if want_free else limit)
        except ValueError:
            limit = None
        if not path or limit is None:
            print(f"gate: bad --disk {spec!r}; expected PATH:MAX_PCT or PATH:MIN_FREE_GB followed by G")
            return 2
        if want_free:
            gb = disk_free_gb(path)
            if gb is None:
                note(f"free space on {path} unmeasured")
            elif gb < limit:
                failures.append(f"disk {path} has {gb} GB free (needs {limit:g} GB)")
        else:
            pct = disk_pct(path)
            if pct is None:
                note(f"disk use for {path} unmeasured")
            elif pct >= limit:
                failures.append(f"disk {path} at {pct}% (stop at {limit:g}%)")
    for f in failures:
        print(f"gate: {f}")
    return 1 if failures else 0


def report(a):
    sims = booted_simulators()
    print(json.dumps({
        "memory_pressure_level": pressure_level(),
        "cpu_idle_pct": cpu_idle(),
        "disk_used_pct": {p: disk_pct(p) for p in a.disk},
        "disk_free_gb": {p: disk_free_gb(p) for p in a.disk},
        "booted_simulators": sims,
        "booted_simulator_count": None if sims is None else len(sims),
        "build_processes": {n: process_count(n) for n in BUILD_PROCESSES},
        "measured_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }, indent=2))
    return 0


def size_bytes(path, timeout=300):
    """Size on disk from du -sk (kilobytes), or None when it cannot be read in time."""
    s = out(["du", "-sk", path], timeout=timeout)
    try:
        return int(s.split()[0]) * 1024
    except (AttributeError, ValueError, IndexError):
        return None


def human(n):
    if n is None:
        return "unmeasured"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1000.0


def quote(path):
    return "'" + path.replace("'", "'\\''") + "'"


def path_item(kind, path, how):
    path = os.path.abspath(os.path.expanduser(path))
    if not os.path.exists(path):
        return {"kind": kind, "path": path, "missing": True, "bytes": 0, "size": "missing", "how": None}
    n = size_bytes(path)
    return {"kind": kind, "path": path, "missing": False, "bytes": n, "size": human(n), "how": how(path)}


def unavailable_simulators():
    s = out(["xcrun", "simctl", "list", "devices", "unavailable", "-j"], timeout=30)
    try:
        devices = json.loads(s)["devices"]
    except (TypeError, ValueError, KeyError):
        return None
    items = []
    for runtime, group in devices.items():
        for d in group:
            data = d.get("dataPath") or ""
            folder = os.path.dirname(data) if data else None
            n = size_bytes(folder) if folder and os.path.isdir(folder) else None
            items.append({"kind": "simulator", "name": d.get("name"), "udid": d.get("udid"),
                          "runtime": runtime, "path": folder, "bytes": n, "size": human(n),
                          "how": "xcrun simctl delete unavailable"})
    return items


def local_snapshots():
    s = out(["tmutil", "listlocalsnapshots", "/"], timeout=30)
    if s is None:
        return None
    items = []
    for name in re.findall(r"com\.apple\.TimeMachine\.(\S+?)\.local", s):
        items.append({"kind": "snapshot", "name": name, "bytes": None,
                      "size": "not reported by macOS (purgeable)",
                      "how": f"tmutil deletelocalsnapshots {name}"})
    return items


def freeable(a):
    items = []
    for wt in a.worktree:
        items.append(path_item("worktree", wt, lambda p: "discard_kept_worktree after the user approves "
                               f"archiving its session, or: git worktree remove {quote(p)}"))
    for bf in a.build_folder:
        items.append(path_item("build-folder", bf, lambda p: f"rm -rf {quote(p)}"))
    for root in a.derived_data_root:
        root = os.path.abspath(os.path.expanduser(root))
        if not os.path.isdir(root):
            items.append({"kind": "derived-data", "path": root, "missing": True, "bytes": 0,
                          "size": "missing", "how": None})
            continue
        for name in sorted(os.listdir(root)):
            full = os.path.join(root, name)
            if os.path.isdir(full) and not os.path.islink(full):
                items.append(path_item("derived-data", full, lambda p: f"rm -rf {quote(p)}"))
    unread = []
    if not a.only_given:
        sims = unavailable_simulators()
        if sims is None:
            unread.append("simulators (xcrun simctl unavailable)")
        else:
            items.extend(sims)
        snaps = local_snapshots()
        if snaps is None:
            unread.append("Time Machine local snapshots (tmutil unavailable)")
        else:
            items.extend(snaps)
    items.sort(key=lambda i: -(i.get("bytes") or 0))
    total = sum(i.get("bytes") or 0 for i in items)
    print(json.dumps({
        "read_only": True,
        "note": "Nothing was deleted. Each 'how' is for the user to run, or to approve by name.",
        "disk_free_gb": {p: disk_free_gb(p) for p in a.disk},
        "disk_used_pct": {p: disk_pct(p) for p in a.disk},
        "items": items,
        "measured_total_bytes": total,
        "measured_total": human(total),
        "unread": unread,
        "measured_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }, indent=2))
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--max-pressure-level", type=int)
    c.add_argument("--min-cpu-idle", type=float)
    c.add_argument("--no-process", action="append", default=[])
    c.add_argument("--disk", action="append", default=[])
    r = sub.add_parser("report")
    r.add_argument("--disk", action="append", default=[])
    f = sub.add_parser("freeable")
    f.add_argument("--disk", action="append", default=[], help="a disk whose free space to report")
    f.add_argument("--worktree", action="append", default=[], help="a kept worktree of an archived session")
    f.add_argument("--build-folder", action="append", default=[], help="build output of a landed or archived row")
    f.add_argument("--derived-data-root", action="append", default=[],
                   help="a folder whose subfolders are each listed (e.g. Xcode's DerivedData)")
    f.add_argument("--only-given", action="store_true", help="skip the simulator and snapshot readings")
    a = p.parse_args()
    if a.cmd == "check":
        return check(a)
    return freeable(a) if a.cmd == "freeable" else report(a)


if __name__ == "__main__":
    sys.exit(main())
