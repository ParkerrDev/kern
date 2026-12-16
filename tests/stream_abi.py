"""Emulate the stream entry point inside each linked desktop executable."""

import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

import unicorn as uc
from desktop_abi import (
    CANARY,
    CODE,
    CPUS,
    INPUT,
    OUTPUT,
    PAGE,
    RETURN,
    RW,
    TOP,
    caller,
)
from native.stream import build, link
from unicorn import x86_const

SCRATCH = 5 << 32
PROBE = """task {
  buf data[54];

  proc dispatch(op) {
    if op == 1 { return 9223372036854775807 + op; }
    if op == 2 { return i64(f64(1) / f64(op)); }
    if op == 3 { return read(1, data, 0, 1); }
    if op == 4 { write(0, data, 0, 1); return 0; }
    if op == 5 { return read(0, data, -1, 1); }
    if op == 6 { write(1, data, 53, 2); return 0; }
    if op == 7 { return read(0, data, 53, 2); }
    if op == 8 { write(1, data, 0, -1); return 0; }
    if op == 9 { return 256; }
    if op == 10 { return -1; }
    if op == 11 { return 255; }
    if op == 12 { return read(0, data, 0, -1); }
    if op == 13 { write(1, data, -1, 1); return 0; }
    if op == 14 { return read(0, data, 9223372036854775807, 0); }
    if op == 15 { copybytes(data, 0, data, 53, 2); return 0; }
    if op == 16 { return i64(f32(9) / f32(3)); }
    if op == 17 { return i64(to_bits(from_bits32(3u) + from_bits32(2u))); }
    if op == 18 { return i64(f64(1) / f64(0)); }
    if op == 19 { try let n=read(0,data,53,2) else {return errno();} return n; }
    if op == 20 { try let n=read(1,data,0,1) else {return errno();} return n; }
    if op == 21 { try let n=read(1,data,53,2) else {return errno();} return n; }
    if op == 22 { return 10 + bit(findbytes.prefix(data,54,0,55),1); }
    if op == 23 { return 10 + bit(cmpbytes.prefix(data,54,1),1); }
    if op == 24 { return 10 + bit(sadbytes.prefix(data,0,-1),1); }
    if op == 25 { return 10 + bit(findbytes(data,53,2,data,0,0),1); }
    if op == 26 { return 10 + bit(cmpbytes(data,0,data,53,2),1); }
    if op == 27 { return 10 + bit(sadbytes(data,0,data,-1,0),1); }
    if op == 28 { return 10+bit(findbyte(data,54,0,256),1); }
    if op == 29 { return 10+bit(findbyte(data,54,0,0,-1),1); }
    if op == 30 { return 10+bit(rfindbyte(data,53,2,1),1); }
    if op == 31 { return 10+bit(countbyte(data,0,0,-1),1); }
    if op == 32 { return 10+bit(putnum(data,53,-1),1); }
    if op == 33 { return 10+bit(putnum(data,-1,1u),1); }
    if op == 34 { try let x=parse64(data,54,1) else {return errno();} return 10+bit(x,1); }
    if op == 35 { try let x=parse64(data,54,0) else {return errno();} return 10+bit(x,1); }
    if op == 36 {
      let n=putnum(data,0,9223372036854775808u);
      try let x=parse64(data,0,n) else {return errno();}
      return 10+bit(x,1);
    }
    if op == 37 {
      let n=putnum(data,0,-75);
      try let x=parse64(data,0,n) else {return 1;}
      if x==-75 {return 0;}
      return 1;
    }
    return 64;
  }

  proc main() {
    if read(0, data, 0, 1) == 0 { return 64; }
    if data[0] != 0 { return dispatch(data[0]); }
    let first = read(0, data, 2, 3);
    let last = read(0, data, 5, 49);
    copybytes(data, 1, data, 2, first);
    write(1, data, 1, first);
    write(1, data, 5, last);
    write(1, data, 54, 0);
    return read(0, data, 54, 0);
  }
}
"""


def linked(work, cpu, system, module, storage, entry, *, chunks=False):
    obj = build.assemble(work, cpu, system, storage, entry, len(module))
    exe = work / ("probe.exe" if system == "windows" else "probe")
    link.build(work, cpu, system, obj, exe, storage, 64, 64, chunks=chunks)
    image = exe.read_bytes()
    if system == "linux":
        section = work / "text.bin"
        subprocess.run(
            ["llvm-objcopy", "--only-section=.text", "-O", "binary", obj, section],
            check=True,
            timeout=10,
        )
        text = section.read_bytes()
    else:
        raw = obj.read_bytes()
        # First section in the COFF file or Mach-O LC_SEGMENT_64.
        header, name, offset = (
            (20, b".text", 20) if system == "windows" else (104, b"__text", 48)
        )
        if raw[header : header + 8].rstrip(b"\0") != name:
            raise AssertionError("cannot locate stream bridge text")
        (start,) = struct.unpack_from("<I", raw, header + offset)
        text = raw[start:]
    payload = text.index(module)
    bridge = text[: payload + len(module)]
    if not payload or image.count(bridge) != 1:
        raise AssertionError("linked bridge differs from the assembled code")
    return bridge, payload


class StreamABI(unittest.TestCase):
    def machine(self, cpu, system, code):
        vm, reg, pc, sp, result, saved = caller(cpu, system, ())
        if cpu == "aarch64":
            arg = "X0"
            controls = {"FPCR": 0x3000000, "FPSR": 0x8000000}
        else:
            arg = "RCX" if system == "windows" else "RDI"
            controls = {"MXCSR": 0xDFE0}
            vm.hook_add(
                uc.UC_HOOK_INSN,
                lambda *_: self.fail("syscall in stream code"),
                None,
                1,
                0,
                x86_const.UC_X86_INS_SYSCALL,
            )
        vm.hook_add(uc.UC_HOOK_INTR, lambda *_: self.fail("interrupt in stream code"))
        for name, value in controls.items():
            vm.reg_write(reg(name), value)
        before = {name: vm.reg_read(reg(name)) for name in [*saved, *controls]}
        vm.mem_map(
            CODE - PAGE,
            PAGE + ((len(code) + PAGE - 1) // PAGE) * PAGE,
            uc.UC_PROT_READ | uc.UC_PROT_EXEC,
        )
        vm.mem_write(CODE, code)
        return vm, reg, pc, sp, result, before, arg

    def invoke(
        self,
        cpu,
        system,
        code,
        storage,
        data,
        capacity,
        consumed,
        output,
        status,
        cursors=(0, 0),
        *,
        crc_steps=0,
        declared_length=None,
    ):
        vm, reg, pc, sp, result, before, arg = self.machine(cpu, system, code)
        read_start, write_start = cursors
        # Finish the input on an unmapped boundary so a short read cannot overfetch.
        src = INPUT + PAGE - len(data)
        vm.mem_map(INPUT, PAGE, uc.UC_PROT_READ)
        if data:
            vm.mem_write(src, data)
        guarded = CANARY * (PAGE // len(CANARY))
        vm.mem_write(OUTPUT, guarded)
        aligned = ((storage + 15) // 16) * 16
        size = ((aligned + 8 + PAGE - 1) // PAGE) * PAGE
        vm.mem_map(SCRATCH, size, RW)
        base = SCRATCH + size - aligned
        vm.mem_write(base - 8, CANARY)
        tail = b"\x5a" * (SCRATCH + size - base - storage)
        if tail:
            vm.mem_write(base + storage, tail)
        length = len(data) if declared_length is None else declared_length
        words = (src, length, read_start, OUTPUT + 8, capacity, write_start)
        vm.mem_write(base + 32, struct.pack("<6Q", *words))
        vm.reg_write(reg(arg), base)
        vm.emu_start(CODE, RETURN, count=1_000_000 + crc_steps)
        self.assertEqual(vm.reg_read(reg(pc)), RETURN)
        self.assertEqual(vm.reg_read(reg(sp)), TOP)
        shadow = 32 if (cpu, system) == ("x86_64", "windows") else 0
        self.assertEqual(vm.mem_read(TOP + shadow, 64 - shadow), (CANARY * 8)[shadow:])
        for name, value in before.items():
            self.assertEqual(vm.reg_read(reg(name)), value, name)
        self.assertEqual(vm.reg_read(reg(result)), status)
        self.assertEqual(vm.mem_read(base - 8, 40), CANARY + bytes(32))
        if tail:
            self.assertEqual(vm.mem_read(base + storage, len(tail)), tail)
        self.assertEqual(
            struct.unpack("<6Q", vm.mem_read(base + 32, 48)),
            (src, length, consumed, OUTPUT + 8, capacity, write_start + len(output)),
        )
        expected = bytearray(guarded)
        start = 8 + write_start
        expected[start : start + len(output)] = output
        self.assertEqual(vm.mem_read(OUTPUT, len(expected)), expected)

    def exercise(self, cpu, system, code, storage, payload, entry):
        for data, capacity, consumed, output, status in (
            (b"", 0, 0, b"", 64),
            (b"\0", 0, 1, b"", 0),
            (b"\0\xff", 1, 2, b"\xff", 0),
            (b"\0a\0cde", 5, 6, b"a\0cde", 0),
            (bytes(range(20)), 19, 20, bytes(range(1, 20)), 0),
            (bytes(range(35)), 34, 35, bytes(range(1, 35)), 0),
            (bytes(range(64)), 52, 53, bytes(range(1, 53)), 0),
            (b"\0abc", 2, 4, b"", 2),
            (b"\0abcdef", 5, 7, b"abc", 2),
        ):
            with self.subTest(data=data, capacity=capacity):
                self.invoke(
                    cpu, system, code, storage, data, capacity, consumed, output, status
                )
        for cursors, consumed, output, status in (
            ((1, 2), 4, b"ab", 0),
            ((5, 0), 5, b"", 2),
            ((1, 5), 4, b"", 2),
        ):
            with self.subTest(cursors=cursors):
                self.invoke(
                    cpu,
                    system,
                    code,
                    storage,
                    b"k\0ab",
                    4,
                    consumed,
                    output,
                    status,
                    cursors,
                )
        for op in range(1, 38):
            with self.subTest(op=op):
                status = {
                    11: 255,
                    16: 3,
                    17: 5,
                    19: 22,
                    20: 9,
                    21: 22,
                    35: 22,
                    36: 75,
                    37: 0,
                }.get(op, 2)
                self.invoke(
                    cpu, system, code, storage, bytes((op, 77)), 16, 1, b"", status
                )
        for index in (payload + 12, payload + entry, len(code) - 1):
            with self.subTest(corrupt=index):
                damaged = bytearray(code)
                damaged[index] ^= 1
                self.invoke(
                    cpu, system, bytes(damaged), storage, b"\0data", 16, 0, b"", 65
                )

    def test_prefix_slices(self):
        task = """task {
          buf a[64];
          buf out[10];
          proc main() {
            let n=read(0,a,0,len(a));
            out[0]=findbytes.prefix(a,1,n-1,4);
            out[1]=cmpbytes.prefix(a,1,n-1)+1;
            store64(out,2,bitcast_u64(sadbytes.prefix(a,1,n-1)));
            write(1,out,0,10);
            return 0;
          }
        }"""
        for cpu in CPUS:
            with tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                src = work / "prefix.kn"
                full = task.replace("bytes.prefix(a,1,n-1)", "bytes(a,1,a,0,n-1)")
                full = full.replace("findbytes.prefix(a,1,n-1,4)", "findbytes(a,1,n-1,a,0,4)")
                self.assertNotIn(".prefix", full)
                src.write_text(full)
                expected = build.module(work, src, cpu)
                src.write_text(task)
                module, storage, entry = build.module(work, src, cpu)
                self.assertTrue((module, storage, entry) == expected)
                for system in ("linux", "macos", "windows"):
                    with self.subTest(cpu=cpu, system=system):
                        code, _ = linked(work, cpu, system, module, storage, entry)
                        # Empty input supplies an invalid length, even for
                        # a pattern wider than the search range.
                        self.invoke(cpu, system, code, storage, b"", 10, 0, b"", 2)
                        for data in (b"x", b"abc", b"abcabca", b"aaaaa",
                                     b"\xff\0"*32, bytes(range(64)), b"abcd"*16):
                            n = len(data)
                            left, right = data[1:], data[:-1]
                            hit = data.find(data[:4], 1) if n >= 5 else -1
                            order = 2 if left > right else int(left == right)
                            sad = sum(abs(x-y) for x, y in zip(left, right, strict=True))
                            reply = struct.pack("<BBQ", n if hit < 0 else hit, order, sad)
                            self.invoke(cpu, system, code, storage, data, 10, n, reply, 0)

    def test_distinct_slices(self):
        # Each read fills its own buffer to the end. A successful search
        # returns the absolute offset in left, including the three-byte gap.
        task = """task {
          buf left[35];
          buf right[36];
          buf out[10];
          proc main() {
            if read(0,left,3,32)!=32 {return 1;}
            if read(0,right,4,32)!=32 {return 1;}
            out[0]=findbytes(left,3,32,right,4,4);
            out[1]=cmpbytes(left,3,right,4,32)+1;
            store64(out,2,bitcast_u64(sadbytes(left,3,right,4,32)));
            write(1,out,0,10);
            return 0;
          }
        }"""
        a = bytes(range(32))
        cases = (a, a[::-1], a[-4:]+a[:-4], a[1:]+b"\0", bytes(32),
                 b"\xff"*32, a[:-1]+b"\0", a[:-1]+b"\xff")
        for cpu in CPUS:
            with tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                src = work / "distinct.kn"
                src.write_text(task)
                module, storage, entry = build.module(work, src, cpu)
                for system in ("linux", "macos", "windows"):
                    code, _ = linked(work, cpu, system, module, storage, entry)
                    for b in cases:
                        with self.subTest(cpu=cpu, system=system, right=b):
                            hit = a.find(b[:4])
                            order = (a > b) - (a < b) + 1
                            sad = sum(abs(x-y) for x, y in zip(a, b, strict=True))
                            reply = struct.pack("<BBQ", 35 if hit < 0 else hit+3, order, sad)
                            self.invoke(cpu, system, code, storage, a+b, 10, 64, reply, 0)

    def test_chunk_output(self):
        # The bridge exposes its private cursor here. The host discards
        # the entire response if any step fails, even after a valid byte.
        program = """task {
          buf input[16];
          proc chunk(n){
            if n!=9 {return 8;}
            let op=input[0];
            byte(1,255);
            if op==0 {number(1,bitcast_i64(load64(input,1)));}
            if op==1 {number(1,load64(input,1));}
            if op==2 {byte(1,bitcast_i64(load64(input,1)));}
            if op==3 {number(2,-1);}
            if op==4 {byte(0,1);}
            if op==5 {number(1,utf8(input,15,2));}
            if op==6 {number(1,wrap_sum64(input,1,7));}
            if op==7 {try let x=sum64(input,9,8) else {return 9;} number(1,x);}
            return 0;
          }
          proc main(){return 0;}
        }"""
        cases = [
            (0, 1 << 63, b"-9223372036854775808"), (0, 0, b"0"),
            (1, (1 << 64)-1, b"18446744073709551615"),
            (2, 0, b"\0"), (2, 255, b"\xff"), (2, 256, None),
            (2, (1 << 64)-1, None), *((op, 0, None) for op in range(3, 8)),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            source = work / "chunk.kn"
            source.write_text(program)
            for cpu in CPUS:
                module, storage, entry = build.module(work, source, cpu, chunks=True)
                for system in ("linux", "macos", "windows"):
                    code, _ = linked(work, cpu, system, module, storage, entry, chunks=True)
                    for op, value, reply in cases:
                        data = struct.pack("<BQ", op, value)
                        with self.subTest(cpu=cpu, system=system, op=op, value=value):
                            if reply is not None:
                                self.invoke(cpu, system, code, storage, data, 1+len(reply),
                                            len(data), b"\xff"+reply, 0)
                            capacity = len(reply) if reply is not None else 64
                            self.invoke(cpu, system, code, storage, data, capacity,
                                        len(data), b"\xff", 2)

    def test_chunk_diagnostic(self):
        # A failed task publishes nothing. Inspect the private bytes to
        # check the error offset and the two distinct write boundaries.
        source = build.ROOT / "examples/utf8.kn"
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for cpu in CPUS:
                module, storage, entry = build.module(work, source, cpu, chunks=True)
                for system in ("linux", "macos", "windows"):
                    code, _ = linked(work, cpu, system, module, storage, entry, chunks=True)
                    for n in (0, 9, 10, 99, 100, 999, 1000):
                        data = b"x"*n + b"\xffend"
                        digits = str(n).encode()
                        for capacity, output, status in [(len(digits)+1, digits+b"\n", 1),
                                                         (len(digits), digits, 2),
                                                         (len(digits)-1, b"", 2)]:
                            with self.subTest(cpu=cpu, system=system, offset=n, capacity=capacity):
                                self.invoke(cpu, system, code, storage, data, capacity,
                                            len(data), output, status)

    def test_chunk_entries(self):
        direct = """task {
          buf prefix[65537]; buf input[33];
          proc chunk(n){
            if n<0 {return 44;}
            prefix[0]=i64(f64(n));
            write(1,prefix,0,1);
            write(1,input,0,n);
            return 0;
          }
          proc main(){return 43;}
        }"""
        buffered = """task {
          buf b[33];
          proc chunk(){
            let n=read(0,b,0,33);
            write(1,b,0,n);
            return 0;
          }
          proc main(){return 43;}
        }"""
        for cpu in CPUS:
            with tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                source = work / "chunk.kn"
                for program in (direct, buffered):
                    source.write_text(program)
                    module, storage, entry = build.module(work, source, cpu, chunks=True)
                    for system in ("linux", "macos", "windows"):
                        code, _ = linked(work, cpu, system, module, storage, entry, chunks=True)
                        if program == direct:
                            # A corrupted length can equal the adapter's -EINVAL.
                            # It must never be passed to the user as a count.
                            self.invoke(cpu, system, code, storage, b"", 64, 0, b"", 2,
                                        declared_length=(1 << 64)-22)
                        for n in (0, 1, 15, 16, 17, 32, 33, 34):
                            with self.subTest(cpu=cpu, system=system, direct=program==direct, n=n):
                                data = bytes(range(n))
                                if program == direct and n > 33:
                                    self.invoke(cpu, system, code, storage, data, 64, 0, b"", 2)
                                else:
                                    prefix = bytes([n]) if n and program == direct else b""
                                    self.invoke(cpu, system, code, storage, data, 64, min(n, 33),
                                                prefix+data[:33], 0 if n else 43)

    def test_stream_fields(self):
        # Only this large task needs extra steps for the portable CRC loop.
        # Both CPUs execute fewer than 72 instructions per module byte.
        source = build.ROOT / "utilities/stream_fields.kn"
        cases = (
            (b"D\t44\tO\t58\tJ\t3\t2\t1\nx,y", b"  y:  x\n", 0),
            (b"W\tF\n587 16040\t587", b"587 2\n16040 1\n", 0),
            (b"B\t1\t2\t3\t2\t4\tk\n3\t4\t6\tk", b"4.5\n", 0),
            (b"W\tT\t1\t2\nn k\n1 a\n3 z",
             b"field sum min max min_length max_length mean stddev\n"
             b"n 4 1 3 1 1 2 1.41421\nk NA a z 1 1 NA NA\n", 0),
            (b"B\t1\t2\t3\t0\t4\tx\n", b"", 2),
            (b"T\t1\t2\nx\ty\n1\ta", b"", 2),
            (b"J\t65\t1\n\n", b"", 2),
            (b"P\t3\t1\t3\na\tb\tc\nx", b"c\ta\tc\n\tx\t\n", 0),
            (b"S\t2\t1\n3\t-12\n-7\t9", b"-3\t-4\n", 0),
            (b"A\t2\t-0.1\na\t-0.1\nb\t-0.09", b"b\t-0.09\n", 0),
            (b"G\t2\t1\t0\n0\tbad\n1\t32", b"32\n", 0),
            (b"M\t1\t2\na\t1\na\t-2\nb\t7", b"a\t-0.5\nb\t7\n", 0),
            (b"S\t1\n9223372036854775807\n1", b"", 2),
            (b"A\t1\t1\t2\t0\n0", b"", 2),
            (b"W\tP\t3\t1\t3\n a   b\tc\nx", b"c a c\n x \n", 0),
            (b"W\tC\t2\n a dog\nx cat\ny dog", b"dog 2\ncat 1\n", 0),
            (b"W\tL\t1\t5##\n 503 ab\n5x2 c", b" 503 ab\n", 0),
            (b"W\tE\t2\t\nshort\na b", b"short\n", 0),
            (b"W\tS\t2\n x  -2\ny\t3", b"1\n", 0),
            (b"W\tG\t2\t1\t0\n1", b"", 2),
            (b"W\tA\t1\t1\t2\t0\n0", b"", 2),
        )
        for cpu in CPUS:
            with tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                module, storage, entry = build.module(work, source, cpu)
                for system in ("linux", "macos", "windows"):
                    code, _ = linked(work, cpu, system, module, storage, entry)
                    for data, reply, status in cases:
                        with self.subTest(cpu=cpu, system=system, data=data):
                            self.invoke(cpu, system, code, storage, data, max(64, len(reply)),
                                        len(data), reply, status, crc_steps=72 * len(module))

    def test_bridges(self):
        for cpu in CPUS:
            with tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                src = work / "probe.kn"
                src.write_text(PROBE)
                module, storage, entry = build.module(work, src, cpu)
                self.assertGreaterEqual(storage, 80 + 54)
                self.assertLessEqual(storage, PAGE - 32)
                for system in ("linux", "macos", "windows"):
                    with self.subTest(cpu=cpu, system=system):
                        code, payload = linked(
                            work, cpu, system, module, storage, entry
                        )
                        self.exercise(cpu, system, code, storage, payload, entry)


if __name__ == "__main__":
    unittest.main()
