"""Linux-only, offline public controls using the shipped package and Make targets."""

import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time

from . import (ARCHES, BINARIES, LOCK, PACKAGE, PROGRAMS, VERSION, diagnostics, digest,
               examples, read, require, sha, wheel)

ARM_FILES = ("libssl.so.3", "libcrypto.so.3", "libc.so.6", "ld-linux-aarch64.so.1")
TOOLS = ("make", "as", "ld", "clang", "ld.lld", "gdb", "qemu-aarch64-static", "unshare", "python3")
MASKS = ["-o", "kern", "-o", "kern-cross", "-o", "build/kern-locate", "-o", "build/kernfmt"]


def identity(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=sha(raw))


def environment(tree):
    return dict(PATH=os.defpath, LC_ALL="C", TZ="UTC", HOME=str(tree / "home"),
                XDG_CACHE_HOME=str(tree / "cache"), TMPDIR=str(tree / "tmp"),
                DEBUGINFOD_URLS="", PYTHONDONTWRITEBYTECODE="1")


def run(tree, args, data=b"", status=0, timeout=45):
    result = subprocess.run(args, cwd=tree, input=data, capture_output=True,
                            env=environment(tree), timeout=timeout)
    require(result.returncode == status,
            f"{args[0]} returned {result.returncode}, wanted {status}: "
            f"{result.stdout[-200:]!r} {result.stderr[-512:]!r}")
    return result


def namespace(original):
    current = os.readlink("/proc/self/ns/net")
    interfaces = sorted(line.split(":", 1)[0].strip() for line in Path("/proc/net/dev").read_text().splitlines()
                        if ":" in line)
    require(current != original and interfaces == ["lo"], "a private loopback-only network namespace is required")
    require(os.geteuid() != 0, "use a regular user")
    return dict(distinct=True, interfaces=interfaces, method="unshare --user --map-current-user --net")


def materialize(tree, sources):
    for folder in ("home", "cache", "tmp", "build"):
        (tree / folder).mkdir(parents=True)
    for name, expected in sources.items():
        blob = read(name)
        require(sha(blob) == expected, f"source changed before execution: {name}")
        path = tree / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(blob)


def package_command(action, prefix, cache):
    return ["make", "--no-print-directory", "-f", "packaging/Makefile", action,
            "LOCK_SHA256=" + PACKAGE, "SOLVER=1", f"PREFIX={prefix}", f"CACHE={cache}"]


def validate_prefix(prefix):
    receipt = prefix / "share/kern/artifacts.sha256"
    names = set()
    for line in receipt.read_text().splitlines():
        checksum, name = line.split("  ", 1)
        path = prefix / name
        require(name not in names and path.is_relative_to(prefix) and path.resolve() == path,
                "duplicate, linked or escaping install path")
        require(sha(path.read_bytes()) == checksum, f"installed file digest mismatch: {name}")
        names.add(name)
    all_files = {str(file.relative_to(prefix)) for file in prefix.rglob("*") if file.is_file()}
    require(names == all_files - {"share/kern/artifacts.sha256"}, "partial install inventory")
    require({f"bin/{name}" for name in BINARIES} | {"bin/.venv/bin/z3"} <= names, "missing installed command")
    require(sha((prefix / "share/kern/kern.lock").read_bytes()) == PACKAGE, "wrong installed source lock")
    return dict(receipt=identity(receipt), commands={key: identity(prefix / "bin" / key)
                for key in (*BINARIES, ".venv/bin/z3")})


def setup(tree, prefix, cache, sources):
    require(not prefix.exists() and not tree.exists(), "an installation must start in a fresh directory")
    materialize(tree, sources)
    run(tree, package_command("install", prefix, cache), timeout=120)
    receipt = validate_prefix(prefix)
    for key in BINARIES:
        target = tree / key if key in ("kern", "kern-cross") else tree / "build" / key
        target.symlink_to(prefix / "bin" / key)
    run(tree, ["./kern", "build", "examples/clamp.kn", "--strict", "--laws", "examples/laws.kn",
               "-o", "build/clamp"])
    reply = run(tree, ["build/clamp", "101"])
    require(reply.stdout == b"100\n" and not reply.stderr, "installed solver and compiler check")
    receipt["clamp"] = dict(image=identity(tree / "build/clamp"), stdout=reply.stdout.decode(), exit=reply.returncode)
    return receipt


def check_lock_tamper(tree, prefix, cache):
    lock = tree / "packaging/kern.lock"
    detached = tree / "packaging/kern.lock.sha256"
    original = lock.read_bytes()
    require(sha(original) == PACKAGE, "unexpected original lock")
    changed = (b"1" if original.startswith(b"0") else b"0") + original[1:]
    lock.write_bytes(changed)
    phases = []
    for replace, message in ((False, b"lockfile digest mismatch"), (True, b"external lockfile digest mismatch")):
        if replace:
            detached.write_text(f"{sha(changed)}  packaging/kern.lock\n")
        failure = run(tree, package_command("install", prefix, cache), status=2)
        require(b"kern package: " + message + b"\n" in failure.stderr and not prefix.exists(),
                "lock corruption accepted or output published")
        phases.append(dict(replaced_detached=replace, exit=failure.returncode,
                           error=message.decode(), stderr_sha256=sha(failure.stderr)))
    return dict(original=PACKAGE, corrupt=sha(changed), phases=phases)


def arm_lib(root):
    for name in ("usr/lib/aarch64-linux-gnu", "lib/aarch64-linux-gnu", "lib"):
        path = root / name
        if all((path / lib).is_file() for lib in ARM_FILES):
            return path
    raise ValueError("provide the local AArch64 sysroot containing the loader, libc, libssl and libcrypto")


def builds(tree, root):
    (tree / "arm-libs").symlink_to(arm_lib(root))
    (tree / "arm-root").symlink_to(root)
    goals = ["utilities", *(f"build/{p}.arm" for p in PROGRAMS)]
    invocation = ["make", "--no-print-directory", "-j1", *MASKS, "ARM_LIB=arm-libs", *goals]
    process = run(tree, invocation, timeout=120)
    require(not process.stderr, "unexpected warnings during utility builds")
    records = {}
    for arch in ARCHES:
        records[arch] = {}
        arm = arch == "aarch64"
        prefix = ["qemu-aarch64-static", "-L", "arm-root"] if arm else []
        for program in PROGRAMS:
            path = f"build/{program}" + (".arm" if arm else "")
            data = (tree / path).read_bytes()
            require(data[:6] == b"\x7fELF\x02\x01" and int.from_bytes(data[18:20], "little") == (183 if arm else 62),
                    "expected native ELF target")
            smoke = run(tree, [*prefix, path, "--version"])
            require(smoke.stdout == f"{program} 0.1.0\n".encode() and not smoke.stderr,
                    f"version text mismatch for {program}")
            records[arch][program] = dict(image=identity(tree / path), stdout=smoke.stdout.decode(),
                                           exit=smoke.returncode, execution="QEMU" if arm else "native")
    return dict(argv=invocation, make_output=process.stdout.decode(), targets=records)


def negative_queries(tree):
    results = []
    for arch in ARCHES:
        for item in diagnostics():
            path = "build/" + item["label"] + ".kn"
            (tree / path).write_text(item["source"])
            started = time.monotonic_ns()
            checked = run(tree, ["./kern-cross", "--json", "check", path, "--target", arch], status=1)
            duration = time.monotonic_ns() - started
            message = json.loads(checked.stderr)
            require(not checked.stdout and message["level"] == "error" and message["path"] == path
                    and message["code"] == item["code"] and message["line"] == item["line"]
                    and message["message"], f"incorrect localized diagnostic {item['label']}")
            results.append(dict(target=arch, fault=item["label"], stderr=message, elapsed_ns=duration,
                                exit=checked.returncode))
    return results


def unittest_group(tree, path, count):
    begin = time.monotonic_ns()
    completed = run(tree, [sys.executable, "-I", "-B", path, "-v"], timeout=150)
    elapsed = time.monotonic_ns() - begin
    names = re.findall(rb"^(test_[A-Za-z0-9_]+) .* \.\.\. ok$", completed.stderr, re.M)
    require(not completed.stdout and len(set(names)) == count and f"Ran {count} tests in ".encode() in completed.stderr
            and completed.stderr.endswith(b"\nOK\n"), f"incomplete control suite {path}: {completed.stderr[-250:]!r}")
    return dict(script=path, checks=[name.decode() for name in names], elapsed_ns=elapsed)


def debugging(tree):
    # Use one fixed session per arch for all three correlated observations.
    process = run(tree, ["make", "--no-print-directory", "-s", *MASKS, "debugger-test"], timeout=100)
    require(not process.stderr, f"debugger diagnostics {process.stderr[:160]!r}")
    sessions = [json.loads(row) for row in process.stdout.splitlines()]
    require([s["arch"] for s in sessions] == list(ARCHES), "incomplete debugger sessions")
    for session in sessions:
        folder = tree / "build/debug" / session["arch"]
        expected = {name: sha((folder / name).read_bytes()) for name in
                    ("program", "source.kn", "symbols.jsonl", "program.kmap")}
        require(expected == session["hashes"], "stale debugger artifacts")
    return sessions


def run_all(fixture, cache, root, original):
    isolated = namespace(original)
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "requires a Linux x86-64 host")
    arm = arm_lib(root)
    tools = {}
    for name in TOOLS:
        path = shutil.which(name, path=os.defpath)
        require(path is not None, f"missing tool: {name}")
        tools[name] = identity(Path(path))
    report = dict(version=VERSION, fixture_sha256=sha(LOCK.read_bytes()), scored=False, acceptance_status="NOT_RUN",
                  host=platform.machine(), kernel=platform.release(), machine_qualified=False, network=isolated,
                  tools=tools, provider_inputs={lib: identity(arm / lib) for lib in ARM_FILES}, trials=[],
                  cells=[dict(id=c["catalog"]["id"], fixture_sha256=c["fixture_sha256"],
                              development=c["development"], acceptance=c["acceptance"]) for c in fixture["cells"]])
    with tempfile.TemporaryDirectory(prefix="kern-tool-") as scratch:
        work = Path(scratch).resolve()
        cached = work / "cache"
        cached.mkdir()
        name, expected = wheel()
        require((cache / name).is_file() and not (cache / name).is_symlink(), "missing pinned local Z3 wheel")
        shutil.copyfile(cache / name, cached / name)
        require(sha((cached / name).read_bytes()) == expected, "incorrect Z3 wheel")
        for trial in range(3):
            folder = work / str(trial)
            tree, prefix = folder / "source", folder / "prefix"
            installation = setup(tree, prefix, cached, fixture["inputs"])
            build = builds(tree, root)
            require(validate_prefix(prefix)["receipt"] == installation["receipt"], "installation changed")
            report["trials"].append(dict(index=trial, install=installation, build=build))
        # All remaining checks run once against the last fresh installation.
        report["examples"] = examples.run(tree, run)
        report["diagnostics"] = negative_queries(tree)
        report["editor"] = unittest_group(tree, "tests/editor.py", 4)
        report["formatter"] = unittest_group(tree, "tests/format.py", 8)
        report["debugger"] = debugging(tree)
        report["tamper"] = check_lock_tamper(tree, work / "rejected", cached)
    return dict(report, report_sha256=digest(report))
