"""apply: workspace isolation, rollback, fallback, --write, git branch mode.

Uses a synthetic project whose "test suite" is a small script that fails when
demo-lib is upgraded to 2.x, so no package installs or network are needed.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from suture import config
from suture.apply import run_apply
from suture.plan import Change, Group, Plan, render, unified_diff

CHECK = """import sys
text = open('requirements.txt').read()
if 'demo-lib==2.' in text:
    print('ImportError: demo_lib 2.x removed old_api()')
    sys.exit(1)
print('ok')
"""


def change(pkg, cur, tgt, line, bump="patch"):
    return Change(ecosystem="PyPI", package=pkg, source="requirements.txt", line=line, current=cur, target=tgt,
                  bump=bump, clears=["X"], remaining=[], reason="test")


class ApplyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "proj"
        self.root.mkdir()
        (self.root / "requirements.txt").write_text("other-lib==1.0.0\ndemo-lib==1.0.0\n")
        (self.root / "check.py").write_text(CHECK)
        (self.root / "show.py").write_text("print(open('requirements.txt').read())\n")
        self.cfg = config.load(self.root)
        self.cfg.update(install=False, test_command=[sys.executable, "check.py"])
        self.cfg["smoke"]["enabled"] = False
        risky = Group(id="G2", title="major demo-lib", risk="risky", kind="deps",
                      changes=[change("demo-lib", "1.0.0", "2.0.0", 2, "major")])
        risky.fallback = Group(id="G2b", title="fallback demo-lib", risk="low", kind="deps",
                               changes=[change("demo-lib", "1.0.0", "1.4.0", 2, "minor")])
        self.plan = Plan(groups=[Group(id="G1", title="patch other-lib", risk="low", kind="deps",
                                       changes=[change("other-lib", "1.0.0", "1.0.1", 1)]), risky])

    def tearDown(self):
        self.tmp.cleanup()

    def run_it(self, **kw):
        logs = []
        res = run_apply(self.root, self.cfg, self.plan, log=logs.append, use_docker=False, **kw)
        return res, logs

    def test_rollback_and_fallback_without_touching_original(self):
        res, _ = self.run_it(prefer_git=False)
        self.assertEqual([(g.group, g.outcome) for g in res.groups],
                         [("G1", "kept"), ("G2", "rolled-back"), ("G2b", "kept")])
        self.assertIn("tests failed", res.groups[1].reason)
        self.assertIn("old_api", res.groups[1].verification["steps"][0]["output"])
        self.assertEqual((self.root / "requirements.txt").read_text(), "other-lib==1.0.0\ndemo-lib==1.0.0\n")
        self.assertEqual(res.written, [])

    def test_write_copies_only_verified_state(self):
        res, _ = self.run_it(prefer_git=False, write=True)
        self.assertEqual(res.written, ["requirements.txt"])
        self.assertEqual((self.root / "requirements.txt").read_text(), "other-lib==1.0.1\ndemo-lib==1.4.0\n")

    def test_red_baseline_aborts(self):
        (self.root / "check.py").write_text("raise SystemExit(3)\n")
        res, _ = self.run_it(prefer_git=False)
        self.assertTrue(res.aborted)
        self.assertEqual(res.groups, [])

    def test_behaviour_must_match(self):
        self.cfg.update(behaviour_command=[sys.executable, "show.py"], behaviour_must_match=True)
        res, _ = self.run_it(prefer_git=False)
        self.assertEqual(res.groups[0].outcome, "rolled-back")
        self.assertIn("behaviour", res.groups[0].reason)
        self.assertIn("+other-lib==1.0.1", res.groups[0].verification["behaviour_diff"])

    def test_behaviour_diff_informational(self):
        self.cfg.update(behaviour_command=[sys.executable, "show.py"])
        res, _ = self.run_it(prefer_git=False)
        self.assertEqual(res.groups[0].outcome, "kept")
        self.assertIn("-other-lib==1.0.0", res.groups[0].verification["behaviour_diff"])

    @unittest.skipUnless(shutil.which("git"), "git not installed")
    def test_git_worktree_branch(self):
        def git(*a):
            return subprocess.run(["git", *a], cwd=self.root, capture_output=True, text=True, check=True).stdout
        git("init", "-q")
        git("add", ".")
        git("-c", "user.name=t", "-c", "user.email=t@localhost", "-c", "commit.gpgsign=false", "commit", "-qm", "init")
        res, _ = self.run_it()
        self.assertEqual(res.workspace_mode, "git")
        self.assertTrue(res.branch.startswith("suture/remediate-"))
        log = git("log", "--format=%s", res.branch)
        self.assertIn("suture G1", log)
        self.assertIn("suture G2b", log)
        self.assertNotIn("suture G2:", log)
        self.assertEqual(git("status", "--porcelain"), "")
        self.assertIn("demo-lib==1.4.0", git("show", f"{res.branch}:requirements.txt"))


class Rendering(unittest.TestCase):
    def test_requirement_edit_keeps_extras_and_markers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "requirements.txt").write_text("Flask[async]==2.2.2 ; python_version>'3.7'  # web\n")
            out = render(root, [change("Flask", "2.2.2", "2.2.5", 1)])
            self.assertEqual(out["requirements.txt"], "Flask[async]==2.2.5 ; python_version>'3.7'  # web\n")
            self.assertIn("+Flask[async]==2.2.5", unified_diff(root, out))

    def test_package_json_keeps_operator(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text('{\n  "dependencies": {\n    "express": "^4.17.1"\n  }\n}\n')
            ch = Change(ecosystem="npm", package="express", source="package-lock.json", line=0, current="4.17.1",
                        target="4.20.0", bump="minor", clears=[], remaining=[], reason="", spec="^4.17.1")
            self.assertIn('"express": "^4.20.0"', render(root, [ch])["package.json"])


if __name__ == "__main__":
    unittest.main()
