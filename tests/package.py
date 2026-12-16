"""Offline package controls. All mutations and lock refreshes use private copies."""
from hashlib import sha256
import os
from pathlib import Path
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = Path("packaging/manifest")
LOCK = Path("packaging/kern.lock")
CHECKSUM = Path("packaging/kern.lock.sha256")
RECIPE = "packaging/Makefile"
CACHE = Path(os.environ.get("CACHE") or ROOT / "build/package-cache").resolve()


def field(name):
    lines = (ROOT / MANIFEST).read_text().splitlines()
    (line,) = [line for line in lines if line.startswith(name + " ")]
    return line.split()[1:]


WHEEL, WHEEL_SHA = field("wheel")
_, Z3_SHA = field("member")


class Package(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="kern-package-")
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name).resolve()
        self.tree = self.base / "source tree"
        self.prefix = self.base / "install here"
        self.cache = self.base / "local cache"
        self.guard = self.base / "guard"
        self.guard.mkdir()
        self.cache.mkdir()
        # A fake downloader would catch accidental calls even if a test
        # happens to run on a machine with a usable network.
        self.sentinel = self.base / "forbidden"
        forbidden = f"touch {shlex.quote(str(self.sentinel))}\nexit 88"
        for program in ("curl", "wget", "pip", "uv"):
            self.wrapper(program, forbidden)
        # Only metallang synth may resolve python3. Its children inherit the guard.
        self.launch = self.base / "launched"
        self.wrapper("python3", f"""
if [ -n "${{TEST_DRIVER:-}}" ] && [ "${{1:-}}" = -IB ] &&
   [ "${{2:-}}" = "$TEST_DRIVER" ] && mkdir {shlex.quote(str(self.launch))}; then
    unset TEST_DRIVER
    exec {shlex.quote(sys.executable)} "$@"
fi
{forbidden}""")
        self.env = {"PATH": f"{self.guard}:{os.environ['PATH']}", "HOME": str(self.base),
                    "TMPDIR": str(self.base), "LC_ALL": "C"}
        # Keep unrelated artifacts and the optional solver outside this tree.
        names = [LOCK, CHECKSUM]
        for line in (ROOT / MANIFEST).read_text().splitlines():
            if line.startswith("source "):
                name = line.split(" ", 1)[1]
                self.assertRegex(name, r"^[A-Za-z0-9_./-]+$")
                path = Path(name)
                self.assertFalse(path.is_absolute() or ".." in path.parts)
                self.assertFalse((ROOT / path).is_symlink())
                names.append(path)
        for path in names:
            (self.tree / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / path, self.tree / path)
        self.digest = sha256((self.tree / LOCK).read_bytes()).hexdigest()

    def wrapper(self, name, body):
        file = self.guard / name
        file.write_text("#!/bin/sh\nset -eu\n" + body + "\n")
        file.chmod(0o755)

    def invoke(self, *args, cwd=None, error=None):
        env = self.env.copy()
        synth = args[1:2] == ("synth",) and Path(args[0]).name == "metallang"
        if synth:
            env["TEST_DRIVER"] = str(Path(args[0]).parent / "synthesis/cli.py")
        result = subprocess.run(args, capture_output=True, cwd=cwd or self.tree,
                                env=env, timeout=45)
        self.assertFalse(self.sentinel.exists(), "unexpected fetch or scripting dependency")
        if synth:
            self.assertTrue(self.launch.is_dir(), "synthesis skipped the installed driver")
            self.launch.rmdir()
        if error is None:
            self.assertEqual(result.returncode, 0, (args, result.stderr[-1600:]))
        else:
            self.assertNotEqual(result.returncode, 0, args)
            self.assertIn(error.encode(), result.stderr, result.stderr[-1600:])
        return result.stdout

    def package(self, command="install", *, error=None, **settings):
        options = {"PREFIX": self.prefix, "CACHE": self.cache, **settings}
        args = [f"{name}={value}" for name, value in options.items()]
        return self.invoke("make", "-f", RECIPE, command, *args, error=error)

    def check_receipt(self, prefix):
        name = "share/metallang/artifacts.sha256"
        self.assertTrue((prefix / "share/slop").samefile(prefix / "share/metallang"))
        self.assertTrue((prefix / "share/kern").samefile(prefix / "share/metallang"))
        for tool in ("metallang", "metallang-cross", "metallangfmt", "metallang-locate"):
            for legacy in ("metal", "kern", "slop"):
                self.assertTrue((prefix / "bin" / tool).samefile(prefix / "bin" / tool.replace("metallang", legacy)))
        self.invoke("sha256sum", "--strict", "--check", name, cwd=prefix)
        lines = (prefix / name).read_text().splitlines()
        self.assertEqual({line.split("  ", 1)[1] for line in lines},
                         {str(p.relative_to(prefix)) for p in prefix.rglob("*")
                          if p.is_file()} - {name})
        self.assertEqual((prefix / "share/metallang/kern.lock").read_bytes(),
                         (self.tree / LOCK).read_bytes())
        return lines

    def test_checkout_matches_catalog(self):
        # The temporary copies include only declared inputs. Also verify the
        # actual checkout, which can contain new, undeclared assembly files.
        self.invoke("make", "-f", RECIPE, "verify", f"LOCK_SHA256={self.digest}", cwd=ROOT)

    def test_interpreter_guard(self):
        driver = str(self.prefix / "bin/synthesis/cli.py")
        for allowed, flag, path in (("", "-IB", driver), (driver, "-B", driver),
                                    (driver, "-IB", driver + ".other")):
            with self.subTest(allowed=allowed, flag=flag, path=path):
                result = subprocess.run(["python3", flag, path],
                                        env={**self.env, "TEST_DRIVER": allowed}, timeout=5)
                self.assertEqual(result.returncode, 88)
                self.assertFalse(self.launch.exists())
                self.sentinel.unlink()

    def test_clean_replay_and_installed_tools(self):
        stale = self.tree / "build/arm-templates.bin"
        stale.parent.mkdir()
        stale.write_bytes(b"unused artifact")
        receipts = []
        for trial in range(3):
            prefix = self.base / f"fresh {trial}"
            if trial == 1:
                prefix.mkdir()
            self.package(PREFIX=prefix, LOCK_SHA256=self.digest)
            receipts.append(self.check_receipt(prefix))
            self.assertFalse((prefix / "bin/.venv").exists())
        self.assertEqual(receipts[0], receipts[1])
        self.assertEqual(receipts[0], receipts[2])
        self.assertEqual(stale.read_bytes(), b"unused artifact")
        self.assertFalse((self.tree / "kern").exists())
        tool = prefix / "bin"
        wing = self.base / "wing"
        self.invoke(tool / "metallang", "synth", "shape", ROOT / "examples/synthesis/geometry/wing.kn",
                    "--budget", "16", "-o", wing, cwd=self.base)
        self.invoke(tool / "metallang", "synth", "mesh", wing / "winner.kn",
                    "-o", wing / "replay.obj", cwd=self.base)
        self.assertEqual((wing / "winner.obj").read_bytes(), (wing / "replay.obj").read_bytes())
        replay = self.invoke(tool / "metallang", "synth", "replay",
                             ROOT / "examples/synthesis/replay.kn", cwd=self.base)
        self.assertTrue(replay.startswith(b"# -4.5 7.75\n# 2.0 3.0\ntable binary64 {"))
        source = self.base / "id.kn"
        source.write_text("fn main(x) = x\n")
        self.invoke(tool / "metallangfmt", "--check", source)
        for compiler, arch, machine in (("metallang", "x86_64", 62), ("metallang-cross", "aarch64", 183)):
            usage = subprocess.run([tool / compiler, "--help"], cwd=self.base, env=self.env,
                                   capture_output=True, timeout=5)
            lines = (usage.stdout + usage.stderr).splitlines()
            self.assertTrue(lines and all(line.startswith(b"metal ") for line in lines), lines)
            binary = self.base / arch
            self.invoke(tool / compiler, "build", source, "--no-solver", "--target", arch,
                        "--map", "-o", binary)
            image = binary.read_bytes()
            self.assertEqual(image[:4], b"\x7fELF")
            self.assertEqual(struct.unpack_from("<H", image, 18), (machine,))
            mapping = binary.with_suffix(".kmap")
            offset, line = struct.unpack_from("<QQ", mapping.read_bytes(), 48)
            self.assertEqual(line, 1)
            self.assertEqual(self.invoke(tool / "metallang-locate", source, mapping, binary, str(offset)),
                             os.fsencode(source) + b":1\n" + source.read_bytes())
        self.assertEqual(self.invoke(self.base / "x86_64", "-42"), b"-42\n")
        records = ROOT / "examples/records.kn"
        self.invoke(tool / "metallangfmt", "--check", records)
        for compiler, target in (("metallang","x86_64"), ("metallang-cross","aarch64")):
            self.invoke(tool / compiler, "build", records, "--io", "--no-solver", "--target",
                        target, "-o", self.base / ("sample-"+target))
        demo = self.base / "borrow.kn"
        src = "task {buf b[8]; proc main(){borrow var x=b {x[0]=5;} return 0;}}"
        demo.write_text(src)
        for compiler, target in (("metallang","x86_64"), ("metallang-cross","aarch64")):
            args = [tool / compiler, "check", demo, "--io", "--target", target]
            self.invoke(*args)
            demo.write_text(src.replace("var x", "x"))
            self.invoke(*args, error="E97")
            demo.write_text(src)

    def test_changed_sources_and_explicit_refresh(self):
        for file in ("src/lex.s", "src/induction.s", "src/naturals.s", "src/crc.inc", "src/task_borrow.s", "src/layout.s",
                     "src/task_opt.s", "src/task_repeat.s", "src/task_shift.s", "src/task_stream.s",
                     "src/task_vector.s", "src/task_power.s", "src/layout_native.s", "native/task/io-aarch64.s",
                     "native/net/transport-x86_64.s", "native/fmt/fmt.s", "native/locate/locate.s"):
            with self.subTest(file=file):
                path = self.tree / file
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                self.package(error="source digest mismatch")
                self.assertFalse(self.prefix.exists())
                self.assertEqual(sha256((self.tree / LOCK).read_bytes()).hexdigest(), self.digest)
                path.write_bytes(original)
        (self.tree / "src/lex.s").write_bytes((self.tree / "src/lex.s").read_bytes() + b"\n")
        self.package("lock", LOCK_SHA256=self.digest, error="cannot refresh a pinned external lock")
        self.package("lock")
        self.package("verify", LOCK_SHA256=self.digest, error="external lockfile digest mismatch")
        self.package("verify")

    def test_declarative_catalog_even_during_refresh(self):
        path = self.tree / MANIFEST
        original = path.read_bytes()
        for line in ("source ../src/private.s", "source $(shell touch ran)", "include hostile",
                     "source src/lex.s", "tool as 1.0"):
            with self.subTest(line=line):
                path.write_bytes(original + (line + "\n").encode())
                self.package("lock", error="manifest")
                self.assertFalse((self.tree / "ran").exists())
        path.write_bytes(original)
        extra = self.tree / "src/unknown.inc"
        extra.write_bytes(b"")
        self.package("lock", error="catalog differs")
        extra.unlink()
        lex = self.tree / "src/lex.s"
        lex.unlink()
        lex.symlink_to(ROOT / "src/lex.s")
        self.package("lock", error="invalid input src/lex.s")
        self.assertEqual(sha256((self.tree / LOCK).read_bytes()).hexdigest(), self.digest)

    def test_lock_anchor_and_input_list(self):
        lock = self.tree / LOCK
        lock.write_bytes(b"0" + lock.read_bytes()[1:] + b"\n")
        self.package(error="lockfile digest mismatch")
        updated = sha256(lock.read_bytes()).hexdigest()
        (self.tree / CHECKSUM).write_text(f"{updated}  {LOCK}\n")
        self.package(error="external lockfile digest mismatch", LOCK_SHA256=self.digest)
        self.package(error="source digest mismatch")
        self.assertFalse(self.prefix.exists())

    def test_generated_bytes_and_tool_minimum(self):
        objcopy = shlex.quote(shutil.which("objcopy"))
        self.wrapper("objcopy", f'{objcopy} "$@"\n'
                     'if test "$1" = -I; then printf X >> build/arm-templates.bin; fi')
        self.package(error="AArch64 template digest mismatch. Check Clang and objcopy versions")
        self.assertFalse(self.prefix.exists())
        self.wrapper("clang", "echo 'clang version 4.0.0'")
        self.package(error="need clang")
        self.assertFalse(self.prefix.exists())

    def test_prefix_refuses_merges_and_links(self):
        self.prefix.mkdir()
        sentinel = self.prefix / ".keep"
        sentinel.write_bytes(b"preserve")
        self.package(error="new or empty PREFIX")
        self.assertEqual(sentinel.read_bytes(), b"preserve")
        self.assertEqual(list(self.prefix.iterdir()), [sentinel])
        alias = self.base / "alias"
        alias.symlink_to(self.prefix)
        self.package(error="without symlinks", PREFIX=alias)
        self.package(error="absolute path", PREFIX="relative")
        self.package(error="non-root", PREFIX="/")

    def test_path_is_data(self):
        literal = self.base / "$(shell touch injected)"
        self.package(PREFIX=literal)
        self.assertFalse((self.tree / "injected").exists())
        self.check_receipt(literal)

    def test_offline_missing_or_corrupt_wheel(self):
        self.package(SOLVER=1, error="missing local")
        (self.cache / WHEEL).write_bytes(b"corrupt")
        self.package(SOLVER=1, error="wheel digest mismatch")
        self.package("fetch", error="wheel digest mismatch")
        self.assertEqual((self.cache / WHEEL).read_bytes(), b"corrupt")
        self.assertFalse(self.prefix.exists())

    @unittest.skipUnless((CACHE / WHEEL).is_file(), "run the explicit fetch for the optional solver")
    def test_verified_cached_solver(self):
        self.package("fetch", CACHE=CACHE)
        self.package(SOLVER=1, CACHE=CACHE)
        self.check_receipt(self.prefix)
        solver = self.prefix / "bin/.venv/bin/z3"
        self.assertEqual(sha256(solver.read_bytes()).hexdigest(), Z3_SHA)
        self.assertIn(b"Z3 version 5.5.0", self.invoke(solver, "-version"))
        app = self.base / "clamp"
        self.invoke(self.prefix / "bin/metallang", "build", ROOT / "examples/clamp.kn", "--strict",
                    "--laws", ROOT / "examples/laws.kn", "-o", app)
        self.assertEqual(self.invoke(app, "101"), b"100\n")
        if shutil.which("qemu-aarch64-static"):
            selection = self.base / "selection"
            self.invoke(self.prefix / "bin/metallang", "synth", "solve", ROOT / "examples/specs/clamp.kn",
                        "-o", selection)
            self.assertIn(b"clamp(", (selection / "winner.kn").read_bytes())
        examples = ROOT / "examples/synthesis"
        destination = self.base / "graph"
        self.invoke(self.prefix / "bin/metallang", "synth", "evolve", examples / "distance.train.kn",
                    "--spec", examples / "distance.spec.kn", "--sketch", examples / "evolve/distance.kn",
                    "--holdout", examples / "distance.test.kn", "-o", destination, cwd=self.base)
        self.assertEqual(self.invoke(destination / "winner", "7", "-6"), b"13\n")
        profile = self.base / "profile.kn"
        self.invoke(self.prefix / "bin/metallang", "synth", "profile", examples / "distance.train.kn",
                    "--budget", "100", "-o", profile, cwd=self.base)
        self.assertIn("table operations", profile.read_text())
        # The installed compiler may use only its own leased provider.
        from struct import pack
        subject = ROOT / "examples/clamp.kn"
        request = b"check\0" + os.fsencode(subject) + b"\0"
        reply = subprocess.run([self.prefix / "bin/metallang", "session"], env=self.env,
                               input=(pack("<I", len(request))+request)*2,
                               capture_output=True, timeout=15, check=True)
        self.assertEqual(reply.stderr, b"")
        self.assertEqual(reply.stdout.splitlines(), [
            b'{"status":0,"proof":"miss","queries":3}',
            b'{"status":0,"proof":"hit","queries":3}'])
        digit = ROOT / "examples/digit.kn"
        policy = self.base / "reviewed.json"
        for compiler, target in (("metallang", "x86_64"), ("metallang-cross", "aarch64")):
            tool = self.prefix / "bin" / compiler
            policy.write_bytes(self.invoke(tool, "assumptions", digit, "--target", target))
            self.invoke(tool, "build", digit, "--target", target, "--policy", policy, "-o", app)
            if target == "x86_64":
                self.assertEqual(self.invoke(app, "11"), b"9\n")
            policy.write_bytes(policy.read_bytes()[:-1])
            self.invoke(tool, "check", digit, "--target", target, "--policy", policy, error="E99")

    @unittest.skipUnless((CACHE / WHEEL).is_file(), "need the pinned wheel for local fetch replay")
    def test_fetch_never_publishes_bad_download(self):
        # Stand in for HTTPS with recorded wheel bytes or a truncated reply.
        # No test performs a real download.
        self.wrapper("curl", 'while test "$1" != --output; do shift; done\nprintf X > "$2"')
        self.package("fetch", error="wheel digest mismatch")
        self.assertEqual(list(self.cache.iterdir()), [])
        self.wrapper("curl", 'while test "$1" != --output; do shift; done\n'
                     f'cp -- {shlex.quote(str(CACHE / WHEEL))} "$2"')
        self.package("fetch")
        self.assertEqual(sha256((self.cache / WHEEL).read_bytes()).hexdigest(), WHEEL_SHA)


if __name__ == "__main__":
    unittest.main(verbosity=2)
