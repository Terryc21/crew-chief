#!/usr/bin/env python3
"""Tests for scripts/claim.py: one running session per item.

Run from the repository root:
  python3 -m unittest discover -s tests -v

Each test makes a throwaway git repository with two worktrees. A "session" is an environment with
its own CLAUDE_CODE_HOST_SESSION_ID and a CLAUDE_PID pointing at a sleeping child process, so a test
can stop a holder by ending that process.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLAIM = ROOT / "skills" / "crew-chief" / "scripts" / "claim.py"
PY = sys.executable
BASE_ENV = {k: v for k, v in os.environ.items()
            if not k.startswith(("GIT_", "CLAUDE_CODE_HOST_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "CLAUDE_PID"))}
BASE_ENV.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t",
                GIT_COMMITTER_EMAIL="t@example.invalid", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


class ClaimTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.main = d / "repo"
        self.main.mkdir()
        git = lambda *a, cwd=self.main: subprocess.run(["git", *a], cwd=cwd, env=BASE_ENV, check=True,
                                                         capture_output=True)
        git("init", "-q", "-b", "main")
        (self.main / "f.txt").write_text("x\n")
        git("add", "f.txt")
        git("commit", "-q", "-m", "init")
        self.wt_a = d / "wt-overnight"
        self.wt_b = d / "wt-codex"
        git("worktree", "add", "-q", "-b", "overnight/rows", str(self.wt_a))
        git("worktree", "add", "-q", "-b", "rows-codex", str(self.wt_b))
        self.procs = []
        self.claims_file = self.main / ".git" / "crew-chief-claims.jsonl"

    def tearDown(self):
        for p in self.procs:
            if p.poll() is None:
                p.kill()
                p.wait()
        self.tmp.cleanup()

    def session(self, sid, running=True):
        """An environment for a session whose Claude process is a sleeping child (or none)."""
        env = dict(BASE_ENV, CLAUDE_CODE_HOST_SESSION_ID=sid)
        if running:
            p = subprocess.Popen([PY, "-c", "import time; time.sleep(600)"])
            self.procs.append(p)
            env["CLAUDE_PID"] = str(p.pid)
            env["_PROC_INDEX"] = str(len(self.procs) - 1)
        return env

    def stop(self, env):
        p = self.procs[int(env["_PROC_INDEX"])]
        p.kill()
        p.wait()

    def run_claim(self, env, *args, cwd=None):
        r = subprocess.run([PY, str(CLAIM), *args], cwd=str(cwd or self.wt_a), env=env,
                           capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def lines(self):
        return self.claims_file.read_text().splitlines() if self.claims_file.exists() else []

    def test_claim_then_who(self):
        a = self.session("local_a")
        code, out = self.run_claim(a, "claim", "A886", "--title", "Overnight rows")
        self.assertEqual(code, 0, out)
        self.assertIn("CLAIMED A886", out)
        self.assertIn("overnight/rows", out)
        code, out = self.run_claim(a, "who", "--json")
        rows = json.loads(out)
        self.assertEqual([r["item"] for r in rows], ["A886"])
        self.assertEqual(rows[0]["holder"], "running")

    def test_the_12_13_collision_is_refused(self):
        """A session outside the coordinator's family holds three rows; a new side session asks for one."""
        overnight = self.session("local_overnight")
        code, out = self.run_claim(overnight, "claim", "A279", "A504", "A886", "--title", "Overnight non-sync blocker rows")
        self.assertEqual(code, 0, out)
        before = self.lines()
        codex = self.session("local_codex")
        code, out = self.run_claim(codex, "claim", "A886", "--title", "Non-sync rows: Q2-Q5 edits", cwd=self.wt_b)
        self.assertEqual(code, 1, out)
        self.assertIn("REFUSED: A886 held by 'Overnight non-sync blocker rows' (local_overnight)", out)
        self.assertIn("branch overnight/rows", out)
        self.assertEqual(self.lines(), before, "a refused claim writes nothing")
        # the coordinator's ownership check sees the same thing before it starts the row
        code, out = self.run_claim(dict(BASE_ENV), "check", "A279", cwd=self.main)
        self.assertEqual(code, 1, out)
        self.assertIn("HELD: A279", out)

    def test_refusal_is_all_or_nothing(self):
        a = self.session("local_a")
        self.run_claim(a, "claim", "A504", "--title", "A")
        before = self.lines()
        b = self.session("local_b")
        code, out = self.run_claim(b, "claim", "A900", "A504", "--title", "B", cwd=self.wt_b)
        self.assertEqual(code, 1, out)
        self.assertEqual(self.lines(), before)

    def test_stopped_holder_does_not_block_but_is_named(self):
        a = self.session("local_a")
        self.run_claim(a, "claim", "A886", "--title", "Old session")
        self.stop(a)
        b = self.session("local_b")
        code, out = self.run_claim(b, "claim", "A886", "--title", "New session", cwd=self.wt_b)
        self.assertEqual(code, 0, out)
        self.assertIn("NOTE: A886 held by 'Old session'", out)
        self.assertIn("unlanded", out)
        self.assertIn("branch overnight/rows", out)

    def test_reused_pid_counts_as_stopped(self):
        a = self.session("local_a")
        self.run_claim(a, "claim", "A1", "--title", "A")
        recs = [json.loads(x) for x in self.lines()]
        recs[-1]["pid_start"] = "Thu Jan  1 00:00:00 1970"
        self.claims_file.write_text("".join(json.dumps(r) + "\n" for r in recs))
        b = self.session("local_b")
        code, out = self.run_claim(b, "claim", "A1", "--title", "B", cwd=self.wt_b)
        self.assertEqual(code, 0, out)

    def test_parts_of_one_row_conflict(self):
        a = self.session("local_a")
        self.run_claim(a, "claim", "A415-impl", "--title", "A")
        b = self.session("local_b")
        code, out = self.run_claim(b, "claim", "a415", "--title", "B", cwd=self.wt_b)
        self.assertEqual(code, 1, out)
        code, out = self.run_claim(b, "claim", "A4150", "--title", "B", cwd=self.wt_b)
        self.assertEqual(code, 0, "A4150 is a different row from A415: " + out)

    def test_take_over_needs_the_users_words(self):
        a = self.session("local_a")
        self.run_claim(a, "claim", "A886", "--title", "A")
        b = self.session("local_b")
        code, out = self.run_claim(b, "claim", "A886", "--title", "B", "--take-over", cwd=self.wt_b)
        self.assertEqual(code, 2, out)
        code, out = self.run_claim(b, "claim", "A886", "--title", "B", "--take-over",
                                   "--said", "Let the codex session continue", cwd=self.wt_b)
        self.assertEqual(code, 0, out)
        last = json.loads(self.lines()[-1])
        self.assertEqual(last["took_from"], ["local_a"])
        self.assertEqual(last["said"], "Let the codex session continue")
        code, out = self.run_claim(a, "check", "A886")
        self.assertEqual(code, 1, "now the first session is the one refused: " + out)

    def test_check_exit_codes(self):
        a = self.session("local_a")
        code, out = self.run_claim(a, "check", "A1")
        self.assertEqual((code, out.strip()), (0, "FREE: A1"))
        self.run_claim(a, "claim", "A1", "--title", "A")
        code, out = self.run_claim(a, "check", "A1")
        self.assertEqual((code, out.strip()), (0, "MINE: A1 is held by this session"))
        code, out = self.run_claim(self.session("local_b"), "check", "A1", cwd=self.wt_b)
        self.assertEqual(code, 1, out)

    def test_release(self):
        a = self.session("local_a")
        self.run_claim(a, "claim", "A1", "A2", "--title", "A")
        b = self.session("local_b")
        code, out = self.run_claim(b, "release", "A1", cwd=self.wt_b)
        self.assertEqual(code, 1, out)
        code, out = self.run_claim(a, "release", "A1")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.run_claim(b, "claim", "A1", "--title", "B", cwd=self.wt_b)[0], 0)
        code, out = self.run_claim(a, "release", "--all")
        self.assertIn("RELEASED A2", out)
        self.assertNotIn("A1", out, "release --all leaves other sessions' claims alone")

    def test_no_process_counts_as_running(self):
        a = self.session("local_a", running=False)
        code, out = self.run_claim(a, "claim", "A7", "--title", "A")
        self.assertEqual(code, 0, out)
        self.assertIn("no CLAUDE_PID", out)
        code, out = self.run_claim(self.session("local_b"), "claim", "A7", "--title", "B", cwd=self.wt_b)
        self.assertEqual(code, 1, out)

    def test_no_identity(self):
        code, out = self.run_claim(dict(BASE_ENV), "claim", "A1", "--title", "x")
        self.assertEqual(code, 2, out)
        self.assertIn("no session identity", out)

    def test_claims_are_outside_the_working_tree(self):
        a = self.session("local_a")
        self.run_claim(a, "claim", "A1", "--title", "A")
        status = subprocess.run(["git", "status", "--porcelain"], cwd=self.wt_a, env=BASE_ENV,
                                capture_output=True, text=True).stdout
        self.assertEqual(status, "")


if __name__ == "__main__":
    unittest.main()
