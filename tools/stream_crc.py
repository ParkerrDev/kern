"""Check native KSM1 startup through the CRC-32C comparison in a stream bridge."""
from .module_replay import require
from .program_decode import signed
from .program_replay import digest

X86_FRAME = "55535657 4154 4155 4156 4157"
ARM_FRAME = "fd7bbfa9 fd030091 fb73bfa9 f96bbfa9 f763bfa9 f55bbfa9 f353bfa9"


def prologue(d, system):
    # Pair the saves with the epilogue decoded by Bridge.setup. The task
    # allocation arrives in the platform's first integer argument register.
    if d.x86:
        d.expect(X86_FRAME)
        if system == "windows":
            d.expect("4989cf 4881eca0000000 f30f7f3424 f30f7f7c2410 f3440f7f442420")
            d.expect("f3440f7f4c2430 f3440f7f542440 f3440f7f5c2450 f3440f7f642460 f3440f7f6c2470")
            d.expect("f3440f7fb42480000000 f3440f7fbc2490000000")
        else:
            d.expect("4989ff")
        d.expect("4883ec08 0fae1c24")
    else:
        d.expect(ARM_FRAME)
        d.expect("ee3fbf6d ec37bf6d ea2fbf6d e827bf6d 01443bd5 22443bd5 e10bbfa9 fa0300aa")


def intel(d, payload, count, compare):
    d.expect("488d35")
    require(d.target() == payload, "wrong x86 checksum base")
    if d.eat(bytes.fromhex("488d7e")):
        length = signed(d.number(1), 8)
    else:
        d.expect("488dbe")
        length = signed(d.number(4), 32)
    require(length == count, "wrong x86 checksum length")
    probe = word = None
    if d.eat(bytes.fromhex("b801000000")):
        probe = d.pos
        d.expect("0fa2 0fbae114 73")  # CPUID.1 ECX bit 20
        fallback = d.rel8()
        d.expect("b8ffffffff")
        if count % 8:
            d.expect("4c8d47")
            require(signed(d.number(1), 8) == -(count % 8), "wrong x86 tail length")
        else:
            d.expect("4c8d07")
        word = d.pos
        d.expect("f2480f38f106 4883c608 4c39c6 72")
        require(d.rel8() == word, "wrong x86 CRC word loop")
        for _ in range(count % 8):
            d.expect("f20f38f006 48ffc6")
        d.expect("f7d0 eb")
        require(d.rel8() == compare and d.pos == fallback, "wrong x86 CRC selection")
    d.expect("b8ffffffff")
    byte = d.pos
    d.expect("4839fe 73")
    done = d.rel8()
    d.expect("3206 48ffc6 b908000000")
    bit = d.pos
    # SHR sets carry to the low bit. SBB turns carry into a full mask.
    d.expect("d1e8 19d2 81e2783bf682 31d0 ffc9 75")
    require(d.rel8() == bit, "wrong x86 CRC bit loop")
    d.expect("eb")
    require(d.rel8() == byte and d.pos == done, "wrong x86 CRC byte loop")
    d.expect("f7d0")
    return dict(selection="cpuid" if probe else "portable", probe=probe, word=word, byte=byte)


def arm(d, system, payload, count, compare):
    probe = target = word = byte = None
    if system == "linux" and d.eat(bytes.fromhex("00028052")):
        probe = d.pos
        target = d.target(True)
        d.expect("06001912")  # AT_HWCAP, bit 7
    elif system == "windows" and d.eat(bytes.fromhex("e0038052")):
        probe = d.pos
        target = d.target(True)
        d.expect("e603002a")  # IsProcessorFeaturePresent(31)
    require(d.address(1) == payload, "wrong ARM checksum base")
    low, high = d.number(4), d.number(4)
    require(low == 0x52800005 | ((count & 65535) << 5) and
            high == 0x72a00005 | ((count >> 16) << 5), "wrong ARM checksum length")
    d.expect("2500058b 00008012")
    if probe is not None:
        fallback = d.rel_arm(0x34000006)
    if probe is not None or (system == "macos" and d.pos+4 <= compare and
                             int.from_bytes(d.data[d.pos:d.pos+4], "little") & ~0x1c00 == 0xd10000a4):
        require(d.number(4) == 0xd10000a4 | ((count % 8) << 10), "wrong ARM tail length")
        word = d.pos
        d.expect("228440f8 005cc29a 3f0004eb")
        require(d.rel_arm(0x54000003) == word, "wrong ARM CRC word loop")
        for _ in range(count % 8):
            d.expect("22144038 0050c21a")
        if probe is not None:
            require(d.target() == compare-8 and d.pos == fallback, "wrong ARM CRC selection")
    if word is None or probe is not None:
        d.expect("046f8752 c45eb072")
        byte = d.pos
        d.expect("22144038 0000024a 03018052")
        bit = d.pos
        d.expect("02000012 e203024b 4200040a 4004404a 63040071")
        require(d.rel_arm(0x54000001) == bit, "wrong ARM CRC bit loop")
        d.expect("3f0005eb")
        require(d.rel_arm(0x54000003) == byte, "wrong ARM CRC byte loop")
    d.expect("e003202a a10040b9")  # complement, then load the stored little-endian word
    selection = "portable" if word is None else "required"
    if probe is not None:
        selection = "getauxval" if system == "linux" else "IsProcessorFeaturePresent"
    return dict(selection=selection, probe=probe, target=target, word=word, byte=byte)


def checksum(d, system, payload, size, compare):
    count = size-4
    require(count >= 8, "short checksum input")
    prefix = bytes.fromhex(X86_FRAME if d.x86 else ARM_FRAME)
    low = max(0, compare-384)
    require(d.data.count(prefix, low, compare) == 1, "missing or ambiguous stream entry")
    start = d.pos = d.data.index(prefix, low, compare)
    prologue(d, system)
    path = intel(d, payload, count, compare) if d.x86 else arm(d, system, payload, count, compare)
    require(d.pos == compare, "extra code before checksum test")
    return dict(start=start, protected_bytes=count, stored_at=payload+count,
                sha256=digest(d.data[start:compare]), **path)
