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
def session(tool, wd, *flags):
    with subprocess.Popen([tool, "session", *flags], cwd=wd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, bufsize=0) as proc:
        try:
            yield proc
            proc.stdin.close()
            if proc.wait(timeout=10) or proc.stdout.read() or proc.stderr.read():
                raise AssertionError("unexpected session exit or trailing output")
        finally:
            if proc.poll() is None:
                proc.kill()


def request(proc, *args, error=None, detail=False):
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
    return reply if detail else reply["proof"]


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

    def test_strict_premise_edits(self):
        self.src.write_text("fn main(x)=x")
        for target in ("x86_64", "aarch64", "wasm32"):
            args = (*self.build, "--strict", "--laws", self.laws.name, "--target", target)
            with self.subTest(target=target), session(self.tool, self.work, "--incremental") as p:
                self.laws.write_text("law positive(x) req x>0 = main(x)>0")
                request(p, *args)
                image = self.output.read_bytes()
                for premise in ("main(x)>0", "main(x)>=1", "x>0 && main(x)==x"):
                    self.laws.write_text(f"law positive(x) req {premise} = main(x)>0")
                    request(p, *args, error="E52")
                    self.assertEqual(self.output.read_bytes(), image)
                    self.laws.write_text("law positive(x) req main(x)>0 = main(x)==x")
                    request(p, *args)
                    self.assertEqual(self.output.read_bytes(), image)

    def test_strict_helper_edits(self):
        safe = "fn main(x)=x fn middle(x)=x def reference(x)=middle(x)"
        self.laws.write_text("law same(x)=main(x)==reference(x)")
        for target in ("x86_64", "aarch64", "wasm32"):
            args = (*self.build, "--laws", self.laws.name, "--target", target)
            for mode in ((), ("--incremental",)):
                with self.subTest(target=target, mode=mode), session(self.tool, self.work, *mode) as p:
                    self.src.write_text(safe)
                    request(p, *args, "--strict")
                    image = self.output.read_bytes()
                    self.src.write_text(safe.replace("middle(x)=x", "middle(x)=main(x)"))
                    request(p, *args, "--strict", error="E52")
                    self.assertEqual(self.output.read_bytes(), image)
                    request(p, *args)
                    request(p, *args, "--strict", error="E52")
                    self.src.write_text(safe)
                    request(p, *args, "--strict")
                    self.assertEqual(self.output.read_bytes(), image)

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
        profiles = ((), web, (*web, "--batch"), (*web, "--batch", "--preserve-input"),
                    (*web, "--batch"), (*web, "--batch", "--simd"),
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

    def increment(self, p, args, status, total, reused):
        self.assertEqual(request(p, *args, detail=True),
                         dict(status=0, proof=status, queries=total, reused=reused))

    def test_incremental_selection_divisors(self):
        safe = ("fn d(x)=if x!=0 && x!=-1 {median(-2,x,2)} else {2} "
                "fn main(x)=-9223372036854775808/d(x)")
        for target in ("x86_64", "aarch64", "wasm32"):
            args = (*self.build, "--target", target)
            with self.subTest(target=target), session(self.tool, self.work, "--incremental") as p:
                self.src.write_text(safe)
                request(p, *args)
                image = self.output.read_bytes()
                for edit, error in [("0,x,2", "E31"), ("-2,x,-1", "E30")]:
                    self.src.write_text(safe.replace("-2,x,2", edit))
                    request(p, *args, error=error)
                    self.assertEqual(self.output.read_bytes(), image)
                    self.src.write_text(safe)
                    request(p, *args)
                    self.assertEqual(self.output.read_bytes(), image)

    def test_incremental_call_domains(self):
        safe = "fn f(a:u8,b:i32)=a+b fn main(x)=f(bit(x,255),-2147483648)"
        for target in ("x86_64", "aarch64", "wasm32"):
            args = (*self.build, "--target", target)
            with self.subTest(target=target), session(self.tool, self.work, "--incremental") as p:
                self.src.write_text(safe)
                request(p, *args)
                image = self.output.read_bytes()
                for old, new in [("255", "511"), ("2147483648", "2147483649"),
                                 ("i32", "u8"), ("=a+b", " req a>0=a+b")]:
                    self.src.write_text(safe.replace(old, new))
                    request(p, *args, error="E32")
                    self.assertEqual(self.output.read_bytes(), image)
                    self.src.write_text(safe)
                    request(p, *args)
                    self.assertEqual(self.output.read_bytes(), image)

    def test_incremental_fold_domains(self):
        safe = ("fn f(n) req 0<=n<=4 ens out==n = fold i in n,s=0 inv s==i "
                "{s+1} fn main(x)=f(bit(x,3))")
        for target in ("x86_64", "aarch64", "wasm32"):
            args = (*self.build, "--target", target)
            with self.subTest(target=target), session(self.tool, self.work, "--incremental") as p:
                self.src.write_text(safe)
                request(p, *args)
                image = self.output.read_bytes()
                for old, new, error in [("0<=n", "-1<=n", "E41"), ("s==i", "i>=0", "E30"),
                                        ("s+1", "s+2", "E43"), ("bit(x,3)", "bit(x,7)", "E32")]:
                    self.src.write_text(safe.replace(old, new))
                    request(p, *args, error=error)
                    self.assertEqual(self.output.read_bytes(), image)
                    self.src.write_text(safe)
                    request(p, *args)
                    self.assertEqual(self.output.read_bytes(), image)

    def test_incremental_requirement_guard(self):
        for target in ("x86_64", "aarch64", "wasm32"):
            args = (*self.build, "--target", target)
            with self.subTest(target=target), session(self.tool, self.work, "--incremental") as p:
                source = "fn f(x) req x<9223372036854775807 = x+1 fn main()=f(1)"
                self.src.write_text(source)
                request(p, *args)
                safe = self.output.read_bytes()
                for edit, error in [("x<=9223372036854775807", "E30"), ("x<1", "E32")]:
                    self.src.write_text(source.replace("x<9223372036854775807", edit))
                    request(p, *args, error=error)
                    self.assertEqual(self.output.read_bytes(), safe)
                self.src.write_text(source)
                request(p, *args)
                self.assertEqual(self.output.read_bytes(), safe)

    def test_incremental_difference_guard(self):
        for target in ("x86_64", "aarch64", "wasm32"):
            args = (*self.build, "--target", target)
            with self.subTest(target=target), session(self.tool, self.work, "--incremental") as p:
                source = ("fn main(x,y)=if x<=0 && y<=0 && y>=-9223372036854775808-x "
                          "{y+x} else {0}")
                self.src.write_text(source)
                self.assertEqual(request(p, *args, "--no-solver"), "none")
                safe = self.output.read_bytes()
                self.src.write_text(source.replace("y>=", "y<="))
                request(p, *args, "--no-solver", error="E47")
                request(p, *args, error="E30")
                self.assertEqual(self.output.read_bytes(), safe)
                self.src.write_text(source)
                self.assertEqual(request(p, *args, "--no-solver"), "none")
                self.assertEqual(self.output.read_bytes(), safe)

    def test_incremental_blocks(self):
        for target in ("x86_64", "aarch64", "wasm32"):
            args = (*self.build, "--target", target)
            with self.subTest(target=target), session(self.tool, self.work, "--incremental") as p:
                def edit(row):
                    words = ["2"]*96
                    words[47] = row
                    self.src.write_text("list v{" + " ".join(words) + "} "
                                        "fn a(i)=v[clamp(i,0,80)] fn b(i)=v[clamp(i,0,81)] "
                                        "fn c(i)=v[clamp(i,0,95)] "
                                        "fn main(i)=-9223372036854775808/v[clamp(i,1,94)]")
                edit("3")
                self.assertEqual(request(p, *args, "--no-solver"), "none")
                safe = self.output.read_bytes()
                for row, code in [("0", "E31"), ("-1", "E30")]:
                    edit(row)
                    request(p, *args, "--no-solver", error="E47")
                    request(p, *args, error=code)
                    self.assertEqual(self.output.read_bytes(), safe)
                edit("4")
                self.assertEqual(request(p, *args, "--no-solver"), "none")
                self.assertNotEqual(self.output.read_bytes(), safe)

    def test_incremental_list_bounds(self):
        for target in ("x86_64", "aarch64", "wasm32"):
            args = (*self.build, "--target", target)
            with self.subTest(target=target), session(self.tool, self.work, "--incremental") as p:
                def edit(row):
                    self.src.write_text("list v{0 -2 "+row+" 0} "
                                        "fn main(i)=-9223372036854775808/v[clamp(i,1,2)]")
                edit("3")
                self.assertEqual(request(p, *args, "--no-solver"), "none")
                safe = self.output.read_bytes()
                for row, code in [("0", "E31"), ("-1", "E30")]:
                    edit(row)
                    request(p, *args, "--no-solver", error="E47")
                    request(p, *args, error=code)
                    self.assertEqual(self.output.read_bytes(), safe)
                edit("4")
                self.assertEqual(request(p, *args, "--no-solver"), "none")
                self.assertNotEqual(self.output.read_bytes(), safe)

    def test_incremental_call_ranges(self):
        for target in ("x86_64", "aarch64", "wasm32"):
            args = (*self.build, "--target", target)
            with self.subTest(target=target), session(self.tool, self.work, "--incremental") as p:
                def edit(body):
                    self.src.write_text(f"fn slot(x)={body} fn relay(x)=slot(x) "
                                        "fn main(i)={let a=[2,4,8]; a[relay(i)]}")
                edit("clamp(x,0,2)")
                self.assertEqual(request(p, *args, "--no-solver"), "none")
                safe = self.output.read_bytes()
                for body in ("clamp(x,0,3)", "x", "clamp(x,-1,2)"):
                    edit(body)
                    request(p, *args, "--no-solver", error="E47")
                    request(p, *args, error="E20")
                    self.assertEqual(self.output.read_bytes(), safe)
                edit("clamp(x,1,2)")
                self.assertEqual(request(p, *args, "--no-solver"), "none")
                self.assertNotEqual(self.output.read_bytes(), safe)

    def test_incremental_guarded_index(self):
        for target in ("x86_64", "aarch64", "wasm32"):
            args = (*self.build, "--target", target)
            with self.subTest(target=target), session(self.tool, self.work, "--incremental") as p:
                def edit(guard):
                    self.src.write_text("fn main(i)={let a=[2,4,8]; if "+guard+" {a[i]} else {0}}")
                edit("0<=i<3")
                self.assertEqual(request(p, *args, "--no-solver"), "none")
                safe = self.output.read_bytes()
                for guard in ("0<=i<=3", "-1<=i<3", "0<=i || i<3"):
                    edit(guard)
                    request(p, *args, "--no-solver", error="E47")
                    request(p, *args, error="E20")
                    self.assertEqual(self.output.read_bytes(), safe)
                edit("0<=i && i<2")
                self.assertEqual(request(p, *args, "--no-solver"), "none")
                self.assertNotEqual(self.output.read_bytes(), safe)

    def test_incremental_short_circuit(self):
        for target in ("x86_64", "aarch64", "wasm32"):
            args = (*self.build, "--target", target)
            with self.subTest(target=target), session(self.tool, self.work, "--incremental") as p:
                for good, bad in (("x>0 && 10/x>1", "x>=0 && 10/x>1"),
                                  ("x<=0 || 10/x>1", "x<0 || 10/x>1"),
                                  ("0<x<10/x", "0<=x<10/x")):
                    self.src.write_text(f"fn main(x)=int({good})")
                    self.assertEqual(request(p, *args, "--no-solver"), "none")
                    safe = self.output.read_bytes()
                    self.src.write_text(f"fn main(x)=int({bad})")
                    request(p, *args, "--no-solver", error="E47")
                    request(p, *args, error="E31")
                    self.assertEqual(self.output.read_bytes(), safe)

    def test_incremental_excluded_divisors(self):
        for target in ("x86_64", "aarch64", "wasm32"):
            args = (*self.build, "--target", target)
            with self.subTest(target=target), session(self.tool, self.work, "--incremental") as p:
                for op in ("/", "%"):
                    def edit(guard):
                        self.src.write_text(f"fn main(x,d)=if {guard} {{x{op}d}} else {{0}}")
                    edit("d!=0 && d!=-1")
                    self.assertEqual(request(p, *args, "--no-solver"), "none")
                    safe = self.output.read_bytes()
                    for change, code in (("d!=-1", "E31"), ("d!=0", "E30"), ("d!=0 && d!=-2", "E30")):
                        edit(change)
                        request(p, *args, "--no-solver", error="E47")
                        request(p, *args, error=code)
                        self.assertEqual(self.output.read_bytes(), safe)
                    edit("!(d==0 || d==-1)")
                    self.assertEqual(request(p, *args, "--no-solver"), "none")

    def test_incremental_divisor_edits(self):
        # A one-byte range edit introduces a trap. A rejected build must
        # leave the preceding image intact, even after a solver-free check.
        for target in ("x86_64", "aarch64", "wasm32"):
            args = (*self.build, "--target", target)
            with self.subTest(target=target), session(self.tool, self.work, "--incremental") as p:
                for op in ("/", "%"):
                    self.src.write_text(f"fn main(x,y)=x{op}clamp(y,-257,-2)+1")
                    self.assertEqual(request(p, *args, "--no-solver"), "none")
                    good = self.output.read_bytes()
                    for high, code in ((-1, "E30"), (0, "E31")):
                        self.src.write_text(f"fn main(x,y)=x{op}clamp(y,-257,{high})+1")
                        request(p, *args, "--no-solver", error="E47")
                        request(p, *args, error=code)
                        self.assertEqual(self.output.read_bytes(), good)
                    self.src.write_text(f"fn main(x,y)=x{op}clamp(y,-257,-3)+1")
                    self.assertEqual(request(p, *args, "--no-solver"), "none")
                    self.assertNotEqual(self.output.read_bytes(), good)

    def test_incremental_scaled_remainder(self):
        limit = 2**63 - 1
        for target in ("x86_64", "aarch64", "wasm32"):
            args = (*self.build, "--target", target)
            with self.subTest(target=target), session(self.tool, self.work, "--incremental") as p:
                for factor in (2, -2, 3):
                    peak = abs(factor)*17226
                    offset = limit-peak if factor > 0 else -limit-1+peak
                    def edit(k):
                        self.src.write_text(f"fn main(d)=51684%clamp(d,16972,17484)*({k}){offset:+}")
                    edit(factor)
                    self.assertEqual(request(p, *args, "--no-solver"), "none")
                    good = self.output.read_bytes()
                    edit(2*factor)
                    request(p, *args, "--no-solver", error="E47")
                    request(p, *args, error="E30")
                    self.assertEqual(self.output.read_bytes(), good)
                    edit(factor)
                    self.assertEqual(request(p, *args, "--no-solver"), "none")
                    self.assertEqual(self.output.read_bytes(), good)

    def test_incremental_variable_factors(self):
        for target in ("x86_64", "aarch64", "wasm32"):
            args = (*self.build, "--target", target)
            with self.subTest(target=target), session(self.tool, self.work, "--incremental") as p:
                for offset in (2**63-1-17226*8, -2**63+17226*8):
                    # Either sign can set the limiting endpoint of a product.
                    def edit(n):
                        self.src.write_text(f"fn main(d,x,y)=51684%clamp(d,16972,17484)"
                                            f"*clamp(x,-2,2)*clamp(y,-{n},3){offset:+}")
                    edit(4)
                    self.assertEqual(request(p, *args, "--no-solver"), "none")
                    good = self.output.read_bytes()
                    edit(5)
                    request(p, *args, "--no-solver", error="E47")
                    request(p, *args, error="E30")
                    self.assertEqual(self.output.read_bytes(), good)
                    edit(3)
                    self.assertEqual(request(p, *args, "--no-solver"), "none")
                    self.assertNotEqual(self.output.read_bytes(), good)

    def test_incremental_laws(self):
        head = "fn main(x)=x\n"
        a = "law ge(x) req x>=0 = main(x)>=0\n"
        b = "law echo(x)=main(x)==x\n"
        c = "law mirror(x)=main(x)>=x\n"
        opened = self.watch()
        for target in ("x86_64", "aarch64", "wasm32"):
            check = (*self.check, "--target", target)
            build = (*self.build, "--target", target)
            with self.subTest(target=target), session(self.tool, self.work, "--incremental") as p:
                self.src.write_text(head+a+b+c)
                self.increment(p, check, "miss", 7, 0)
                opened()
                self.src.write_text("# line offset\n"+head+a+b+c)
                self.increment(p, build, "hit", 7, 7)
                self.assertFalse(opened())
                image = self.output.read_bytes()
                self.src.write_text(head+a+b.replace("==x", ">=x+0")+c)
                self.increment(p, build, "partial", 7, 5)
                self.assertTrue(opened())
                self.assertEqual(self.output.read_bytes(), image)
                # A different query count in one scope leaves later laws reusable.
                self.src.write_text(head+a.replace(" req x>=0", "").replace(">=0", ">=x")+b+c)
                self.increment(p, check, "partial", 6, 2)
                self.src.write_text(head+a+b+c)
                self.increment(p, check, "partial", 7, 4)
                self.src.write_text(head+a+b.replace("==", "!=")+c)
                request(p, *build, error="E34")
                self.assertEqual(self.output.read_bytes(), image)
                self.src.write_text(head+a+b+c)
                self.increment(p, check, "miss", 7, 0)
                self.src.write_text(head+a+b+c.replace(">=x", ">x"))
                request(p, *build, error="E34")

    def test_incremental_dependencies(self):
        with session(self.tool, self.work, "--incremental") as p:
            for expr, outcome in (("x", "miss"), ("x", "hit"), ("min(x,x)", "miss")):
                self.src.write_bytes(IDENTITY.replace(b" = x\n", b" = "+expr.encode()+b"\n"))
                self.increment(p, self.check, outcome, 2, 2 if outcome=="hit" else 0)
            self.src.write_bytes(IDENTITY.replace(b" = x\n", b" = min(x,0)\n"))
            request(p, *self.build, error="E34")
            self.src.write_bytes(IDENTITY)
            self.increment(p, self.check, "miss", 2, 0)
            arm = (*self.check, "--target", "aarch64")
            self.increment(p, arm, "miss", 2, 0)
            self.increment(p, arm, "hit", 2, 2)
            request(p, *arm, "--no-solver", error="E47")
            self.increment(p, arm, "miss", 2, 0)
            request(p, "build", self.src.name, "-o", "absent/program", error="E06")
            self.increment(p, self.check, "miss", 2, 0)
            self.src.write_text("fn main(x)=x\n")
            spec = (*self.check, "--spec", self.laws.name)
            self.laws.write_text("spec(x)=out==x")
            self.increment(p, spec, "miss", 3, 0)
            self.increment(p, spec, "hit", 3, 3)
            self.laws.write_text("spec(x)=out==x || x==0")
            request(p, *spec, error="E69")
            strict = (*self.check, "--strict", "--laws", self.laws.name)
            self.laws.write_text("law a(x)=main(x)==x\nlaw b(x)=main(x)<=x\n")
            self.increment(p, strict, "miss", 6, 0)
            self.laws.write_text("law a(x)=main(x)==x\nlaw b(x)=main(x)>=x\n")
            self.increment(p, strict, "partial", 6, 3)
            self.laws.write_text("law a(x)=main(x)==x\nlaw b(x)=main(x)==main(x)\n")
            request(p, *strict, error="E52")

    def test_incremental_provider(self):
        with session(self.tool, self.work, "--incremental") as p:
            self.increment(p, self.check, "miss", 2, 0)
            replacement = self.work/"copy"
            shutil.copy2(self.solver, replacement)
            os.replace(replacement, self.solver)
            request(p, *self.check, error="E40")
        self.solver.rename(self.solver.with_name("real"))
        self.solver.write_text('#!/bin/sh\nexec .venv/bin/real "$@"\n')
        self.solver.chmod(0o700)
        with session(self.tool, self.work, "--incremental") as p:
            for _ in range(2):
                self.increment(p, self.check, "fresh", 2, 0)

    def witness(self, name, marker, replacement):
        original = (ROOT/"src"/name).read_text()
        self.assertEqual(original.count(marker), 1)
        folder = self.work/"src"
        folder.mkdir(exist_ok=True)
        (folder/name).write_text(original.replace(marker, replacement))
        run(self.work, "as", "--64", "-I", ROOT, ROOT/"src/kern.s", "-o", "worker.o")
        run(self.work, "ld", "-z", "noexecstack", "worker.o", "-o", "worker")
        return self.work/"worker"

    def traced_compiler(self):
        marker = "solve:\n    save\n"
        return self.witness("verify.s", marker, marker + """    mov edi,2
    mov esi,offset script
    mov rdx,[script_end]
    sub rdx,rsi
    call write_all
""")

    def test_incremental_solver_input(self):
        # Record actual solver requests on stderr in an isolated build.
        tool = self.traced_compiler()
        head = "fn main(x)=x\n"
        laws = ["law start(x)=main(x)>=x\n", "law mid(x)=main(x)==x\n", "law last(x)=main(x)<=x\n"]
        self.src.write_text(head+"".join(laws))
        self.laws.write_text(head+laws[0]+laws[1].replace("==x","==x+0")+laws[2])
        def script(path):
            return subprocess.check_output([self.tool, "smt", path], timeout=5)
        def squash(data):
            return b" ".join(data.split())
        inputs = frame(*self.check)+frame("check", self.laws.name)*2
        result = subprocess.run([tool, "session", "--incremental"], cwd=self.work,
                                input=inputs, capture_output=True, check=True, timeout=10)
        self.assertEqual([json.loads(line)["reused"] for line in result.stdout.splitlines()], [0,4,6])
        self.laws.write_text(head+laws[1].replace("==x","==x+0"))
        self.assertEqual(squash(result.stderr), squash(script(self.src)+script(self.laws)))

    def test_incremental_faults(self):
        marker = "    mov [rbx+C_LENGTH],r13\n"
        for slot in ("C_LENGTH", "C_INVERSE", "C_FIRST", "C_SECOND+16",
                     "C_FIRST+I_HEADER", "C_SECOND+I_HEADER+4", "C_SECOND+I_HEADER+8",
                     "C_SECOND+I_HEADER+12", "C_FIRST+r13-1", "C_SECOND+r13-1"):
            with self.subTest(slot=slot):
                tool = self.witness("incremental.s", marker, marker+f"    xor byte ptr [rbx+{slot}],1\n")
                with session(tool, self.work, "--incremental") as p:
                    for _ in range(2):
                        self.increment(p, self.check, "miss", 2, 0)

    def test_incremental_model(self):
        from call_registers import replay_model
        replay_model(self.work, "Incremental", {
            "": "cut",
            "propext": "coverage checked invalidation unchanged global_change",
            "propext, Quot.sound": "injective one_bad_copy reuse",
        })
        replay_model(self.work, "Dependencies", {
            "propext": "changed preserved",
            "": "bitRange",
            "propext, Quot.sound": "lowBits collision visible propagate localProof coverage session",
        })
        replay_model(self.work, "Dispatch", {
            "": "name",
            "propext": "selected",
            "propext, Quot.sound": "arguments expression literal reuse",
        })

    def test_incremental_projection(self):
        cases = [
            ("fn root()={}\nfn main(x)=min(root(),x)\nlaw ok(x)=main(x)<=0\n",
             ("0", "min(0,0)", "1"), 3, 1, "E34"),
            ("fn src(x) req {} = x\nfn main(x)=src(max(x,0))\nlaw ok(x)=main(x)>=0\n",
             ("x>=0", "0<=x", "x>0"), 5, 3, "E32"),
            ("fn base(x)={}\nfn pre(x) req base(x)>=0 = x\n"
             "fn main(x)=pre(max(x,0))\nlaw ok(x)=main(x)>=0\n",
             ("x", "max(x,x)", "min(x,-1)"), 6, 3, "E37"),
            ("fn root(x)={}\nfn branch(x)=root(x)\nfn main(x)=min(branch(x),x)\n"
             "law ok(x)=main(x)==x\n", ("x", "max(x,x)", "min(x,1)"), 3, 1, "E34"),
        ]
        for src, versions, count, reused, code in cases:
            for target in ("x86_64", "aarch64", "wasm32"):
                args = (*self.build, "--target", target)
                with self.subTest(src=src, target=target), session(self.tool, self.work, "--incremental") as p:
                    def write(i):
                        self.src.write_text(src.format(versions[i])+"law unrelated(x)=x==x\n")
                    write(0)
                    self.increment(p, args, "miss", count, 0)
                    write(1)
                    self.increment(p, args, "partial", count, reused)
                    self.increment(p, args, "hit", count, count)
                    previous = self.output.read_bytes()
                    write(2)
                    request(p, *args, error=code)
                    self.assertEqual(self.output.read_bytes(), previous)
                    write(1)
                    self.increment(p, args, "miss", count, 0)

    def test_incremental_global_fallback(self):
        with session(self.tool, self.work, "--incremental") as p:
            for body, proof, reused in (("fn a(x)=x", "miss", 0),
                                        ("fn a(x)=min(x,0)", "hit", 2),
                                        ("fn b(x)=min(x,0)", "miss", 0),
                                        ("fn b(x,y)=min(x,y)", "miss", 0),
                                        ("fn b(x,y)=min(x,y)", "hit", 2)):
                self.src.write_text(body+"\nfn main(x)=x\nlaw other(x)=main(x)==x\n")
                self.increment(p, self.check, proof, 2, reused)

    def test_incremental_collision(self):
        # Fv_tag3060 and Fv_tag1602 both map to bit 22528. Arrange for
        # independent lookups after the change without a new declaration.
        def tag(name):
            h = 0
            for b in ("Fv_"+name).encode():
                h = (33*h + b) % 65536
            return h
        self.assertEqual(tag("tag3060"), tag("tag1602"))
        for name, reuse in (("tag1602", 0), ("tag1603", 2)):
            with session(self.tool, self.work, "--incremental") as p:
                for idx, value in enumerate(("x", "min(x,x)", "min(x,1)")):
                    self.src.write_text(f"fn {name}(x)=x\nfn tag3060(x)={value}\nfn main(x)=x\n"
                                        f"law collision(x)={name}(x)==x\nlaw changed(x)=tag3060(x)==x\n")
                    if idx == 2:
                        request(p, *self.check, error="E34")
                    else:
                        n = idx*reuse
                        self.increment(p, self.check, "partial" if n else "miss", 4, n)

    def test_incremental_transcript(self):
        tool = self.traced_compiler()
        code = ("fn a(x)={}\nfn foo(x)=a(x)\nfn main(x)=foo(x)\n"
                "law first(x)=main(x)==x\nlaw middle(x)=x>=x\nlaw last(x)=a(x)==x\n")
        self.src.write_text(code.format("x"))
        self.laws.write_text(code.format("max(x,x)"))
        def script(path):
            return subprocess.check_output([self.tool, "smt", path], timeout=5)
        before, after = script(self.src), script(self.laws)
        # The whole middle scope alone must disappear, with identical offsets.
        start = after.index(b"(push)\n(declare-const", after.index(b"(Fv_main v_x)"))
        end = after.index(b"(push)\n(declare-const", start+1)
        self.assertIn(b"(>= v_x v_x)", after[start:end])
        expected = before+after[:start]+b" "*(end-start)+after[end:]
        payload = frame(*self.check)+frame("check", self.laws.name)*2
        r = subprocess.run([tool, "session", "--incremental"], cwd=self.work, input=payload,
                           capture_output=True, check=True, timeout=10)
        self.assertEqual([json.loads(line)["reused"] for line in r.stdout.splitlines()], [0,1,5])
        self.assertEqual(r.stderr, expected)

    def test_dispatch_boundaries(self):
        # The independent predicates decide which call sites can read tune.
        # Cover both operand orders, endpoints, nested arms and long literals.
        cases = [
            ("op==4", lambda n: n == 4), ("4==op", lambda n: 4 == n),
            ("op<4", lambda n: n < 4), ("4<op", lambda n: 4 < n),
            ("op<=4", lambda n: n <= 4), ("4<=op", lambda n: 4 <= n),
            ("op>4", lambda n: n > 4), ("4>op", lambda n: 4 > n),
            ("op>=4", lambda n: n >= 4), ("4>=op", lambda n: 4 >= n),
            ("3<=op<=5", lambda n: 3 <= n <= 5),
            ("op==9223372036854775807", lambda n: n == 2**63-1),
        ]
        selectors = [0, 2, 3, 4, 5, 6, 2**63-1]
        calls = "\n".join(f"law ok{i}(x)=main({n},x)==x" for i,n in enumerate(selectors))
        for cond, active in cases:
            src = (f"fn main(op,option)=if {cond} {{ min(tune(option),option) }} "
                   f"else {{ option }}\n{calls}\n")
            count = 2*len(selectors)
            keep = 2*sum(not active(n) for n in selectors)
            with self.subTest(cond=cond), session(self.tool, self.work, "--incremental") as p:
                for body, status, hits in (("x","miss",0), ("min(x,x)","partial",keep)):
                    self.src.write_text(f"fn tune(x)={body}\n"+src)
                    self.increment(p, self.check, status, count, hits)
                self.src.write_text("fn tune(x)=min(x,1)\n"+src)
                request(p, *self.check, error="E34")

    def test_dispatch_fallback(self):
        # Even when an outer call is clean we must check every nested use.
        # A variable with the first formal's prefix must not match it.
        cases = [
            ("op==1", "main(1,x)", 2),
            ("op==1", "main(0,tune(x))", 3),
            ("op==1", "main(0,main(1,x))", 3),
            ("op==1", "main(tune(1),x)", 3),
            ("op==1", "main(0+1,x)", 2),
            ("op<=1", "main(-1,x)", 2),
            ("op>=1", "main(x,x)", 2),
            ("option>=1", "main(0,x)", 2),
            ("1<=option", "main(0,x)", 2),
            ("op<=option", "main(0,x)", 2),
            ("op==0 && option>1", "main(0,x)", 2),
        ]
        for cond, call, count in cases:
            src = (f"fn main(op,option)=if {cond} {{ tune(option) }} else {{ if op==0 {{ option }} else {{ option }} }}\n"
                   f"law ok(x)={call}==x\n")
            with self.subTest(cond=cond, call=call), session(self.tool, self.work, "--incremental") as p:
                for body in ("x", "min(x,x)"):
                    self.src.write_text(f"fn tune(x)={body}\n"+src)
                    self.increment(p, self.build, "miss", count, 0)
                previous = self.output.read_bytes()
                self.src.write_text("fn tune(x)=min(x,1)\n"+src)
                fresh = subprocess.run([self.tool, "--json", *self.check], cwd=self.work, capture_output=True, timeout=5)
                self.assertEqual(fresh.returncode, 1)
                self.assertEqual(json.loads(fresh.stderr)["code"], "E34")
                request(p, *self.build, error="E34")
                self.assertEqual(self.output.read_bytes(), previous)

    def test_dispatch_identity(self):
        # The second callee collides with the first. Its unchanged body
        # qualifies for branch selection, but only for its exact name.
        code = ("fn tag1602(op,x)=if op==0 {{ x }} else {{ op }}\nfn tune(x)={}\n"
                "fn tag3060(op,x)=if op==1 {{ tune(x) }} else {{ {} }}\nfn main(x)=x\n"
                "law a(x)=tag1602(0,x)==x\nlaw b(x)=tag3060(0,x)==x\n")
        with session(self.tool, self.work, "--incremental") as p:
            self.src.write_text(code.format("x","x"))
            self.increment(p, self.check, "miss", 4, 0)
            self.src.write_text(code.format("max(x,x)","x"))
            self.increment(p, self.check, "partial", 4, 2)
            self.src.write_text(code.format("x","min(x,0)"))
            request(p, *self.check, error="E34")
        marker = "mov qword ptr [dispatch_budget],SCRIPT_LIMIT"
        tool = self.witness("incremental.s", marker, marker.replace("SCRIPT_LIMIT", "0"))
        with session(tool, self.work, "--incremental") as p:
            for body in ("x", "max(x,x)"):
                self.src.write_text(code.format(body,"x"))
                self.increment(p, self.check, "miss", 4, 0)

    def test_dispatch_transcript(self):
        tool = self.traced_compiler()
        code = ("fn tune(x)={}\nfn main(op,x)=if op==0 {{ x }} else {{ "
                "if 2<=op<=4 {{ tune(x) }} else {{ x }} }}\n"
                "law a(x)=main(0,x)==x\nlaw b(x)=main(3,x)==x\nlaw c(x)=main(5,x)==x\n")
        self.src.write_text(code.format("x"))
        self.laws.write_text(code.format("max(x,x)"))
        before, after = [subprocess.check_output([self.tool, "smt", path], timeout=5)
                         for path in (self.src, self.laws)]
        first, middle, last = [m.start() for m in re.finditer(rb"\(push\)\n\(declare-const",
                                after) if m.start() > after.index(b"(define-fun Fv_main")]
        expected = after[:first]+b" "*(middle-first)+after[middle:last]+b" "*(len(after)-last)
        payload = frame(*self.check)+frame("check", self.laws.name)
        r = subprocess.run([tool, "session", "--incremental"], cwd=self.work, input=payload,
                           capture_output=True, check=True, timeout=10)
        self.assertEqual([json.loads(line)["reused"] for line in r.stdout.splitlines()], [0,4])
        self.assertEqual(r.stderr, before+expected)

    def test_incremental_graph(self):
        # Generate acyclic call graphs independently of SMT. All functions
        # compute identity until one becomes a cap. Every path through that
        # cap must invalidate the corresponding law, including indirect uses.
        import random
        rng = random.Random(92508)
        for graph in range(6):
            deps = [[] if i < 3 else rng.sample(range(i), 2) for i in range(16)]
            # Every query has one precondition check and one equality check.
            names = [f"node{i}" for i in range(len(deps)-1)]+["main"]
            laws = [f"law ok{i}(x)={name}(x)==x" for i, name in enumerate(names)]
            def body(i):
                if not deps[i]:
                    return "x"
                a, b = deps[i]
                return f"min({names[a]}(x),{names[b]}(x))"
            def source(edits, bad=None):
                fns = []
                for i, name in enumerate(names):
                    term = body(i)
                    if i in edits:
                        term = f"min({term},{'1' if i == bad else 'x'})"
                    fns.append(f"fn {name}(x)={term}")
                return "\n".join(fns+laws)+"\n"
            def reachable(roots):
                changed = set(roots)
                for i, parents in enumerate(deps):
                    if changed.intersection(parents):
                        changed.add(i)
                return changed
            with session(self.tool, self.work, "--incremental") as p:
                edits = set()
                self.src.write_text(source(edits))
                self.increment(p, self.build, "miss", 32, 0)
                for step in range(8):
                    roots = set(rng.sample(range(16), 1+step%3))
                    edits ^= roots
                    self.src.write_text(source(edits))
                    n = 32-2*len(reachable(roots))
                    self.increment(p, self.build, "partial" if n else "miss", 32, n)
                    run(self.work, self.tool, "build", self.src.name, "-o", "clean")
                    self.assertEqual(self.output.read_bytes(), (self.work/"clean").read_bytes())
                # Keep only a descendant's law. The edited function has no
                # checks of its own, and the failure must reach the last law.
                root = deps[deps[-1][0]][0] if deps[deps[-1][0]] else deps[-1][0]
                for bad in (None, root):
                    text = source({root}, bad).split("law ok0")[0]+laws[-1]+"\n"
                    self.src.write_text(text)
                    if bad is None:
                        request(p, *self.build)
                    else:
                        request(p, *self.build, error="E34")
                        clean = run(self.work, self.tool, "--json", *self.check, status=1)
                        self.assertEqual(json.loads(clean.stderr)["code"], "E34")

    def test_incremental_policy(self):
        self.src.write_text("axiom nonzero(x:int)=x!=0\nlaw ok(x:int) assuming nonzero(x)=x!=0\n")
        policy = subprocess.check_output([self.tool, "assumptions", self.src.name], cwd=self.work)
        self.laws.write_bytes(policy)
        check = (*self.check, "--policy", self.laws.name)
        with session(self.tool, self.work, "--incremental") as p:
            for _ in range(2):
                self.increment(p, check, "fresh", 3, 0)
            self.laws.write_bytes(policy+b" ")
            request(p, *check, error="E99")

    def test_incremental_edits(self):
        # Compare inserted, replaced and removed obligations against a clean
        # compiler, including diagnostics and retained output after failure.
        import random
        rng = random.Random(29075)
        laws = ["law a(x)=main(x)>=x", "law b(x)=main(x)==x", "law c(x)=main(x)<=x"]
        with session(self.tool, self.work, "--incremental") as p:
            retained = b"initial"
            self.output.write_bytes(retained)
            for i in range(48):
                current = laws.copy()
                if i % 5 == 0:
                    rng.shuffle(current)
                if i % 3 == 0:
                    current.pop(rng.randrange(len(current)))
                if i % 4 == 0:
                    current.insert(1, "law extra(x) req x>=0 = main(x)>=0")
                if i % 7 == 1:
                    current.insert(rng.randrange(len(current)+1), "law wrong(x)=main(x)!=x")
                body = rng.choice(["x", "x", "max(x,x)", "min(x,x)"])
                self.src.write_text("\n".join([f"fn main(x)={body}", *current])+"\n")
                clean = subprocess.run([self.tool, "--json", *self.build[:-1], "clean"],
                                       cwd=self.work, timeout=10, capture_output=True)
                p.stdin.write(frame(*self.build))
                self.assertTrue(select.select([p.stdout], [], [], 10)[0])
                reply = json.loads(p.stdout.readline())
                self.assertEqual((reply["status"], clean.returncode), (int(i%7==1),)*2)
                if clean.returncode:
                    self.assertTrue(select.select([p.stderr], [], [], 1)[0])
                    prior, now = json.loads(clean.stderr), json.loads(p.stderr.readline())
                    for field in ("code", "line", "path", "message"):
                        self.assertEqual(prior[field], now[field])
                    self.assertEqual(prior["code"], "E34")
                else:
                    retained = (self.work/"clean").read_bytes()
                self.assertEqual(self.output.read_bytes(), retained)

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
        fields = ("arm_target", "wasm_target", "w_batch", "w_preserve", "w_simd", "w_relaxed", "strict_mode",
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
                # Read through the end of dispatch. New profile words
                # increase both serialized keys and the emitted routine.
                size = symbols["nat_limit"] - symbols["session_dispatch"]
                _, dispatch = load_region(binary, ("session_dispatch",), size)
                self.assertEqual(dispatch.count(block), 1)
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
                     "C_SECOND+I_HEADER+12", "C_FIRST+r13-1", "C_SECOND+r13-1"):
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
