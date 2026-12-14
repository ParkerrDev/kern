"""Checks on the public, supplemental target transition evidence."""
import copy
import json
import unittest

from evaluation.builds import target_switch as switch


class TargetSwitch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(switch.REPORT.read_bytes())

    def test_replay(self):
        outcome = switch.verify(self.report)
        self.assertEqual(outcome, dict(purpose="public-development", scored=False, status="NOT_RUN",
                                       switches=8, checks=2*(549+545+549)))
        cases = self.report["cases"]
        self.assertEqual([case["id"] for case in cases],
                         [f"BS-BUILD-{16*i+suffix:04d}" for i in range(4) for suffix in (15,16)])
        for case in cases:
            first, arm, last = case["steps"]
            self.assertEqual(first | {"stale_map_rejected": True}, last)
            self.assertEqual(arm["result"]["mode"], "supplemental_emulation")
            self.assertEqual(first["compiler_sha256"], arm["compiler_sha256"])
            self.assertEqual(first["source_sha256"], arm["source_sha256"])
            self.assertEqual(first["oracle_sha256"], arm["oracle_sha256"])

    def test_previous_switches(self):
        archive = switch.HERE/"history"
        old = (archive/"scan-target-switch.json").read_bytes()
        self.assertEqual(switch.sha(old),"25393f7cf8f644472525cfde5aa4273de114d88a557a0812ebcbca92f0572418")
        data = json.loads(old)
        self.assertEqual(data["inputs"]["evaluation/builds/target_switch.py"],
                         switch.sha((archive/"scan-target_switch.py").read_bytes()))
        self.assertEqual(data["plans_sha256"], switch.sha((archive/"scan-plans.json").read_bytes()))
        self.assertEqual(data["control_sha256"], switch.sha(
            (switch.HERE.parent/"evidence/scan/profile-tools.json").read_bytes()))
        with self.assertRaises(ValueError):
            switch.verify(data)
        raw = (archive/"frontier-target-switch.json").read_bytes()
        self.assertEqual(switch.sha(raw),"1d5a4975252ff4ebb6b355a8547bb7a25975fb888fae176bd6cef4f38f9a906b")
        prior = json.loads(raw)
        self.assertEqual(prior["inputs"]["evaluation/builds/target_switch.py"],
                         switch.sha((archive/"frontier-target_switch.py").read_bytes()))
        self.assertEqual(prior["plans_sha256"],switch.sha((archive/"frontier-plans.json").read_bytes()))
        self.assertEqual(prior["control_sha256"], switch.sha(
            (switch.HERE.parent/"evidence/frontier/profile-tools.json").read_bytes()))
        with self.assertRaises(ValueError):
            switch.verify(prior)
        seq_raw = (archive/"seq-target-switch.json").read_bytes()
        self.assertEqual(switch.sha(seq_raw),"05adf799cb508a5dafcb1a24975ccd511713b93bb09e8f7a4ed1818c38ff0c48")
        seq = json.loads(seq_raw)
        self.assertEqual(seq["inputs"]["evaluation/builds/target_switch.py"],
                         switch.sha((archive/"seq-target_switch.py").read_bytes()))
        self.assertEqual(seq["plans_sha256"],switch.sha((archive/"seq-plans.json").read_bytes()))
        self.assertEqual(seq["control_sha256"],switch.sha(
            (switch.HERE.parent/"evidence/seq/profile-tools.json").read_bytes()))
        with self.assertRaises(ValueError):
            switch.verify(seq)
        reports = []
        for revision,digest in (
                ("pool","0adcf0ead826d9c33f84023281eb0c9feb0d212476171f4b96bcf94f52d1550f"),
                ("slices","300a555185baa8b8160e9c151f1e7a7bc9f56074a55527087008e334cb00459e"),
                ("maps","6d4429962eba6495d509feb1f46a275b65efb7585fa60b8573ccb0218b5494ad"),
                ("decimal","69d350337ceb00af329d6f40dfbca36ad0802fe60869fef8affdc0db329a5253"),
                ("fields","b43ea33dc6a4cdb76d8078b58961d1ea7e0d0c8f7bee68ff2075e396511da7cd"),
                ("seek","8009c8ed9f61184fb8847633228c77c48727dd804157b7c83c01b8e8087000ec"),
                ("gather","e61b36f0a0e02dade838e94ab8c6d639f96cb13f2dba8d2c7cc874b810fd34b7"),
                ("probe","e9971da1324856925aaef0758ba4208fb2738dbd2bc5681351d9b752e98415d8"),
                ("lanes","758ccc4b3dab3a06c4452afb0be4490f6e858e9ddae435b450ccfa71bebea4f2"),
                ("owed","da1a0d95716086cb5514f677a8db26b00fcb57fd916d439467be6529cbab26e0"),
                ("radix","152596d019352d8b71b9f6f67af37e15815146d3a9172d8dab82b5eb513d6e2f"),
                ("lex","63b5c4a0f93a122546afa8dbe4797134e7ea6e66ea81b17f228160995c70e95a"),
                ("bits","5ffb013cc2079075de7216370f65b1f43c436e89eb75ce17609cbf5fdd06e6f2"),
                ("order","a72d82301cb6d25e396d857f43e6f40111ad015d8dfc8939076ce17962c558f7"),
                ("edges","561c08bc54e59d0cb3b4dd6c69d6e90d9bf0632c682106664dca103349d1f352"),
                ("names","a8492d25d6895242477568890767626e6e3cd05d76151c4f5d7ab46e95f557e8"),
                ("tails","07b13dbb107c3e25e4046bb62665583c6bb9cc5e32f0f676356012019e8fa990")):
            archived_raw = (archive/f"{revision}-target-switch.json").read_bytes()
            self.assertEqual(switch.sha(archived_raw),digest)
            report = json.loads(archived_raw)
            self.assertEqual(report["inputs"]["evaluation/builds/target_switch.py"],
                             switch.sha((archive/f"{revision}-target_switch.py").read_bytes()))
            self.assertEqual(report["plans_sha256"],switch.sha((archive/f"{revision}-plans.json").read_bytes()))
            self.assertEqual(report["control_sha256"],switch.sha(
                (switch.HERE.parent/f"evidence/{revision}/profile-tools.json").read_bytes()))
            with self.assertRaises(ValueError):
                switch.verify(report)
            reports.append(report)
        pool, fields, probe, lanes = reports[0], reports[4], reports[7], reports[8]
        for old,new in zip(reports, [*reports[1:], self.report], strict=True):
            for before,after in zip(old["cases"],new["cases"],strict=True):
                client = old is lanes and before["id"] in ("BS-BUILD-0063","BS-BUILD-0064")
                if client:
                    self.assertNotEqual(before["plan_sha256"],after["plan_sha256"])
                    before = before | {"plan_sha256":after["plan_sha256"]}
                for a,b in zip(before["steps"],after["steps"],strict=True):
                    self.assertNotEqual(a["compiler_sha256"],b["compiler_sha256"])
                    expected = a | {"compiler_sha256":b["compiler_sha256"]}
                    if client:
                        for key in ("source_sha256","map_sha256"):
                            self.assertNotEqual(a[key],b[key])
                            expected[key] = b[key]
                    changed = old is fields or (old is probe and a["target"]=="x86_64")
                    if changed and before["id"] in (
                            "BS-BUILD-0015","BS-BUILD-0016","BS-BUILD-0047","BS-BUILD-0048"):
                        for field in ("binary_sha256","module_sha256","map_sha256"):
                            self.assertNotEqual(a[field],b[field])
                            expected[field] = b[field]
                        for field in ("module_bytes","executable_bytes"):
                            if old is fields:
                                expected[field] += {"x86_64":364,"aarch64":128}[a["target"]]
                            else:
                                expected[field] += 292 if before["id"] in ("BS-BUILD-0015","BS-BUILD-0016") else 284
                        expected["result"] = a["result"] | {"binary_sha256":b["binary_sha256"]}
                    self.assertEqual(expected,b)
                self.assertEqual(before | {"steps":after["steps"]},after)
        for before,after in zip(seq["cases"],pool["cases"],strict=True):
            self.assertEqual(before["id"],after["id"])
            changed = before["id"] in ("BS-BUILD-0047","BS-BUILD-0048")
            for a,b in zip(before["steps"],after["steps"],strict=True):
                self.assertNotEqual(a["compiler_sha256"],b["compiler_sha256"])
                self.assertEqual(a["result"] | {"binary_sha256":b["binary_sha256"]},b["result"])
                for field in ("source_sha256","binary_sha256","map_sha256","module_sha256"):
                    self.assertEqual(a[field]!=b[field],changed)
        for before, after in zip(prior["cases"],seq["cases"],strict=True):
            for a,b in zip(before["steps"],after["steps"],strict=True):
                self.assertNotEqual(a["compiler_sha256"],b["compiler_sha256"])
                a["compiler_sha256"] = b["compiler_sha256"]
            self.assertEqual(before,after)
        prior = json.loads(raw)
        for before, after in zip(data["cases"], prior["cases"], strict=True):
            self.assertEqual(before["id"],after["id"])
            if before["id"] not in ("BS-BUILD-0047","BS-BUILD-0048"):
                self.assertEqual(before,after)
                continue
            for a,b in zip(before["steps"],after["steps"],strict=True):
                self.assertEqual(a["result"] | {"binary_sha256":b["binary_sha256"]}, b["result"])
                for field in ("source_sha256","binary_sha256","map_sha256","module_sha256"):
                    self.assertNotEqual(a[field],b[field])

    def test_reject_changes(self):
        def rejects(path, bad):
            report = copy.deepcopy(self.report)
            subject = report
            for key in path[:-1]:
                subject = subject[key]
            subject[path[-1]] = bad
            with self.subTest(field=path), self.assertRaises(ValueError):
                switch.verify(report)

        rows = self.report["cases"]
        rejects(["scored"], True)
        rejects(["policy", "reused_evidence"], ["proof"])
        rejects(["inputs", "native/net/host-aarch64.s"], "0"*64)
        rejects(["cases"], rows[:-1])
        rejects(["cases"], rows[::-1])
        rejects(["cases", 0, "steps"], rows[0]["steps"][:-1])
        for i in (0, 7):
            first = rows[i]["steps"][0]
            arm = ["cases", i, "steps", 1]
            for key in ("target", "map_sha256", "module_sha256", "binary_sha256", "flags"):
                rejects([*arm, key], first[key])
            rejects([*arm, "stale_map_rejected"], False)
            rejects([*arm, "emulated"], False)
            rejects([*arm, "result", "mode"], "host")
            rejects([*arm, "result", "checks"], 1)
            rejects([*arm, "result", "failed"], ["mismatch"])
        rejects(["cases", 5, "steps", 1, "result", "descriptor_limits_covered"], True)
        rejects(["cases", 2, "steps", 2, "binary_sha256"], "f"*64)
