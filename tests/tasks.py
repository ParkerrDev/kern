"""Exercise language and runtime checks on actual task executables."""
from pathlib import Path
import subprocess
import tempfile
import unittest


def run(command, status=0):
    proc = subprocess.run(command, capture_output=True, timeout=10)
    if proc.returncode != status:
        raise AssertionError((command, proc, status))
    return proc


class Tasks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir="build")
        self.addCleanup(temp.cleanup)
        self.src = Path(temp.name) / "program.kn"
        self.program = self.src.with_suffix(".elf")

    def compile(self, source, target, flags, expected=0):
        self.src.write_text(source)
        return run(["./kern-cross", "build", self.src, "--target", target, *flags, "-o",
                    self.program], expected)

    def test_compact_io(self):
        import struct
        from task_io import extract

        extract(self.src.parent.resolve(), "x86_64")
        full = (self.src.parent / "io.bin").read_bytes()
        offsets = struct.unpack_from("<9I", full)
        # The signed formatter ends with a short jump to the shared flush.
        signed = full[offsets[6]:offsets[7]-2]
        self.assertEqual(full[offsets[7]-2], 0xeb)
        scalar = full[offsets[1]:offsets[2]]
        openat = bytes.fromhex("b8 01 01 00 00 0f 05")
        self.assertEqual(full.count(openat), 1)
        source = "task {buf b[8];proc main(){number(1,0u);return b[0];}}"
        self.compile(source, "x86_64", ["--io"])
        direct = self.program.read_bytes()
        start = direct.index(full)
        self.compile(source, "x86_64", ["--io", "--opt"])
        small = self.program.read_bytes()
        self.assertLess(len(small), len(direct))
        for body in (scalar, openat, signed):
            self.assertNotIn(body, small)
        self.assertEqual(run([self.program]).stdout, b"0")
        calls = """task {buf b[8];proc main(){
            if argc()==1 {number(1,1);return open(b,1);}
            number(1,2);return open(b,2);
        }}"""
        self.compile(calls, "x86_64", ["--io", "--opt"])
        image = self.program.read_bytes()
        self.assertNotIn(scalar, image)
        self.assertEqual(image.count(openat), 1)
        self.assertEqual(image.count(signed), 1)
        entries = struct.unpack_from("<9I", image, start)
        jump = image.index(signed) + len(signed)
        self.assertEqual(image[jump], 0xe9)
        target = jump + 5 + struct.unpack_from("<i", image, jump + 1)[0]
        self.assertTrue(start + entries[7] < target < start + entries[8])
        self.assertEqual(image[target], 0xe8)

    def test_io_first_use(self):
        source = """task {buf path[4097];buf data[16];proc main(){
            if argc()==1 {
                number(1,0);
                try let probe=open(path,0) else {return errno();}
                return probe;
            }
            let n=arg(1,path);
            try let fd=open(path,n) else {return errno();}
            let size=read(fd,data,0,16);
            close(fd);
            write(1,data,0,size);
            number(1,-9223372036854775808);
            byte(1,10);
            number(1,18446744073709551615u);
            if argc()==3 {number(-1,42);}
            return 0;
        }}"""
        data = self.src.with_suffix(".dat")
        data.write_bytes(b"\x00ok\n")
        expected = data.read_bytes() + b"-9223372036854775808\n18446744073709551615"
        for arch, runner in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
            for flags in ([], ["--opt"]):
                with self.subTest(arch=arch, flags=flags):
                    self.compile(source, arch, ["--io", *flags])
                    run(["./kern-cross", "audit", self.program])
                    for args, status, output in (([], 22, b"0"), ([""], 22, b""),
                                                 ([str(data)+"x"], 2, b""),
                                                 (["x"*4096], 36, b""), ([data], 0, expected)):
                        result = run([*runner, self.program, *args], status)
                        self.assertEqual((result.stdout, result.stderr), (output, b""))
                    failure = run([*runner, self.program, data, "badfd"], 2)
                    self.assertEqual(failure.stdout, expected)
                    self.assertIn(b"task failed", failure.stderr)

    def test_task_checksum(self):
        # Both CPU profiles must check the same bytes, including all tail lengths.
        for size in range(1, 9):
            message = "A"*size
            source = 'task {proc main(){say("'+message+'"); return 0;}}'
            self.compile(source, "x86_64", ["--io", "--opt"])
            image = self.program.read_bytes()
            for cpu in ("qemu64,-sse4.2", "max"):
                command = ["qemu-x86_64-static", "-cpu", cpu, self.program]
                self.program.write_bytes(image)
                self.assertEqual(run(command).stdout, message.encode()+b"\n")
                damaged = bytearray(image)
                damaged[-5] ^= 1
                self.program.write_bytes(damaged)
                self.assertEqual(run(command, 65).stdout, b"")

    def test_candidate(self):
        # Use a seed and byte patterns outside the timed random streams.
        from math import gcd, isqrt
        from itertools import pairwise

        source = Path("evaluation/leaderboard/candidate.kn").read_text()
        seed = 0
        n = 1000000+seed
        prime = bytearray([1])*(n+1)
        for p in range(2, isqrt(n)+1):
            if prime[p]:
                prime[p*p::p] = bytes(len(range(p*p, n+1, p)))
        expected = [seed, seed*pow(48271, 3000000, 2147483647)%2147483647,
                    sum(gcd(i+seed, 360360) for i in range(1, 150001)), sum(prime[2:])]
        data = b"\xff\0"*(1<<19)
        for arch, prefix in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
            for flags in ([], ["--opt"]):
                self.compile(source, arch, ["--io", *flags])
                for mode, value in enumerate(expected):
                    result = run([*prefix, self.program, str(mode), str(seed)])
                    self.assertEqual(result.stdout, f"{value}\n".encode())
                # Each block is constant with one difference at its boundary.
                blocks = b"".join(bytes([i])*32768 for i in range(32))
                for stream in (data, blocks, data[:-1], blocks[:32768]):
                    result = subprocess.run([*prefix, self.program, "4", "7"], input=stream,
                                            timeout=10, capture_output=True, check=True)
                    total = sum(abs(a-b) for a,b in pairwise(b"\x07"+stream)) if len(stream)==len(data) else -1
                    self.assertEqual(result.stdout, f"{total}\n".encode())

    def test_rejected(self):
        valid = 'task {proc main(){return 0;}}'
        net = 'task net {buf b[4]; proc main(){'
        opaque = 'task net {secret key;buf b[4];proc main(){'
        tail = ' else { return errno(); } return 0;}}'
        both = ["--io", "--net"]
        self.program.write_bytes(b"previous")
        for src, flags, code in [
                (valid, [], "E70"), (valid, ["--io", "--raw"], "E70"),
                (valid, both, "E79"),
                (net+"return len(b);}}", ["--net"], "E70"),
                (net+"return len(b);}}", ["--io"], "E79"),
                (net+"return len(b);}}", [*both, "--raw"], "E70"),
                (net+"try net(3,b,4,0)"+tail, both, "E78"),
                (net+"try let x=net(4,b,4,0)"+tail, both, "E78"),
                (net+"try net(10,b,4,0)"+tail, both, "E78"),
                (net+"try net(11,b,4,0)"+tail, both, "E79"),
                (net+"try net(argc(),b,4,0)"+tail, both, "E79"),
                (net+"return net(3,b,4,0);}}", both, "E71"),
                (opaque+"return findbyte(key,0,1,1);}}", both, "E82"),
                (opaque+"return findbyte(key,0,1,1,0);}}", both, "E82"),
                (opaque+"return rfindbyte(key,0,1,1);}}", both, "E82"),
                (opaque+"return countbyte(key,0,1,1);}}", both, "E82"),
                (opaque+"return findrun(b,0,1,key,1);}}", both, "E82"),
                (opaque+"return findrun(key,0,1,b,1);}}", both, "E82"),
                (opaque+"return findbytes(b,0,1,key,0,1);}}", both, "E82"),
                (opaque+"return findbytes(key,0,1,b,0,1);}}", both, "E82"),
                (opaque+"copybytes(b,0,key,0,1);return 0;}}", both, "E82"),
                (opaque+"copybytes(key,0,b,0,1);return 0;}}", both, "E82"),
                (opaque+"try let d=childdir(0,key,0,1)"+tail, both, "E82"),
                (opaque+"try let d=searchdir(0,key,0,1)"+tail, both, "E82"),
                (opaque+"try dirmeta(0,key)"+tail, both, "E82"),
                (opaque+"try childmeta(0,b,0,1,key)"+tail, both, "E82"),
                (opaque+"return shl(key,1);}}", both, "E82"),
                (opaque+"return ushr(1,key);}}", both, "E82"),
                ("task {proc main(){return shr(0,true);}}", ["--io"], "E10"),
                ("task {proc main(){return shl(false,1);}}", ["--io"], "E10"),
                ("task {proc main(){return ushr(1);}}", ["--io"], "E02"),
                ("task {words w[9];proc main(){try dirmeta(0,w)"+tail, ["--io"], "E75"),
                ("task {buf b[80];proc main(){try dirmeta(0,b)"+tail, ["--io"], "E12"),
                ("task {words w[10];proc main(){try let x=dirmeta(0,w)"+tail, ["--io"], "E78"),
                ("task {buf b[8];proc main(){try childdir(0,b,0,1)"+tail, ["--io"], "E78"),
                ("task {buf b[8];proc main(){try searchdir(0,b,0,1)"+tail, ["--io"], "E78"),
                ("task {buf b[8];words w[9];proc main(){try childmeta(0,b,0,1,w)"+tail, ["--io"], "E75"),
                ("task {buf b[8];words w[10];proc main(){try let x=childmeta(0,b,0,1,w)"+tail, ["--io"], "E78"),
                ("task {buf b[8];words w[10];proc main(){return childmeta(0,b,0,1,w);}}", ["--io"], "E71"),
                ("task {words w[10];proc main(){try let d=childdir(0,w,0,1)"+tail, ["--io"], "E74"),
                ("task {words w[10];proc main(){try let d=searchdir(0,w,0,1)"+tail, ["--io"], "E74"),
                ("task {buf b[8];proc main(){return childdir(0,b,0,1);}}", ["--io"], "E71"),
                ("task {buf b[8];proc main(){return searchdir(0,b,0,1);}}", ["--io"], "E71"),
                ("task {words w[10];proc main(){return dirmeta(0,w);}}", ["--io"], "E71"),
                (net+"try net(4,b,4,0) else { warn(\"failed\"); } return 0;}}", both, "E78"),
                (net.replace(" net", "")+"try net(4,b,4,0)"+tail, ["--io"], "E79"),
                (valid, ["--io", "--laws", "examples/laws.kn"], "E70"),
                (valid, ["--io", "--strict", "--laws", "examples/laws.kn"], "E70"),
                ("fn main()=0", ["--io"], "E70"),
                ("task {buf a[0]; proc main(){return len(a);}}", ["--io"], "E75"),
                ("task {words a[67108864]; proc main(){return len(a);}}", ["--io"], "E75"),
                ("task {proc main(){return main();}}", ["--io"], "E17"),
                ("task {proc main(){let x=0; x=1; return x;}}", ["--io"], "E73"),
                ("task {proc main(){var x=1; return 0;}}", ["--io"], "E16"),
                ("task {proc main(){var x=1; var x=2; return x;}}", ["--io"], "E15"),
                ("task {proc main(){if 1 {return 1;} return 0;}}", ["--io"], "E12"),
                ("task {proc main(){return true;}}", ["--io"], "E10"),
                ("task {proc main(){return 0; return 1;}}", ["--io"], "E77"),
                ("task {proc main(){}}", ["--io"], "E72"),
                ("task {proc main(x){return x;}}", ["--io"], "E76"),
                ("task {proc main(){return asm(0) \"nop\";}}", ["--io"], "E71"),
                ("task {words a[2];proc main(){return read(0,a,0,1);}}", ["--io"], "E74"),
                ("task {words w[4];proc main(){return findbyte(w,0,4,1);}}", ["--io"], "E74"),
                ("task {words w[4];proc main(){return findbyte(w,0,4,1,2);}}", ["--io"], "E74"),
                ("task {buf b[4];proc main(){return findbyte(b,0,4,1,true);}}", ["--io"], "E10"),
                ("task {words w[4];proc main(){return rfindbyte(w,0,4,1);}}", ["--io"], "E74"),
                ("task {words w[4];proc main(){return countbyte(w,0,4,1);}}", ["--io"], "E74"),
                ("task {buf b[4];words w[4];proc main(){return findbytes(b,0,1,w,0,1);}}", ["--io"], "E74"),
                ("task {buf b[4];proc main(){return findbytes(b,0,true,b,0,1);}}", ["--io"], "E10"),
                ("task {words w[4];buf b[4];proc main(){copybytes(w,0,b,0,4);return 0;}}", ["--io"], "E74"),
                ("task {buf b[4];words w[4];proc main(){copybytes(b,0,w,0,4);return 0;}}", ["--io"], "E74"),
                ("task {buf b[4];proc main(){return copybytes(b,0,b,0,4);}}", ["--io"], "E71"),
                ("task {buf b[4];proc main(){findbyte(b,0,4,0);return 0;}}", ["--io"], "E71"),
                ("task {buf b[4];proc main(){return findbyte(b,0,4,true);}}", ["--io"], "E10"),
                ("task {buf b[4];proc main(){try copybytes(b,0,b,0,1) else {return 1;} return 0;}}", ["--io"], "E78"),
                ("task {buf a[4];proc main(){read(0,a,0,1);return 0;}}", ["--io"], "E71")]:
            for target in ("x86_64", "aarch64"):
                with self.subTest(target=target, src=src, flags=flags):
                    result = self.compile(src, target, flags, 1)
                    self.assertIn(code.encode(), result.stderr)
                    self.assertEqual(self.program.read_bytes(), b"previous")

    def execute(self, source, status, output):
        for arch, runner in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
            with self.subTest(arch=arch, source=source):
                self.compile(source, arch, ["--io", "--no-solver"])
                run(["./kern", "audit", self.program])
                result = run([*runner, self.program], status)
                self.assertEqual(result.stdout, output)
                self.assertEqual(bool(result.stderr), status == 2)
                image = bytearray(self.program.read_bytes())
                image[180] ^= 1
                self.program.write_bytes(image)
                self.assertEqual(run([*runner, self.program], 65).stdout, b"")

    def test_directory_operations(self):
        source = """task {buf b[32];words w[10];
          proc main(){
            if false { try dirmeta(-1,w) else {return 1;} }
            let n=put(b,0,"./utilities");
            try let root=dir(b,1,0) else {return 3;}
            try childmeta(root,b,2,n-2,w) else {return 10;}
            if bit(w[0],61440)!=16384 {return 11;}
            let inode=w[6];
            try let fd=childdir(root,b,2,n-2) else {return 4;}
            close(root);
            try dirmeta(fd,w) else {return 5;}
            close(fd);
            if bit(w[0],61440)!=16384 || w[6]!=inode {return 6;}
            try dirmeta(fd,w) else {return errno();}
            return 7;
          }
        }"""
        self.execute(source, 9, b"")
        self.execute('task {buf b[2];proc main(){try let fd=childdir(0,b,1,2) '
                     'else {return errno();} return fd;}}', 22, b"")

    def test_shift_evaluation(self):
        self.execute("""task {var seen;
          proc step(x){ seen=seen*10+x; return x; }
          proc main(){
            let lhs=shl(step(3),step(2));
            if lhs!=12 || seen!=32 {return 4;}
            if false && shl(1,63)==0 {return 5;}
            if true || shr(1,64)==0 {number(1,ushr(shl(-1,63),shr(126,1)));}
            return 0;
          }
        }""", 0, b"1")

    def test_failures_stop_execution(self):
        self.execute('task {buf a[2]; proc main(){return put(a,1,"ab");}}', 2, b"")
        self.execute('task {buf a[2]; proc main(){return put(a,-1,"a");}}', 2, b"")
        self.execute('task {buf a[2]; proc main(){let n=put(a,0,"ab"); write(1,a,0,n); return 0;}}', 0, b"ab")
        for body in ["b[-1]=1;", "b[4]=0;", "b[0]=256;", "b[1]=-1;", "w[4]=1;",
                     "number(1,b[4]);", "number(1,w[-1]);", "write(1,b,3,2);",
                     "number(1,9223372036854775807+1);", "number(1,-9223372036854775808-1);",
                     "number(1,9223372036854775807*2);", "number(1,-(-9223372036854775808));",
                     "number(1,7/0);", "number(1,-9223372036854775808%-1);", "number(1,arg(999,b));", "bad();", "close(-1);", "byte(1,256);"]:
            source = ("task {buf b[4]; words w[4]; proc bad(){return 1;} proc main(){"
                      "if false {bad();} w[0]=b[0]; if w[0]!=0 {return 3;} " + body + 'say("escaped"); return 0;}}')
            self.execute(source, 2, b"")

    def test_checked_slices(self):
        for args in ["-1,b,0,0", "0,b,-1,0", "0,b,0,-1", "1,b,0,4", "0,b,3,2",
                     "5,b,0,0", "0,b,5,0", "1,b,1,9223372036854775807"]:
            self.execute("task {buf b[4];proc main(){copybytes(b,"+args+");return 0;}}", 2, b"")
        for args in ["-1,0,1", "0,-1,1", "1,4,0", "5,0,1", "0,0,-1", "0,0,256",
                     "0,1,4294967296", "1,9223372036854775807,0", "9223372036854775807,1,1"]:
            for op in ("findbyte", "rfindbyte", "countbyte"):
                self.execute("task {buf b[4];proc main(){return "+op+"(b,"+args+");}}", 2, b"")
        for args in ["-1,0,p,0,0", "0,-1,p,0,1", "5,0,p,0,0", "4,1,p,0,0",
                     "0,0,p,-1,0", "0,4,p,0,-1", "0,0,p,9,0", "0,0,p,7,2",
                     "1,9223372036854775807,p,0,1", "0,1,p,1,9223372036854775807"]:
            self.execute("task {buf b[4];buf p[8];proc main(){return findbytes(b,"+args+");}}", 2, b"")

    def test_copy_overlap(self):
        data = bytearray(range(64))
        changes = [(3, 0, 61), (0, 1, 63), (2, 2, 17), (64, 64, 0), (32, 0, 32), (4, 2, 3)]
        output = bytearray()
        source = """task {buf b[64];buf c[65];proc main(){
            if false {copybytes(c,1,b,0,findbyte(b,0,64,1));}
            var i=0;
            while i<64 {b[i]=i; i=i+1;}
        """
        for dst, src, n in changes:
            data[dst:dst+n] = data[src:src+n]
            source += f"copybytes(b,{dst},b,{src},{n});write(1,b,0,64);"
            output.extend(data)
        source += "copybytes(c,1,b,0,findbyte(b,0,64,255));write(1,c,0,65);return 0;}}"
        self.execute(source, 0, output+b"\0"+data)

    def test_findbyte_boundaries(self):
        data = bytes((i*57) % 256 for i in range(65))
        expected = bytearray()
        for start in (0, 1, 7, 15, 16, 17, 32, 64, 65):
            for n in range(66-start):
                for value in (0, 1, 255, data[16], data[32], data[64]):
                    found = data.find(bytes([value]), start, start+n)
                    expected.append(found if found >= 0 else start+n)
        self.execute("""task {buf b[65];proc scan(start){
            var n=0;
            while n<=65-start {
              byte(1,findbyte(b,start,n,0)); byte(1,findbyte(b,start,n,1));
              byte(1,findbyte(b,start,n,255)); byte(1,findbyte(b,start,n,b[16]));
              byte(1,findbyte(b,start,n,b[32])); byte(1,findbyte(b,start,n,b[64]));
              n=n+1;
            }
            return 0;
          }
          proc main(){
            var i=0; while i<len(b) {b[i]=(i*57)%256; i=i+1;}
            scan(0);scan(1);scan(7);scan(15);scan(16);scan(17);scan(32);scan(64);scan(65);
            b[20]=255;b[21]=255;b[40]=255;byte(1,findbyte(b,2,63,255));
            return 0;
          }}""", 0, expected+bytes([20]))

    def test_slice_search(self):
        # All starts and ends, including an incomplete vector tail. The
        # first candidate for "abcde" agrees at both ends and the middle.
        text = "a"*17 + "axcyeabcdeababaac" + "f"*15 + "abcde" + "a"*11
        data = b"\0"+text.encode()+b"\xff"
        patterns = b"abcdeababa"
        expected = bytearray()
        for start in range(len(data)+1):
            for end in range(start, len(data)+1):
                segment = data[start:end]
                for c in (0, 97, 255):
                    last = segment.rfind(bytes([c]))
                    expected.extend([end if last < 0 else start+last, segment.count(c)])
                for needle in (b"", b"a", b"ab", b"aba", b"abcd", b"abcde", patterns, data[1:18]):
                    pos = segment.find(needle)
                    expected.append(end if pos < 0 else start+pos)
        source = '''task {buf b[67];buf p[10];
          proc check(i,n,c){
            byte(1,rfindbyte(b,i,n,c));
            byte(1,countbyte(b,i,n,c));
            return 0;
          }
          proc main(){
            if false {return findbytes(b,0,67,p,0,10);}
            let last=put(b,1,"TEXT"); b[last]=255;
            let width=put(p,0,"abcdeababa");
            var i=0;
            while i<=len(b) {
              var n=0;
              while n<=len(b)-i {
                check(i,n,0); check(i,n,97); check(i,n,255);
                byte(1,findbytes(b,i,n,p,width,0));
                byte(1,findbytes(b,i,n,p,0,1));
                byte(1,findbytes(b,i,n,p,0,2));
                byte(1,findbytes(b,i,n,p,5,3));
                byte(1,findbytes(b,i,n,p,0,4));
                byte(1,findbytes(b,i,n,p,0,5));
                byte(1,findbytes(b,i,n,p,0,width));
                byte(1,findbytes(b,i,n,b,1,17));
                n=n+1;
              }
              i=i+1;
            }
            return 0;
          }}'''
        self.assertEqual(len(data), 67)
        self.execute(source.replace("TEXT", text), 0, expected)

    def test_long_binary_slices(self):
        # More than 255 matches in adjacent lanes, a long overlapping
        # pattern and a match in the last legal slot of the search slice.
        self.execute('''task {
            buf b[8192]; buf p[513];
            proc main(){
              b[8191]=255; p[512]=255;
              number(1,countbyte(b,1,8191,0));byte(1,10);
              let width=rfindbyte(p,0,len(p),255)+1;
              let index=findbytes(b,0,len(b),p,0,width);
              number(1,index);byte(1,10);
              number(1,findbytes(b,0,len(b)-1,p,0,width));byte(1,10);
              number(1,findbytes(b,1,len(b)-1,b,index,width));byte(1,10);
              number(1,findbytes(b,findbyte(b,0,len(b),255),1,p,width-1,1));
              return 0;
            }}''', 0, b"8190\n7679\n8191\n7679\n8191")

    def test_compute_and_short_circuit(self):
        self.execute("""task {
            buf b[2]; words w[2]; var state;
            proc sum(a,c){return a+c;}
            proc main(){
              let ok=true; var v=false;
              if !ok || (v && b[9]==0) {return 2;}
              b[1]=255; w[0]=-9223372036854775808;
              while state<2 {number(1,sum(state,b[state])); byte(1,10); state=state+1;}
              number(1,w[0]); byte(1,10); number(1,-(7*6)); byte(1,10);
              return 0;
            }}""", 0, b"0\n256\n-9223372036854775808\n-42\n")

    def test_comparison_values_and_branches(self):
        # Exercise the same comparisons as values, conditional jumps and
        # inputs to short-circuit joins. The skipped branches must not trap.
        self.execute("""task {
            proc compare(x,y) {
              let less=x<y;
              if x>=y {return 1;}
              if x>y {return 2;}
              if x==y {return 3;}
              if x!=y && less {if x<=y {return 0;}}
              return 4;
            }
            proc main(){
              let a=compare(-9223372036854775808,9223372036854775807);
              if a!=0 || a==0 && 1<0 {return 5;}
              if a<0 && 1/0==0 {return 6;}
              if a==0 || 1/0==0 {return compare(7,7);}
              return 7;
            }}""", 1, b"")

    def test_direct_operands_and_overflow(self):
        self.execute("""task {
            proc calc(x,y) {return (x+y)*y-(x-3)*-2;}
            proc main(){
              let k=-2147483648;
              number(1,calc(11,4)); byte(1,10);
              number(1,2147483648+k); byte(1,10);
              number(1,2147483648- -2147483648); byte(1,10);
              number(1,35/(2+3)+35%4); byte(1,10);
              return 0;
            }}""", 0, b"76\n0\n4294967296\n10\n")
        for rhs in ("9223372036854775807+x", "-9223372036854775808-x",
                    "9223372036854775807*x", "-9223372036854775808/(x-3)"):
            self.execute("task {proc main(){let x=2; number(1," + rhs + "); return 0;}}", 2, b"")

    def test_checked_task_helpers(self):
        src = """fn spend(left,n) ens out==-1 || (out>=0 && out+n==left) =
          if n<0 || n>left { -1 } else { left-n }
        fn positive(x):bool = x>0
        never over(left,n) = spend(left,n)>=0 && n>left
        task {
          buf b[8];
          proc main() {
            let n=read(0,b,0,len(b));
            if positive(n) {
              number(1,spend(7,n));
              write(1,b,0,n);
            }
            return 0;
          }
        }"""
        for arch, runner in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
            self.compile(src, arch, ["--io"])
            clean = self.program.read_bytes()
            for data, expected in [(b"", b""), (b"a", b"6a"), (b"code", b"3code"),
                                   (b"abcdefgh", b"-1abcdefgh")]:
                p = subprocess.run([*runner, self.program], input=data, timeout=5, capture_output=True)
                self.assertEqual((p.returncode, p.stdout, p.stderr), (0, expected, b""))
            errors = [
                (src.replace("left-n", "left+n"), [], "E30"),
                (src.replace("n>left\n", "n<=left\n"), [], "E35"),
                (src, ["--no-solver"], "E47"),
                (src.replace("left,n) ens", "left,n) req n>0 ens"), [], "E80"),
                (src.replace("positive(x)", "positive(x:u8)"), [], "E80"),
                (src.replace("positive(x):bool = x>0", "positive(x:bool):bool = x"), [], "E80"),
                (src.replace("positive(n)", "positive(true)"), [], "E10"),
                (src.replace("if positive(n)", "positive(n); if true"), [], "E10"),
                ("fn main()=0\n"+src, [], "E80"),
                ("def hidden(x)=x\ntask {proc main(){return hidden(0);}}", [], "E17"),
                ("fn spare(x)=x\ntask {proc main(){return 0;}}", [], "E16"),
                (src.replace("return 0;", "return positive(n);"), [], "E10"),
            ]
            for text, flags, code in errors:
                with self.subTest(arch=arch, code=code, source=text):
                    failure = self.compile(text, arch, ["--io", *flags], 1)
                    self.assertIn(code.encode(), failure.stderr)
                    self.assertEqual(clean, self.program.read_bytes())


if __name__ == "__main__":
    unittest.main(verbosity=2)
