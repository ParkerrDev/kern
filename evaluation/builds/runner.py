"""Isolated unscored development execution. Input validation precedes every trial."""

from collections import defaultdict
import json
import os
from pathlib import Path
import struct
import tempfile

from . import cold, proof_edit
from . import CHECKS, LOADER, LOCK, VERSION, commands, digest, edit, read, sha, source
from .trace import CLOCK, fingerprint, host, invoke, tool_identity, tool_paths

SEED = 1711
MAX_TRIALS = 1000


def crc32c(data):
    total = 0xffffffff
    for value in data:
        total ^= value
        for _ in range(8):
            total = (total >> 1) ^ (0x82f63b78 if total & 1 else 0)
    return total ^ 0xffffffff


def module_path(program):
    return "build/lfetch.x86_64.ktm" if program == "lfetch" else "build/" + program


def validate_image(tree, program):
    binary = tree / "build" / program
    module = tree / module_path(program)
    if binary.is_symlink() or module.is_symlink() or not os.access(binary, os.X_OK):
        raise ValueError("missing, linked or nonexecutable artifact")
    image, data = binary.read_bytes(), module.read_bytes()
    if (len(image) < 64 or image[:7] != b"\x7fELF\x02\x01\x01"
            or struct.unpack_from("<HH", image, 16) != (3, 62)):
        raise ValueError("wrong executable target")
    magic = b"KTM1" if program == "lfetch" else b"\x7fELF"
    if (len(data) < 184 or data[:4] != magic or data[-8:-4] != b"KRN1"
            or crc32c(data[:-4]) != int.from_bytes(data[-4:], "little")):
        raise ValueError("damaged compiler output")
    if program == "lfetch" and image.count(data) != 1:
        raise ValueError("linked executable does not embed exactly the checked module")
    return dict(executable=fingerprint(binary), module=fingerprint(module), crc32c="matched")


def validate_oracle(data, program, binary_hash):
    receipt = json.loads(data)
    if (not isinstance(receipt, dict) or receipt.get("scored") is not False or receipt.get("checks") != CHECKS[program]
            or receipt.get("binary_sha256") != binary_hash or receipt.get("host") != "x86_64"
            or receipt.get("mode") != "host" or receipt.get("failed") != []):
        raise ValueError("unexpected oracle receipt")
    if program != "lfetch" and receipt.get("permission_covered") is not True:
        raise ValueError("permission oracle missing")
    if program == "lfind" and receipt.get("descriptor_limits_covered") is not True:
        raise ValueError("descriptor oracle missing")
    return receipt


def dependencies(tree, trace):
    # GNU ld -t reports both objects and expanded linker-script file names.
    # Dynamic loader activity and transitive dlopen paths remain untraced.
    inputs = trace.decode("utf8").splitlines()
    if inputs[:3] != [f"build/{p}-x86_64.o" for p in ("host", "output", "transport")]:
        raise ValueError("unexpected network link object list")
    if not all(any(Path(p).name == name for p in inputs)
               for name in ("libssl.so", "libcrypto.so", "libc.so")):
        raise ValueError("incomplete network link trace")
    result = {}
    for name in [*inputs, LOADER]:
        path = tree / name
        result[name] = fingerprint(path)
    return result


def tree_inventory(tree):
    current = {}
    for path in sorted(tree.rglob("*")):
        if path.is_symlink():
            raise ValueError("unexpected symlink in private workspace")
        if not path.is_dir():
            current[path.relative_to(tree).as_posix()] = fingerprint(path)
    return current


def seed_tree(tree, compiler, provider, project, sources):
    for subdir in ("build", "home", "cache", "temp"):
        (tree / subdir).mkdir()
    if not sources:
        (tree / "kern").write_bytes(compiler)
        (tree / "kern").chmod(0o500)
    for name, expected in (project["inputs"] | sources).items():
        content = read(name)
        if sha(content) != expected:
            raise ValueError(f"changed project input {name}")
        path = tree / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(content)
        path.chmod(0o400)
    if project["solver_sha256"]:
        if provider is None or sha(provider) != project["solver_sha256"]:
            raise ValueError("the pinned Z3 executable is needed for the checked helper laws")
        path = tree / ".venv/bin/z3"
        path.parent.mkdir(parents=True)
        path.write_bytes(provider)
        path.chmod(0o500)


def modify(tree, program, project, state):
    path = tree / source(program)
    if state == proof_edit.STATE:
        updated = proof_edit.edit(path.read_bytes())
    else:
        updated = edit(program, path.read_bytes())
        if sha(updated) != project["edit"]["result_sha256"]:
            raise ValueError("unexpected edited bytes")
    replacement = path.with_suffix(".next")
    replacement.write_bytes(updated)
    replacement.chmod(0o400)
    replacement.replace(path)


def build(tree, tools, detail, record, edited=False):
    streams = {}
    program = detail["program"]
    record.update(start_ns=CLOCK(), commands=[])
    for entry in detail["commands"]["phases"]:
        phase = entry[0]
        if phase == "helper_manifest":
            proof_edit.project(tree, edited)
        if phase == "oracle":
            record["validation_start_ns"] = CLOCK()
            record["artifact"] = validate_image(tree, program)
        out = invoke(tree, tools, entry, record["commands"])
        if phase in proof_edit.STREAMS:
            proof_edit.receive(tree, phase, out, edited)
            streams[phase] = out
        if phase == "compiler_assemble":
            deps = (tree / "build/kern.d").read_bytes().decode("ascii")
            cold.check_dependencies(deps, detail["compiler_sources"])
            record["bootstrap"] = dict(dependencies=deps)
        if phase == "compiler_link":
            record["bootstrap"].update(compiler_segments=cold.static_types((tree/"kern").read_bytes(), 2),
                                       files={k:fingerprint(tree/k) for k in cold.OUTPUTS})
        if phase == "compile" and "bootstrap" in record:
            image = (tree / "build" / program).read_bytes()
            record["bootstrap"]["application_segments"] = cold.static_types(image, 3)
        if phase == "link":
            record["link_inputs"] = dependencies(tree, out)
        if phase == "oracle":
            identity = record["artifact"]["executable"]["sha256"]
            record["oracle"] = validate_oracle(out, program, identity)
            if validate_image(tree, program) != record["artifact"]:
                raise ValueError("artifact changed during validation")
    if "proof" in detail:
        record["proof"] = proof_edit.receipt(tree_inventory(tree), streams, record["artifact"], edited)
    record["end_ns"] = CLOCK()


def trial(tree, tools, compiler, provider, project, plan, row):
    detail = plan["details"]
    program = detail["program"]
    state = plan["catalog"]["parameters"]["build_state"]
    profile = plan["catalog"]["parameters"]["optimization_profile"]
    if (plan["development"] != "runnable" or detail.get("actual_profile") != profile
            or detail["commands"] != commands(program, profile, state)):
        raise ValueError("unsupported or mislabelled build cell")
    sources = detail.get("compiler_sources", {})
    if state == cold.STATE and sources != cold.inputs():
        raise ValueError("stale bootstrap sources")
    seed_tree(tree, compiler, provider, project, sources)
    row.update(prebuild=[], cache=dict(
        dependency="prebuilt compiler with embedded runtime, no standalone application libraries",
        compiler="new process per command, no persistent compiler cache exposed",
        code="no reusable code cache exposed", daemon="none launched or contacted",
        proof="no proof cache exposed, application evidence incomplete",
        filesystem="OS page cache uncontrolled, no flush or eviction",
        application="empty" if state in ("clean_app", cold.STATE) else "validated prior executable retained"))
    if sources:
        row["cache"]["dependency"] = cold.START
    if program == "lfetch":
        row["cache"].update(dependency="private transport and output objects, preinstalled system libraries",
                            proof="pure helper laws checked with the compiler, solver dispatch untraced")
    if state == proof_edit.STATE:
        row["cache"]["proof"] = proof_edit.START
    for entry in detail["commands"]["prebuild"]:
        invoke(tree, tools, entry, row["prebuild"])
    base = tree_inventory(tree)
    expected = set(project["inputs"]) | (set(sources) if sources else {"kern"})
    if program == "lfetch":
        expected.update((".venv/bin/z3", "build/output-x86_64.o", "build/transport-x86_64.o"))
    if set(base) != expected:
        raise ValueError("unexpected private input or application cache")
    row["prepared"] = base
    if state not in ("clean_app", cold.STATE):
        row["prime"] = {}
        build(tree, tools, detail, row["prime"])
    prior = tree_inventory(tree)
    if any(prior.get(k) != v for k, v in base.items()):
        raise ValueError("a declared dependency changed before the trial")
    row["before"] = prior
    row["intent_ns"] = CLOCK()
    if state in ("local_edit", proof_edit.STATE):
        modify(tree, program, project, state)
        row["edit_finished_ns"] = CLOCK()
    row["attempt"] = {}
    build(tree, tools, detail, row["attempt"], edited=state == proof_edit.STATE)
    row["after"] = tree_inventory(tree)
    current = row["after"]
    outputs = {"build/" + program}
    if program == "lfetch":
        outputs.update(("build/host-x86_64.o", module_path(program)))
    if state == proof_edit.STATE:
        outputs.update(proof_edit.OUTPUTS)
        if row["attempt"]["artifact"] != row["prime"]["artifact"]:
            raise ValueError("proof changed executable or module")
    if sources:
        outputs.update(cold.OUTPUTS)
        if any(current[k] != v for k,v in row["attempt"]["bootstrap"]["files"].items()):
            raise ValueError("changed compiler during validation")
    if set(current) != set(base) | outputs:
        raise ValueError("undeclared final file or missing output")
    for name, original in base.items():
        wanted = original["sha256"]
        if name == source(program) and state == "local_edit":
            wanted = project["edit"]["result_sha256"]
        if name == source(program) and state == proof_edit.STATE:
            wanted = proof_edit.CHANGED
        if current[name]["sha256"] != wanted:
            raise ValueError(f"unexpected change to {name}")
    if state == "no_change" and current != prior:
        raise ValueError("no-change run changed file bytes")
    if state == "local_edit" and current["build/" + program] == prior["build/" + program]:
        raise ValueError("edit did not change the executable under the selected profile")
    if "prime" in row and row["prime"].get("link_inputs", {}).keys() != row["attempt"].get("link_inputs", {}).keys():
        raise ValueError("changed link closure")
    row["public_control"] = "observed"


def ordered(plans, index):
    return sorted(plans, key=lambda p: digest([VERSION, SEED, index, p["catalog"]["id"]]))


def execute(meta, plans, compiler_path, trials):
    if not 1 <= trials <= MAX_TRIALS:
        raise ValueError(f"trials must be 1 through {MAX_TRIALS}")
    supported = [p for p in plans if p["development"] == "runnable"]
    if not supported:
        raise ValueError("choose at least one runnable development cell")
    machine = host()
    compiler = None
    if any("compiler_sources" not in p["details"] for p in supported):
        compiler_path = compiler_path.resolve(strict=True)
        if not os.access(compiler_path, os.X_OK):
            raise ValueError("the supplied compiler must be executable")
        compiler = compiler_path.read_bytes()
    network = any(p["details"]["program"] == "lfetch" for p in supported)
    provider = None
    if network:
        path = compiler_path.parent / ".venv/bin/z3"
        if path.is_file():
            provider = path.read_bytes()
    tools = tool_paths(network or any("compiler_sources" in p["details"] for p in supported))
    identities = tool_identity(tools)
    report = dict(version=VERSION, public_only=True, scored=False, acceptance_status="NOT_RUN",
                  lock_sha256=sha(LOCK.read_bytes()), machine=machine, trials=trials, seed=SEED,
                  tools=identities, compiler_sha256=sha(compiler) if compiler else None, compiler_invocations_in_parallel=1,
                  compiler_origin="source bootstrap for cold_deps, caller-supplied executable otherwise",
                  compiler_cache_policy="private checkout per trial, shared caches untouched",
                  provider_execution="untraced", declared_threads=8, profile="per-case",
                  limits=["phase interiors, H1, matched baselines and independent verification unavailable",
                          "compiler internal worker count unknown, eight-thread budget unvalidated",
                          "external package fetch and install excluded, compiler construction only for cold_deps",
                          "clock overhead uncalibrated, no acceptance statistics or warm/cold page-cache claim"],
                  selected=[p["catalog"]["id"] for p in plans],
                  omitted=[p["catalog"]["id"] for p in plans if p["development"] != "runnable"],
                  observations=[], errors=[])
    artifacts = defaultdict(set)
    links = {}
    built = {}
    for block in range(trials):
        for plan in ordered(supported, block):
            item = plan["catalog"]
            program = item["parameters"]["program"]
            row = dict(block=block, case=item["id"], plan_sha256=plan["plan_sha256"],
                       state=item["parameters"]["build_state"], program=program, status="BLOCKED",
                       profile=item["parameters"]["optimization_profile"])
            report["observations"].append(row)
            try:
                with tempfile.TemporaryDirectory(prefix="kern-build-") as temp:
                    trial(Path(temp), tools, compiler, provider, meta["projects"][program], plan, row)
                if row["state"] == cold.STATE:
                    for path in cold.OUTPUTS:
                        if built.setdefault(path, row["after"][path]) != row["after"][path]:
                            raise ValueError(f"inconsistent bootstrap output {path}")
                for side in ("prime", "attempt"):
                    if side not in row:
                        continue
                    for name, data in row[side].get("link_inputs", {}).items():
                        if name.startswith("/") and links.setdefault(name, data) != data:
                            raise ValueError(f"system dependency drift {name}")
                    source_kind = "edited" if row["state"] == "local_edit" and side == "attempt" else "original"
                    artifacts[(program, source_kind, row["profile"])].add(row[side]["artifact"]["executable"]["sha256"])
            except (OSError, ValueError, KeyError) as exc:
                row.update(public_control="error", error=str(exc))
                report["errors"].append(dict(case=item["id"], block=block, reason=str(exc)))
            row["trace_sha256"] = digest(row)
    for (program, kind, profile), values in artifacts.items():
        if len(values) != 1:
            report["errors"].append(dict(program=program, source=kind, profile=profile, reason="inconsistent artifacts"))
        if profile == "optimized" and values & artifacts.get((program, kind, "fast"), set()):
            report["errors"].append(dict(program=program, source=kind, reason="profile images coincide"))
    if tool_identity(tools) != identities or (compiler and compiler_path.read_bytes() != compiler):
        report["errors"].append(dict(reason="toolchain changed during the run"))
    report["report_sha256"] = digest(report)
    return report
