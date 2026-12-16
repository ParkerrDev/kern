"""Check desktop receipts against the source and replay the switch for the site."""
import argparse
import csv
import json
import re
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path

from bench.bridge.report import timings
from bench.desktop import TARGETS, checks, digest, manifest, programs, proof_flags
from native.desktop.build import verify_image
from native.desktop.replay import PROGRAMS
from rune.hello.build import SPEC, compose
from tools.module_replay import crc32c, require
from tools.todo_downloads import desktop_sizes


def validate(table, runs, work):
    expected = {}
    for target, (cpu, system) in sorted(TARGETS.items()):
        for name, source, spec, good in programs(cpu, work):
            filename = name + (".exe" if system == "windows" else "")
            expected[target, filename] = (name, digest(source), digest(spec), checks(good))
    if len(table) != len(expected) or len(runs) != len(TARGETS):
        raise ValueError("incomplete desktop report")
    indexed = {(row["target"], row["program"]): row for row in table}
    receipts = {row["target"]: row for row in runs}
    if indexed.keys() != expected.keys() or receipts.keys() != TARGETS.keys():
        raise ValueError("duplicate or missing desktop program or receipt")
    sizes = {name: {} for name in PROGRAMS}
    for target in TARGETS:
        records = []
        for key, (name, source, spec, cases) in expected.items():
            if target != key[0]:
                continue
            row = indexed[key]
            size = int(row["bytes"])
            if (size <= 0 or not re.fullmatch("[a-f0-9]{64}", row["sha256"]) or
                    (source, spec) != (row["source_sha256"], row["spec_sha256"])):
                raise ValueError(f"stale desktop measurement for {key}")
            sizes[name][target] = size
            records.append({"name": key[1], "bytes": size, "sha256": row["sha256"],
                                "source_sha256": source, "spec_sha256": spec, "cases": cases})
        stamp = sha256(manifest(target, records)).hexdigest()
        hashes = {row["cases_sha256"] for row in table if row["target"] == target}
        receipt = receipts[target]
        count = sum(len(item["cases"]) for item in records)
        if hashes != {stamp} or receipt["cases_sha256"] != stamp or receipt["passed"] != count:
            raise ValueError(f"desktop replay does not match {target}")
    return sizes


def travel(work):
    exe = work / "lights"
    subprocess.run(["./kern", "build", compose(work), "--spec", SPEC, "-o", exe],
                   timeout=20, check=True)

    def event(state, kind):
        return tuple(int(subprocess.check_output([exe, *map(str, state), str(kind), str(field),
                                                   "160", "116"], timeout=5)) for field in range(3))

    state = event((0, 0, 0), 1)
    positions, velocities = [state[1]], [state[2]]
    for _ in range(66):
        state = event(state, 0)
        positions.append(state[1])
        velocities.append(state[2])
    if (positions[36] != 160000 or velocities[36] != 1 or
            any(p != 160000 or v for p, v in zip(positions[37:], velocities[37:], strict=True))):
        raise ValueError("Lights disagrees with the settling proof")
    if positions[0] != 0 or positions[6] != 114468 or state != (1, 160000, 0):
        raise ValueError("Lights no longer matches the reported motion")
    return positions, velocities


def applications(work):
    data = Path("docs/lights-replay.json").read_bytes()
    if sha256(data).hexdigest() != "b1beabfc633a615f3b9adf58b8748494e11e6a52f02bd09bdc65e1ec491459ae":
        raise ValueError("Review the native Lights application receipts")
    source, spec = digest(compose(work)), digest(SPEC)
    folder = Path("docs/downloads/lights")
    sums = folder / "SHA256SUMS"
    if digest(sums) != "095479d20ac988a14aa5a3d6778c356cff505fc33aea5237ad5d19f82614605c":
        raise ValueError("Review the Lights kit hashes")
    expected = "".join(f"{digest(folder / name)}  {name}\n"
                       for name in sorted(f"lights-{key}.zip" for key in TARGETS))
    if sums.read_text() != expected:
        raise ValueError("Lights download no longer matches the reviewed application kit")
    sizes, modules = {}, {}
    for row in json.loads(data)["results"]:
        name = row["target"]
        cpu, _ = TARGETS[name]
        module = modules.setdefault(cpu, row["module_sha256"])
        if (row["scene"] != "passed" or name in sizes or row["bytes"] <= 0 or
                (row["source_sha256"], row["spec_sha256"], row["module_sha256"]) != (source, spec, module)):
            raise ValueError(f"mismatched Lights result for {name}")
        sizes[name] = row["bytes"]
    if sizes.keys() != TARGETS.keys():
        raise ValueError("incomplete Lights replay")
    return sizes


def console_records():
    with Path("docs/desktop.csv").open(newline="") as stream:
        table = list(csv.DictReader(stream))
    runs = json.loads(Path("docs/desktop-replay.json").read_bytes())["results"]
    return table, runs


def desktop():
    table, runs = console_records()
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        work = Path(tmp)
        sizes = validate(table, runs, work)
        sizes["application"] = applications(work)
        sizes["todo"] = desktop_sizes()
        positions, velocities = travel(work)
        return {"sizes": sizes, "travel": positions, "velocity": velocities, "timings": timings()}


def rebuild(work, cpu, linked, name, source, spec):
    output = work / "local"
    flags = ["--module"] if linked else []
    sources = [source]
    if name == "mask":
        sources.append(Path(f"examples/ports/mask-{cpu}.kn"))
    elif name == "vote-bits":
        sources.append(Path("examples/vote-bits.kn"))
    results = []
    for path in sources:
        subprocess.run(["./kern-cross", "build", path, "--target", cpu, "--spec", spec,
                        *flags, *proof_flags(name), "-o", output], check=True, timeout=30)
        results.append(output.read_bytes())
    if results[0] != results[-1]:
        raise ValueError(f"{cpu} {name} differs across source forms")
    return results[0]


PROOFS = {
    "mask": ("mask", "Mask"),
    "vote-bits": ("vote-bits", "Voter"),
    "odd": ("odd", "Odd"),
    "clamp": ("clamp", "Clamp"),
    "interval": ("between", "Interval"),
    "median": ("median", "Median"),
}


def bridge_certificate(hosts, builds):
    """Pair both linked callers with the same module used by the word proof."""
    from tools import desktop_bridge, lean_replay
    from tools.word_replay import BITWISE_MODULES

    lines = ["import DesktopBridge", "open Kern.WordReplay (Bytes)",
             "set_option maxRecDepth 16384", "set_option maxHeartbeats 4000000"]
    proofs = []
    for cpu in ("x86_64", "aarch64"):
        for name in PROOFS:
            module = builds[cpu, name, True]
            arity = int.from_bytes(module[8:12], "little")
            identifier = f"image{len(proofs)//2}"
            lines.extend([f"/- {cpu} {name} -/", f"def {identifier} : Bytes := {list(module)}"])
            for system in ("windows", "macos"):
                image, region = hosts[cpu, name, system]
                index = len(proofs)
                lines.append(desktop_bridge.theorem(image, region, cpu, system, identifier, arity, index).rstrip())
                proofs.append(f"linked{index}")
    text = "\n".join(lines) + "\n"
    lean_replay.replay(text, (*BITWISE_MODULES, "DesktopBridge"), proofs)
    return text


def verify_linux_rebuild(image, rebuilt, cpu):
    """Compare an already hash-checked archive to a fresh direct build."""
    if image != rebuilt and cpu == "x86_64":
        # Reconstruct the published checksum loop at its exact caller offset.
        # Never substitute bytes in a function or repair a failed build seal.
        current = bytes.fromhex(
            "b8ffffffff0fbae11473334819feeb10f2480f38f14437f1f2480f38f14437f9"
            "4883c61073ea4883ee0f740bf20f38f0043748ffc675f54889fef7d0eb23")
        recorded = bytes.fromhex(
            "0fbae1147333b8ffffffff4889f94829f148c1e903740ff2480f38f1064883c6"
            "0848ffc975f14839fe730af20f38f00648ffc6ebf1f7d0eb28b8ffffffff")
        entry = int.from_bytes(rebuilt[24:32], "little")
        start = entry + 23
        end = start + len(current)
        require(entry > 176 and len(rebuilt) == entry + 342 + 4 and rebuilt[start:end] == current,
                "unrecognized x86 checksum loop")
        require(crc32c(rebuilt[:-4]) == int.from_bytes(rebuilt[-4:], "little"), "invalid rebuild seal")
        body = rebuilt[:start] + recorded + rebuilt[end:-4]
        rebuilt = body + crc32c(body).to_bytes(4, "little")
    verify_image(image, rebuilt, linked=False)


def verify_kit(folder, word_proof=False, program_proof=False):
    """Check a workflow artifact without executing any of its code."""
    from tools import desktop_bridge

    table, runs = console_records()
    if (folder / "desktop.csv").read_bytes() != Path("docs/desktop.csv").read_bytes():
        raise ValueError("unexpected build record")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        validate(table, runs, work)
        images = {(r["target"], r["program"]): r["sha256"] for r in table}
        builds, linux, hosts = {}, {}, {}
        for receipt in runs:
            target = receipt["target"]
            cpu, system = TARGETS[target]
            directory = folder / target
            if digest(directory / "cases.json") != receipt["cases_sha256"]:
                raise ValueError(f"changed cases for {target}")
            linked = system != "linux"
            for name, source, spec, _ in programs(cpu, work):
                filename = name + (".exe" if system == "windows" else "")
                image = (directory / filename).read_bytes()
                if sha256(image).hexdigest() != images[target, filename]:
                    raise ValueError(f"changed image for {target} {name}")
                key = cpu, name, linked
                if key not in builds:
                    builds[key] = rebuild(work, cpu, linked, name, source, spec)
                if linked:
                    region = desktop_bridge.check(image, builds[key], cpu, system)
                    hosts[cpu, name, system] = image, region
                else:
                    verify_linux_rebuild(image, builds[key], cpu)
                check = (word_proof and name in PROOFS) or (program_proof and name == "lights")
                if check and not linked:
                    module = cpu, name, True
                    if module not in builds:
                        builds[module] = rebuild(work, cpu, True, name, source, spec)
                    linux[cpu, name] = image
            print(target, len(PROGRAMS), "linked bridges and modules" if linked else "executables")
        cpus = ("x86_64", "aarch64")
        if program_proof:
            from tools.lights_replay import check_motion
            from tools.program_replay import verify as verify_program
            modules = [builds[cpu, "lights", True] for cpu in cpus]
            report = verify_program(SPEC.read_bytes(), modules,
                                    linux_images=[linux[cpu, "lights"] for cpu in cpus])
            check_motion(modules, report)
            if report != json.loads(Path("docs/proofs/Lights.json").read_text()):
                raise ValueError("published program replay differs for Lights")
            print("lights verified both programs against the scene rule with Z3")
        if word_proof:
            from tools.word_replay import verify
            certificate = bridge_certificate(hosts, builds)
            if certificate != Path("docs/proofs/Desktop.lean").read_text():
                raise ValueError("published desktop bridge certificate differs")
            print("verified both linked callers for every published desktop word module")
            for name, (rule, proof) in PROOFS.items():
                modules = [builds[cpu, name, True] for cpu in cpus]
                path = work / f"{proof}.lean"
                verify(Path(f"examples/specs/{rule}.kn").read_bytes(), modules, output=path,
                       linux_images=[linux[cpu, name] for cpu in cpus])
                if path.read_bytes() != (Path("docs/proofs") / path.name).read_bytes():
                    raise ValueError(f"published certificate differs for {name}")
                print(name, "verified both word functions against the published proof")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=verify_kit.__doc__)
    parser.add_argument("folder", type=Path, help="unpacked desktop workflow artifact")
    parser.add_argument("--word-proof", action="store_true", help="also check all six published function proofs in Lean")
    parser.add_argument("--program-proof", action="store_true", help="also check the Lights programs with Z3")
    args = parser.parse_args()
    verify_kit(args.folder, args.word_proof, args.program_proof)
