"""Paired public task controls. Both profiles keep the original recipe oracles."""
import argparse
import gzip
from io import BytesIO
import json
from pathlib import Path
import re

from .conformance import fixtures, offline, schedules
from .conformance.__main__ import run
from .conformance.bundle import selection
from .contract import canonical, digest, require
from .public_run import MARKERS, observe

EVIDENCE = Path(__file__).parent/"evidence"
FLAGS = {"fast": (), "optimized": ("--opt",)}
TARGETS = {"x86_64": "kern", "aarch64": "kern-cross"}


# These selections predate rejection of statements after an unconditional
# exit. Reconstruct only the two affected recipes from their original text.
# A fresh run always uses the live fixtures, including the error controls.
ARCHIVE = {
    "fast": "a4cf367c19de565e0fd4ddb87e167069f6d32ad33897ca0acd846e490ee1ca15",
    "optimized": "2c168e29e3ec54f977810728b11ca28cec6e26eeca450019b7e8c16e51313c7a",
}
EXIT_SOURCES = {
    "io-admission/error/direct": 'task {  proc main(){ fail("halt"); return 0; } }\n',
    "io-admission/error/helper": 'task { proc action(){fail("halt"); return 0;} proc main(){ action(); return 0; } }\n',
}


def cases(profile, *, archived=False):
    for case in fixtures():
        recipe = case["recipe"]
        if "--io" in recipe["flags"]:
            if archived and recipe["rule"] in EXIT_SOURCES:
                source = EXIT_SOURCES[recipe["rule"]]
                recipe = dict(recipe, source=source, source_sha256=digest(source.encode()))
            recipe = dict(recipe, flags=[*recipe["flags"], *FLAGS[profile]])
            yield dict(case, recipe=recipe, fixture_sha256=digest(canonical(recipe)))


def valid_hash(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def linked(row, env):
    compile_step, assembly, linker, *runs = row["trace"]
    module = compile_step["artifact_sha256"]
    require(valid_hash(module) and linker["artifact_sha256"] == row["artifact_sha256"], "missing offline image")
    for step, argv in zip((assembly, linker), offline.commands(env), strict=True):
        require(step["command"] == argv and step["status"] == 0
                and step["stdin_hex"] == step["stdout_hex"] == step["stderr_hex"] == "", "bad link")
    start, end = linker["module_span"]
    require(0 < start < end, "bad module span")
    # The runner withholds synthetic opaque streams. Validate only their recorded
    # lengths, commands, exit codes and redaction, never invent output bytes.
    prefix = [env["emulator"]] if env["emulator"] else []
    for step, expected in zip(runs, row["recipe"]["runs"], strict=True):
        require(step == dict(command=[*prefix, "./program", *expected["arguments"]],
                             interrupt=expected["interrupt"], timeout_seconds=5,
                             opaque_length=expected["opaque_length"], streams_withheld=True,
                             status=expected["status"]), "unexpected opaque observation")
    compile_only = dict(row["recipe"], runs=[])
    observe(dict(row, recipe=compile_only, trace=[compile_step], artifact_sha256=module), env)


def check_case(row, case, env):
    require(canonical({k:row[k] for k in case}) == canonical(case)
            and row["kind"] == "observation" and row["matched"] is True and "error" not in row,
            "unexpected recipe or mismatch")
    recipe = row["recipe"]
    if not recipe["diagnostic"]:
        require(valid_hash(row["artifact_sha256"]), "missing artifact digest")
        if "--net" in recipe["flags"]:
            linked(row, env)
            return
    actual = observe(row, env)["results"]
    steps = row["trace"][1+int(bool(recipe["erased"])):]
    for step, result, expected in zip(steps, actual, recipe["runs"], strict=True):
        require(step["interrupt"] is expected["interrupt"]
                and step.get("sigchld") == ("ignore" if expected.get("auto_reap") else None),
                "changed process conditions")
        reply = result[0], bytes.fromhex(result[1]), bytes.fromhex(result[2])
        if "lanes" in expected:
            schedules.replay(expected, reply)
        else:
            require(reply == (expected["status"], expected["stdout"].encode("latin1"),
                              expected["stderr"].encode("latin1")), "incorrect public reply")


def verify(data, target, profile):
    lines = data.splitlines(keepends=True)
    require(len(lines) >= 2, "incomplete profile")
    header = json.loads(lines[0])
    require(isinstance(header, dict), "invalid profile header")
    expected = list(cases(profile, archived=header.get("selection_sha256") == ARCHIVE[profile]))
    require(len(lines) == len(expected)+2, "incomplete profile")
    rows = [header, *map(json.loads, lines[1:])]
    require(all(canonical(r)+b"\n" == line for r,line in zip(rows,lines,strict=True)), "changed encoding")
    header, *rows, end = rows
    env = header["environment"]
    require(header == dict(**MARKERS, kind="start", mode="run", count=len(expected), environment=env,
                           selection_sha256=selection(expected), build_log_sha256=None), "changed selection")
    require(env["target"] == target and Path(env["compiler"]).name == TARGETS[target]
            and bool(env["emulator"]) == (target == "aarch64"), "wrong execution target")
    compiler = env["tools"][env["compiler"]]
    require(valid_hash(compiler), "missing compiler identity")
    for row, case in zip(rows, expected, strict=True):
        check_case(row, case, env)
    steps = sum(len(r["trace"]) for r in rows)
    require(end == dict(**MARKERS, kind="end", count=len(expected), environment_unchanged=True,
                        mismatches=0, subprocesses=steps, preceding_bytes_sha256=digest(b"".join(lines[:-1]))),
            "invalid profile receipt")
    report = dict(count=len(expected), selection_sha256=selection(expected), log_sha256=digest(data),
                  rejections=sum(bool(r["recipe"]["diagnostic"]) for r in rows), subprocesses=steps,
                  replies=sum(len(r["recipe"]["runs"]) for r in rows))
    return env, report, {r["id"]:r["artifact_sha256"] for r in rows if "artifact_sha256" in r}


def collect(directory):
    directory.mkdir(parents=True, exist_ok=False)
    for target, compiler in TARGETS.items():
        for profile in FLAGS:
            stream = BytesIO()
            require(run(list(cases(profile)), Path(compiler), target == "aarch64", stream) == 0, "failed controls")
            raw = stream.getvalue()
            verify(raw, target, profile)
            (directory/f"profiles-{target}-{profile}.jsonl.gz").write_bytes(gzip.compress(raw, mtime=0))


def summarize(directory):
    for target in TARGETS:
        reports, images, envs = {}, {}, {}
        for profile in FLAGS:
            raw = gzip.decompress((directory/f"profiles-{target}-{profile}.jsonl.gz").read_bytes())
            envs[profile], reports[profile], images[profile] = verify(raw, target, profile)
        require(len({r["selection_sha256"] == ARCHIVE[p] for p, r in reports.items()}) == 1,
                "different input generations across profiles")
        env = envs["fast"]
        require(env == envs["optimized"] and images["fast"].keys() == images["optimized"].keys(),
                "profile environment or build selection changed")
        changed = sum(value != images["optimized"][key] for key,value in images["fast"].items())
        require(changed > 0, "no optimized artifacts")
        yield dict(**MARKERS, target=target, emulated=bool(env["emulator"]),
                   compiler_sha256=env["tools"][env["compiler"]], profiles=reports, changed_images=changed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path, help="run all eligible recipes into a new directory")
    parser.add_argument("--verify", type=Path, default=EVIDENCE)
    args = parser.parse_args()
    if args.collect:
        collect(args.collect)
    print(json.dumps(list(summarize(args.collect or args.verify)), indent=2))
