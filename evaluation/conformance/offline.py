"""Static public bearer-denial controls. No network or TLS libraries are linked."""
from hashlib import shake_256
from pathlib import Path
import shutil

from evaluation.contract import digest, require

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEPENDENCIES = [ROOT / "src/crc.inc", *sorted((ROOT / "native/net").glob("host-*.s")),
                *sorted(HERE.glob("offline-*.s"))]


def synthetic(length):
    """Only generated input is allowed. There is no reader for actual credentials."""
    require(length in (0, 1, 1024, 1025), "unexpected synthetic input size")
    return shake_256(b"public/6301/opaque-input").hexdigest((length+1)//2)[:length].encode("ascii")


def tools(target):
    if target == "aarch64":
        # Keep the driver name. Resolving an ld.lld symlink can invoke generic lld.
        def llvm(name):
            for suffix in ("", "-18", "-19", "-20", "-21", "-22", "-17", "-16", "-15", "-14"):
                if path := shutil.which(name + suffix):
                    return path
        paths = [llvm("clang"), llvm("ld.lld")]
    else:
        paths = [shutil.which("as"), shutil.which("ld")]
    require(all(paths), "missing offline assembler or linker for " + target)
    return paths


def commands(env):
    assembler, linker = env["offline"]
    if env["target"] == "aarch64":
        assembly = [assembler, "--target=aarch64-linux-gnu", "-c"]
        link = [linker, "-m", "aarch64elf"]
    else:
        assembly = [assembler, "--64"]
        link = [linker]
    return [assembly + ["host.s", "-o", "host.o"],
            link + ["-z", "noexecstack", "-o", "program", "host.o"]]


def validate(data, target, module=False):
    machine = 183 if target == "aarch64" else 62
    require(int.from_bytes(data[18:20], "little") == machine, "wrong target machine")
    if module:
        entry = int.from_bytes(data[24:32], "little")
        require(data[:4] == b"KTM1" and 104 <= entry < len(data)-4 and
                int.from_bytes(data[96:104], "little") == len(data), "invalid network task module")
    else:
        require(data.startswith(b"\x7fELF\x02\x01"), "expected a native executable")


def link(directory, env, data, trace, invoke):
    target = env["target"]
    (directory / "build").mkdir()
    (directory / "program").rename(directory / f"build/lfetch.{target}.ktm")
    for source in (ROOT / f"native/net/host-{target}.s", ROOT / "src/crc.inc"):
        dest = directory / source.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
    shutil.copyfile(HERE / f"offline-{target}.s", directory / "host.s")
    for command in commands(env):
        require(invoke(directory, command, trace, timeout=10) == (0,b"",b""), "offline host build failed")
    image = (directory / "program").read_bytes()
    validate(image, target)
    require(image.count(data) == 1, "network task module missing or duplicated")
    start = image.index(data)
    trace[-1].update(module_span=[start, start+len(data)], artifact_sha256=digest(image))
    return image


def verify_link(image, env, trace):
    require(len(trace) == 3, "missing offline link steps")
    for step, command in zip(trace[1:], commands(env)):
        require(step["command"] == command and step["status"] == 0
                and step["stdout_hex"] == step["stderr_hex"] == "", "unrecognized host build")
    link_step = trace[-1]
    start, stop = link_step["module_span"]
    require(0 <= start < stop <= len(image) and link_step["artifact_sha256"] == digest(image),
            "invalid linked image")
    module = image[start:stop]
    validate(module, env["target"], module=True)
    require(digest(module) == trace[0]["artifact_sha256"] and image.count(module) == 1,
            "compiled module differs from embedded bytes")
