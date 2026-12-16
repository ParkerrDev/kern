"""Offline controls, including a real failed child and a short-lived successful command."""

import gzip
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from evaluation.leaderboard.publish import check_sample
from evaluation.leaderboard.run import HERE, build, digest, verify_artifacts
from evaluation.observe.compare import matched
from evaluation.observe.devices import parse_drm, supplies
from evaluation.observe.power import integrate
from evaluation.observe.report import (
    analyze,
    audit,
    busy,
    delta,
    devices,
    drm_load,
    process_changes,
)
from evaluation.observe.sample import process


class Counters(unittest.TestCase):
    def test_reset_and_idle(self):
        self.assertIsNone(delta(4, 3))
        self.assertIsNone(delta(None, 0))
        self.assertIsNone(busy([1] * 8, [1] * 8))
        self.assertEqual(busy([0] * 8, [20, 5, 20, 45, 5, 3, 2, 0]), 50)
        self.assertIsNone(busy([1] * 8, [2, 2, 2, 2, 0, 2, 2, 2]))

    def test_pid_reuse_and_stat(self):
        fields = ["0"] * 37
        for k, v in [(0, "S"), (11, "3"), (12, "5"), (19, "100"), (36, "7")]:
            fields[k] = v
        key, row = process("22 (a ) b) " + " ".join(fields), {})
        self.assertEqual(key, "22:100")
        self.assertEqual(row[1:4], ["a ) b", "S", 8])
        self.assertEqual(row[6:], [7, None, None])
        self.assertEqual(list(process_changes({"processes": {key: row}}, {"processes": {"22:101": row}})), [])

    def test_storage_and_reset(self):
        def fixture(t):
            return {
                "gpu": {},
                "disks": {
                    "nvme": dict(read_sectors=2048 * t, write_sectors=0, active_ms=20 * t, queued_ms=10 * t)
                },
                "domains": {"pkg": {"uj": 3_000_000 * t, "domain": "cpu"}},
            }

        values = {}
        devices(fixture(0), fixture(1), 2, values.__setitem__)
        self.assertEqual(values["disk/nvme/read_mib_s"], 0.5)
        self.assertEqual(values["disk/nvme/active_pct"], 1)
        self.assertEqual(values["power/pkg/cpu_w"], 1.5)
        values.clear()
        devices(fixture(1), fixture(0), 1, values.__setitem__)
        self.assertNotIn("power/pkg/cpu_w", values)

    def test_gpu_capacity(self):
        line = "drm-pdev: card\ndrm-client-id: 42\ndrm-engine-render: 500000000 ns\ndrm-engine-capacity-render: 2\n"
        pci, client, engines = parse_drm(line)
        self.assertEqual((pci, client), ("card", "42"))
        prev = {client: {"engines": {"render": [0, 2]}}}
        now = {client: {"engines": engines}}
        self.assertEqual(drm_load(prev, now, 1), {"render": 25})
        self.assertEqual(drm_load(now, prev, 1), {})
        self.assertIsNone(parse_drm("drm-client-id: 22"))

    def test_zero_battery_is_not_wall_power(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.assertIsNone(supplies(root)["ac"])
            for kind in ("Battery", "Mains", "USB"):
                (root / kind).mkdir()
                (root / kind / "type").write_text(kind)
            (root / "Mains/online").write_text("1")
            (root / "USB/scope").write_text("Device")
            (root / "Battery/power_now").write_text("0")
            state = supplies(root)
            self.assertTrue(state["ac"])
            self.assertIsNone(state["wall_w"])
            self.assertEqual(state["batteries"]["Battery"]["flow_w"], 0)
            (root / "Mains/online").write_text("0")
            (root / "Battery/power_now").unlink()
            self.assertFalse(supplies(root)["ac"])
            self.assertIsNone(supplies(root)["batteries"]["Battery"]["flow_w"])

    def test_meter(self):
        points = [(0, 20), (1_000_000_000, 30), (2_000_000_000, 40)]
        cost = integrate(points, 500_000_000, 1_500_000_000)
        self.assertEqual(cost["estimated_joules"], 30)
        for rows in (points[::-1], points[:1], [(0, 1), (1, float("nan"))], [(0, 2), (3_000_000_000, 2)]):
            with self.assertRaises(ValueError):
                integrate(rows, 0, 2_000_000_000)

    def test_absolute_difference(self):
        for a in range(256):
            for b in range(256):
                d = a - b
                self.assertEqual(d - 2 * (d & (d >> 63)), abs(d))

    def test_tuned_controls_are_local_and_complete(self):
        with self.assertRaises(ValueError):
            build(binary_gcd=True)
        with self.assertRaises(ValueError):
            build(controls=True, strided=True)
        with self.assertRaises(ValueError):
            build(controls=True, binary_gcd=True, periodic=True)
        with self.assertRaises(ValueError):
            build(controls=True, binary_gcd=True, strided=True, batched=True)
        for level in range(5):
            binary, strided, periodic, batched = level >= 1, level >= 2, level >= 3, level >= 4
            with self.subTest(binary=binary, strided=strided, periodic=periodic, batched=batched):
                self.check_controls(binary, strided, periodic, batched)

    def check_controls(self, binary, strided, periodic, batched):
        data = json.loads(Path("evaluation/leaderboard/thirteen/results.json").read_text())
        entries = build(candidate=True, controls=True, binary_gcd=binary, strided=strided, periodic=periodic, batched=batched)
        self.assertEqual(entries["Kern"][1], "candidate.kn")
        extra = {"Tuned C gcc", "Tuned C clang"}
        if binary:
            extra.update({"Tuned C binary32 gcc", "Tuned C binary32 clang",
                          "Tuned C binary64 gcc", "Tuned C binary64 clang"})
        if strided:
            extra.update({"Tuned C strided gcc", "Tuned C strided clang"})
        if periodic:
            extra.update(f"Tuned C periodic{n} {cc}" for n in (8, 16) for cc in ("gcc", "clang"))
        if batched:
            extra.update({"Tuned C batched gcc", "Tuned C batched clang"})
        self.assertEqual(set(entries) - set(build()), extra)
        # Reuse observations only as a fixture for field and receipt validation.
        for name in sorted(extra):
            _, source, command, run = entries[name]
            path = HERE / source
            data["entries"][name] = dict(
                source=str(path), sha256=digest(path.read_bytes()), build=command, command=run, tokens=1
            )
            data["runs"].extend([[b, i, name, *times] for b, i, c, *times in data["runs"] if c == "C"])
        jobs = [
            dict(block=b, group=data["tasks"][i], case=name, wall_ms=w, cpu_ms=c, peak_kib=r, completed=True)
            for b, i, name, w, c, r in data["runs"]
        ]
        host = dict(
            window={"completed": True}, observer={"target_cpus": [data["cpu"]]}, metadata=data, trials=jobs
        )
        self.assertEqual(len(matched(data, host, "all")), 15 * (len(entries) - 1))
        with self.assertRaisesRegex(ValueError, "unexpected field"):
            check_sample(data)
        key = "Tuned C binary64 clang" if binary else "Tuned C clang"
        if strided:
            key = "Tuned C strided clang"
        if periodic:
            key = "Tuned C periodic16 gcc"
        if batched:
            key = "Tuned C batched gcc"
        entry = data["entries"][key]
        entry["build"] = data["entries"]["Tuned C gcc"]["build"]
        with self.assertRaisesRegex(ValueError, "unexpected tuned control"):
            matched(data, host, "all")
        del data["entries"][key]
        with self.assertRaisesRegex(ValueError, "unexpected field"):
            matched(data, host, "all")

    def test_artifact_retention(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            originals = [root / name for name in ("first", "second")]
            data = b"\x7fELF\0example"
            for path in originals:
                path.write_bytes(data)
            images = [(path, digest(data)) for path in originals]
            archive = root / "saved"
            verify_artifacts(images)
            self.assertFalse(archive.exists())
            verify_artifacts(images, archive)
            saved = archive / digest(data)
            self.assertEqual(list(archive.iterdir()), [saved])
            self.assertEqual(saved.read_bytes(), data)
            self.assertEqual(saved.stat().st_mode & 0o177, 0)
            with self.assertRaises(FileExistsError):
                verify_artifacts(images, archive)
            originals[1].write_bytes(data + b"!")
            with self.assertRaisesRegex(ValueError, "Artifact changed"):
                verify_artifacts(images)
            with self.assertRaisesRegex(ValueError, "Artifact changed"):
                verify_artifacts(images, root / "another")

    def test_matched_has_no_implicit_missing_values(self):
        data = json.loads(Path("evaluation/leaderboard/results.json").read_text())
        jobs = [
            dict(block=b, group=data["tasks"][i], case=name, wall_ms=w, cpu_ms=c, peak_kib=r, completed=True)
            for b, i, name, w, c, r in data["runs"]
        ]
        host = dict(
            window={"completed": True}, observer={"target_cpus": [data["cpu"]]}, metadata=data, trials=jobs
        )
        family = matched(data, host, "C")
        self.assertEqual(len(family), 15)
        self.assertTrue(all(len(v) == 15 for v in family.values()))
        all_peers = matched(data, host, "all")
        self.assertEqual(len(all_peers), 15 * (len(data["entries"]) - 1))
        host["metadata"] = dict(data, meter_sha256="invalid")
        data["meter_sha256"] = "invalid"
        with self.assertRaisesRegex(ValueError, "meter_sha256"):
            matched(data, host, "C")
        del data["meter_sha256"]
        host["metadata"]["meter_sha256"] = digest(b"timer")
        with self.assertRaisesRegex(ValueError, "meter_sha256"):
            matched(data, host, "C")
        data["meter_sha256"] = digest(b"other")
        with self.assertRaisesRegex(ValueError, "meter_sha256"):
            matched(data, host, "C")
        data["meter_sha256"] = digest(b"timer")
        for name in data["entries"].keys() - {"Kern"}:
            for key, rows in matched(data, host, name).items():
                self.assertEqual(rows, all_peers[name + "/" + key])
        jobs[0]["completed"] = False
        with self.assertRaises(ValueError):
            matched(data, host, "C")
        jobs.pop()
        with self.assertRaises(ValueError):
            matched(data, host, "C")


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux observation")
class Live(unittest.TestCase):
    def capture(self, path, code, word):
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "evaluation.observe",
                "run",
                "--interval-ms",
                "250",
                "-o",
                path,
                "--",
                sys.executable,
                "-c",
                f"import sys;sys.exit({code})",
                word,
            ],
            capture_output=True,
            timeout=30,
            check=False,
        )

    def test_private_trace_and_audit(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test.json"
            secret = "test-argument-never-record"
            p = self.capture(path, 0, secret)
            self.assertEqual(p.returncode, 0, p.stderr)
            record = audit(path, private=True)
            self.assertEqual(record["acceptance"], "NOT_RUN")
            raw = path.with_name(record["raw_file"])
            self.assertFalse(raw.stat().st_mode & 0o077)
            self.assertFalse(path.stat().st_mode & 0o077)
            with gzip.open(raw, "rt") as file:
                lines = file.readlines()
            self.assertNotIn(secret, "".join(lines) + path.read_text())
            self.assertTrue(record["trials"][0]["completed"])
            self.assertGreater(record["trials"][0]["peak_kib"], 0)
            original = path.read_bytes()
            altered = json.loads(original)
            altered["trials"][0]["exit"] = 22
            path.write_text(json.dumps(altered))
            with self.assertRaises(ValueError):
                audit(path)
            path.write_bytes(original)
            self.assertNotEqual(self.capture(path, 0, secret).returncode, 0)
            changed = json.loads(lines[2])
            changed["sample"]["power"]["ac"] = not changed["sample"]["power"]["ac"]
            changed["sample"]["power_profile"] = "test-power"
            lines[2] = json.dumps(changed) + "\n"
            with gzip.open(raw, "wt") as f:
                f.writelines(lines)
            conditions = analyze(raw)
            self.assertIn("ac_changed", conditions["risks"])
            self.assertIn("profile_changed", conditions["risks"])
            with self.assertRaises(ValueError):
                audit(path)
            with gzip.open(raw, "wt") as f:
                f.writelines(lines[:-1])
            with self.assertRaises(ValueError):
                analyze(raw)

    def test_failure_is_retained(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "failure.json"
            p = self.capture(path, 19, "unused")
            self.assertEqual(p.returncode, 19, p.stderr)
            row = audit(path)
            self.assertEqual(row["review"], "incomplete")
            self.assertFalse(row["trials"][0]["completed"])
            self.assertEqual(row["trials"][0]["exit"], 19)


if __name__ == "__main__":
    unittest.main()
