"""Exercise the eight public target switches without granting native ARM credit."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from evaluation import profile_tools as cli
from evaluation.contract import require
from evaluation.public_run import MARKERS
from . import CHECKS, HERE, LOCK, NETWORK, PROFILES, ROOT, canonical, checked, oracle, read, sha, source
from .runner import crc32c

CONTROL = HERE.parent / "evidence/frontier/profile-tools.json"
REPORT = HERE / "target-switch.json"
ARCHES = ("x86_64", "aarch64", "x86_64")
LOCATE = ROOT / "build/kern-locate"
STALE = b"kern-locate: source or artifact is invalid or stale\n"
POLICY = dict(inputs=["source", "profile", "oracle"], reused_evidence=[],
              regenerate=["check", "module", "map", "executable", "behavior"])


def plans():
    rows = [p for p in checked()[1] if p["catalog"]["parameters"]["build_state"] == "target_switch"]
    params = [p["catalog"]["parameters"] for p in rows]
    keys = [(p["program"], p["optimization_profile"]) for p in params]
    require(keys == [(tool, profile) for tool in CHECKS for profile in PROFILES], "incomplete switch plans")
    return rows


def controls():
    return {(r["tool"], profile, r["target"]): data
            for r in json.loads(CONTROL.read_bytes()) for profile, data in r["profiles"].items()}


def locate(name, side, image, previous):
    mapping = side.read_bytes()
    offset, line = struct.unpack_from("<QQ", mapping, 48)
    ref = read(name).splitlines()[line-1]
    result = subprocess.run([LOCATE, name, side, image, str(offset)], cwd=ROOT, capture_output=True, timeout=10)
    require(result.returncode == 0 and not result.stderr and
            result.stdout == f"{name}:{line}\n".encode() + ref + b"\n", "wrong source line")
    if previous:
        # Use the old map's own known-good offset, so a missing line cannot pass this check.
        old = side.with_suffix(".previous")
        old.write_bytes(previous)
        at = struct.unpack_from("<Q", previous, 48)[0]
        bad = subprocess.run([LOCATE, name, old, image, str(at)], cwd=ROOT,
                             capture_output=True, timeout=10)
        require((bad.returncode, bad.stdout, bad.stderr) == (2, b"", STALE), "stale map accepted")
    return mapping


def executable(work, tool, arch, module, sysroot):
    if tool != "lfetch":
        return module
    # Rebuild the host from scratch. Only the new module enters this directory.
    (work/"build").mkdir(parents=True)
    for folder in ("src", "native"):
        (work/folder).symlink_to(ROOT/folder)
    target = work/"build"/f"lfetch.{arch}.ktm"
    target.write_bytes(module.read_bytes())
    return cli.link(work, arch, target, sysroot)


def step(work, index, tool, profile, sysroot, before):
    arch = ARCHES[index]
    arm = arch == "aarch64"
    module, side = work/"program", work/"program.kmap"
    name = source(tool)
    compiler = ROOT/"kern-cross"
    flags = ["--io", *cli.TOOLS[tool], *cli.FLAGS[profile], "--target", arch]
    old = side.read_bytes() if index else None
    if index:
        require(sha(module.read_bytes()) == before["module_sha256"] and
                sha(old) == before["map_sha256"], "missing prior state")
    for action, extra in (("check", []), ("build", ["--map", "-o", module])):
        subprocess.run([compiler, action, name, *flags, *extra], cwd=ROOT, check=True, timeout=60)
    data = module.read_bytes()
    require(data[-8:-4] == b"KRN1" and crc32c(data[:-4]) == int.from_bytes(data[-4:], "little")
            and struct.unpack_from("<H", data, 18)[0] == (183 if arm else 62), "wrong module")
    mapping = locate(name, side, module, old)
    root = sysroot if arm else None
    binary = executable(work/str(index), tool, arch, module, root)
    image = binary.read_bytes()
    require(image[:4] == b"\x7fELF" and struct.unpack_from("<HH", image, 16) == (3,183 if arm else 62),
            "wrong executable")
    identity = dict(compiler_sha256=sha(compiler.read_bytes()), flags=flags, source_sha256=sha(read(name)),
                    module_sha256=sha(data), module_bytes=len(data), map_sha256=sha(mapping),
                    binary_sha256=sha(image), executable_bytes=len(image))
    result = cli.exercise(tool, binary, identity, arch, root)
    require(data == module.read_bytes() and image == binary.read_bytes() and mapping == side.read_bytes(),
            "artifact changed during validation")
    return dict(target=arch, emulated=arm, stale_map_rejected=bool(index), **result)


def header():
    files = ["evaluation/builds/target_switch.py", "evaluation/profile_tools.py", "Makefile",
             "native/locate/locate.s", "src/crc.inc", "evaluation/builds/runner.py"]
    files.extend(f"native/net/{part}-{arch}.s" for part in NETWORK for arch in ARCHES[:2])
    return dict(**MARKERS, policy=POLICY, plans_sha256=sha(LOCK.read_bytes()),
                control_sha256=sha(CONTROL.read_bytes()), inputs={name:sha(read(name)) for name in files})


def verify(report):
    require(canonical({k:v for k,v in report.items() if k != "cases"}) == canonical(header()),
            "wrong switch scope or inputs")
    refs = controls()
    checks = 0
    for plan, row in zip(plans(), report["cases"], strict=True):
        case = plan["catalog"]
        tool = case["parameters"]["program"]
        profile = case["parameters"]["optimization_profile"]
        require(set(row) == {"id", "plan_sha256", "steps"} and row["id"] == case["id"] and
                row["plan_sha256"] == plan["plan_sha256"], "changed switch order or plan")
        cross = refs[tool, profile, "aarch64"]["compiler_sha256"]
        prior = None
        for i, (arch, item) in enumerate(zip(ARCHES, row["steps"], strict=True)):
            control = refs[tool, profile, arch]
            require(control["source_sha256"] == sha(read(source(tool))) and
                    control["oracle_sha256"] == sha(read(oracle(tool))), "input changed")
            expected = dict(control, compiler_sha256=cross, target=arch,
                            emulated=arch=="aarch64", stale_map_rejected=bool(i))
            require(canonical(expected) == canonical(item), "different output or behavior")
            if prior:
                for key in ("module_sha256", "binary_sha256", "map_sha256"):
                    require(prior[key] != item[key], "target-dependent artifact reused")
            prior = item
            checks += item["result"]["checks"]
    return dict(**MARKERS, switches=len(report["cases"]), checks=checks)


def collect(sysroot):
    cross = sha(read("kern-cross"))
    require(all(row["compiler_sha256"] == cross for (_,_,arch), row in controls().items()
                if arch == "aarch64"), "cross compiler differs from clean control")
    report = dict(**header(), cases=[])
    for plan in plans():
        case = plan["catalog"]
        params = case["parameters"]
        print(case["name"], file=sys.stderr, flush=True)
        steps = []
        with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
            for i in range(len(ARCHES)):
                steps.append(step(Path(tmp), i, params["program"], params["optimization_profile"],
                                  sysroot, steps[-1] if steps else None))
        report["cases"].append(dict(id=case["id"], plan_sha256=plan["plan_sha256"], steps=steps))
    require(cross == sha(read("kern-cross")), "compiler changed during collection")
    verify(report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sysroot", type=Path, help="collect using an arm64 sysroot and QEMU")
    parser.add_argument("--verify", type=Path, default=REPORT, help="replay a saved report offline")
    args = parser.parse_args()
    output = collect(args.sysroot.resolve()) if args.sysroot else verify(json.loads(args.verify.read_bytes()))
    print(json.dumps(output, indent=2))
