"""Run public recipe checks, optionally including the 23 core CLI controls."""
import argparse
from collections import Counter
import dataclasses
import json
from pathlib import Path
import shutil
import socket
import ssl
from urllib.parse import urlsplit
import subprocess
import tempfile
import unittest

import cli
from common import Unavailable, paths, summary
import live
import loopback
import search
import trees
import transport


class Oracles(unittest.TestCase):
    def test_constant_link(self):
        delay = {"delay": 0.005, "jitter": 0, "correlation": 0}
        opts = dict(limit=1000, delay=delay, seed=5003, ecn=False, gap=0)
        self.assertTrue(transport.constant_delay(opts, 10))
        self.assertFalse(transport.constant_delay(opts, 100))
        for change in [dict(ecn=True), dict(gap=1), dict(loss=0.001), dict(seed=5004),
                       dict(limit=10), dict(delay=dict(delay, jitter=1)),
                       dict(delay=dict(delay, correlation=1)), dict(delay="5ms")]:
            self.assertFalse(transport.constant_delay({**opts, **change}, 10))

    def test_lf_and_binary(self):
        self.assertEqual(search.records(b""), [])
        self.assertEqual(search.records(b"\n\n"), [b"", b""])
        self.assertEqual(search.records(b"a\n\nb"), [b"a", b"", b"b"])
        self.assertEqual(list(search.select(b"A\x00B\n\xffb", [b"b", b"B"], fold=True)),
                         [(1, b"A\x00B"), (2, b"\xffb")])
        self.assertEqual(list(search.select(b"\n", [b""])), [(1, b"")])
        self.assertEqual(list(search.select(b"\n", [])), [])
        self.assertEqual(list(search.select(b"\n", [], invert=True)), [(1, b"")])

    def test_path_multiplicity(self):
        self.assertEqual(paths(b"x\0\xfe\n\0"), paths(b"\xfe\n\0x\0"))
        self.assertNotEqual(paths(b"x\0x\0"), paths(b"x\0"))
        for bad in [b"\0", b"x\0\0", b"abc"]:
            with self.assertRaises(ValueError):
                paths(bad)
        self.assertNotEqual(trees.escape(b"\\x0a"), trees.escape(b"\n"))

    def test_mutation_oracle(self):
        stable = b"".join(name + b"\0" for name in live.base_names())
        self.assertTrue(live.check("vanishing_entry", stable, 0, False))
        self.assertTrue(live.check("vanishing_entry", stable + b"target\0", 0, False))
        self.assertFalse(live.check("vanishing_entry", stable + b"invented\0", 0, False))
        self.assertFalse(live.check("vanishing_entry", stable[11:], 0, False))

    def test_malformed_and_fragmented_wire(self):
        for name, fragment in (("truncated_content_length", b"20\r\n\r\nhello"),
                               ("conflicting_framing", b"0\r\nTransfer-Encoding: chunked"),
                               ("malformed_chunk", b"\r\n\r\nx\r\n")):
            endpoint = loopback.Endpoint(1, scenario=name)
            self.assertIn(fragment, b"".join(endpoint.response(0)))
        fragmented = loopback.Endpoint(7, scenario="fragmented_headers")
        self.assertEqual(b"".join(fragmented.response(0)),
                         b"".join(loopback.Endpoint(7).response(0)))


class Catalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not catalog:
            raise unittest.SkipTest("pass the pinned catalog path")
        cls.cases = {c["id"]: c for c in cli.load_catalog(catalog)}

    def test_registry(self):
        self.assertEqual(len(self.cases), 170)
        self.assertEqual(sum(c["core_performance_case"] for c in self.cases.values()), 23)
        with tempfile.TemporaryDirectory() as tmp:
            other = Path(tmp) / "catalog"
            other.write_bytes(catalog.read_bytes() + b"\n")
            with self.assertRaises(ValueError):
                cli.load_catalog(other)

    def test_binding(self):
        case = self.cases["BS-GREP-0012"]
        plan = cli.expand(case)
        expected = cli.manifest(case, plan)
        self.assertEqual(expected, cli.manifest(case, cli.expand(case)))
        changed = cli.manifest(case, dataclasses.replace(plan, status=1))
        self.assertNotEqual(expected["recipe_sha256"], changed["recipe_sha256"])
        self.assertEqual(plan.output, plan.inputs["input"])
        self.assertEqual(plan.output["bytes"], 4096)
        self.assertEqual(cli.expand(self.cases["BS-GREP-0041"]).status, 1)
        self.assertEqual(cli.expand(self.cases["BS-GREP-0040"]).output,
                         summary(b"sun\nred fox\nred foxes\nmoon\n"))
        self.assertEqual(cli.expand(self.cases["BS-GREP-0055"]).status, 2)
        with self.assertRaises(Unavailable):
            cli.expand(self.cases["BS-HTTP-0016"])

    def test_control_samples(self):
        for name in ("BS-GREP-0001", "BS-GREP-0011", "BS-LS-0008",
                     "BS-FIND-0009", "BS-HTTP-0006"):
            with self.subTest(name=name):
                row = cli.exercise(self.cases[name])
                self.assertTrue(row["matched"], row)

    def test_grep_stdin(self):
        case = self.cases["BS-GREP-0037"]
        row = cli.exercise(case, Path(shutil.which("grep")))
        self.assertTrue(row["matched"], row)
        row = cli.exercise(case, Path(shutil.which("true")))
        self.assertFalse(row["matched"], row)

    def test_hardlink_identity(self):
        case = self.cases["BS-FIND-0022"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            actual = cli.expand(case, root)
            self.assertTrue((root / "tree/x").samefile(root / "tree/copy"))
            self.assertEqual(actual.output, cli.expand(case).output)
            self.assertEqual(actual.output, summary(paths(b"tree/x\0tree/copy\0tree/a/f\0")))

    def test_live_controls(self):
        for name in ("BS-LS-0026", "BS-FIND-0032", "BS-FIND-0033", "BS-FIND-0034"):
            with self.subTest(name=name):
                binary = "ls" if "LS" in name else "find"
                row = cli.exercise(self.cases[name], Path(shutil.which(binary)))
                self.assertTrue(row["matched"], row)

    def negative_tls(self, temp, cert, key):
        for number in (37, 38, 39):
            case = self.cases[f"BS-HTTP-{number:04d}"]
            directory = Path(temp) / str(number)
            directory.mkdir()
            plan = cli.expand(case, directory, cert)
            with self.subTest(case=case["id"]), loopback.serving(plan, directory, key) as (args, transcript):
                uri = urlsplit(args[-1])
                ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                if number != 37:
                    ctx.load_verify_locations(cafile=directory / "trust.pem")
                with socket.create_connection((uri.hostname, uri.port), timeout=5) as conn:
                    with self.assertRaises(ssl.SSLCertVerificationError) as caught:
                        ctx.wrap_socket(conn, server_hostname=uri.hostname)
                    self.assertEqual(caught.exception.verify_code, {37: 18, 38: 64, 39: 10}[number])
            self.assertIn("tls_alert", transcript[0])

    def test_full(self):
        if not full:
            self.skipTest("run with --full for the 1 GiB stream and 100,000 file fixtures")
        with tempfile.TemporaryDirectory() as temp:
            key, cert = Path(temp) / "key", Path(temp) / "cert"
            subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt",
                            "ec_paramgen_curve:prime256v1", "-sha256", "-noenc", "-days", "2",
                            "-subj", "/CN=localhost", "-addext", "subjectAltName=IP:127.0.0.1",
                            "-keyout", key, "-out", cert], check=True, capture_output=True)
            subprocess.run(["openssl", "req", "-x509", "-key", key, "-sha256",
                            "-not_before", "20190101000000Z", "-not_after", "20200101000000Z",
                            "-subj", "/CN=localhost", "-addext", "subjectAltName=IP:127.0.0.1",
                            "-out", cert.with_suffix(".expired.pem")], check=True, capture_output=True)
            self.negative_tls(temp, cert, key)
            expanded = Counter()
            core = 0
            for case in self.cases.values():
                with self.subTest(case=case["id"]):
                    try:
                        recipe = cli.manifest(case, cli.expand(case, cert=cert))
                    except Unavailable:
                        self.assertFalse(case["core_performance_case"])
                        continue
                    self.assertEqual(recipe["status"], "NOT_RUN")
                    json.dumps(recipe)
                    expanded[case["suite_id"]] += 1
                    if case["core_performance_case"]:
                        row = cli.exercise(case, cert=cert, key=key)
                        self.assertTrue(row["matched"], row)
                        self.assertEqual(row["recipe_sha256"], recipe["recipe_sha256"])
                        core += 1
            self.assertEqual(core, 23)
            self.assertEqual(expanded, {"BS-GREP": 57, "BS-LS": 28, "BS-FIND": 36, "BS-HTTP": 49})


catalog, full = None, False
if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("catalog", type=Path)
    ap.add_argument("--full", action="store_true")
    opts = ap.parse_args()
    catalog, full = opts.catalog, opts.full
    unittest.main(argv=["test_fixtures"], verbosity=2)
