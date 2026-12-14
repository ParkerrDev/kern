"""Private compiler sessions. Exercise the real solver and isolated fault builds."""
from contextlib import contextmanager
import ctypes
import json
import os
from pathlib import Path
import re
import select
import shutil
import struct
import subprocess
import tempfile
import unittest

from evaluation.conformance.cache import frame
from recheck_proofs import image_symbols, load_region, run

ROOT = Path(__file__).resolve().parents[1]
IDENTITY = b"fn main(x) = x\nlaw same(x) = main(x) == x\n"


@contextmanager
def session(tool, wd):
    with subprocess.Popen([tool, "session"], cwd=wd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, bufsize=0) as proc:
        try:
            yield proc
            proc.stdin.close()
            if proc.wait(timeout=10) or proc.stdout.read() or proc.stderr.read():
                raise AssertionError("unexpected session exit or trailing output")
        finally:
            if proc.poll() is None:
                proc.kill()


def request(proc, *args, error=None):
    data = frame(*args)
    proc.stdin.write(data[:2])
    proc.stdin.write(data[2:])
    if not select.select([proc.stdout], [], [], 10)[0]:
        raise AssertionError("missing session reply")
    reply = json.loads(proc.stdout.readline())
    if error:
        if reply != {"status": 1, "proof": "rejected", "queries": 0}:
            raise AssertionError(reply)
        if not select.select([proc.stderr], [], [], 1)[0]:
            raise AssertionError("missing diagnostic")
        row = json.loads(proc.stderr.readline())
        if (row["level"], row["code"]) != ("error", error):
            raise AssertionError(row)
    elif reply["status"] != 0:
        raise AssertionError((args, reply))
    return reply["proof"]


class Session(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.src = self.work/"subject.kn"
        self.src.write_bytes(IDENTITY)
        self.laws = self.work/"contract.kn"
        self.output = self.work/"program"
        self.tool = self.work/"kern-cross"
        shutil.copy2(ROOT/"kern-cross", self.tool)
        self.solver = self.work/".venv/bin/z3"
        self.solver.parent.mkdir(parents=True)
        shutil.copy2(ROOT/".venv/bin/z3", self.solver)
        self.check = ("check", self.src.name)
        self.build = ("build", self.src.name, "-o", self.output.name)

    def watch(self):
        # On Linux, executing the real ELF provider opens its private inode.
        # Watch an isolated copy and drain after each completed request.
        libc = ctypes.CDLL(None)
        fd = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
        self.assertGreaterEqual(fd, 0)
        self.addCleanup(os.close, fd)
        self.assertGreater(libc.inotify_add_watch(fd, os.fsencode(self.solver), 32), 0)

        def opened():
            try:
                events = os.read(fd, 65536)
            except BlockingIOError:
                return False
            for _, flags, _, size in struct.iter_unpack("<iIII", events):
                self.assertEqual((flags, size), (32, 0))
            return bool(events)
        return opened

    def test_session_cannot_publish_modules(self):
        self.laws.write_text("spec(x)=out==x")
        flags = ("--spec", self.laws.name)
        with session(self.tool, self.work) as p:
            self.assertEqual(request(p, *self.build, *flags), "miss")
            image = self.output.read_bytes()
            request(p, *self.build, *flags, "--module", error="E51")
            self.assertEqual(self.output.read_bytes(), image)
            self.assertFalse(self.output.with_name("program.kern-tmp").exists())

    def test_task_profile_is_part_of_session_identity(self):
        self.src.write_text("fn id(x)=x\nlaw same(x)=id(x)==x\n"
                            "task { proc main(){ return id(0); } }\n")
        with session(self.tool, self.work) as p:
            for flags, expected in (([], "miss"), ([], "hit"), (["--opt"], "miss"),
                                    (["--opt"], "hit"), ([], "miss")):
                self.assertEqual(request(p, *self.build, "--io", *flags), expected)

    def test_provider_activity_and_publication(self):
        opened = self.watch()
        for _ in range(2):
            with session(self.tool, self.work) as p:
                self.assertEqual(request(p, *self.check), "miss")
                opened()  # includes the initial descriptor open
                self.assertEqual(request(p, *self.build, "--map"), "hit")
                self.assertFalse(opened())
                original = self.output.read_bytes()
                self.assertEqual(subprocess.check_output([self.output, "-9"]), b"-9\n")
                self.assertTrue(self.output.with_suffix(".kmap").is_file())
                # An edited subject with exactly the same proof script must miss.
                self.src.write_bytes(IDENTITY+b"# source change\n")
                self.assertEqual(request(p, *self.check), "miss")
                self.assertTrue(opened())
                self.assertEqual(request(p, *self.build), "hit")
                self.assertFalse(opened())
                self.assertEqual(self.output.read_bytes(), original)
                self.src.write_bytes(IDENTITY.replace(b"==", b"!="))
                request(p, *self.build, error="E34")
                self.assertTrue(opened())
                self.assertEqual(self.output.read_bytes(), original)
                self.src.write_bytes(IDENTITY)
                self.assertEqual(request(p, *self.check), "miss")
                self.assertTrue(opened())
                request(p, *self.build, "--no-solver", error="E47")
                self.assertFalse(opened())
                self.assertEqual(request(p, *self.check), "miss")
                self.assertTrue(opened())
                request(p, "build", self.src.name, "-o", "absent/program", error="E06")
                self.assertEqual(request(p, *self.check), "miss")
                self.assertTrue(opened())

    def test_target_external_contract_and_strictness(self):
        self.src.write_text("fn main(x)=x\n")
        self.laws.write_text("law identity(x)=main(x)==x\n")
        args = (*self.check, "--laws", self.laws.name)
        with session(self.tool, self.work) as p:
            for options in ((), ("--strict",), ("--strict", "--target", "aarch64"), ()):
                self.assertEqual(request(p, *args, *options), "miss")
                self.assertEqual(request(p, *args, *options), "hit")
            self.laws.write_text("law identity(x)=main(x)==x\n# changed\n")
            self.assertEqual(request(p, *args), "miss")
            self.laws.write_text("law identity(x)=main(x)!=x\n")
            request(p, *args, error="E34")
            self.laws.write_text("law weak(x)=main(x)==main(x)\n")
            self.assertEqual(request(p, *args), "miss")
            request(p, *args, "--strict", error="E52")
            self.assertEqual(request(p, *self.check), "none")

    def test_wasm_exports_checked_again_on_proof_hit(self):
        self.src.write_text("fn one(x) = x fn two(x) = x fn narrow(x:u8) = x law same(x) = one(x) == x")
        args = (*self.build, "--target", "wasm32", "--export")
        with session(self.tool, self.work) as p:
            self.assertEqual(request(p, *args, "one"), "miss")
            first = self.output.read_bytes()
            self.assertEqual(request(p, *args, "two"), "hit")
            second = self.output.read_bytes()
            self.assertNotEqual(first, second)
            request(p, *args, "narrow", error="E24")
            self.assertEqual(self.output.read_bytes(), second)

    def test_target_and_solver_transitions(self):
        # Keep the source and solver queries identical through every change.
        # The first request must run the solver. Only its repeat can reuse it.
        web = ("--target", "wasm32")
        profiles = ((), web, (*web, "--batch"), (*web, "--batch", "--simd"),
                    (*web, "--batch", "--relaxed-simd"), (*web, "--batch", "--simd"),
                    (*web, "--batch"), web, (), ("--order",), (), ("--target", "aarch64"))
        opened = self.watch()
        with session(self.tool, self.work) as p:
            for options in profiles:
                with self.subTest(options=options):
                    self.assertEqual(request(p, *self.check, *options), "miss")
                    self.assertTrue(opened())
                    self.assertEqual(request(p, *self.build, *options), "hit")
                    self.assertFalse(opened())
                    image = self.output.read_bytes()
                    if "wasm32" in options:
                        self.assertEqual(image[:8], b"\0asm\1\0\0\0")
                    else:
                        self.assertEqual(image[:4], b"\x7fELF")
                        machine, = struct.unpack_from("<H", image, 18)
                        self.assertEqual(machine, 183 if "aarch64" in options else 62)

    def test_changed_assumptions_and_review(self):
        data = (ROOT/"examples/digit.kn").read_bytes()
        self.src.write_bytes(data)
        policy = self.work/"reviewed.json"
        args = (*self.check, "--policy", policy.name)
        def review():
            policy.write_bytes(subprocess.check_output([self.tool, "assumptions", self.src]))
        review()
        with session(self.tool, self.work) as p:
            self.assertEqual(request(p, *args), "miss")
            self.assertEqual(request(p, *args), "hit")
            policy.write_bytes(policy.read_bytes()[:-1])
            request(p, *args, error="E99")
            review()
            self.assertEqual(request(p, *args), "miss")
            self.src.write_bytes(data.replace(b"nonnegative(x) = x >= 0", b"nonnegative(x) = x > 0"))
            request(p, *args, error="E99")
            review()
            self.assertEqual(request(p, *args), "miss")
            self.assertEqual(request(p, *args), "hit")
            request(p, *self.check, error="E99")

    def test_provider_identity(self):
        # Even an equal-content replacement at the original name forces
        # a new session. A script wrapper can verify but cannot prime a slot.
        with session(self.tool, self.work) as p:
            self.assertEqual(request(p, *self.check), "miss")
            request(p, *self.build[:3], str(self.solver), error="E07")
            self.assertEqual(request(p, *self.check), "miss")
            replacement = self.work/"new"
            shutil.copy2(self.solver, replacement)
            os.replace(replacement, self.solver)
            request(p, *self.check, error="E40")
        with session(self.tool, self.work) as p:
            self.assertEqual(request(p, *self.check), "miss")
        self.solver.rename(self.solver.with_name("real"))
        self.solver.write_text('#!/bin/sh\nexec "${0%/*}/real" "$@"\n')
        self.solver.chmod(0o700)
        with session(self.tool, self.work) as p:
            for _ in range(2):
                self.assertEqual(request(p, *self.check), "fresh")

    def test_protocol(self):
        with session(self.tool, self.work) as p:
            for cmd in ("session", "symbols", "smt", "assumptions", "audit", "other"):
                request(p, cmd, self.src.name, error="E00")
            request(p, "check", error="E00")
            request(p, *self.check, *(["--json"]*63), error="E00")
            self.assertEqual(request(p, *self.check, *(["--json"]*62)), "miss")
            self.src.rename(self.work/"odd\n name.kn")
            self.assertEqual(request(p, "check", "odd\n name.kn"), "hit")
        for malformed in (b"\0", bytes(4), struct.pack("<I", 65537), frame("check", "foo")[:-1],
                          struct.pack("<I", 1)+b"A"):
            result = subprocess.run([self.tool, "session"], input=malformed, capture_output=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout), (1, b""))
            self.assertEqual(json.loads(result.stderr)["code"], "E00")

    def test_profile_in_both_compilers(self):
        # A field count alone misses substitutions such as recording the
        # file permission twice and losing the process permission.
        effects = ("allow_parallel", "allow_raw", "allow_io", "allow_net",
                   "allow_workers", "allow_spawn", "allow_files")
        fields = ("arm_target", "wasm_target", "w_batch", "w_simd", "w_relaxed", "strict_mode",
                  *effects, "no_solver", "order_enabled", "t_opt", "nqueries")
        for program in ("kern", "kern-cross"):
            with self.subTest(program=program):
                binary = ROOT/program
                symbols = image_symbols(binary)
                self.assertCountEqual(effects, [k for k in symbols if k.startswith("allow_")])
                size = symbols["session_verify"] - symbols["session_context"]
                _, code = load_region(binary, ("session_context",), size)
                # setne al and stosq record the policy bit. Each subsequent
                # pair loads a named 64-bit word and writes it to the key.
                block = bytes.fromhex("0f95c0 48ab")
                for key in fields:
                    block += bytes.fromhex("488b0425") + struct.pack("<I", symbols[key]) + b"\x48\xab"
                self.assertEqual(code.count(block), 1)
                self.assertEqual(symbols["KEY_FLAGS"], 1 + len(fields))

    def test_model(self):
        lean = Path(shutil.which("lean")).resolve()
        def replay(name):
            log = run(self.work, lean, "-j1", "-t0", "-DmaxRecDepth=4096", "-DwarningAsError=true", "-o",
                      name+".olean", name+".lean").stdout.decode()
            check = run(self.work, lean.with_name("leanchecker"), "-v", name)
            self.assertIn(b"replaying " + name.encode(), check.stdout + check.stderr)
            return log
        shutil.copy2(ROOT/"proofs/Recheck.lean", self.work)
        replay("Recheck")
        expected = {"": "cut unchunk one_bad_copy preserved failure_clears identical",
                    "propext": "injective invalidation provenance cannot_relabel",
                    "propext, Quot.sound": "transcript"}
        model = (ROOT/"proofs/Session.lean").read_text()
        names = {n: group for group, ns in expected.items() for n in ns.split()}
        self.assertCountEqual(re.findall(r"^theorem (\w+)", model, re.M), names.keys())
        claims = [f"#print axioms Session.{n}" for n in names]
        wrong = ["import Session"]
        symbols = ("session_verify", "nqueries", "session_page", "session_solver",
                   "verify", "session_provider", "session_context", "session_key")
        for program in ("kern", "kern-cross"):
            layout = image_symbols(ROOT/program)
            self.assertEqual(layout["KEY_HEADER"], 8*(layout["KEY_FLAGS"]+2))
            self.assertEqual(layout["KEY_MAX"], layout["SOURCE_KEY"] + layout["SCRIPT_LIMIT"]
                             + 32*layout["Q_LIMIT"] + layout["KEY_HEADER"])
            claims.append(f"example : Session.flagCount = {layout['KEY_FLAGS']} := by rfl")
            region, data = load_region(ROOT/program, symbols, 268)
            address = ", ".join(map(str, region["symbols"].values()))
            lhs = f"Session.routine ⟨{address}⟩"
            claims.append(f"example : {lhs} = {list(data)} := by rfl")
            # A shifted guard, shortened comparison, omitted recheck or
            # changed publication cannot satisfy the byte equality.
            for at in (62, 81, 93, 111, 133, 170, 198, 219, 232):
                changed = bytearray(data)
                changed[at] ^= 1
                wrong.append(f"example : {lhs} = {list(changed)} := by rfl")
        (self.work/"Session.lean").write_text(model+"\n"+"\n".join(claims)+"\n")
        log = replay("Session")
        (self.work/"Changed.lean").write_text("\n".join(wrong)+"\n")
        result = run(self.work, lean, "-j1", "-t0", "-DmaxRecDepth=4096", "Changed.lean", status=1)
        errors = (result.stdout+result.stderr).decode()
        lines = re.findall(r"Changed.lean:(\d+):\d+: error: (.*)", errors)
        self.assertEqual([int(n) for n, _ in lines], list(range(2, 20)))
        self.assertTrue(all("rfl" in reason for _, reason in lines), lines[:2])
        for name, group in names.items():
            suffix = f"depends on axioms: [{group}]" if group else "does not depend on any axioms"
            self.assertIn(f"'Session.{name}' {suffix}", log.splitlines())

    def test_faults(self):
        # Isolated build-time substitutions only. Each one damages the
        # retained batch after verification and before the second lookup.
        original = (ROOT/"src/session.s").read_text()
        marker = "    mov qword ptr [rbx+C_RESULT],2\n"
        self.assertEqual(original.count(marker), 1)
        folder = self.work/"src"
        folder.mkdir()
        opened = self.watch()
        for slot in ("C_LENGTH", "C_INVERSE", "C_FIRST", "C_FIRST+8", "C_SECOND+8",
                     "C_FIRST+r13-1", "C_SECOND+r13-1"):
            with self.subTest(slot=slot):
                fault = f"    xor byte ptr [rbx+{slot}],1\n"
                (folder/"session.s").write_text(original.replace(marker, fault+marker))
                run(self.work, "as", "--64", "-I", ROOT, ROOT/"src/kern.s", "-o", "worker.o")
                run(self.work, "ld", "-z", "noexecstack", "worker.o", "-o", "worker")
                with session(self.work/"worker", self.work) as p:
                    self.assertEqual(request(p, *self.check), "miss")
                    opened()
                    self.assertEqual(request(p, *self.check), "miss")
                    self.assertTrue(opened())


if __name__ == "__main__":
    unittest.main()
