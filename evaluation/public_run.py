"""Read complete, pinned, unscored conformance runs for public extracts."""
import json
import re

from evaluation.conformance import axioms, cache, fixtures
from evaluation.conformance.bundle import selection
from evaluation.conformance.runner import SENTINEL, diagnostic
from evaluation.contract import canonical, digest, require

MARKERS = {"purpose": "public-development", "status": "NOT_RUN", "scored": False}

SHIFT_RUN = (732, "df320ea022864600a1dd776e6f096b95052773d3d5e8dde1dccc1f7a152fc1b9")
ROTATION_RUN = (1230, "08c86a2351a857a334076701df46fe81c4ffa8c5946f31f7883faa81e34d2fa0")
LAYOUT_RUN = (1166, "ae9eba432014c711b245cb91c2ccfe198c3d2d308f5b91ba11a093767c9ca8f0")
CACHE_RUN = (1098, "529ae6a2a03ab5db663bb2415e0ecdeb2176925f1c3f4edb6202ca97fdcfa93b")
AXIOM_RUN = (1050, "276608b14ff8d92b038e8adcafd8e2c4eaf39b3057d1f0df41d78318996a672a")
BOUNDS_RUN = (1002, "4ce1a9202120f219611aab1e1abc3f0567ec94b3d81aff016a3e6fd9d2deffae")
ALIAS_RUN = (954, "d611fe61acbadd8a926538529a666d4445cd2a08d18937e41a4af2307f89e5b1")
LIFETIME_RUN = (876, "5eb16f9d32448e88b2e4938274b7878b8a22cf7d0ce428ca7bff734db93a5e30")
ORDERED_RUN = (844, "2fbd81e747d7f143e263dd885c109b50e2703c0f9449a745a65cfc70ea8c2e26")
SCHEDULE_RUN = (820, "b3290538989e73b0bd620e991df45e45d013694b35f22ee1421a9c65f6ad55c3")
PATTERN_RUN = (780, "83e024ae57b0db5cfb5b91709fccbccd87e23b184a3debf34f73fd4635a9983e")


def read_run(log, expected_arch, family):
    raw = log.read_bytes()
    lines = raw.splitlines(keepends=True)
    cases = list(fixtures())
    require(len(lines) >= 2, "empty conformance log")
    start = json.loads(lines[0])
    key = start["count"], start["selection_sha256"]
    previous = {SHIFT_RUN: {"nondeterminism", "pattern_exhaustiveness"},
                PATTERN_RUN: {"nondeterminism"}, SCHEDULE_RUN: set(), ORDERED_RUN: set(),
                LIFETIME_RUN: set(), ALIAS_RUN: set(), BOUNDS_RUN: set(), AXIOM_RUN: set(), CACHE_RUN: set(),
                LAYOUT_RUN: set(), ROTATION_RUN: set()}
    require(key in previous and family not in previous[key], "unrecognized conformance selection")
    cases = [c for c in cases if c["recipe"]["family"] not in previous[key]]
    if key != ROTATION_RUN:
        cases = [c for c in cases if not c["recipe"]["rule"].startswith("power/")]
    if key not in (ROTATION_RUN, LAYOUT_RUN):
        require(family != "foreign_layout", "no record cases in earlier selections")
        cases = [c for c in cases if c["recipe"]["family"] != "foreign_layout"]
    if key not in (ROTATION_RUN, LAYOUT_RUN, CACHE_RUN):
        require(family != "cache_invalidation", "no session cases in earlier selections")
        cases = [c for c in cases if c["recipe"]["family"] != "cache_invalidation"]
    if key not in (ROTATION_RUN, LAYOUT_RUN, CACHE_RUN, AXIOM_RUN):
        require(family != "axioms", "no axiom cases in earlier selections")
        cases = [c for c in cases if c["recipe"]["family"] != "axioms"]
    if key not in (ROTATION_RUN, LAYOUT_RUN, CACHE_RUN, AXIOM_RUN, BOUNDS_RUN):
        cases = [c for c in cases if not c["recipe"]["rule"].startswith("call-store/")]
    if key not in (ROTATION_RUN, LAYOUT_RUN, CACHE_RUN, AXIOM_RUN, BOUNDS_RUN, ALIAS_RUN):
        require(family != "aliasing", "no borrow cases in earlier selections")
        cases = [c for c in cases if c["recipe"]["family"] != "aliasing"]
    if key not in (ROTATION_RUN, LAYOUT_RUN, CACHE_RUN, AXIOM_RUN, BOUNDS_RUN, ALIAS_RUN, LIFETIME_RUN):
        cases = [c for c in cases if not c["recipe"]["rule"].startswith("loop-lifetime/")]
    if key==SCHEDULE_RUN:
        cases = [c for c in cases if not c["recipe"]["rule"].startswith("ordered-")]
    require(len(lines) == len(cases)+2, "incomplete conformance log")
    header, *rows, end = map(json.loads, lines)
    require(all(row[k] == v for row in (header, end) for k,v in MARKERS.items()), "wrong run scope")
    require(header["kind"] == "start" and header["mode"] == "run"
            and header["selection_sha256"] == selection(cases), "wrong selection")
    env = header["environment"]
    require(env["target"] == expected_arch and bool(env["emulator"]) == (expected_arch == "aarch64"),
            "expected local x86-64 and supplemental AArch64 emulation")
    require(end["kind"] == "end" and end["environment_unchanged"] is True and end["mismatches"] == 0
            and end["count"] == header["count"] == len(cases)
            and end["preceding_bytes_sha256"] == digest(b"".join(lines[:-1])), "invalid run receipt")
    require(end["subprocesses"] == sum(len(row["trace"]) for row in rows), "trace length mismatch")
    output = []
    for case, row in zip(cases, rows, strict=True):
        require(row["matched"] is True and row["kind"] == "observation"
                and canonical({k: row[k] for k in case}) == canonical(case), "changed or failed case")
        if case["recipe"]["family"] == family:
            output.append(row)
    report = dict(**MARKERS, target=expected_arch, host=env["host"], emulated=bool(env["emulator"]),
                  compiler_sha256=env["tools"][env["compiler"]], log_sha256=digest(raw),
                  selection_sha256=header["selection_sha256"], count=len(cases), observations=[])
    return report, env, output


def validate_run(run, arch, selections):
    require(all(run[k] == v for k,v in MARKERS.items()) and run["target"] == arch
            and run["emulated"] is (arch == "aarch64"), "wrong report scope")
    require((run["count"], run["selection_sha256"]) in selections, "unexpected conformance selection")
    require(all(re.fullmatch("[0-9a-f]{64}", run[name]) for name in ("compiler_sha256", "log_sha256")),
            "missing build or run identity")


def observe(row, env):
    """Extract build identities and visible streams for standalone test programs."""
    recipe = row["recipe"]
    steps = iter(row["trace"])
    output = dict(id=row["id"], fixture_sha256=row["fixture_sha256"])
    for name, source in (("program", recipe["source"]), ("bare", recipe["erased"])):
        if source is None:
            continue
        build = next(steps)
        axioms.check_policy(recipe, name, env["target"], build)
        if "policy_sha256" in build:
            output[name + "_policy_sha256"] = build["policy_sha256"]
        command = [env["compiler"], "--json", "build", "case.kn", "--target", env["target"],
                   *recipe["flags"], "-o", name]
        if "prior" in recipe:
            result, output["session"] = cache.decode(recipe, env, build)
        else:
            require(build["command"] == command and build["source_sha256"] == digest(source.encode())
                    and build["stdin_hex"] == "", "unexpected source or compiler command")
            result = build["status"], bytes.fromhex(build["stdout_hex"]), bytes.fromhex(build["stderr_hex"])
        if recipe["diagnostic"]:
            err = result[2]
            diagnostic(result, recipe["diagnostic"], source)
            require(build["artifact_sha256"] == digest(SENTINEL) and "artifact_sha256" not in row,
                    "rejection published an image")
            output["rejected"] = json.loads(err)["code"]
        else:
            require(result == (0, b"", b"")
                    and row["artifact_sha256"] == build["artifact_sha256"], "failed build or erasure")
            output[name + "_sha256"] = build["artifact_sha256"]
    prefix = [env["emulator"]] if env["emulator"] else []
    output["results"] = []
    for step, expected in zip(steps, recipe["runs"], strict=True):
        require(step["command"] == [*prefix, "./program", *expected["arguments"]]
                and step["stdin_hex"] == expected["stdin"].encode("latin1").hex(), "wrong program or input")
        output["results"].append([step["status"], step["stdout_hex"], step["stderr_hex"]])
    return output


def validate_exact(run, family):
    """Verify compiler rejections, executable identities, erasure and every byte."""
    for case, row in zip(fixtures(family), run["observations"], strict=True):
        recipe = case["recipe"]
        expected = dict(id=case["id"], fixture_sha256=case["fixture_sha256"],
                        results=[[r["status"], r["stdout"].encode("latin1").hex(), r["stderr"].encode("latin1").hex()]
                                 for r in recipe["runs"]])
        if recipe["diagnostic"]:
            expected["rejected"] = recipe["diagnostic"]
        else:
            require(re.fullmatch("[0-9a-f]{64}", row.get("program_sha256", "")), "missing program identity")
            expected["program_sha256"] = row["program_sha256"]
            if recipe["erased"]:
                expected["bare_sha256"] = row["program_sha256"]
        if "graph" in recipe:
            for name in ("program", "bare") if recipe["erased"] else ("program",):
                expected[name + "_policy_sha256"] = digest(axioms.policy(recipe, name, run["target"]))
        if "prior" in recipe:
            expected["session"] = cache.expected_rows(recipe)
            require(canonical(row["session"]) == canonical(expected["session"]), "changed session sequence")
        require(row == expected, "different public fixture or outcome")
