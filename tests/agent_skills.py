"""Run python3 -B tests/agent_skills.py with the Linux cross-test tools and Z3."""

from html import unescape
import io
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
REPORT = SKILLS / "metal-lang-improve/scripts/report.py"
SYNTH = SKILLS / "metal-lang-synthesize/scripts/run.py"
BASE = "1" * 40
FIX = "2" * 40
ISSUE = ["--key", "example-check", "--title", "example check", "--revision", BASE]
PR = [*ISSUE, "--head", "contributor:fix/check", "--tested", FIX]
REPO = "repos/ParkerrDev/metal-lang"
URL = "https://github.com/ParkerrDev/metal-lang/issues/7"


class Examples(unittest.TestCase):
    def test_agent_setup(self):
        readme = (ROOT / "README.md").read_text()
        site = (ROOT / "docs/index.html").read_text()
        guide = (SKILLS / "README.md").read_text()
        guide_url = "https://raw.githubusercontent.com/ParkerrDev/metal-lang/master/skills/README.md"
        for tag, name, required in (("div", "agent-prompt", guide_url),
                                    ("code", "commands", "python3 skills/install.py")):
            block = re.search(fr'<{tag} id="{name}">(.*?)</{tag}>', site, re.S)
            self.assertIsNotNone(block)
            copied = unescape(re.sub(r"<[^>]+>", "", block[1]))
            self.assertIn("\n" + copied + "\n```", readme)
            self.assertIn(required, copied)
        for link in re.findall(r"\]\(([^)]+)\)", guide):
            self.assertTrue((SKILLS / link.split("#")[0]).is_file(), link)
        for skill in SKILLS.glob("*/SKILL.md"):
            self.assertIn(f"]({skill.relative_to(SKILLS)})", guide)
            self.assertIn(f"/{skill.relative_to(ROOT)}", site)

    def test_default_install(self):
        with tempfile.TemporaryDirectory() as home:
            subprocess.run([sys.executable, SKILLS/"install.py"], check=True, capture_output=True,
                           env={**os.environ, "CODEX_HOME": home})
            installed = Path(home) / "skills"
            names = {"metal-lang-write", "metal-lang-synthesize", "metal-lang-port",
                     "metal-lang-support-my-hardware", "metal-lang-improve"}
            self.assertEqual({path.name for path in installed.iterdir()}, names)
            for name in names:
                self.assertEqual((installed/name/"SKILL.md").read_bytes(), (SKILLS/name/"SKILL.md").read_bytes())
            self.assertEqual((installed/"metal-lang-synthesize/scripts/run.py").read_bytes(), SYNTH.read_bytes())

    def test_product_skill_includes_improvement(self):
        for skill in ("metal-lang-write", "metal-lang-synthesize", "metal-lang-port", "metal-lang-support-my-hardware"):
            with self.subTest(skill=skill), tempfile.TemporaryDirectory() as dest:
                subprocess.run([sys.executable, SKILLS/"install.py", "--dest", dest, skill],
                               check=True, capture_output=True)
                self.assertEqual({p.name for p in Path(dest).iterdir()}, {skill, "metal-lang-improve"})
                self.assertIn("../metal-lang-improve/SKILL.md", (Path(dest)/skill/"SKILL.md").read_text())
                self.assertEqual((Path(dest)/"metal-lang-improve/scripts/report.py").read_bytes(), REPORT.read_bytes())

    def test_legacy_install_names(self):
        for name in ("kern-write", "slop-write"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as dest:
                subprocess.run([sys.executable, SKILLS/"install.py", "--dest", dest, name],
                               check=True, capture_output=True)
                self.assertEqual({p.name for p in Path(dest).iterdir()},
                                 {"metal-lang-write", "metal-lang-improve"})

    def test_agent_feedback(self):
        script = SKILLS / "metal-lang-improve/scripts/feedback.py"
        def invoke(text):
            return subprocess.run([sys.executable, script], input=text, capture_output=True, text=True)
        example = dict(level="error", code="E30", line=7, model="local model", path="local path")
        p = invoke((json.dumps(example)+"\n")*2)
        self.assertEqual(p.returncode, 0)
        data = json.loads(p.stdout)
        self.assertEqual((data["errors"],data["code"],data["line"]), (2,"E30",7))
        self.assertTrue(data["model_present"])
        self.assertNotIn("local model",p.stdout)
        self.assertNotIn("local path",p.stdout)
        self.assertIn("i64",data["next"])
        for text in ("", "broken", "{}", '{"level":"info","success":false}'):
            self.assertNotEqual(invoke(text).returncode,0)

    def test_programs(self):
        for path in [SKILLS / "README.md", *sorted(SKILLS.glob("*/SKILL.md"))]:
            with self.subTest(skill=path):
                text = path.read_text()
                script, = re.findall(r"^```sh\n(.*?)^```$", text, re.M | re.S)
                subprocess.run(["sh", "-ec", script], cwd=ROOT, check=True, timeout=90)


class Synthesis(unittest.TestCase):
    def invoke(self, cwd, *args, expected=0):
        proc = subprocess.run([sys.executable, SYNTH, *args], cwd=cwd, text=True,
                              capture_output=True, timeout=15)
        self.assertEqual(proc.returncode, expected, proc.stderr)
        return Path(proc.stdout.strip())

    def wait_status(self, job):
        status = job / "status"
        deadline = time.monotonic() + 7
        while status.read_text().strip() == "running" and time.monotonic() < deadline:
            time.sleep(0.05)
        return status.read_text().strip()

    def test_shortlist(self):
        with tempfile.TemporaryDirectory() as temp:
            cwd = Path(temp)
            (cwd / "metallang").symlink_to(ROOT / "metallang")
            (cwd / ".venv").symlink_to(ROOT / ".venv")
            bad = cwd / "bad.kn"
            bad.write_text("fn main(x) = clamp(x,0,99)\n")
            good = ROOT / "bench/clamp.kn"
            args = ("check", ROOT / "examples/specs/clamp.kn", bad)
            job = self.invoke(cwd, "--background", "--seconds", "6", *args, good)
            self.assertEqual(self.wait_status(job), "finished")
            self.assertEqual((job / "result/winner.kn").read_bytes(), good.read_bytes())
            self.assertEqual(json.loads((job / "result/trial1.log").read_text())["code"], "E34")
            rejected = self.invoke(cwd, *args, expected=1)
            self.assertEqual((rejected / "status").read_text().strip(), "no-match")
            bad.write_text("invalid\n")
            broken = self.invoke(cwd, *args, good, expected=1)
            self.assertEqual((broken / "status").read_text().strip(), "failed")
            self.assertFalse((broken / "result/winner.kn").exists())

    def test_shape(self):
        with tempfile.TemporaryDirectory() as temp:
            cwd = Path(temp)
            for name in ("metallang", "metallang-cross", "synthesis", ".venv"):
                (cwd / name).symlink_to(ROOT / name)
            job = self.invoke(cwd, "shape", ROOT / "examples/synthesis/geometry/wing.kn",
                              "--budget", "8", "--brief")
            self.assertEqual(self.wait_status(job), "finished")
            self.assertEqual((job / "run.log").read_bytes(), (job / "result/winner.kn").read_bytes())
            self.assertTrue((job / "result/winner.obj").is_file())

    def test_background(self):
        with tempfile.TemporaryDirectory() as temp:
            cwd = Path(temp)
            compiler = cwd / "metallang"
            compiler.write_text('#!/bin/sh\nexec sleep 20\n')
            compiler.chmod(0o700)
            args = ("solve", "example.kn", "--budget", "4")
            self.invoke(cwd, "solve", "example.kn", expected=2)
            self.invoke(cwd, *args, "-o", "elsewhere", expected=2)
            job = self.invoke(cwd, "--background", "--seconds", "5", *args)
            self.assertEqual((job / "status").read_text().strip(), "running")
            (job / "stop").touch()
            self.assertEqual(self.wait_status(job), "cancelled")
            other = self.invoke(cwd, "--seconds", "1", *args, expected=1)
            self.assertNotEqual(job, other)
            self.assertEqual((other / "status").read_text().strip(), "timed-out")


class Reports(unittest.TestCase):
    """Intercept every gh call, including reads. No account or network required."""

    def invoke(self, args, replies=()):
        self.calls = []

        def fake_gh(cmd, **options):
            self.assertEqual(cmd[:4], ["gh", "api", "--hostname", "github.com"])
            self.calls.append((cmd[4:], options["input"]))
            self.assertLessEqual(len(self.calls), len(replies))
            reply = replies[len(self.calls)-1]
            if isinstance(reply, Exception):
                raise reply
            return subprocess.CompletedProcess(cmd, 0, json.dumps(reply))

        with patch.object(sys, "argv", [str(REPORT), *args]), \
                patch.object(sys, "stdin", io.StringIO("Public synthetic case.")), \
                patch.object(sys, "stdout", io.StringIO()) as output, \
                patch.object(sys, "stderr", io.StringIO()), \
                patch("subprocess.run", side_effect=fake_gh):
            runpy.run_path(str(REPORT), run_name="__main__")
            return output.getvalue()

    def test_preview_is_offline(self):
        report = json.loads(self.invoke(ISSUE))
        self.assertEqual(report["endpoint"], REPO + "/issues")
        self.assertIn(BASE, report["payload"]["body"])
        self.assertEqual(self.calls, [])

    def test_issue(self):
        output = self.invoke([*ISSUE, "--publish"], [{"sha": BASE}, [[]], {"html_url": URL}])
        self.assertEqual(output.strip(), URL)
        self.assertEqual(self.calls[1][0], [REPO + "/issues?state=all&per_page=100", "--paginate", "--slurp"])
        cmd, body = self.calls[-1]
        self.assertEqual(cmd, [REPO + "/issues", "--method", "POST", "--input", "-"])
        self.assertIn("metallang-finding:example-check", json.loads(body)["body"])

    def test_existing_issue_or_pr_on_later_page(self):
        for match in ({"title": "Example Check", "body": None},
                      {"title": "previous", "body": "<!-- kern-finding:example-check -->"},
                      {"title": "renamed", "body": "<!-- metallang-finding:example-check -->", "pull_request": {}}):
            item = dict(match, html_url=URL, state="closed")
            output = self.invoke([*ISSUE, "--publish"], [{"sha": BASE}, [[], [item]]])
            self.assertIn(URL, output)
            self.assertEqual(len(self.calls), 2)

    def test_draft_references_open_issue(self):
        item = {"title": "example check", "number": 7, "state": "open"}
        self.invoke([*PR, "--publish"], [{"sha": BASE}, {"commit": {"sha": FIX}},
                                        [[item]], {"html_url": URL.replace("issues", "pull")}])
        self.assertEqual(self.calls[1][0], ["repos/contributor/metal-lang/branches/fix/check"])
        cmd, body = self.calls[-1]
        self.assertEqual(cmd, [REPO + "/pulls", "--method", "POST", "--input", "-"])
        data = json.loads(body)
        self.assertEqual((data["base"], data["head"], data["draft"]), ("master", "contributor:fix/check", True))
        self.assertIn("Related to #7", data["body"])

    def test_same_repo_draft_and_existing_pr(self):
        args = [*ISSUE, "--head", "ParkerrDev:fix/check", "--tested", FIX]
        data = json.loads(self.invoke(args))["payload"]
        self.assertEqual(data["head"], "fix/check")
        existing = {"title": "example check", "state": "open", "pull_request": {}, "html_url": URL}
        output = self.invoke([*args, "--publish"], [{"sha": BASE}, {"commit": {"sha": FIX}}, [[existing]]])
        self.assertIn("Existing report", output)
        self.assertEqual(len(self.calls), 3)

    def test_refuse_stale_or_invalid_inputs(self):
        for args, replies in [
            (ISSUE, [{"sha": FIX}]),
            (PR, [{"sha": BASE}, {"commit": {"sha": BASE}}]),
            ([*ISSUE, "--head", "owner:master", "--tested", FIX], []),
            ([*ISSUE, "--head", "owner:fix"], []),
            (ISSUE, [FileNotFoundError()]),
        ]:
            with self.subTest(args=args), self.assertRaises(SystemExit):
                self.invoke([*args, "--publish"], replies)
            self.assertFalse(any("POST" in cmd for cmd, _ in self.calls))

    def test_no_retry_after_timeout(self):
        with self.assertRaisesRegex(SystemExit, "unconfirmed"):
            self.invoke([*ISSUE, "--publish"], [{"sha": BASE}, [[]], subprocess.TimeoutExpired("gh", 60)])
        self.assertEqual(len(self.calls), 3)


if __name__ == "__main__":
    unittest.main()
