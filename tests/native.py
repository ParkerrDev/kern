"""Execute the public machine-interface controls. No timing or acceptance scoring."""
import argparse
import json
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evaluation.contract import digest, require
from evaluation.micro import catalog, fixture, manifest

MODES = {"modular_u64_add": "a", "bounded_byte_scan": "s", "bounded_byte_copy": "c"}
MACHINE = {"x86_64": 62, "aarch64": 183}
ADD_CODE = {"x86_64": "4889f84801f0c3", "aarch64": "0000018bc0035fd6"}


def run(*cmd):
    return subprocess.check_output(cmd, timeout=30, text=True)


def functions(exe, target):
    data = exe.read_bytes()
    require(data[:6] == b"\x7fELF\x02\x01", "expected little-endian ELF64")
    require(struct.unpack_from("<HH", data, 16) == (2, MACHINE[target]), "wrong native target")
    phoff = struct.unpack_from("<Q", data, 32)[0]
    stride, count = struct.unpack_from("<HH", data, 54)
    segments = []
    for n in range(count):
        kind, flags, pos, addr, _, size = struct.unpack_from("<IIQQQQ", data, phoff+n*stride)
        require(kind not in (2, 3), "dynamic executable")
        if kind == 1 and flags & 1:
            require(flags == 5 and pos + size <= len(data), "invalid executable segment")
            segments.append((addr, pos, size))
    result = {}
    for line in run("readelf", "--wide", "--symbols", exe).splitlines():
        columns = line.split()
        if len(columns) != 8 or columns[-1] not in MODES:
            continue
        name, address, length = columns[-1], int(columns[1], 16), int(columns[2])
        require(name not in result and columns[3] == "FUNC" and length > 0, "ambiguous symbol")
        offsets = [pos + address - addr for addr, pos, size in segments
                   if addr <= address and address + length <= addr + size]
        require(len(offsets) == 1, "missing or ambiguous load segment")
        start = offsets[0]
        code = data[start:start+length]
        result[name] = dict(offset=start, virtual_address=address, size=length,
                            sha256=digest(code), code=code.hex())
    require(result.keys() == MODES.keys(), "missing native function")
    require(result["modular_u64_add"]["code"] == ADD_CODE[target], "unexpected raw addition")
    return result


def controls(target, cross):
    root = Path("build/cpu") / target / "control"
    root.mkdir(parents=True, exist_ok=True)
    source = Path(f"native/cpu/{target}.s")
    obj, exe = root / "kernels.o", root / "kernels"
    linker = "ld.lld" if cross else "ld"
    run("clang", "--target=" + target + "-linux-gnu", "-c", source, "-o", obj)
    run(linker, "-static", "-z", "noexecstack", "-o", exe, obj)
    logic = functions(exe, target)
    prefix = []
    if cross:
        emulator = shutil.which("qemu-" + target + "-static") or shutil.which("qemu-" + target)
        require(emulator, "missing supplemental emulator")
        prefix = [emulator]
    receipt = dict(arch=target, host=platform.machine(), system=platform.system(),
                   kernel=platform.release(), scored=False,
                   mode="supplemental_emulation" if cross else "host_isa",
                   assembler=run("clang", "--version").splitlines()[0],
                   linker=run(linker, "--version").splitlines()[0],
                   source_sha256=digest(source.read_bytes()), elf_sha256=digest(exe.read_bytes()),
                   functions=logic, cases={})
    for case in catalog():
        if case["suite_id"] != "BS-ASM" or case["parameters"]["target"] != target+"-linux-gnu":
            continue
        operation = case["parameters"]["operation"]
        vectors = fixture(case)
        answers = {}
        for v, expected in vectors:
            got = subprocess.run([*prefix, exe, MODES[operation]], input=v.packet,
                                 capture_output=True, timeout=5)
            require(got.returncode == 0 and got.stdout == expected and not got.stderr,
                    f"{case['id']}/{v.label} mismatch: {got.returncode}, {got.stdout[:12]!r}")
            answers[v.label] = digest(got.stdout)
        receipt["cases"][case["id"]] = dict(recipe=manifest(case, vectors)["recipe_sha256"],
                                             outputs=answers)
    require(len(receipt["cases"]) == 3, "incomplete primitive inventory")
    for data in (b"", bytes(48), b"Z"*32817):
        require(subprocess.check_output([*prefix, exe, "c"], input=data, timeout=5) == b"\4",
                "malformed frame accepted")
    dest = root / "receipt.json"
    dest.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({**receipt, "cases": {k: len(v["outputs"]) for k, v in receipt["cases"].items()},
                      "receipt_sha256": digest(dest.read_bytes())}, sort_keys=True))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--target", choices=MACHINE, default=platform.machine())
    cli.add_argument("--emulate", action="store_true")
    args = cli.parse_args()
    require(platform.system() == "Linux" and args.target in MACHINE, "unsupported OS or architecture")
    require(args.emulate == (args.target != platform.machine()), "target or emulation flag mismatch")
    controls(args.target, args.emulate)
