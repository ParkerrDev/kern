"""Validate raw controls separately from the runner. This does not authenticate a report."""

import json
import re

from . import ARCHES, BINARIES, LOCK, PACKAGE, PROGRAMS, VERSION, digest, require, sha
from .workflows import ARM_FILES, TOOLS


def unique(pairs):
    mapping = dict(pairs)
    require(len(mapping) == len(pairs), "duplicate report field")
    return mapping


def fingerprint(item):
    return item["bytes"] > 0 and bool(re.fullmatch("[0-9a-f]{64}", item["sha256"]))


def cells(fixture):
    return [dict(id=c["catalog"]["id"], fixture_sha256=c["fixture_sha256"],
                 development=c["development"], acceptance=c["acceptance"]) for c in fixture["cells"]]


def check_builds(trials):
    require(len(trials) == 3, "expected three fresh trials")
    for i, trial in enumerate(trials):
        require(trial["index"] == i and trial["install"] == trials[0]["install"], "install drift")
        receipt = trial["install"]
        require(set(receipt["commands"]) == {*BINARIES, ".venv/bin/z3"}
                and all(fingerprint(v) for v in receipt["commands"].values()) and fingerprint(receipt["receipt"]),
                "incomplete toolchain")
        require(receipt["clamp"]["stdout"] == "100\n" and receipt["clamp"]["exit"] == 0
                and fingerprint(receipt["clamp"]["image"]), "broken example after install")
        build = trial["build"]
        require(build["targets"] == trials[0]["build"]["targets"] and set(build["targets"]) == set(ARCHES),
                "clean utility builds differ")
        require("utilities" in build["argv"] and "ARM_LIB=arm-libs" in build["argv"], "missing build goals")
        for arch in ARCHES:
            items = build["targets"][arch]
            require(set(items) == set(PROGRAMS), "missing a utility")
            for name, entry in items.items():
                require(entry["execution"] == ("native" if arch == "x86_64" else "QEMU"), "wrong execution kind")
                require(fingerprint(entry["image"]) and entry["exit"] == 0
                        and entry["stdout"] == f"{name} 0.1.0\n", "version smoke failed")
                compiler = "kern" if arch == "x86_64" else "kern-cross"
                require(f"./{compiler} build utilities/{name}.kn" in build["make_output"],
                        "missing compiler invocation")


def check_examples(actual, fixture):
    wanted = {(key, arch) for key in fixture["examples"] for arch in ARCHES
              if not (key == "docs/language.md#5" and arch == "aarch64")}
    require(len(actual) == len(wanted), "missing documentation check")
    for result in actual:
        key = result["source"]
        item = (key, result["target"])
        require(item in wanted, "unexpected documentation check")
        wanted.remove(item)
        expected = fixture["examples"][key]
        require(result["source_sha256"] == expected["sha256"]
                and result["observations"] == expected["outcomes"], "documentation mismatch")
        if expected["outcomes"]:
            require(result["action"] == "build" and re.fullmatch("[0-9a-f]{64}", result["image_sha256"]),
                    "expected an executable example")
        else:
            require(result["action"] == "check" and result["image_sha256"] is None, "expected a proof check")


def check_editor(report, fixture):
    wanted = [(arch, error) for arch in ARCHES for error in fixture["errors"]]
    for (arch, item), result in zip(wanted, report["diagnostics"], strict=True):
        message = result["stderr"]
        require(result["target"] == arch and result["fault"] == item["label"] and result["exit"] == 1
                and result["elapsed_ns"] > 0 and message["code"] == item["code"]
                and message["path"] == "build/" + item["label"] + ".kn"
                and message["line"] == item["line"] and message["level"] == "error", "wrong diagnostic")
    for group, script, count, mandatory in (("editor", "tests/editor.py", 4, {"test_tasks", "test_pure"}),
                                            ("formatter", "tests/format.py", 8,
                                             {"test_repository", "test_native_bytes"})):
        item = report[group]
        require(item["script"] == script and len(set(item["checks"])) == len(item["checks"]) == count
                and mandatory <= set(item["checks"]) and item["elapsed_ns"] > 0, "partial tooling checks")


def check_debugger(sessions, fixture):
    for arch, session in zip(ARCHES, sessions, strict=True):
        require(session["arch"] == arch and session["emulated"] is (arch == "aarch64")
                and session["exit"] == 42 and session["scored"] is False and session["status"] == "NOT_RUN",
                "debugger assurance drift")
        require(set(session["hashes"]) == {"program", "program.kmap", "source.kn", "symbols.jsonl"}
                and session["hashes"]["source.kn"] == fixture["inputs"]["examples/debug.kn"]
                and all(re.fullmatch("[0-9a-f]{64}", h) for h in session["hashes"].values()),
                "unbound debugger artifacts")
        callee, caller = session["stack"]
        require((callee["proc"], callee["line"], callee["x"], callee["value"]) == ("twice", 4, 21, 42)
                and (caller["proc"], caller["line"]) == ("main", 7)
                and 176 <= callee["offset"] < caller["return_offset"], "bad stack or local")


def verify(raw, fixture):
    report = json.loads(raw, object_pairs_hook=unique)
    require(report["report_sha256"] == digest({k: v for k, v in report.items() if k != "report_sha256"}),
            "altered tooling receipt")
    require(report["version"] == VERSION and report["fixture_sha256"] == sha(LOCK.read_bytes())
            and report["cells"] == cells(fixture) and report["host"] == "x86_64"
            and report["machine_qualified"] is False and report["acceptance_status"] == "NOT_RUN"
            and report["scored"] is False, "unsupported tooling assurance or stale fixtures")
    require(report["network"]["distinct"] is True and report["network"]["interfaces"] == ["lo"],
            "offline isolation missing")
    for key, expected in (("tools", TOOLS), ("provider_inputs", ARM_FILES)):
        require(set(report[key]) == set(expected) and all(fingerprint(item) for item in report[key].values()),
                "incomplete tooling identities")
    check_builds(report["trials"])
    check_examples(report["examples"], fixture)
    check_editor(report, fixture)
    check_debugger(report["debugger"], fixture)
    tamper = report["tamper"]
    require(tamper["original"] == PACKAGE and tamper["corrupt"] != PACKAGE, "missing lock mutation")
    for replaced, step in zip((False, True), tamper["phases"], strict=True):
        require(step["replaced_detached"] is replaced and step["exit"] == 2 and step["error"] ==
                ("external " if replaced else "") + "lockfile digest mismatch", "tamper response mismatch")
    return dict(cases=len(report["cells"]), trials=len(report["trials"]), examples=len(report["examples"]),
                diagnostics=len(report["diagnostics"]), debugger_sessions=len(report["debugger"]),
                report_sha256=report["report_sha256"], acceptance_status="NOT_RUN", scored=False)
