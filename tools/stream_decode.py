"""Decode the native stream bridge from the entry through both callbacks."""
from dataclasses import dataclass
import struct

from .module_replay import require
from .program_decode import Decoder, signed
from .program_replay import digest
from .stream_crc import checksum
from .stream_image import Image


@dataclass(frozen=True)
class Callbacks:
    read_fd: int
    write_fd: int
    checks: tuple
    output_if: str
    shorten_if: str
    full_if: str
    on_full: int


# Unsigned condition codes for the two compare instructions. Other flags
# (including signed comparisons) have no interpretation in this decoder.
INTEL = {0x72: "<", 0x73: ">=", 0x74: "=", 0x75: "distinct", 0x76: "<=", 0x77: ">"}
ARM = {0: "=", 1: "distinct", 2: ">=", 3: "<", 8: ">", 9: "<="}


class Bridge(Decoder):
    def rel8(self):
        delta = signed(self.number(1), 8)
        return self.pos+delta

    def rel_arm(self, pattern, bits=19):
        pc = self.pos
        word = self.number(4)
        mask = (1 << bits)-1
        require(word & ~(mask << 5) == pattern, f"wrong ARM branch at {pc}")
        return pc+4*signed((word >> 5) & mask, bits)

    def compare(self):
        if self.x86:
            op = INTEL.get(self.number(1))
            dest = self.rel8()
        else:
            require(self.pos < len(self.data), "missing ARM condition")
            cond = self.data[self.pos] & 15
            op = ARM.get(cond)
            dest = self.rel_arm(0x54000000 | cond)
        require(op, "unsupported bridge branch")
        return op, dest

    def address(self, reg):
        if self.x86:
            self.expect("488d05")
            return self.target()
        pc = self.pos
        word = self.number(4)
        require(word & 0x9f00001f == 0x10000000+reg, "bad callback address")
        delta = ((word >> 5 & 0x7ffff) << 2) | (word >> 29 & 3)
        return pc+signed(delta, 21)

    def setup(self, entry, system):
        # Compare the computed and stored words. A mismatch must skip
        # registration and the task call and return 65 via the epilogue.
        if self.x86:
            self.expect("3b07 b841000000 7548 498927")
            fault = self.address(0)
            self.expect("49894708")
            read = self.address(0)
            self.expect("49894710")
            write = self.address(0)
            self.expect("49894718 e8")
        else:
            self.expect("1f00016b 20088052 01020054 fc030091")
            fault = self.address(1)
            self.expect("5c0700a9")
            read, write = self.address(1), self.address(2)
            self.expect("410b01a9 ff0344d1")
        require(self.target(True) == entry, "bridge calls wrong task entry")
        self.expect("483dff000000 7605" if self.x86 else "1ffc03f1 49000054")
        require(self.pos == fault, "wrong stream recovery address")
        if self.x86:
            self.expect("b802000000 498b27 660fefc0 f3410f7f07 f3410f7f4710 0fae1424 4883c408")
            if system == "windows":
                self.expect("f30f6f3424 f30f6f7c2410 f3440f6f442420 f3440f6f4c2430 f3440f6f542440")
                self.expect("f3440f6f5c2450 f3440f6f642460 f3440f6f6c2470 f3440f6fb42480000000")
                self.expect("f3440f6fbc2490000000 4881c4a0000000")
            self.expect("415f 415e 415d 415c 5f 5e 5b 5d c3")
        else:
            self.expect("40008052 410340f9 3f000091 5f7f00a9 5f7f01a9")
            self.expect("e10bc1a8 01441bd5 22441bd5 df3f03d5 e827c16c ea2fc16c ec37c16c ee3fc16c")
            self.expect("f353c1a8 f55bc1a8 f763c1a8 f96bc1a8 fb73c1a8 fd7bc1a8 c0035fd6")
        require(self.pos == read, "wrong stream read address")
        return fault, read, write

    def guard(self, intel, arm, op):
        # Stress the sign bit before unsigned address arithmetic. The add
        # guards branch on carry, the subtraction guards on borrow.
        self.expect(intel if self.x86 else arm)
        if self.x86:
            return op, self.rel8()
        if op.startswith("sign"):
            return op, self.rel_arm(0xb7f80002 if op == "signTask" else 0xb7f80008, 14)
        return op, self.rel_arm(0x54000002 if op.startswith("wrap") else 0x54000003)

    def arm_literal64(self, reg, negative=False):
        word = self.number(4)
        require(word & 0xffe0001f == (0x92800000 if negative else 0xd2800000)+reg,
                "wrong stream literal")
        v = word >> 5 & 65535
        return ~v if negative else v

    def channels(self, write):
        if self.x86:
            self.expect("4531d2 4d8d4f20 eb")
            read_fd, join = 0, self.rel8()
        else:
            read_fd = self.arm_literal64(9)
            self.expect("46830091")
            join = self.target()
        require(self.pos == write, "wrong stream write address")
        if self.x86:
            self.expect("41ba")
            write_fd = self.number(4)
            self.expect("4d8d4f38")
        else:
            write_fd = self.arm_literal64(9)
            self.expect("46e30091")
        require(self.pos == join, "wrong stream guard entry")
        return read_fd, write_fd

    def guards(self):
        checks = [self.guard("4885d2 78", "", "signTask"),
                  self.guard("4889f0 4801d0 72", "250002ab", "wrapTask"),
                  self.guard("4829ca 72", "420003eb", "off")]
        self.expect("4939d0" if self.x86 else "9f0002eb")
        checks.append(self.compare())
        self.expect("4c39d7" if self.x86 else "1f0009eb")
        checks.append(self.compare())
        # Task pointer += offset. Only now read the selected descriptor.
        self.expect("4801ce 4d8b5110 4d8b5908" if self.x86 else "2100038b c72040a9 c90840f9")
        checks.extend((self.guard("4d85db 78", "", "signStream"),
                       self.guard("498b01 4c01d8 72", "e50008ab", "wrapStream"),
                       self.guard("4d29d3 72", "080109eb", "cursor")))
        return checks

    def routing(self):
        if self.x86:
            self.expect("4889f8 498b39 4c01d7 4885c0")
            route, output = self.compare()
            self.expect("4d39d8 4d0f")
            choose = INTEL.get(self.number(1)+0x30)
            self.expect("c3 4887f7 eb")
            join = self.rel8()
        else:
            self.expect("e700098b")
            route = "distinct" if self.data[self.pos+3:self.pos+4] == b"\xb5" else "="
            output = self.rel_arm(0xb5000000 if route == "distinct" else 0xb4000000)
            self.expect("9f0008eb")
            select = self.number(4)
            require(select & ~0xf000 == 0x9a880084, "wrong stream selection")
            # csel retains the request when its condition is true.
            choose = ARM.get(((select >> 12) & 15) ^ 1)
            self.expect("e50301aa e10307aa e70305aa")
            join = self.target()
        require(choose and self.pos == output, "wrong stream direction or read selection")
        self.expect("4d39d8" if self.x86 else "9f0008eb")
        full, target = self.compare()
        require(self.pos == join, "wrong stream copy entry")
        return route, choose, full, target

    def copy(self):
        if self.x86:
            self.expect("4c89c1 f3a4 4d01c2 4d895110 4c89c0 c3")
        else:
            # Preserve the count in x0. Each complete pair moves 16 bytes.
            # Both the empty and exact-block cases skip the scalar tail.
            self.expect("e00304aa 9f4000f1 a3000054 220cc1a8 e20c81a8 844000d1 fbffff17")
            self.expect("a40000b4 22144038 e2140038 840400f1 a1ffff54")
            self.expect("2901008b c90800f9 c0035fd6")

    def errors(self):
        codes = {}
        for _ in range(3):
            at = self.pos
            if self.x86:
                self.expect("48c7c0")
                codes[at] = signed(self.number(4), 32)
                self.expect("c3")
            else:
                codes[at] = self.arm_literal64(0, True)
                self.expect("c0035fd6")
        return codes

    def parse(self, task, cpu, system):
        require(40 <= len(task) and self.data.count(task) == 1, "expected one stream module")
        payload = self.data.index(task)
        entry, = struct.unpack_from("<I", task, 12)
        require(32 <= entry < len(task)-8 and (self.x86 or (entry | len(task)) % 4 == 0), "invalid task entry")
        marker = bytes.fromhex("3b07 b841000000" if self.x86 else "1f00016b 20088052")
        low = max(0, payload-512)
        require(self.data.count(marker, low, payload) == 1, "missing or ambiguous stream setup")
        start = self.pos = self.data.index(marker, low, payload)
        crc = checksum(self, system, payload, len(task), start)
        Image(self.data, cpu, crc, payload+len(task)).check(system)
        fault, read, write = self.setup(payload+entry, system)
        rd, wr = self.channels(write)
        checks = self.guards()
        route, choose, full, target = self.routing()
        copy = self.pos
        self.copy()
        errors = self.errors()
        require(all(pc in errors for _, pc in checks) and target in errors, "bad rejection edge")
        require(0 <= payload-self.pos < 16 and (self.x86 or (payload-self.pos) % 4 == 0),
                "unexpected bridge extent")
        code = self.data[read:self.pos]
        record = dict(system=system, checksum=crc, setup=start, fault=fault, read=read, write=write,
                      copy=copy, end=self.pos, payload=payload, entry=payload+entry,
                      setup_sha256=digest(self.data[start:read]), callbacks_sha256=digest(code))
        return record, code, Callbacks(rd, wr, tuple((op, errors[pc]) for op, pc in checks),
                                       route, choose, full, errors[target])
