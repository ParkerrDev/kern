"""Release and process-level controls for bounded stream tasks."""

import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from evaluation.builds.runner import crc32c

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "native"))
from stream import build

KERN = build.COMPILER
COPY = """task {
  buf block[257];
  proc main() {
    var n = read(0, block, 0, len(block));
    while n > 0 {
      write(1, block, 0, n);
      n = read(0, block, 0, len(block));
    }
    return 0;
  }
}"""
SMALL = "task { proc main() { return 0; } }"


def run(*cmd, data=b"", stdout=subprocess.PIPE):
    return subprocess.run(
        cmd, input=data, stdout=stdout, stderr=subprocess.PIPE, check=False, timeout=25
    )


class Streams(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.src = self.work / "task.kn"
        self.out = self.work / "program"
        self.src.write_text(COPY)

    def test_stream_policy(self):
        flags = ("--io", "--stream")
        self.out.write_bytes(b"keep")
        for options in [
            ("--stream",),
            flags + ("--target", "wasm32", "--batch"),
            *(
                flags + (flag,)
                for flag in (
                    "--opt",
                    "--stream",
                    "--net",
                    "--parallel",
                    "--workers",
                    "--raw",
                    "--module",
                    "--map",
                )
            ),
        ]:
            with self.subTest(options=options):
                result = run(KERN, "build", self.src, *options, "-o", self.out)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(self.out.read_bytes(), b"keep")
        for source in [
            SMALL.replace("task", "task(1)"),
            'task {proc main(){say("x");return 0;}}',
            'task {proc main(){fail("x");}}',
            'task {proc main(){warn("x");return 0;}}',
            "task {proc main(){return argc();}}",
            "task {buf a[8];proc main(){return cmpbytes.prefix(a,argc(),1);}}",
            "task {buf a[8];proc main(){return sadbytes.prefix(a,0,open(a,1));}}",
            "task {buf a[8];proc main(){return findbytes.prefix(a,0,8,arg(1,a));}}",
            "task {buf a[8];proc main(){return findbyte(a,0,8,9,argc());}}",
            "task {buf a[8];proc main(){return rfindbyte(a,0,8,open(a,1));}}",
            "task {buf a[8];proc main(){return countbyte(a,0,arg(1,a),9);}}",
            "task {buf a[8];proc main(){return putnum(a,0,argc());}}",
            "task {buf a[8];proc main(){return parse64(a,0,arg(1,a));}}",
            "task {proc main(){close(0);return 0;}}",
            "task {proc main(){number(1,4);return 0;}}",
            "task {proc main(){number(1,4u);return 0;}}",
            "task {proc main(){byte(1,4);return 0;}}",
            "task {buf a[8];proc main(){return utf8(a,0,argc());}}",
            "task {buf a[8];proc main(){return sum64(a,0,open(a,1));}}",
            "task {buf b[1];proc main(){return open(b,1);}}",
            "task {buf b[1];proc main(){try let d=open(b,1) else {return 2;}return d;}}",
            "fn id(x)={keep y=x; y} task {proc main(){return id(1);}}",
        ]:
            self.src.write_text(source)
            with self.subTest(source=source):
                result = run(KERN, "build", self.src, *flags, "-o", self.out)
                self.assertEqual(result.returncode, 1)
                self.assertIn(b"E70", result.stderr)
                self.assertEqual(self.out.read_bytes(), b"keep")

    def test_check_profiles(self):
        # Check must finish the image without opening the default output.
        # For each target include the exact storage limit, tables and laws.
        cases = [
            ("task {buf a[8];proc main(){return countbyte(a,0,8,9);}}", None),
            ("fn g(x)=x law ok(x)=g(x)==x task {proc main(){return g(0);}}", None),
            ("fn g(x)=x law bad(x)=g(x)==1 task {proc main(){return g(0);}}", b"E34"),
            ("task {proc main(){return argc();}}", b"E70"),
            ("task {buf a[536870833];proc main(){return len(a);}}", b"E75"),
            ("task {buf a[536870832];proc main(){return findbyte(a,0,0,1);}}", None),
            ("task {proc main(){return -1;}}", None),
            ("task {proc main(){return 0;}}", None),
            ("task {buf a[32];proc main(){return putnum(a,0,1);}}", None),
            ("task {proc main(){return 1+;}}", b"E71"),
            ("list points{2 9} task {proc main(){return points[1];}}", None),
            ("task {proc main(){return 0;} proc foo(){return 1;}}", b"E76"),
            ("fn main(x)=x", b"E70"),
        ]
        for cpu in build.CPUS:
            for source, error in cases:
                self.src.write_text(source)
                for extra in ("", "--no-solver", "--stream", "--opt", "--workers", "--parallel",
                              "--files", "--net", "--spawn", "--raw", "--batch", "--chunks", "--simd"):
                    with self.subTest(cpu=cpu, source=source, extra=extra):
                        flags = [self.src, "--target", cpu, "--io", "--stream", *extra.split()]
                        self.out.write_bytes(b"keep")
                        checked = subprocess.run([KERN, "--json", "check", *flags], cwd=self.work,
                                                 capture_output=True, timeout=10)
                        self.assertEqual(set(self.work.iterdir()), {self.src, self.out})
                        self.assertEqual(self.out.read_bytes(), b"keep")
                        built = run(KERN, "--json", "build", *flags, "-o", self.out)
                        self.assertEqual(checked.returncode, built.returncode)
                        if extra not in ("", "--no-solver"):
                            self.assertEqual(built.returncode, 1)
                        else:
                            code = b"E47" if extra and " law " in source else error
                            self.assertEqual(built.returncode, int(code is not None), built.stderr)
                            if code:
                                self.assertIn(code, checked.stderr)
                        if built.returncode:
                            self.assertEqual(checked.stderr, built.stderr)
                            self.assertEqual(self.out.read_bytes(), b"keep")
                        else:
                            self.assertEqual(self.out.read_bytes()[:4], b"KSM1")
                            self.assertEqual(run(KERN, "audit", self.out).returncode, 0)

    def test_check_matches_build(self):
        source = """task {
          buf a[24];
          proc main() {
            let n=putnum(a,0,18446744073709551615u);
            write(1,a,0,n);
            return 0;
          }
        }"""
        for cpu in build.CPUS:
            flags = (self.src, "--target", cpu, "--io", "--stream")
            self.src.write_text(source)
            build.build(self.src, self.out, cpu+"-linux")
            cmd = [self.out] if cpu == "x86_64" else ["qemu-aarch64-static", self.out]
            result = run(*cmd)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (0, b"18446744073709551615", b""))
            original = self.out.read_bytes()
            for body, code in [
                ("return argc();", b"E70"),
                ("return countbyte(a,0,8,true);", b"E10"),
                ("borrow var w=a { w[0]=1; return findbyte(a,0,8,9); } return 0;", b"E96"),
                ("borrow w=a { return putnum(a,0,w[0]); } return 0;", b"E96"),
            ]:
                self.src.write_text("task {buf a[24];proc main(){"+body+"}}")
                with self.subTest(cpu=cpu, body=body):
                    check = run(KERN, "--json", "check", *flags)
                    built = run(KERN, "--json", "build", *flags, "-o", self.out)
                    self.assertEqual((check.returncode, built.returncode), (1, 1))
                    self.assertEqual(check.stderr, built.stderr)
                    self.assertIn(code, check.stderr)
                    self.assertEqual(self.out.read_bytes(), original)

    def test_checked_helpers(self):
        # The list, the callee with a domain and the law are pure. Only
        # the total entry may cross from task code into that call chain.
        src = """list prices{8 12 14}
        fn at(i) req 0<=i<3 = prices[i]
        fn cost(i) = if 0<=i<3 {at(i)} else {0}
        fn price(i) = 2*cost(i)
        law top(i) = price(i)<=28
        task {
          buf data[1];
          proc main() {
            if read(0,data,0,1)!=1 {return 64;}
            data[0]=price(data[0]);
            write(1,data,0,1);
            return 0;
          }
        }"""
        self.src.write_text(src)
        for cpu, prefix in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
            build.build(self.src, self.out, cpu + "-linux")
            for x, expected in enumerate([16, 24, 28, 0]):
                result = run(*prefix, self.out, data=bytes([x]))
                self.assertEqual((result.returncode, result.stdout), (0, bytes([expected])))
        before = self.out.read_bytes()
        for text, extra, code in [
            (src.replace("price(data[0])", "at(data[0])"), [], b"E17"),
            (src.replace("<=28", "<28"), [], b"E34"),
            (src.replace("price(data[0])", "cost(data[0])"), [], b"E16"),
            (src.replace("at(i)}", "at(i+1)}"), [], b"E32"),
            (src, ["--no-solver"], b"E47"),
            (src, ["--target", "wasm32"], b"E70"),
        ]:
            self.src.write_text(text)
            rejected = run(KERN, "build", self.src, "--io", "--stream", *extra, "-o", self.out)
            self.assertEqual(rejected.returncode, 1)
            self.assertIn(code, rejected.stderr)
            self.assertEqual(self.out.read_bytes(), before)

    def test_buffered_scans(self):
        self.src.write_text("""task {
          buf b[65537]; buf out[24];
          proc main(){
            let n=read(0,b,1,65536);
            store64(out,0,bitcast_u64(utf8(b,1,n)));
            store64(out,8,wrap_sum64(b,1,n));
            try let total=sum64(b,1,n) else {return errno();}
            store64(out,16,bitcast_u64(total));
            write(1,out,0,24);
            return 0;
          }
        }""")
        lo, hi = -(1 << 63), (1 << 63)-1
        for cpu in build.CPUS:
            build.build(self.src, self.out, cpu+"-linux", input_limit=65536, output_limit=24)
            cmd = [self.out] if cpu == "x86_64" else ["qemu-aarch64-static", self.out]
            for words, status in [((), 0), ((-75,), 0), ((hi, lo), 0),
                                  ((1, -2)*4096, 0), ((hi, 1, -1), 75),
                                  ((0,)*8190+(lo, -1), 75)]:
                data = struct.pack("<" + "q"*len(words), *words)
                with self.subTest(cpu=cpu, count=len(words), status=status):
                    try:
                        data.decode("utf8")
                        end = len(data)
                    except UnicodeDecodeError as error:
                        end = error.start
                    expected = b"" if status else struct.pack("<Qqq", 1+end, sum(words), sum(words))
                    result = run(*cmd, data=data)
                    self.assertEqual((result.returncode, result.stdout, result.stderr),
                                     (status, expected, b""))
            result = run(*cmd, data=b"unaligned")
            self.assertEqual((result.returncode, result.stdout, result.stderr), (2, b"", b""))

    def test_chunk_profiles(self):
        self.out.write_bytes(b"keep")
        for cpu in build.CPUS:
            args = [self.src, "--target", cpu, "--io", "--stream", "--chunks"]
            for proc in (
                "proc chunk(n) {return n;}",
                "var input; proc chunk(n) {return input+n;}",
                "buf input[2]; proc chunk(n:u64) {return input[bitcast_i64(n)];}",
                "buf input[2]; proc chunk(a,b) {return input[a]+b;}",
                "proc chunk():u64 {return 1u;}",
                "proc chunk() {return argc();}",
                "proc chunk() {return 1+;}",
            ):
                self.src.write_text("task {"+proc+" proc main(){return 0;} }")
                with self.subTest(cpu=cpu, proc=proc):
                    check = run(KERN, "--json", "check", *args)
                    built = run(KERN, "--json", "build", *args, "-o", self.out)
                    self.assertEqual((check.returncode, built.returncode), (1, 1))
                    self.assertEqual(check.stderr, built.stderr)
                    self.assertEqual(self.out.read_bytes(), b"keep")
            self.src.write_text("task {proc chunk(){return 0;}proc main(){return 0;}}")
            for opts in (dict(session=True), dict(input_limit=0), dict(input_limit=1<<30)):
                with self.assertRaises(ValueError):
                    build.build(self.src, self.out, cpu+"-linux", chunks=True, **opts)
                self.assertEqual(self.out.read_bytes(), b"keep")

    def test_chunk_transaction(self):
        # The direct entry must consume the whole block before the first
        # user read. Exercise the float wrapper around both entry paths.
        self.src.write_text("""task {
          buf input[7];
          buf marker[1];
          var seen;
          proc chunk(n) {
            if read(0,marker,0,1)!=0 {return 71;}
            write(1,input,0,n);
            seen+=i64(f64(n));
            if input[0]==33 {return 13;}
            if input[0]==63 {return input[n+7];}
            if input[0]==35 {return 256;}
            return 0;
          }
          proc main(){
            if seen==11 {return 17;}
            marker[0]=seen;
            write(1,marker,0,1);
            return 0;
          }
        }""")
        for cpu in build.CPUS:
            build.build(self.src, self.out, cpu+"-linux", input_limit=64, output_limit=22, chunks=True)
            cmd = [self.out] if cpu == "x86_64" else ["qemu-aarch64-static", self.out]
            for n in range(25):
                data = bytes(range(n))
                status = 17 if n == 11 else 2 if n > 21 else 0
                result = run(*cmd, data=data)
                self.assertEqual((result.returncode, result.stdout, result.stderr),
                                 (status, b"" if status else data+bytes([n]), b""))
            for tail, status in [(b"!", 13), (b"?", 2), (b"#", 2)]:
                result = run(*cmd, data=b"1234567"*2 + tail)
                self.assertEqual((result.returncode, result.stdout), (status, b""))
            data, storage, entry = build.module(self.work, self.src, cpu, chunks=True)
            self.assertEqual(data[:4], b"KSC1")
            self.assertEqual(struct.unpack_from("<I", data, -12), (7,))
            path = self.work / "module.ksm"
            for offset, value in [(len(data)-12, storage-79), (12, len(data)-12),
                                  (len(data)-12, 0xffffffff), (12, 31)]:
                bad = bytearray(data)
                struct.pack_into("<I", bad, offset, value)
                struct.pack_into("<I", bad, len(data)-4, crc32c(bad[:-4]))
                path.write_bytes(bad)
                self.assertEqual(run(KERN, "audit", path).returncode, 1)
            exe = bytearray(self.out.read_bytes())
            exe[exe.index(data)+entry] ^= 1
            self.out.write_bytes(exe)
            damaged = run(*cmd, data=b"x")
            self.assertEqual((damaged.returncode, damaged.stdout), (65, b""))

    def test_chunk_reads(self):
        self.src.write_text("""task {
          buf block[5];
          proc chunk(){
            let n=read(0,block,0,5);
            write(1,block,0,n);
            return 0;
          }
          proc main(){return 0;}
        }""")
        for cpu in build.CPUS:
            cmd = [self.out] if cpu == "x86_64" else ["qemu-aarch64-static", self.out]
            for size in (1, 5, 6, 16385):
                build.build(self.src, self.out, cpu+"-linux", input_limit=size, chunks=True)
                for data in (b"", b"12345", b"012345", b"12345"*3700):
                    result = run(*cmd, data=data)
                    want = (2, b"") if size > 5 and len(data) > 5 else (0, data)
                    self.assertEqual((result.returncode, result.stdout), want)

    def test_module_header(self):
        for cpu in build.CPUS:
            data, storage, entry = build.module(self.work, self.src, cpu)
            self.assertEqual(storage, 80 + 257)
            self.assertGreater(entry, 32)
            path = self.work / "module.ksm"
            fields = [
                (0, 0),
                (4, 42),
                (8, 79),
                (8, (512 << 20) + 1),
                (12, 31),
                (12, len(data) - 8),
                (16, len(data) + 1),
                (24, (1 << 20) + 1),
            ]
            if cpu == "aarch64":
                fields.append((12, entry + 1))
            for offset, value in fields:
                with self.subTest(cpu=cpu, offset=offset, value=value):
                    bad = bytearray(data)
                    struct.pack_into("<I", bad, offset, value)
                    struct.pack_into("<I", bad, len(data) - 4, crc32c(bad[:-4]))
                    path.write_bytes(bad)
                    result = run(KERN, "audit", path)
                    self.assertEqual(result.returncode, 1)
                    self.assertIn(b"E48", result.stderr)
            for i in [0, entry, len(data) - 1]:
                bad = bytearray(data)
                bad[i] ^= 1
                path.write_bytes(bad)
                self.assertEqual(run(KERN, "audit", path).returncode, 1)

    def test_preserve_inputs(self):
        self.out.write_bytes(b"keep")
        with self.assertRaises(ValueError):
            build.build(self.src, self.src, "x86_64-linux")
        for limit in (-1, (512 << 20) + 1, True):
            with self.assertRaises(ValueError):
                build.build(self.src, self.out, "x86_64-linux", output_limit=limit)
        with self.assertRaises(subprocess.CalledProcessError):
            self.src.write_text("task {")
            build.build(self.src, self.out, "x86_64-linux")
        self.assertEqual(self.out.read_bytes(), b"keep")

    def test_outline_storage(self):
        root = KERN.parent
        for cpu in build.CPUS:
            result = run(
                sys.executable,
                "-B",
                "-m",
                "rune.paint.build",
                "--outline",
                root / "rune/paint/arrow.kn",
                "--target",
                cpu + "-linux",
                "-o",
                self.out,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            cmd = [self.out] if cpu == "x86_64" else ["qemu-aarch64-static", self.out]
            original = run(*cmd)
            self.assertEqual(original.returncode, 0)
            self.assertEqual(len(original.stdout), 9 * 8 * 4)
            extra = run(*cmd, data=b"x")
            self.assertEqual((extra.returncode, extra.stdout), (0, original.stdout))
            image = self.out.read_bytes()
            phoff = struct.unpack_from("<Q", image, 32)[0]
            step, count = struct.unpack_from("<HH", image, 54)
            allocated = sum(
                struct.unpack_from("<Q", image, pos + 40)[0]
                for pos in range(phoff, phoff + count * step, step)
                if struct.unpack_from("<I", image, pos)[0] == 1
            )
            self.assertLess(allocated, build.INPUT_LIMIT + (1 << 20))

    def test_terminal_branches(self):
        self.src.write_text("""task {
          buf b[1];
          proc main() {
            if read(0,b,0,1)==0 { return 4; }
            else {
              write(1,b,0,1);
              if b[0]==0 { return 7; } else { return 0; }
            }
          }
        }""")
        cases = [(b"", 4, b""), (b"\0", 7, b""), (b"Z", 0, b"Z")]
        for cpu in build.CPUS:
            module, _, _ = build.module(self.work, self.src, cpu)
            for system in ("linux", "macos", "windows"):
                target = f"{cpu}-{system}"
                exe = self.work / target
                with self.subTest(target=target):
                    build.build(self.src, exe, target, input_limit=1, output_limit=1)
                    self.assertIn(module, exe.read_bytes())
            linux = self.work / f"{cpu}-linux"
            cmd = [linux] if cpu == "x86_64" else ["qemu-aarch64-static", linux]
            for data, status, output in cases:
                with self.subTest(cpu=cpu, data=data):
                    result = run(*cmd, data=data)
                    self.assertEqual(
                        (result.returncode, result.stdout), (status, output)
                    )

    def test_long_prefixes(self):
        # The x86 comparison can share a private dispatch byte across
        # calls. Exercise cold, repeated and late mismatches in one task.
        self.src.write_text("""task {
          buf a[8193];
          buf out[24];
          proc main() {
            let n=read(0,a,0,len(a));
            var i=0;
            while i<8 {
              store64(out,0,bitcast_u64(findbytes.prefix(a,1,n-1,4)));
              store64(out,8,bitcast_u64(cmpbytes.prefix(a,1,n-1)));
              store64(out,16,bitcast_u64(sadbytes.prefix(a,1,n-1)));
              write(1,out,0,24);
              i+=1;
            }
            return 0;
          }
        }""")
        sizes = [1, 2, 4, 5, 16, 17, 32, 33, 34, 64, 65, 128, 129, 130,
                 256, 257, 384, 385, 4096, 4097, 8192, 8193]
        for cpu in build.CPUS:
            build.build(self.src, self.out, cpu+"-linux", input_limit=8193, output_limit=192)
            cmd = [self.out] if cpu == "x86_64" else ["qemu-aarch64-static", self.out]
            for n in sizes:
                for data in (b"x"*n, b"x"*(n-1)+b"y", b"x"*(n-1)+b"\x00",
                             bytes(i%251 for i in range(n))):
                    with self.subTest(cpu=cpu, n=n, tail=data[-1]):
                        hit = data.find(data[:4], 1) if n >= 5 else -1
                        left, right = data[1:], data[:-1]
                        order = (left > right) - (left < right)
                        sad = sum(abs(x-y) for x, y in zip(left, right, strict=True))
                        record = struct.pack("<qqq", n if hit < 0 else hit, order, sad)
                        result = run(*cmd, data=data)
                        self.assertEqual((result.returncode, result.stdout, result.stderr),
                                         (0, record*8, b""))

    def test_binary_pipes(self):
        payload = bytes(range(256)) * 513
        for cpu in build.CPUS:
            target = cpu + "-linux"
            cmd = [self.out] if cpu == "x86_64" else ["qemu-aarch64-static", self.out]
            for source, cap, cases in [
                (COPY, len(payload), [(b"", 0), (payload, 0), (payload + b"x", 2)]),
                (COPY, len(payload) - 1, [(payload, 2)]),
                (
                    COPY.replace("return 0;", "return 64;"),
                    len(payload),
                    [(payload, 64)],
                ),
                (COPY.replace("return 0;", "return -1;"), len(payload), [(payload, 2)]),
                (COPY, 0, [(b"", 0), (b"X", 2)]),
            ]:
                self.src.write_text(source)
                build.build(
                    self.src,
                    self.out,
                    target,
                    input_limit=len(payload),
                    output_limit=cap,
                )
                for data, status in cases:
                    with self.subTest(
                        target=target, length=len(data), status=status, capacity=cap
                    ):
                        result = run(*cmd, data=data)
                        self.assertEqual(result.returncode, status, result.stderr)
                        self.assertEqual(result.stdout, data if status == 0 else b"")
                if source == COPY and cap == len(payload):
                    reader, writer = os.pipe()
                    os.close(reader)
                    with os.fdopen(writer, "wb") as pipe:
                        self.assertEqual(
                            run(*cmd, data=b"x", stdout=pipe).returncode, 2
                        )


if __name__ == "__main__":
    unittest.main()
