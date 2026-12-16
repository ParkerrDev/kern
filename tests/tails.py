"""Check pure call transfers, stack limits and declaration lifetime on both targets."""
import json
from pathlib import Path
from random import Random
import resource
import struct
import subprocess
import tempfile
import unittest

from evaluation.builds.runner import crc32c
from session import IDENTITY, request, session

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ("x86_64", "aarch64")
LIMIT = 8 << 20


def run(*args, error=None, **opts):
    result = subprocess.run(args, capture_output=True, timeout=40, **opts)
    if result.returncode != int(bool(error)) or (error and error.encode() not in result.stderr):
        raise AssertionError((args, result.returncode, result.stderr[:300]))
    return result.stdout


def transfer(target, n, start, end):
    # n arguments arrive in reverse order in slots 2 to n+1.
    if target == "x86_64":
        stores = bytes.fromhex("48894510") if n else b""
        for i in range(1, n):
            stores += b"\x8f\x85" + struct.pack("<I", 16+8*i)
        return stores + b"\xc9\xe9" + struct.pack("<i", start-end)
    words = []
    for i in range(n):
        if i:
            words.append(0xf8408780)
        words.append(0xf90003a0 | ((2+i) << 10))
    words.extend((0xaa1d03fc, 0xa8c17b9d, 0x14000000 | ((start-end+4)//4 & 0x3ffffff)))
    return struct.pack(f"<{len(words)}I", *words)


def reversal(n):
    params = [f"p{i}" for i in range(n)]
    args = ",".join(params)
    # Keep the one-argument transfer on the stack path. The direct
    # identity chain and the private register entry have separate tests.
    check = "if p0==0 {p0} else {p0}" if n == 1 else "p0" if n else "0"
    for i in range(1, n):
        check = f"if p{i}=={i} {{ {check} }} else {{ -99 }}"
    values = ",".join(str(i) for i in reversed(range(n)))
    return (f"fn f({args})={check}\nfn g({args})=f({','.join(reversed(params))})\n"
            f"fn main()=g({values})\n")


def mixed_programs():
    # Vary calling direction, repeated reads, permutations and conditionals.
    # The reference evaluation operates on immutable tuples of input values.
    rng = Random(512358)
    inputs = [-(1 << 63), -31, -1, 0, 1, 17, (1 << 63)-1]
    for _ in range(24):
        widths = [1] + [rng.randint(1, 9) for _ in range(18)]
        lines = ["fn identity(x)=x", "fn f0(x)=x"]
        transitions = []
        for i, (outgoing, incoming) in enumerate(zip(widths, widths[1:]), 1):
            names = [f"v{j}" for j in range(incoming)]
            slots = list(range(incoming))
            rng.shuffle(slots)
            slots.extend(rng.choices(slots, k=max(0, outgoing-incoming)))
            groups = [slots[j::outgoing] for j in range(outgoing)]
            transitions.append(groups)
            args = []
            for group in groups:
                value = names[group[0]]
                for j in group[1:]:
                    value = f"if {names[j]}<0 {{ {value} }} else {{ {names[j]} }}"
                if rng.getrandbits(1):
                    value = f"identity({value})"
                args.append(value)
            call = f"f{i-1}({','.join(args)})"
            if rng.randrange(4) == 0:
                call = f"{{let result={call};result}}"
            name = "main" if i == len(widths)-1 else f"f{i}"
            lines.append(f"fn {name}({','.join(names)})={call}")

        checks = []
        for _ in range(5):
            args = rng.choices(inputs, k=widths[-1])
            values = tuple(args)
            for groups in reversed(transitions):
                values = tuple(next((values[j] for j in reversed(group[1:]) if values[j] >= 0),
                                    values[group[0]]) for group in groups)
            checks.append((list(map(str, args)), f"{values[0]}\n".encode()))
        yield "\n".join(lines)+"\n", checks


def small_stack():
    resource.setrlimit(resource.RLIMIT_STACK, (128 << 10, 128 << 10))


class Tails(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.src = self.work / "unit.kn"
        self.out = self.work / "program"

    def program(self, target, *flags, solver=False):
        tool = ROOT / ("kern" if target == "x86_64" else "kern-cross")
        opts = [self.src, "--target", target, *flags]
        if not solver:
            opts.append("--no-solver")
        run(tool, "build", *opts, "-o", self.out)
        records = run(tool, "symbols", *opts)
        rows = [json.loads(line) for line in records.splitlines()]
        offsets = {r["name"]: r["offset"] for r in rows if r["kind"] in ("fn", "raw fn")}
        return self.out.read_bytes(), offsets, rows

    def execute(self, target, *args):
        qemu = [] if target == "x86_64" else ["qemu-aarch64-static"]
        return run(*qemu, self.out, *args)

    def test_all_arity_transfers(self):
        for target in TARGETS:
            for n in range(33):
                with self.subTest(target=target, count=n):
                    text = reversal(n)
                    self.src.write_text(text)
                    data, offset, rows = self.program(target)
                    code = data[offset["g"]:offset["main"]]
                    self.assertTrue(code.endswith(transfer(target, n, offset["f"], offset["main"])))
                    self.assertEqual(self.execute(target), b"0\n")
                    self.assertEqual(len(rows), 3+2*n)
                    for owner, line in (("f", 1), ("g", 2)):
                        params = [r for r in rows if r["owner"] == owner]
                        self.assertEqual([x["frame"] for x in params], list(range(16, 16+8*n, 8)))
                        for i, p in enumerate(reversed(params)):
                            self.assertEqual((p["name"], p["line"]), (f"p{i}", line))
                            self.assertTrue(text.startswith(p["name"], p["byte"]))

    def test_return_context_and_narrower_target(self):
        self.src.write_text("""fn pick(a,b)=if a==0 {b} else {a}
fn wider(x)=pick(x,8)
fn bound(x)={let y=wider(x);y}
fn joined(x)=if x==9 {wider(x)} else {wider(x)}
raw fn foreign(x)=wider(x)
fn smaller(a,b)=wider(if a==0 {b} else {a})
fn main(x)=joined(bound(smaller(x,3)))
""")
        for target in TARGETS:
            data, off, _ = self.program(target, "--raw")
            ret = (bytes.fromhex("c9c3") if target == "x86_64"
                   else bytes.fromhex("fc031daa9d7bc1a8c0035fd6"))
            for fn, next_fn in zip(("wider", "bound", "joined", "foreign"),
                                   ("bound", "joined", "foreign", "smaller"), strict=True):
                self.assertTrue(data[off[fn]:off[next_fn]].endswith(ret), (target, fn))
            body = data[off["smaller"]:off["main"]]
            self.assertTrue(body.endswith(transfer(target, 1, off["wider"], off["main"])))
            for x, expected in (("0", b"3\n"), ("9", b"9\n"), ("-5", b"-5\n")):
                self.assertEqual(self.execute(target, x), expected)

    def test_mixed_argument_paths(self):
        for i, (source, checks) in enumerate(mixed_programs()):
            self.src.write_text(source)
            for target in TARGETS:
                with self.subTest(program=i, target=target):
                    self.program(target)
                    for args, expected in checks:
                        self.assertEqual(self.execute(target, *args), expected)

    def test_stack_bound_counts_earlier_calls(self):
        # Reserve startup, one leaf, then 16 bytes and two pushes per body.
        last = ((1 << 20)-320-16)//32
        for expr in ("if x==0 {{f{}(x)}} else {{x}}", "identity(f{}(x))"):
            def body(i):
                return f"fn f{i}(x)={expr.format(i-1)}\n"
            good = "fn identity(x)=x\nfn f0(x)=x\n" + "".join(body(i) for i in range(1, last+1))
            for target in TARGETS:
                opts = [ROOT/"kern-cross", "check", self.src, "--no-solver", "--target", target]
                self.src.write_text(good)
                run(*opts)
                self.src.write_text(good + body(last+1))
                run(*opts, error=f":{last+3}: E45")
                self.out.write_bytes(b"prior")
                run(opts[0], "build", *opts[2:], "-o", self.out, error="E45")
                self.assertEqual(self.out.read_bytes(), b"prior")

    def test_deep_chain_with_small_runtime_stack(self):
        n = 100000
        self.src.write_text("fn f0(x)=x\n" + "".join(f"fn f{i}(x)=f{i-1}(x)\n"
                            for i in range(1, n-1)) + f"fn main(x)=f{n-2}(x)\n")
        for target in TARGETS:
            run(ROOT/"kern-cross", "build", self.src, "--target", target, "--no-solver", "-o", self.out)
            if target == "x86_64":
                self.assertEqual(run(self.out, "-12", preexec_fn=small_stack), b"-12\n")
            else:
                self.assertEqual(self.execute(target, "-12"), b"-12\n")

    def test_declaration_lifetime_and_transcripts(self):
        self.src.write_text("fn first(x)=x\nnat {law reflexive(y)=y==y}\n"
                            "fn second(x)=first(x)\nfn main(x)=second(x)\n")
        for target in TARGETS:
            _, _, rows = self.program(target)
            self.assertEqual([r["line"] for r in rows if r["name"]=="second"], [3])
            self.assertEqual(self.execute(target, "-22"), b"-22\n")
        laws = self.work / "contract.kn"
        laws.write_text("law identity(x)=main(x)==x\n")
        self.src.write_text("fn first(x)=x\nfn main(x)=first(x)\nfn later(y)=first(y)\n")
        opts = [self.src, "--strict", "--laws", laws]
        run(ROOT/"kern", "check", *opts)
        transcript = run(ROOT/"kern", "smt", *opts)
        self.assertIn(b"(check-sat)", transcript)
        self.assertEqual(run(ROOT/"kern", "smt", *opts, "--no-solver"), transcript)
        run(ROOT/"kern", "check", *opts, "--no-solver", error="E47")
        laws.write_text("law weak(x)=main(x)==main(x)\n")
        run(ROOT/"kern", "check", *opts, error="E52")
        self.src.write_text("fn bytevalue(x:u8)=x\nfn main(x)=bytevalue(x)\n")
        run(ROOT/"kern", "check", self.src, "--no-solver", error="E47")

    def test_source_limit_and_cache_key(self):
        source = IDENTITY + b"#" + b"a"*(LIMIT-len(IDENTITY)-1)
        self.src.write_bytes(source)
        with session(ROOT/"kern", ROOT) as proc:
            for letter in (b"a", b"b"):
                self.src.write_bytes(source[:-1]+letter)
                self.assertEqual(request(proc, "check", str(self.src)), "miss")
                self.assertEqual(request(proc, "check", str(self.src)), "hit")
        self.src.write_bytes(source+b"b")
        run(ROOT/"kern", "check", self.src, error="E01")

    def test_checksum_boundaries(self):
        run("lean", "-j1", "-DwarningAsError=true", ROOT/"proofs/Checksum.lean")
        # Link the compiler object to a C entry point without changing its text.
        obj = self.work/"checksum.o"
        compiled = self.work/"compiler.o"
        run("as", "--64", "--defsym", "ENABLE_ARM=1", "src/kern.s", "-o", compiled, cwd=ROOT)
        run("objcopy", "--localize-symbol=_start", "--globalize-symbol=host_checksum",
            compiled, obj)
        run("gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-no-pie",
            ROOT/"tests/checksum.c", obj, "-o", self.out)
        for runner in ([], ["qemu-x86_64-static", "-cpu", "max,-sse4.2"],
                       ["qemu-x86_64-static", "-cpu", "max,+sse4.2"]):
            self.assertEqual(run(*runner, self.out), b"1028 guarded checksums passed\n")

    def test_startup_checksum_on_both_cpu_paths(self):
        # Use full-width literals to cycle through all trailing byte counts.
        tails = set()
        for n in range(16):
            self.src.write_text("".join(f"fn f{i}()=4294967296\n" for i in range(n)) + "fn main(x)=x")
            data, _, _ = self.program("x86_64")
            tails.add((len(data) - 4) % 16)
            self.assertEqual(crc32c(data[:-4]), int.from_bytes(data[-4:], "little"))
            for cpu in ("max,-sse4.2", "max,+sse4.2"):
                cmd = ["qemu-x86_64-static", "-cpu", cpu, self.out, "-29"]
                self.out.write_bytes(data)
                self.assertEqual(run(*cmd), b"-29\n")
                for pos in (176, len(data) - 5, len(data) - 1):
                    damaged = bytearray(data)
                    damaged[pos] ^= 1
                    self.out.write_bytes(damaged)
                    result = subprocess.run(cmd, capture_output=True, timeout=10)
                    self.assertEqual((result.returncode, result.stdout), (65, b""))
        self.assertEqual(tails, set(range(16)))

    def test_checksum_paths(self):
        scalar = self.work / "scalar"
        obj = self.work / "scalar.o"
        run("as", "--64", "--defsym", "ENABLE_ARM=1", "--defsym", "SCALAR_CRC=1",
            "src/kern.s", "-o", obj, cwd=ROOT)
        run("ld", "-z", "noexecstack", obj, "-o", scalar)
        for target in TARGETS:
            for n in range(8):
                self.src.write_text(reversal(n))
                data, _, _ = self.program(target)
                self.assertEqual(crc32c(data[:-4]), int.from_bytes(data[-4:], "little"))
                run(scalar, "build", self.src, "--target", target, "--no-solver", "-o", self.out)
                self.assertEqual(self.out.read_bytes(), data)
                run(ROOT/"kern-cross", "audit", self.out)
                self.out.write_bytes(data[:-5]+bytes([data[-5]^1])+data[-4:])
                run(ROOT/"kern-cross", "audit", self.out, error="E48")


if __name__ == "__main__":
    unittest.main()
