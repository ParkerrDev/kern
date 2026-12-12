"""Reject incomplete or inconsistent public traces. No authentication or scoring."""

import base64
import json
import math
import re

from . import LOADER, LOCK, VERSION, digest, sha, source
from .runner import MAX_TRIALS, SEED, module_path, ordered, validate_oracle
from .trace import LIMITS


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON key")
    return result


def valid_sha(value):
    return isinstance(value, str) and bool(re.fullmatch("[0-9a-f]{64}", value))


def sealed(record, field):
    actual = digest({k: v for k, v in record.items() if k != field})
    require(actual == record[field], f"stale {field}")


def decode(stream):
    data = base64.b64decode(stream["base64"], validate=True)
    require(sha(data) == stream["sha256"] and len(data) == stream["bytes"], "altered process stream")
    return data


def sequence(commands, steps, earliest):
    require(len(commands) == len(steps), "incomplete command sequence")
    for cmd, (phase, args) in zip(commands, steps, strict=True):
        require(cmd["phase"] == phase and cmd["argv"] == args, "changed command or order")
        require(cmd["timeout_s"] == LIMITS.get(phase, LIMITS["default"]), "changed timeout")
        require(cmd["exit"] == 0 and cmd["timeout"] is False, "failed process")
        require(earliest <= cmd["start_ns"] <= cmd["end_ns"], "misordered process spans")
        earliest = cmd["end_ns"]
        for key in ("user_s", "system_s", "maxrss_kib", "input_blocks", "output_blocks",
                    "major_faults", "minor_faults", "voluntary_switches", "involuntary_switches"):
            require(cmd[key] >= 0 and math.isfinite(cmd[key]), "invalid usage")
        expected = {"check": b"checked\n", "audit": b"CRC-32C matches\n"}.get(phase, b"")
        require(decode(cmd["stderr"]) == expected, "wrong diagnostic")
        out = decode(cmd["stdout"])
        require(not out or phase in ("link", "oracle"), "extraneous stdout")
    return earliest


def phase_checks(build, plan, files, earliest):
    detail = plan["details"]
    program = detail["program"]
    require(earliest <= build["start_ns"], "misordered build")
    steps = build["commands"]
    end = sequence(steps, detail["commands"]["phases"], build["start_ns"])
    require(end <= build["end_ns"], "command outside build interval")
    require(steps[-2]["end_ns"] <= build["validation_start_ns"] <= steps[-1]["start_ns"],
            "misordered validation")
    image = files["build/" + program]
    require(build["artifact"] == dict(executable=image, module=files[module_path(program)], crc32c="matched"),
            "artifact identity mismatch")
    if program == "lfetch":
        link = build["link_inputs"]
        observed = set(decode(steps[-2]["stdout"]).decode().splitlines())
        require(observed | {LOADER} == set(link), "missing or extra link trace")
        require(all(item["bytes"] > 0 and valid_sha(item["sha256"]) for item in link.values()),
                "bad link input identity")
        for part in ("host", "output", "transport"):
            name = f"build/{part}-x86_64.o"
            require(link[name] == files[name], "stale network object")
    receipt = validate_oracle(decode(steps[-1]["stdout"]), program, image["sha256"])
    require(receipt == build["oracle"], "altered focused oracle")
    return build["end_ns"]


def check_row(row, block, plan, project, compiler, earliest):
    sealed(row, "trace_sha256")
    state = plan["catalog"]["parameters"]["build_state"]
    name = plan["details"]["program"]
    require(row["state"] == state and row["program"] == name and row["status"] == "BLOCKED"
            and row["block"] == block and row["case"] == plan["catalog"]["id"]
            and row["plan_sha256"] == plan["plan_sha256"], "plan identity mismatch")
    require(row["public_control"] == "observed", "failed development observation")
    require(set(row["cache"]) == {"dependency", "compiler", "code", "daemon", "proof", "filesystem",
                                  "application"} and all(row["cache"].values()), "incomplete cache state")
    base, prior, after = row["prepared"], row["before"], row["after"]
    expected = {**project["inputs"], "kern": compiler}
    if project["solver_sha256"]:
        expected[".venv/bin/z3"] = project["solver_sha256"]
    for key, value in expected.items():
        require(base[key]["sha256"] == value, f"changed input {key}")
    names = set(expected)
    outputs = {"build/" + name}
    if name == "lfetch":
        names.update(("build/output-x86_64.o", "build/transport-x86_64.o"))
        outputs.update((module_path(name), "build/host-x86_64.o"))
    require(set(base) == names and set(after) == names | outputs, "unaccounted files or cache")
    for files in (base, prior, after):
        require(all(v["bytes"] > 0 and valid_sha(v["sha256"]) for v in files.values()), "bad file identity")
    earliest = sequence(row["prebuild"], plan["details"]["commands"]["prebuild"], earliest)
    if state == "clean_app":
        require(prior == base and "prime" not in row, "dirty application start")
    else:
        require(set(prior) == set(after), "missing warm executable")
        earliest = phase_checks(row["prime"], plan, prior, earliest)
    require(earliest <= row["intent_ns"], "intent precedes preparation")
    earliest = row["intent_ns"]
    for key, value in base.items():
        require(prior[key] == value, "preparation changed an input")
        if state == "local_edit" and key == source(name):
            require(after[key]["sha256"] == project["edit"]["result_sha256"], "wrong body edit")
        else:
            require(after[key] == value, "modified dependency")
    if state == "local_edit":
        require(earliest <= row["edit_finished_ns"] and prior["build/" + name] != after["build/" + name],
                "missing body edit or stale executable")
        earliest = row["edit_finished_ns"]
    else:
        require("edit_finished_ns" not in row, "unexpected edit")
    if state == "no_change":
        require(after == prior, "no-change drift")
    return phase_checks(row["attempt"], plan, after, earliest)


def verify(raw, meta, plans):
    report = json.loads(raw, object_pairs_hook=unique)
    sealed(report, "report_sha256")
    require(report["lock_sha256"] == sha(LOCK.read_bytes()) and report["version"] == VERSION, "stale plans")
    require(report["public_only"] is True and report["scored"] is False and report["profile"] == "direct"
            and report["acceptance_status"] == "NOT_RUN" and report["errors"] == [], "invalid report status")
    require(1 <= report["trials"] <= MAX_TRIALS and report["seed"] == SEED, "invalid trial configuration")
    require(valid_sha(report["compiler_sha256"]) and report["machine"]["machine"] == "x86_64",
            "missing compiler or target identity")
    machine = report["machine"]
    require(machine["role"] == "unqualified development machine" and machine["clock"]["monotonic"] is True
            and machine["clock"]["calibrated"] is False and machine["allowed_cpus"]
            and machine["timeouts_s"] == LIMITS, "changed host or clock assurance")
    selected = [plan for plan in plans if plan["catalog"]["id"] in report["selected"]]
    active = [plan for plan in selected if plan["development"] == "runnable"]
    require(active and [plan["catalog"]["id"] for plan in selected] == report["selected"], "invalid selection")
    require([p["catalog"]["id"] for p in selected if p not in active] == report["omitted"], "hidden exclusion")
    tools = {"python"}
    if any(p["details"]["program"] == "lfetch" for p in active):
        tools.update(("as", "ld"))
    require(set(report["tools"]) == tools and all(v["version"] and valid_sha(v["sha256"])
            and v["bytes"] > 0 for v in report["tools"].values()), "missing tool identity")
    rows = report["observations"]
    require(len(rows) == report["trials"] * len(active), "missing or extra trial")
    earliest = 0
    identities = {}
    dependencies = {}
    for i in range(report["trials"]):
        for j, plan in enumerate(ordered(active, i)):
            row = rows[i * len(active) + j]
            program = plan["details"]["program"]
            earliest = check_row(row, i, plan, meta["projects"][program], report["compiler_sha256"], earliest)
            for side in ("prime", "attempt"):
                if side in row:
                    key = (program, side == "attempt" and row["state"] == "local_edit")
                    artifact = row[side]["artifact"]
                    require(identities.setdefault(key, artifact) == artifact, "inconsistent repeated output")
                    for path, item in row[side].get("link_inputs", {}).items():
                        if path.startswith("/"):
                            require(dependencies.setdefault(path, item) == item, "system dependency drift")
    return dict(checked_observations=len(rows), report_sha256=report["report_sha256"],
                scored=False, acceptance_status="NOT_RUN")
