"""Exhaustive public keys for the captured builds, outside the timing interval."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import tempfile

from evaluation.stats import load, require
from . import scale as s
from . import chains

# Reuse the complete position-independent image, including all functions and
# their original relative addresses. Only this extra driver enters main
# directly. Output raw i64 results so the host can check every answer.
DRIVER = """
.intel_syntax noprefix
.global _start
.text
_start:
    xor r12d,r12d
.Lnext:
    push r12
    call original+{target}
    add rsp,8
    mov [results+r12*8],rax
    inc r12
    cmp r12,{n}
    jb .Lnext
    mov esi,offset results
    mov edx,{n}*8
.Loutput:
    mov eax,1
    mov edi,1
    syscall
    test rax,rax
    jle .Lfailed
    add rsi,rax
    sub rdx,rax
    jnz .Loutput
    xor edi,edi
    jmp .Lexit
.Lfailed:
    mov edi,1
.Lexit:
    mov eax,60
    syscall
.balign 4096
original:
    .incbin "program"
.bss
.balign 8
results: .skip {n}*8
"""


def direct(data, n):
    entry, = struct.unpack_from("<Q", data, 24)
    after = data.index(bytes.fromhex("4989c04885c0"), entry)
    target = after + struct.unpack_from("<i", data, after-4)[0]
    require(data[after-5] == 232 and 176 <= target < entry and
            data[target:target+4] == bytes.fromhex("554889e5"), "unexpected main call")
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        (work/"program").write_bytes(data)
        (work/"batch.s").write_text(DRIVER.format(target=target, n=n))
        for cmd in (["as", "--64", "-o", "batch.o", "batch.s"],
                    ["ld", "-z", "noexecstack", "-o", "batch", "batch.o"]):
            subprocess.run(cmd, cwd=work, check=True, timeout=30)
        out = subprocess.check_output([work/"batch"], cwd=work, timeout=900)
    require(len(out) == n*8, "missing answers")
    for i, (value,) in enumerate(struct.iter_unpack("<q", out)):
        require(value == -1-i, f"bad answer at {i}")
    return dict(main=target, stream=s.describe(out))


def expected(n, engine):
    if n == 100000 and engine == "Kern":
        return dict(stream=s.describe(b"".join(struct.pack("<q", -1-i) for i in range(n))),
                    probe=s.oracle(n, False), keys=n)
    return dict(cli=s.oracle(n, True), keys=n)


def verify_program(folder, n, engine, image):
    path = folder/f"image-{n}-{engine}"
    data = path.read_bytes()
    require(s.describe(data) == image, "different artifact")
    if n == 100000 and engine == "Kern":
        subprocess.run([s.ROOT/"kern", "audit", path], check=True, timeout=10, capture_output=True)
        result = dict(**direct(data, n), keys=n, probe=s.oracle(n, False, [path]))
    else:
        result = dict(cli=s.oracle(n, True, [path]), keys=n)
    require(s.describe(path.read_bytes()) == image, "image changed during oracle")
    return dict(**result, image=image)


def verify(folder, engine):
    # May run after the first warmup block. A final check binds each
    # independent receipt to the image digest retained by *all* blocks.
    raw = load(folder/"progress.json")[0]
    for n, key in reversed(s.COUNTS.items()):
        if engine not in raw["jobs"][key]:
            continue
        item = raw["images"][key][engine]
        record = verify_program(folder, n, engine, item["image"])
        with (folder/f"verified-{n}-{engine}.json").open("x") as out:
            json.dump(record, out, sort_keys=True)
        print(engine, n, record, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("engine", choices=list(s.EXT))
    args = parser.parse_args()
    verify(args.work.resolve(), args.engine)
