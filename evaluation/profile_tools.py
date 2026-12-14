"""Run the full CLI tests on private builds of both task profiles."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from .builds.runner import crc32c
from .contract import digest, require
from .profiles import FLAGS, MARKERS, TARGETS

ROOT = Path(__file__).resolve().parents[1]
TOOLS = {"lgrep": ["--workers", "--no-solver"], "lls": ["--no-solver"],
         "lfind": ["--workers", "--no-solver"], "lfetch": ["--net"]}


def link(work, arch, module, sysroot):
    # Reuse the production recipes for the native host, TLS adapters and link.
    # The private module has already been compiled with the requested profile.
    dest = "build/lfetch" if arch == "x86_64" else "build/lfetch.arm"
    args = ["make", "-s", "-f", ROOT/"Makefile", "-o", module.relative_to(work), dest]
    if sysroot:
        args.append(f"ARM_LIB={sysroot}/usr/lib/aarch64-linux-gnu")
    subprocess.run(args, cwd=work, check=True, stdout=sys.stderr, timeout=60)
    require((work/dest).read_bytes().count(module.read_bytes()) == 1, "incorrect embedded task")
    return work/dest


def build(work, tool, profile, arch, sysroot):
    compiler = ROOT/TARGETS[arch]
    source = Path("utilities")/(tool+".kn")
    flags = ["--io", *TOOLS[tool], *FLAGS[profile], "--target", arch]
    module = work/"build"/(f"lfetch.{arch}.ktm" if tool == "lfetch" else tool)
    command = [compiler, "build", source, *flags, "-o", module]
    subprocess.run([*command, "--map"], cwd=ROOT, check=True, timeout=30)
    raw = module.read_bytes()
    mapping = Path(str(module)+".kmap").read_bytes()
    rows = list(struct.iter_unpack("<QQ", mapping[48:-8]))
    require(rows and all(left[0] < right[0] for left,right in zip(rows, rows[1:])), "unordered map")
    subprocess.run(command, cwd=ROOT, check=True, timeout=30)
    require(module.read_bytes() == raw and raw[-8:-4] == b"KRN1"
            and crc32c(raw[:-4]) == int.from_bytes(raw[-4:], "little"), "image or map mismatch")
    binary = link(work, arch, module, sysroot) if tool == "lfetch" else module
    data = binary.read_bytes()
    require(data[:7] == b"\x7fELF\x02\x01\x01" and struct.unpack_from("<HH", data, 16) ==
            (3, 62 if arch == "x86_64" else 183), "wrong target")
    identity = dict(compiler_sha256=digest(compiler.read_bytes()), flags=flags,
                    source_sha256=digest((ROOT/source).read_bytes()), module_sha256=digest(raw),
                    module_bytes=len(raw), executable_bytes=len(data), binary_sha256=digest(data),
                    map_sha256=digest(mapping))
    return binary, identity, [line for _,line in rows]


def exercise(tool, binary, identity, arch, sysroot):
    oracle = ROOT/"tests"/(tool+".py")
    args = [sys.executable, "-B", oracle, binary]
    if tool != "lfetch":
        args.append("--full")
    if arch == "aarch64":
        args.append("--emulate")
        if tool == "lfetch":
            args.extend(["--sysroot", sysroot])
    result = json.loads(subprocess.check_output(args, cwd=ROOT, timeout=240))
    mode = "host" if arch == "x86_64" else "supplemental_emulation"
    require(result["scored"] is False and result["mode"] == mode and result["failed"] == []
            and result["checks"] > 0 and result["binary_sha256"] == identity["binary_sha256"],
            "missing CLI coverage or wrong executable")
    return dict(oracle_sha256=digest(oracle.read_bytes()), result=result, **identity)


def compare(tool, arch, sysroot):
    results = {}
    lines = {}
    for profile in FLAGS:
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work/"build").mkdir()
            for folder in ("src", "native"):
                (work/folder).symlink_to(ROOT/folder)
            binary, identity, lines[profile] = build(work, tool, profile, arch, sysroot)
            results[profile] = exercise(tool, binary, identity, arch, sysroot)
            print(arch, tool, profile, results[profile]["result"]["checks"], file=sys.stderr)
    fast, opt = results["fast"], results["optimized"]
    require(lines["fast"] == lines["optimized"], "source lines changed")
    for field in ("compiler_sha256", "source_sha256", "oracle_sha256"):
        require(fast[field] == opt[field], "changed input")
    require(fast["result"] == dict(opt["result"], binary_sha256=fast["binary_sha256"]), "different checks")
    return dict(**MARKERS, tool=tool, target=arch, emulated=arch == "aarch64",
                source_rows=len(lines["fast"]), profiles=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sysroot", type=Path, help="also exercise AArch64 via QEMU with a Debian arm64 sysroot")
    args = parser.parse_args()
    targets = ["x86_64"]
    if args.sysroot:
        targets.append("aarch64")
    results = [compare(tool, target, args.sysroot.resolve() if target == "aarch64" else None)
               for target in targets for tool in TOOLS]
    print(json.dumps(results, indent=2))
