"""Public control checks, including a complete rotation on the local utility builds."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
from time import monotonic
import unittest
from unittest.mock import patch

from evaluation.fuzz import cli


ROOT = Path(__file__).resolve().parents[2]
TOOLS = {name: ROOT / "build" / name for name in ("lgrep", "lls", "lfind", "lfetch")}
ROTATIONS = {
    cli.CLI: "6acea02683b13add09dea96629af289c5eb6fab7dc5c9445d63e99c1d7dfcdf8",
    cli.HTTP: "3837304b3e9c52c43279f5b9817c1929e9c0cce08fb7a069623782579206f9be",
    cli.PATHS: "80afc15d2e9748436bfbfe5eee9a4b08483c3c3140b58e71c3e3fe7982c9a204",
}


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


class PublicRecipes(unittest.TestCase):
    def test_rotations(self):
        self.assertEqual(cli.CATEGORIES.keys(), ROTATIONS.keys())
        for target, kinds in cli.CATEGORIES.items():
            rows = [cli.case(target, 6501, i) for i in range(len(kinds))]
            self.assertEqual(sha256(encode(rows)).hexdigest(), ROTATIONS[target])
            self.assertEqual([r["category"] for r in rows], list(kinds))
            self.assertEqual(len(set(kinds)), len(kinds))
            self.assertEqual(json.loads(encode(rows)), rows)
            for row in rows:
                self.assertEqual(row, cli.case(target, 6501, row["index"]))

    def test_ranges_and_coverage(self):
        outcomes = {name: set() for name in TOOLS}
        for target, kinds in cli.CATEGORIES.items():
            for i in range(len(kinds) * 4):
                r, fixture = cli._generate(target, 6501, i)
                if target == cli.CLI:
                    outcomes[r["tool"]].add(fixture.status == 2)
                args = cli._arguments(fixture, 65535)
                self.assertTrue(0 < cli._inputs(fixture, args) <= 1048576)
                self.assertTrue(all(b"\0" not in arg for arg in args))
                if r["tool"] == "lfetch":
                    self.assertTrue(args[-1].startswith(b"http://127.0.0.1:65535/"))
                    self.assertTrue(all(b"://" not in arg for arg in args[:-1]))
            first = cli.case(target, 6501, 0)
            self.assertNotEqual(first["fixture_sha256"], cli.case(target, 6502, 0)["fixture_sha256"])
        self.assertEqual(outcomes, {tool: {True, False} for tool in TOOLS})
        for triple in [(cli.HTTP, 6501, -1), ("other", 6501, 0), (cli.CLI, False, 0), (cli.CLI, 1, True)]:
            with self.assertRaises(ValueError):
                cli.case(*triple)
        with self.assertRaises(ValueError):
            cli._inputs(cli.Fixture((), stdin=bytes(1048577)), ())

    def test_recipe_and_filesystem_guards(self):
        recipe = cli.case(cli.HTTP, 6501, 0)
        with tempfile.TemporaryDirectory() as temp, patch.object(cli, "_execute") as invoke:
            root = Path(temp)
            for changes in [dict(endpoint="external"), dict(index=1), dict(tool="lfind"),
                            dict(fixture_sha256="0" * 64), dict(category="lfetch.ignored")]:
                with self.assertRaises(ValueError):
                    cli.run(dict(recipe, **changes), TOOLS, root)
            with self.assertRaises(ValueError):
                cli.run(recipe, {"lfetch": Path("relative")}, root)
            for name in (b"/absolute", b".", b"..", b"t/../x", b"a//b", b"t/\0"):
                with self.assertRaises(ValueError):
                    cli._local(root, name)
            marker = root / "occupied"
            marker.write_bytes(b"unchanged")
            with self.assertRaises(ValueError):
                cli.run(recipe, TOOLS, root)
            self.assertEqual(marker.read_bytes(), b"unchanged")
            invoke.assert_not_called()

    def test_multiplicity_and_termination(self):
        result = lambda data: cli._result(0, data, False, "none", True)
        expected = result(b"z\0y\0z\0")
        self.assertEqual(result(b"z\0z\0y\0"), expected)
        for malformed in (b"y\0z\0", b"y\0z\0z", b"y\0z\0z\0\0", b"y\0z\0y\0"):
            self.assertNotEqual(result(malformed), expected)
        self.assertNotEqual(cli._result(0, b"z\0z\0y\0", False, "none", False), expected)

    def test_process_failures(self):
        recipe = cli.case(cli.CLI, 6501, cli.CATEGORIES[cli.CLI].index("lgrep.unknown"))
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            for status, out, err in [(0, b"", b""), (2, b"", b" \n"), (2, b"x", b"bad"), (-6, b"", b"")]:
                child = subprocess.CompletedProcess([], status, out, err)
                with patch.object(cli, "_execute", return_value=(child, "none", ())):
                    result = cli.run(recipe, TOOLS, work)
                self.assertFalse(result["matched"])
                self.assertEqual(result["signal"], max(0, -status))
            for fault in [subprocess.TimeoutExpired("test", 1), TimeoutError("socket")]:
                with patch.object(cli, "_execute", side_effect=fault), self.assertRaises(type(fault)):
                    cli.run(recipe, TOOLS, work)

    def test_request_parser(self):
        class Reader:
            def __init__(self, data):
                self.data = data

            def recv(self, size):
                part, self.data = self.data[:3], self.data[3:]
                return part

            def settimeout(self, interval):
                if interval <= 0:
                    raise AssertionError("unbounded wait")

        exchange = cli.Exchange(b"/p", b"", b"POST", b"abc", b"ok")
        request = (b"POST /p HTTP/1.1\r\nHost: 127.0.0.1:23456\r\nAccept-Encoding: identity\r\n"
                   b"Content-Length: 3\r\nX-Public: ok\r\n\r\nabc")
        for before, after, why in [
            (b"", b"", "valid"), (b"abc", b"abd", "upload"), (b"POST", b"GET", "request-line"),
            (b":23456", b":34567", "authority"), (b"identity", b"gzip", "encoding"),
            (b"ok", b"no", "custom-header"), (b"Length: 3", b"Length: 2", "request-length"),
        ]:
            fake = Reader(request.replace(before, after))
            self.assertEqual(cli._request(fake, 23456, exchange, monotonic() + 1), why)

    @unittest.skipUnless(all(p.is_file() for p in TOOLS.values()), "build all four utilities first")
    def test_public_rotation(self):
        for target, kinds in cli.CATEGORIES.items():
            for i, label in enumerate(kinds):
                with self.subTest(target=target, index=i, category=label), tempfile.TemporaryDirectory() as temp:
                    recipe = cli.case(target, 6501, i)
                    result = cli.run(json.loads(encode(recipe)), TOOLS, Path(temp))
                    self.assertTrue(result["matched"], result)
                    self.assertEqual(result["expected"], result["observed"])
                    self.assertEqual(result["category"], label)
                    self.assertEqual(result["signal"], 0)
                    self.assertTrue(0 < result["input_bytes"] <= 1048576)
                    self.assertEqual(json.loads(encode(result)), result)


if __name__ == "__main__":
    unittest.main()
