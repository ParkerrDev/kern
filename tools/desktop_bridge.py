"""Check a standard KPM1 bridge in the linked PE or Mach-O executable."""
from dataclasses import dataclass
import struct

from .module_replay import CPUS, crc32c, require
from .stream_crc import X86_FRAME, arm, intel
from .stream_decode import Bridge
from .stream_image import Image

ARM_FRAME = "fd7bbfa9 fb73bfa9 f353bfa9"
MAX_BRIDGE = 512


@dataclass(frozen=True)
class Region:
    start: int
    arguments: int
    call: int
    result: int
    recovery: int
    end: int
    payload: int


def macho(image):
    """Require a single file-backed executable __TEXT,__text range."""
    machine = 0x1000007 if image.cpu == "x86_64" else 0x100000c
    magic, cpu, _, kind, count, size = image.fields("6I", 0)
    require((magic, cpu, kind) == (0xfeedfacf, machine, 2), "wrong Mach-O executable")
    require(1 <= count <= 128 and 32+size <= image.start, "bad Mach-O load commands")
    pc, matches = 32, 0
    for _ in range(count):
        cmd, length = image.fields("II", pc)
        require(8 <= length <= 32+size-pc, "invalid Mach-O command")
        if cmd == 25:
            seg, va, vsize, base, raw, _, prot, n = image.fields("16s4Q3I", pc+8)
            require(n <= 128 and length == 72+80*n, "invalid Mach-O sections")
            if seg.rstrip(b"\0") == b"__TEXT":
                require(prot == 5 and raw <= vsize and base+raw <= len(image.data),
                        "invalid Mach-O text mapping")
                for i in range(n):
                    name, owner, addr, extent, pos, _, _, relocs, flags = image.fields(
                        "16s16sQQ5I", pc+72+80*i)
                    if name.rstrip(b"\0") == b"__text" and owner == seg:
                        require(base <= pos and addr == va+pos-base and pos+extent <= base+raw
                                and flags & 255 == 0 and flags & 0x80000000 and relocs == 0,
                                "invalid Mach-O instruction section")
                        matches += pos <= image.start < image.end <= pos+extent
        pc += length
    require(pc == 32+size and matches == 1, "desktop bridge outside Mach-O text")


def x86(d, system, n, payload, size, entry):
    d.expect(X86_FRAME)
    d.expect("4989cc 4989d5" if system == "windows" else "4989fc 4989f5")
    d.expect("4989e6 4c8d3d")
    fault = d.target()
    path = intel(d, payload, size-4, payload)
    require(path["selection"] == "portable", "unexpected desktop CRC path")
    d.expect("3b07 b841000000")
    if d.eat(b"\x75"):
        reject = d.rel8()
    else:
        d.expect("0f85")
        reject = d.target()
    args = d.pos
    for _ in range(n):
        d.expect("41ff3424 4983c408")
    call = d.pos
    d.expect("e8")
    require(d.target(True) == payload+entry, "wrong x86 desktop call")
    result = d.pos
    d.expect("49894500 31c0")
    require(d.pos == fault == reject, "wrong x86 recovery path")
    d.expect("4c89f4 415f 415e 415d 415c 5f 5e 5b 5d c3")
    return args, call, result, fault


def arm64(d, system, n, payload, size, entry):
    d.expect(ARM_FRAME)
    d.expect("f30300aa f40301aa")
    path = arm(d, system, payload, size-4, payload)
    require(path["selection"] == "portable", "unexpected desktop CRC path")
    d.expect("1f00016b 20088052")
    reject = d.rel_arm(0x54000001)
    d.expect("fc030091 ff0344d1")
    fault = d.address(27)
    args = d.pos
    for _ in range(n):
        d.expect("628640f8 828f1ff8")
    call = d.pos
    require(d.target(True) == payload+entry, "wrong ARM desktop call")
    result = d.pos
    d.expect("800200f9 00008052")
    require(d.pos == fault, "wrong ARM stack recovery")
    d.expect("ff034491")
    require(d.pos == reject, "wrong ARM checksum exit")
    d.expect("f353c1a8 fb73c1a8 fd7bc1a8 c0035fd6")
    return args, call, result, fault


def check(image, module, cpu, system):
    """Bind the module to its executable section, caller and continuation."""
    require(system in ("windows", "macos") and len(module) > 40, "expected linked desktop module")
    magic, machine, n, entry, size, stack = struct.unpack_from("<4sIIIQQ", module)
    require(magic == b"KPM1" and cpu in CPUS.values() and cpu == CPUS.get(machine)
            and n <= 32 and 32 <= entry < size-8 and size == len(module) and stack <= 1 << 20
            and module[-8:-4] == b"KRN1" and crc32c(module[:-4]) == int.from_bytes(module[-4:], "little"),
            "invalid desktop module")
    payload = image.find(module)
    require(payload >= 0 and image.find(module, payload+1) < 0, "missing or duplicate desktop module")
    d = Bridge(image, cpu)
    head = bytes.fromhex(X86_FRAME if d.x86 else ARM_FRAME)
    start = d.pos = image.rfind(head, max(0, payload-MAX_BRIDGE), payload)
    require(start >= 0 and start % 16 == 0, "missing or misaligned desktop bridge")
    if not d.x86:
        require((entry | size) % 4 == 0, "unaligned ARM desktop module")
    host = Image(image, cpu, {"start": start, "selection": "portable"}, payload+size)
    if system == "windows":
        host.pe()
    else:
        macho(host)
    decode = x86 if d.x86 else arm64
    args, call, result, fault = decode(d, system, n, payload, size, entry)
    require(0 <= payload-d.pos < 16 and payload % 16 == 0, "incorrect desktop alignment")
    return Region(start, args, call, result, fault, d.pos, payload)


def theorem(image, region, cpu, system, module_name, arity, index):
    arch = ".x86" if cpu == "x86_64" else ".arm"
    windows = str(system == "windows").lower()
    code = list(image[region.start:region.end])
    return (
        f"def bridge{index} : Bytes := {code}\n"
        f"theorem linked{index} : Slop.DesktopBridge.Linked {arch} {windows} bridge{index} "
        f"{module_name} {arity} {region.payload-region.start} :=\n"
        "  Slop.DesktopBridge.certify (by decide +kernel)\n"
        f"#print axioms linked{index}\n"
    )
