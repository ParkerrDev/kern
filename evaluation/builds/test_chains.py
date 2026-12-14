"""Replay the dependency chains behind the site's build scaling chart."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from evaluation.builds import ROOT, chain_verify, chains, scale, startup


class Chains(unittest.TestCase):
    def test_incomplete_receipt(self):
        study = json.loads(chains.REPORT.read_bytes())
        jobs = chain_verify.environment(study)
        chain_verify.validate(study, jobs)
        del study["receipts"][chains.LARGE]["Kern"]
        with self.assertRaisesRegex(ValueError, "incomplete program checks"):
            chain_verify.validate(study, jobs)

    def test_startup_trial(self):
        raw = json.loads(startup.REPORT.read_bytes())
        builds = json.loads(chains.REPORT.read_bytes())
        self.assertEqual(len(startup.analyze(raw, builds)["cells"]), 24)
        row = raw["runs"][0]["measurements"]["Kern"]
        row["output"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "wrong answer"):
            startup.analyze(raw, builds)

    def test_both_targets(self):
        with tempfile.TemporaryDirectory() as directory:
            for count in scale.COUNTS:
                source = Path(directory) / f"chain{count}.kn"
                source.write_bytes(scale.sources(count)["kn"])
                for target, prefix in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
                    with self.subTest(count=count, target=target):
                        output = source.with_suffix("." + target)
                        subprocess.run(
                            [
                                ROOT / "kern-cross",
                                "build",
                                source,
                                "--no-solver",
                                "--target",
                                target,
                                "-o",
                                output,
                            ],
                            check=True,
                            timeout=30,
                        )
                        self.assertEqual(
                            scale.oracle(count, False, [*prefix, output]), scale.oracle(count, False)
                        )
