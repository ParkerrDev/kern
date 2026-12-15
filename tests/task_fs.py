"""Exercise the actual filesystem table bytes with local Linux filesystem controls."""
import argparse
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import tempfile

from task_io import ROOT, TOOLS, tool

OPS = ("dir", "entries", "meta", "target", "dirmeta", "childdir", "childmeta", "diskmeta", "childdisk", "searchdir")
PAD = b"\xa5" * 8
SPACE = PAD + b"\xcb" * 512 + PAD
OUTPUT_SIZE = 16 + 4096 + len(SPACE)
INPUT_SIZE = 64 + OUTPUT_SIZE
FILE = b"d/f\xff"
LINK = b"filelink"

# A fixed-address test executable reads seven arguments and a table index from
# a regular file. Python obtains data addresses from that executable's symbols.
# Return the status, F_GETFD for each new fd, input bytes and guarded output.
X86 = f"""
.intel_syntax noprefix
.text
.global _start
_start:
    mov r14, rsp
    xor eax, eax
    xor edi, edi
    lea rsi, [rip+params]
    mov edx, {INPUT_SIZE}
    syscall
    cmp rax, {INPUT_SIZE}
    jne bad
    mov r12, [rip+selector]
    cmp r12, {len(OPS)-1}
    ja bad
    lea r11, [rip+table]
    mov eax, SEARCH_OFFSET
    cmp r12, {OPS.index("searchdir")}
    je 1f
    movsxd rax, dword ptr [r11+r12*4]
1:
    add rax, r11
    lea r10, [rip+params]
    mov rdi, [r10]
    mov rsi, [r10+8]
    mov rdx, [r10+16]
    mov rcx, [r10+24]
    mov r8, [r10+32]
    mov r9, [r10+40]
    mov r10, [r10+48]
    call rax
    cmp rsp, r14
    jne bad
    cmp [rip+selector], r12
    jne bad
    mov [rip+result], rax
    test r12, r12
    jz opened
    cmp r12, {OPS.index("searchdir")}
    jz opened
    cmp r12, {OPS.index("childdir")}
    jnz finish
opened:
    test rax, rax
    js finish
    mov rdi, rax
    mov esi, 1
    mov eax, 72
    syscall
    mov [rip+result+8], rax
finish:
    mov eax, 1
    mov edi, 1
    lea rsi, [rip+result]
    mov edx, {OUTPUT_SIZE}
    syscall
    cmp rax, {OUTPUT_SIZE}
    jne bad
    xor edi, edi
    jmp exit
bad:
    mov edi, 1
exit:
    mov eax, 60
    syscall
"""
ARM = f"""
.text
.global _start
_start:
    mov x27, sp
    mov x0, #0
    adr x1, params
    mov x2, #{INPUT_SIZE}
    mov x8, #63
    svc #0
    cmp x0, x2
    b.ne bad
    adr x9, params
    ldr x19, [x9, #56]
    cmp x19, #{len(OPS)-1}
    b.hi bad
    adr x16, table
    mov x17, #SEARCH_OFFSET
    cmp x19, #{OPS.index("searchdir")}
    b.eq 1f
    ldrsw x17, [x16, x19, lsl #2]
1:
    add x16, x16, x17
    ldp x0, x1, [x9]
    ldp x2, x3, [x9, #16]
    ldp x4, x5, [x9, #32]
    ldr x6, [x9, #48]
    blr x16
    cmp sp, x27
    b.ne bad
    adr x9, selector
    ldr x10, [x9]
    cmp x10, x19
    b.ne bad
    str x0, [x9, #8]
    cbz x19, opened
    cmp x19, #{OPS.index("searchdir")}
    b.eq opened
    cmp x19, #{OPS.index("childdir")}
    b.ne finish
opened:
    tbnz x0, #63, finish
    mov x1, #1
    mov x8, #25
    svc #0
    str x0, [x9, #16]
finish:
    mov x0, #1
    adr x1, result
    mov x2, #{OUTPUT_SIZE}
    mov x8, #64
    svc #0
    cmp x0, x2
    b.ne bad
    mov x0, #0
    b exit
bad:
    mov x0, #1
exit:
    mov x8, #93
    svc #0
"""
TAIL = f"""
.balign 4
table:
    .incbin "fs.bin"
.bss
.balign 8
params: .skip 56
selector: .skip 8
result: .skip 16
sample: .skip 4096
output: .skip {len(SPACE)}
"""


def symbols(folder, name):
    return {fields[-1]: int(fields[1], 16)
            for line in tool(folder, "readelf", "-sW", name).splitlines()
            if len(fields := line.split()) == 8 and fields[0] != "Num:"}


def build(folder, arch):
    assembler, linker = TOOLS[arch]
    tool(folder, *assembler, ROOT / "native/task" / f"fs-{arch}.s", "-o", "fs.o")
    if "There are no relocations" not in tool(folder, "readelf", "-rW", "fs.o"):
        raise AssertionError("relocation in filesystem runtime")
    tool(folder, "llvm-objcopy", "-O", "binary", "-j", ".text", "fs.o", "fs.bin")
    blob = (folder / "fs.bin").read_bytes()
    labels = symbols(folder, "fs.o")
    search = labels["op_TSEARCHDIR" if arch == "aarch64" else "tx_searchdir"]
    if labels["fs_begin"] != 0 or labels["fs_end"] != search or search >= len(blob):
        raise AssertionError("incorrect filesystem blob limits")
    count = OPS.index("searchdir")
    offsets = struct.unpack_from(f"<{count}i", blob)
    if len(set(offsets)) != count or not all(4*count <= i < search for i in offsets):
        raise AssertionError(f"invalid filesystem table {offsets}")
    if arch == "aarch64" and any(i % 4 for i in offsets):
        raise AssertionError("unaligned function")
    probe = ARM if arch == "aarch64" else X86
    (folder / "probe.s").write_text(probe.replace("SEARCH_OFFSET", str(search)) + TAIL)
    tool(folder, *assembler, "probe.s", "-o", "probe.o")
    tool(folder, *linker, "-z", "noexecstack", "-o", "probe", "probe.o")
    return symbols(folder, "probe"), len(blob)


class Probe:
    def __init__(self, folder, arch, runner):
        labels, self.length = build(folder, arch)
        self.folder, self.runner = folder, runner
        self.path = labels["sample"]
        self.out = labels["output"] + len(PAD)
        self.calls = 0

    def call(self, op, args, want, path=b"", changed=0, inherited=()):
        self.calls += 1
        params = [*args, *([0] * (7 - len(args)))]
        header = struct.pack("<7qQ16x", *params, OPS.index(op))
        sample = path.ljust(4096, b"\xfa")
        with tempfile.TemporaryFile() as f:
            f.write(header + sample + SPACE)
            f.seek(0)
            packet = subprocess.check_output([*self.runner, "./probe"], cwd=self.folder,
                                             stdin=f, pass_fds=inherited, timeout=10)
        if len(packet) != OUTPUT_SIZE or packet[16:4112] != sample:
            raise AssertionError(f"{op} damaged its input")
        status, flags = struct.unpack_from("<qq", packet)
        if want == "directory":
            if status < 0 or flags != 1:
                raise AssertionError(f"dir returned fd {status} flags {flags}")
        elif want == "records":
            if not 0 <= status <= args[2]:
                raise AssertionError(f"invalid getdents64 byte count {status}")
            changed = status
        elif status != want:
            raise AssertionError(f"{op}{args} returned {status}, expected {want}")
        data = packet[4112:]
        stop = len(PAD) + changed
        if data[:len(PAD)] != PAD or data[stop:] != SPACE[stop:]:
            raise AssertionError(f"{op} wrote beyond its result")
        return data[len(PAD):stop]


def fixture(folder):
    (folder / "d").mkdir()
    path = folder / os.fsdecode(FILE)
    path.write_bytes(b"a\0b")
    os.link(path, folder / "d/hard")
    os.utime(path, ns=(-1_000_000_100, -1_000_000_100))
    os.symlink(b"d", folder / "dirlink")
    os.symlink(FILE, folder / os.fsdecode(LINK))
    os.symlink(b"absent", folder / "dangling")
    (folder / "d/.hidden").touch()
    for index in range(24):
        (folder / "d" / f"item{index}").touch()


def paths(p):
    for path, follow, want in [
        (b"d", 0, "directory"), (b"dirlink", 0, -20), (b"dirlink", 1, "directory"),
        (FILE, 1, -20), (b"d", 2, -22), (b"d", -1, -22), (b"absent", 0, -2),
        (b"." + b"/" * 4093 + b"d", 0, "directory"),
    ]:
        p.call("dir", (p.path, len(path), len(path), follow), want, path)
    for op, rest in [("dir", (0,)), ("meta", (0, p.out, 10)), ("target", (p.out, 8))]:
        for base, cap, length, error in [
            (p.path, 2, 3, -22), (p.path, 3, 3, -22), (p.path, 3, 0, -22),
            (p.path, 3, -1, -22), (p.path, -1, 1, -22), (p.path, 4096, 4096, -36),
            (-1, 2, 1, -22), (0, 4, 1, -22),
        ]:
            p.call(op, (base, cap, length, *rest), error, b"d\0x")


def metadata(p):
    for path, follow in [(FILE, 0), (LINK, 0), (LINK, 1), (b"dirlink", 1), (b"dangling", 0)]:
        stat = os.stat(p.folder / os.fsdecode(path), follow_symlinks=bool(follow))
        sec, nsec = divmod(stat.st_mtime_ns, 10**9)
        expected = (stat.st_mode, stat.st_nlink, stat.st_uid, stat.st_gid,
                    stat.st_size, sec, stat.st_ino, os.major(stat.st_dev),
                    os.minor(stat.st_dev), nsec)
        args = (p.path, len(path), len(path), follow, p.out, 11 if follow else 10)
        got = struct.unpack("<5Qq4Q", p.call("meta", args, 0, path, 80))
        if got != expected:
            raise AssertionError(f"statx({path!r}, {follow}) yielded {got}, expected {expected}")
        disk = (stat.st_mode, stat.st_nlink, stat.st_size, stat.st_blocks, stat.st_ino,
                os.major(stat.st_dev), os.minor(stat.st_dev))
        for count in (7, 11):
            got = struct.unpack("<7Q", p.call("diskmeta", (*args[:-1], count), 0, path, 56))
            if got != disk:
                raise AssertionError(("diskmeta", path, follow, got, disk))
    p.call("diskmeta", (p.path, 8, 8, 1, p.out, 7), -2, b"dangling")
    p.call("meta", (p.path, 8, 8, 1, p.out, 10), -2, b"dangling")
    for follow, base, count in [(2, p.out, 10), (0, p.out, 9), (0, p.out, -1),
                                (0, p.out, 1 << 60), (1, p.path + 1, 10), (0, -5, 10),
                                (0, 0, 10)]:
        p.call("meta", (p.path, len(FILE), len(FILE), follow, base, count), -22, FILE)
        p.call("diskmeta", (p.path, len(FILE), len(FILE), follow, base, 6 if count == 9 else count), -22, FILE)


def links(p):
    for path, target in [(LINK, FILE), (b"dangling", b"absent")]:
        for cap in (1, len(target), len(target)+1, 64):
            want = -36 if cap <= len(target) else len(target)
            args = (p.path, len(path), len(path), p.out, cap)
            got = p.call("target", args, want, path, min(cap, len(target)))
            if got != target[:cap]:
                raise AssertionError(f"expected link prefix {target[:cap]!r}, got {got!r}")
    p.call("target", (p.path, len(FILE), len(FILE), p.out, 8), -22, FILE)
    for out, cap in [(p.out, 0), (p.out, -1), (p.out, 2**31), (p.path, 5),
                     (p.path - 1, 2), (0, 5), (-1, 5)]:
        p.call("target", (p.path, len(LINK), len(LINK), out, cap), -22, LINK)


def relative(p):
    base = p.folder / "reference"
    base.mkdir()
    for child in (b"x", b"..more", b".hidden", b"\xff\n"):
        os.mkdir(os.fsencode(base)+b"/"+child)
    (base / "alias").symlink_to("x")
    (base / "file").write_bytes(b"sample")
    fd = os.open(base, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for child, result in [
            (b"x", "directory"), (b"..more", "directory"), (b".hidden", "directory"),
            (b"\xff\n", "directory"), (b"alias", -20), (b"absent", -2), (b"file", -20),
            (b"", -22), (b".", -22), (b"..", -22), (b"/", -22), (b"x/", -22),
            (b"\0", -22), (b"x\0y", -22), (b"x/..", -22), (b"/tmp", -22),
        ]:
            data = b"/.\0"+child+b"/tail"
            p.call("childdir", (fd,p.path,len(data),3,len(child)), result, data, inherited=(fd,))
            expected = -40 if child == b"alias" else result
            p.call("searchdir", (fd,p.path,len(data),3,len(child)), expected, data, inherited=(fd,))
            args = (fd,p.path,len(data),3,len(child),p.out,10)
            if result in ("directory", -20):
                name = b"reference/" + child
                want = p.call("meta", (p.path,len(name),len(name),0,p.out,10), 0, name, 80)
                if p.call("childmeta", args, 0, data, 80, inherited=(fd,)) != want:
                    raise AssertionError(f"child metadata differed for {child!r}")
                disk = p.call("diskmeta", (p.path,len(name),len(name),0,p.out,7), 0, name, 56)
                if p.call("childdisk", (*args[:-1],7), 0, data, 56, inherited=(fd,)) != disk:
                    raise AssertionError(f"child disk data differed for {child!r}")
            else:
                p.call("childmeta", args, result, data, inherited=(fd,))
                p.call("childdisk", (*args[:-1],7), result, data, inherited=(fd,))
        for ptr, cap, off, n, want in [
            (0, 3, 1, 1, -22), (-1, 2, 1, 1, -22), (-2, 3, 1, 1, -22),
            (p.path, -1, 0, 1, -22), (p.path, 2, -1, 1, -22), (p.path, 2, 2, 1, -22),
            (p.path, 4, 1, -1, -22), (p.path, 4, 1, 2**63-1, -22),
            (p.path, 2, 2**63-1, 1, -22), (p.path, 4096, 0, 4096, -36),
        ]:
            p.call("childdir", (fd,ptr,cap,off,n), want, b"xx", inherited=(fd,))
            p.call("searchdir", (fd,ptr,cap,off,n), want, b"xx", inherited=(fd,))
            p.call("childmeta", (fd,ptr,cap,off,n,p.out,10), want, b"xx", inherited=(fd,))
            p.call("childdisk", (fd,ptr,cap,off,n,p.out,7), want, b"xx", inherited=(fd,))
        # A 4093-byte name leaves exactly enough room for slash, dot and NUL.
        # The next size must be rejected before the slash in the input is read.
        p.call("searchdir", (fd,p.path,4096,3,4093), -36, b"x"*4096, inherited=(fd,))
        p.call("searchdir", (fd,p.path,4096,2,4094), -36, b"/"*4096, inherited=(fd,))
        for bad in (-1, 2**31, fd+2**32):
            p.call("childdir", (bad,p.path,1,0,1), -9, b"x", inherited=(fd,))
            p.call("searchdir", (bad,p.path,1,0,1), -9, b"x", inherited=(fd,))
            p.call("dirmeta", (bad,p.out,10), -9, inherited=(fd,))
            p.call("childmeta", (bad,p.path,1,0,1,p.out,10), -9, b"x", inherited=(fd,))
            p.call("childdisk", (bad,p.path,1,0,1,p.out,7), -9, b"x", inherited=(fd,))
        for ptr, count in [(0,10), (-1,10), (p.out,-1), (p.out,9), (p.out,2**60)]:
            p.call("dirmeta", (fd,ptr,count), -22, inherited=(fd,))
            p.call("childmeta", (fd,p.path,1,0,1,ptr,count), -22, b"x", inherited=(fd,))
            p.call("childdisk", (fd,p.path,1,0,1,ptr,6 if count == 9 else count), -22, b"x", inherited=(fd,))
        p.call("childdisk", (fd,p.path,2,1,1,p.path,7), -22, b"xx", inherited=(fd,))
        p.call("childmeta", (fd,p.path,2,1,1,p.path,10), -22, b"xx", inherited=(fd,))
        # A renamed open directory still selects the original object.
        moved = base.rename(p.folder/"moved")
        base.mkdir()
        expected = p.call("meta", (p.path,5,5,0,p.out,10), 0, b"moved", 80)
        if p.call("dirmeta", (fd,p.out,10), 0, changed=80, inherited=(fd,)) != expected:
            raise AssertionError("directory identity changed on rename")
        p.call("childdir", (fd,p.path,1,0,1), "directory", b"x", inherited=(fd,))
        p.call("searchdir", (fd,p.path,1,0,1), "directory", b"x", inherited=(fd,))
        expected = p.call("meta", (p.path,10,10,0,p.out,10), 0, b"moved/file", 80)
        if p.call("childmeta", (fd,p.path,4,0,4,p.out,10), 0, b"file", 80, inherited=(fd,)) != expected:
            raise AssertionError("renamed parent selected a different child")
        if os.geteuid() != 0:
            (moved/"x").chmod(0o400)
            try:
                p.call("childdir", (fd,p.path,1,0,1), "directory", b"x", inherited=(fd,))
                p.call("searchdir", (fd,p.path,1,0,1), -13, b"x", inherited=(fd,))
            finally:
                (moved/"x").chmod(0o700)
            moved.chmod(0o400)
            try:
                p.call("dirmeta", (fd,p.out,10), -13, inherited=(fd,))
                p.call("childdir", (fd,p.path,1,0,1), -13, b"x", inherited=(fd,))
                p.call("searchdir", (fd,p.path,1,0,1), -13, b"x", inherited=(fd,))
                p.call("childmeta", (fd,p.path,1,0,1,p.out,10), -13, b"x", inherited=(fd,))
            finally:
                moved.chmod(0o700)
    finally:
        os.close(fd)


def records(data):
    pos = 0
    while pos < len(data):
        length = struct.unpack_from("<H", data, pos+16)[0]
        if length < 20 or length % 8 or pos + length > len(data):
            raise AssertionError("malformed directory record")
        name = data[pos+19:data.index(b"\0", pos+19, pos+length)]
        if not name:
            raise AssertionError("empty entry")
        yield name
        pos += length


def entries(p):
    directory = p.folder / "d"
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for base, cap in [(p.out, 0), (p.out, -1), (p.out, 2**31), (p.out, 1),
                          (0, 128), (-1, 128)]:
            p.call("entries", (fd, base, cap), -22, inherited=(fd,))
        p.call("entries", (fd + 2**32, p.out, 512), -9, inherited=(fd,))
        got = []
        for _ in range(64):
            data = p.call("entries", (fd, p.out, 256), "records", inherited=(fd,))
            if not data:
                break
            got.extend(records(data))
        else:
            raise AssertionError("directory stream failed to reach EOF")
        expected = [b".", b"..", *os.listdir(os.fsencode(directory))]
        if sorted(got) != sorted(expected):
            raise AssertionError(f"directory mismatch {got} vs {expected}")
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=TOOLS)
    args = parser.parse_args()
    for arch in [args.target] if args.target else TOOLS:
        runner = []
        if platform.machine() != arch:
            emulator = shutil.which(f"qemu-{arch}-static") or shutil.which(f"qemu-{arch}")
            if not emulator:
                parser.error(f"need qemu-{arch} for cross execution")
            runner.append(emulator)
        with tempfile.TemporaryDirectory() as temp:
            fixture(Path(temp))
            p = Probe(Path(temp), arch, runner)
            for check in paths, metadata, links, entries, relative:
                check(p)
            print(f"{arch} ({runner[0] if runner else 'native'}), {p.length} bytes, "
                  f"{p.calls} filesystem calls passed")


if __name__ == "__main__":
    main()
