"""Name index, lexical boundaries and declaration order on both targets."""
import json
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TARGETS = [("kern", "x86_64", []), ("kern-cross", "aarch64", ["qemu-aarch64-static"])]
CORE = """fn law never def raw req ens let prove if else true false asm bytes fold in inv
len keep watch both enum match""".split()
TASK = """buf words var proc while return argc arg open read write close number byte is dir
entries meta target say fail warn try errno bit put net secret bearer copybytes findbyte
rfindbyte countbyte findbytes dirmeta childdir shl shr ushr i64 u64 bor bxor bnot wrap_add
wrap_sub wrap_mul load64 store64 f32 f64 from_bits32 from_bits64 to_bits isfinite isnan
sqrt putnum workers ordered pool offer poll cmpbytes sum64 wrap_sum64 get32 count32 put32
reset32 map32 parse64 bitcast_i64 bitcast_u64 parse64s load32 store32 put32s radix64 sadbytes utf8
spawn reap kill waitfds monotonic getenv create seek sync lock resize rename unlink mkdir
json jsonmap jsonwrite get32s copyrows dropbefore childmeta sumjobs pipepool writebatch""".split()


def record(action, value, word=""):
    raw = word.encode() + b"\0"
    return struct.pack("<BHH", action, value, len(raw)) + raw


def tokens():
    keywords = {word: i for i, word in enumerate(CORE, 259)}
    probes = {"a", "_", "Z", "A0", "_9", "a"*1024, "task", "borrow"}
    extended = {"diskmeta": 407, "childdisk": 408, "claimpair": 409, "findrun": 410,
                "zstdseq": 411, "xxhstripes": 412, "huffread": 413, "dirrecord": 414, "searchdir": 415, "findpair": 416}
    extended["wordspans"] = 429
    extended["crcbytes"] = 430
    probes.update(("xstdseq", "ystdseq", "yxhstripes"))
    for word in CORE + TASK + list(extended):
        probes.update([word, word.upper(), word + "1", word + "_", "_" + word])
        for i in range(len(word)):
            probes.add(word[:i+1])
            probes.add(word[:i] + "Z" + word[i+1:])
    for mode in (1, 2):
        if mode == 2:
            keywords.update(extended)
            keywords.update({word: i for i, word in enumerate(TASK, 300)})
        for word in sorted(probes):
            yield record(mode, keywords.get(word, 256), word)


def scopes():
    # The high action bit uses the protected v_x string in the assembly driver.
    for suffix in "bc":
        yield record(3, 0, "v_" + "x"*1023 + suffix)
    yield record(128+5, 0)
    yield record(128+3, 0)
    yield record(128+5, 3)
    yield record(4, 2)
    yield record(128+5, 0)
    yield record(4, 0)

    rng = random.Random(923661)
    words = ["v_" + "x"*n for n in range(1, 1025)]
    words += ["v_" + "x"*1023 + c for c in "ABCDEF0123456789"]
    words.extend(f"v_x{i:06x}" for i in range(4096 - len(words)))
    live = {}
    spare = words[:]
    for count in (4096, 3213, 239, 1, 3891, 1024, 1, 0):
        rng.shuffle(spare)
        while spare:
            word = spare.pop()
            live[word] = len(live) + 1
            yield record(3, 0, word)
            yield record(5, live[word], word)
        for word in words:
            yield record(5, live[word], word)
        yield record(4, count)
        while len(live) > count:
            spare.append(live.popitem()[0])
        for word in words + ["v_xx_", "v_y", "v_x0000000"]:
            yield record(5, live.get(word, 0), word)


class Names(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name)
        self.source = self.folder / "test.kn"
        self.out = self.folder / "product"

    def test_record_stream(self):
        self.assertEqual((len(CORE), len(TASK)), (24, 105))
        (self.folder/"cases.bin").write_bytes(b"".join(tokens()) + b"".join(scopes()) + b"\0")
        for step in [["as", "--64", "-I", ROOT, ROOT/"tests/names.s", "-o", "test.o"],
                     ["ld", "-e", "name_test", "test.o", "-o", self.out], [self.out]]:
            subprocess.run(step, cwd=self.folder, check=True, timeout=20)

    def check(self, text, *, code=None, args=("-52",), expected=b"-52\n", io=False):
        self.source.write_text(text)
        for tool, target, prefix in TARGETS:
            self.out.write_bytes(b"old")
            cmd = [ROOT/tool, "--json", "build", self.source, "--target", target,
                   "--no-solver", "-o", self.out]
            if io:
                cmd.append("--io")
            p = subprocess.run(cmd, capture_output=True, timeout=15)
            self.assertEqual(p.returncode, int(bool(code)), (target, p.stderr[:320]))
            if code:
                self.assertEqual(json.loads(p.stderr)["code"], code, p.stderr)
                self.assertEqual(self.out.read_bytes(), b"old")
            else:
                q = subprocess.run([*prefix, self.out, *args], capture_output=True, timeout=10)
                self.assertEqual((q.returncode, q.stdout, q.stderr), (0, expected, b""), target)

    def test_declarations(self):
        chain = "fn f0(x)=x\n" + "".join(f"fn f{i}(x)=f{i-1}(x)\n" for i in range(1, 131071))
        self.check(chain + "fn main(x)=f131070(x)\n")
        self.check(chain + "fn main(x)=f131070(x)\nfn more(x)=x\n", code="E01")
        self.check(chain + "fn f203(x)=x\n", code="E15")

    def test_visibility(self):
        for src in ("fn main(x)=main(x)", "fn main(x)=later(x)\nfn later(x)=x",
                    "fn main(x)={let y=y; y}", "fn main(x)=if x<1 {let y=x; y} else {y}"):
            self.check(src, code="E17")
        for decl in ("def same(x:int)=x", "fn same(x)=x", "law same(x)=x==x",
                     "nat {rec same(x)=0|succ(prev)}",
                     "seq {rec same(xs:[A])=nil(A)|cons(head,prev)}"):
            self.check("fn same(x)=x\n" + decl + "\nfn main(x)=same(x)", code="E15")
        self.check("fn main(x)=if x<1 {let x=1; x} else {x}", code="E15")

    def test_assumptions(self):
        self.source.write_text("fn same(x)=x\naxiom same(x)=x==x\nfn main(x)=same(x)")
        for tool, target, _ in TARGETS:
            p = subprocess.run([ROOT/tool, "assumptions", self.source, "--target", target],
                               capture_output=True, timeout=5)
            self.assertEqual((p.returncode, p.stdout), (1, b""))
            self.assertIn(b":2: E15 ", p.stderr)

    def test_prefixes(self):
        prefix = "a"*1023
        self.check(f"fn {prefix}b(x)=x\nfn {prefix}c(x)={prefix}b(x)\n"
                   f"fn a(x)={prefix}c(x)\nfn main(x)=a(x)")
        self.check(f"fn {prefix}bc(x)=x\nfn main(x)=x", code="E01")

    def test_sibling_scopes(self):
        block = "let t0=x;" + "".join(f"let t{i}=t{i-1};" for i in range(1, 500))
        self.check(f"fn main(x)=if x<0 {{{block} t499}} else {{{block} if t499==0 {{0}} else {{t499}}}}")
        self.check("fn helper(x)=x\ntask {proc main(){"
                   "if argc()==1 {let y=helper(5); number(1,y);}"
                   "if argc()==1 {let y=helper(7); number(1,y);} return 0;}}",
                   args=(), expected=b"57", io=True)

    def test_signature_boundaries(self):
        params = ",".join(f"p{i}" for i in range(32))
        body = "".join(f"if p{i}==0 {{0}} else {{" for i in range(1,32)) + "p0" + "}"*31
        self.check(f"fn wide({params},p32)=p32\nfn main(x)=x", code="E01")
        self.check(f"fn wide({params})={body}\nfn id(x)=x\nfn main(x)=wide(id(x)" + ",1"*31 + ")")


if __name__ == "__main__":
    unittest.main()
