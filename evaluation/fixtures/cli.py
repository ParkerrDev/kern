"""Expand and exercise the public utility fixtures without issuing scores."""
import argparse
from contextlib import nullcontext
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time

from common import Unavailable, canonical, digest, summary
import live
import loopback
import search
import trees

CATALOG = "e8f324491908e5604f7be278d5cb8bdc5b35e78f604a03ace7aa54b08ec25e0d"
SUITES = ("BS-GREP", "BS-LS", "BS-FIND", "BS-HTTP")


def load_catalog(path):
    data = path.read_bytes()
    if digest(data) != CATALOG:
        raise ValueError("expected the original v0.1.0 benchmark_suites.json")
    return [c for c in json.loads(data)["cases"] if c["suite_id"] in SUITES]


def expand(case, directory=None, cert=None):
    if case["id"] in {"BS-LS-0026", *(f"BS-FIND-{i:04d}" for i in range(32, 37))}:
        return live.plan(case, directory)
    if case["suite_id"] == "BS-HTTP":
        return loopback.plan(case, directory, cert)
    return {"BS-GREP": search.plan, "BS-LS": trees.listing,
            "BS-FIND": trees.walk}[case["suite_id"]](case, directory)


def manifest(case, plan):
    scripts = {f: digest(Path(__file__).with_name(f).read_bytes()) for f in
               ["cli.py", "common.py", "live.py", "loopback.py", "transport.py", "search.py", "trees.py"]}
    recipe = {"catalog_sha256": CATALOG, "case": case, "scripts": scripts,
              "plan": plan.manifest(), "environment": {"LC_ALL": "C", "TZ": "UTC"}}
    fixture = {"environment": recipe["environment"], "plan": recipe["plan"], "case": case["id"]}
    return {"id": case["id"], "status": "NOT_RUN", "purpose": "public-development",
            "fixture_digest": digest(canonical(fixture)), "scripts_sha256": digest(canonical(scripts)),
            "recipe_sha256": digest(canonical(recipe)), "recipe": recipe}


def control(case, plan, args):
    """GNU and curl cross-checks only on a documented intersection."""
    if "scenario" in case["parameters"]:
        raise Unavailable("scenario requires native interface, no default tool substitution")
    if plan.tool == "lgrep":
        return ["grep", "-a", *args]
    if plan.tool == "lls":
        return ["ls", "--color=never", "--time-style=+%s", "--quoting-style=literal", *args]
    if plan.tool == "lfind":
        return ["find", *args]
    return ["curl", "-q", "--noproxy", "*", "-sS", "--http1.1", "-H",
            "Accept-Encoding: identity", *args]


def drain(command, plan, directory, output, errors):
    # Collect bytes on a separate pipe reader to cap memory on the emit workloads.
    if "rlimit_fsize" in plan.auxiliary or "rlimit_nofile" in plan.auxiliary:
        if not shutil.which("prlimit"):
            raise Unavailable("prlimit required")
        option = "--nofile=3:3" if "rlimit_nofile" in plan.auxiliary else "--fsize=4093:4093"
        command = ["prlimit", option, "--", *command]

    failures = []
    event = plan.auxiliary.get("event")
    parent = os.open(directory / "tree", os.O_DIRECTORY | os.O_NOFOLLOW) if event else None
    fd, writer = os.pipe()

    def consume():
        try:
            with os.fdopen(fd, "rb") as reader, output.open("xb") as sink:
                if event:
                    first = reader.read(live.POINT)
                    if len(first) != live.POINT:
                        raise ValueError("output ended before event trigger")
                    live.trigger(event, parent, child)
                    sink.write(first)
                for block in iter(lambda: reader.read(65536), b""):
                    if sink.tell() + len(block) > 128 << 20:
                        raise ValueError("stdout exceeded the fixture safety limit")
                    sink.write(block)
        except Exception as exc:
            failures.append(exc)

    reader = threading.Thread(target=consume, daemon=True)
    try:
        with os.fdopen(writer, "wb") as stream, errors.open("xb") as stderr:
            if event:
                capacity = fcntl.fcntl(writer, fcntl.F_SETPIPE_SZ, live.POINT)
                if capacity + live.POINT >= live.ITEMS * 11:
                    raise Unavailable("kernel pipe too large to synchronize")
            if plan.pipe_error:
                os.close(fd)
                fd = None
                output.touch()
            child = subprocess.Popen(command, cwd=directory,
                                     stdin=subprocess.PIPE if plan.stdin is not None else subprocess.DEVNULL,
                                     stdout=stream, stderr=stderr,
                                     restore_signals="rlimit_fsize" not in plan.auxiliary,
                                     env={"PATH": os.defpath, "LC_ALL": "C", "TZ": "UTC"})
            if not plan.pipe_error:
                reader.start()
            try:
                child.communicate(plan.stdin, timeout=90)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
                raise
    finally:
        if fd is not None and reader.ident is None:
            os.close(fd)
        if parent is not None:
            os.close(parent)
    if not plan.pipe_error:
        reader.join(timeout=10)
        if failures or reader.is_alive():
            raise ValueError(f"pipe drain failed: {failures}")
    return child.returncode


def normalize_ls(file):
    rows = file.read_bytes().splitlines()
    if not rows or not rows[0].startswith(b"total "):
        raise ValueError("missing GNU ls block summary")
    # The regular benchmark files have no spaces in their names.
    file.write_bytes(b"".join(b" ".join(row.split()) + b"\n" for row in rows[1:]))


def exercise(case, binary=None, cert=None, key=None):
    with tempfile.TemporaryDirectory(prefix="kern-public-") as tmp:
        base = Path(tmp)
        directory = base / "work"
        directory.mkdir()
        plan = expand(case, directory, cert)
        output, errors = base / "out", base / "err"
        exchange = (loopback.serving(plan, directory, key) if plan.service
                    else nullcontext((plan.argv, [])))
        with exchange as (argv, transcript):
            command = [str(binary), *argv] if binary else control(case, plan, argv)
            command[0] = shutil.which(command[0]) or command[0]
            start = time.monotonic()
            status = drain(command, plan, directory, output, errors)
            elapsed = time.monotonic() - start
        if not binary and plan.tool == "lls" and "-l" in argv:
            normalize_ls(output)
        actual = plan.stdout_summary(output)
        valid = actual == plan.output and status == plan.status
        if plan.service and plan.service.scenario in ("timeout_body", "timeout_connect"):
            valid &= 0.95 <= elapsed < 2.0
        if "event" in plan.auxiliary:
            valid = live.check(plan.auxiliary["event"], output.read_bytes(),
                               status, bool(errors.stat().st_size))
        if "resource_failure" in plan.auxiliary and status == 1:
            valid = actual == summary(b"") and bool(errors.stat().st_size)
        if "rlimit_nofile" in plan.auxiliary:
            valid &= bool(errors.stat().st_size)
        if "prefix_hex" in plan.auxiliary:
            valid = status == plan.status and bytes.fromhex(plan.auxiliary["prefix_hex"]).startswith(output.read_bytes())
        if "partial_file" in plan.auxiliary:
            valid &= summary((directory / "target").read_bytes()) == plan.auxiliary["partial_file"]
        if "preserved" in plan.auxiliary:
            valid &= summary((directory / "target").read_bytes()) == plan.auxiliary["preserved"]
        binding = manifest(case, plan)
        return {"id": case["id"], "purpose": "public-development",
                "recipe_sha256": binding["recipe_sha256"], "fixture_digest": binding["fixture_digest"],
                "runner": "candidate" if binary else "control",
                "matched": valid, "exit": status,
                "expected_exit": plan.status, "stdout": actual, "expected": plan.output,
                "stderr": summary(errors.read_bytes()), "transcript": transcript}


def main():
    api = argparse.ArgumentParser(description=__doc__)
    api.add_argument("catalog", type=Path)
    which = api.add_mutually_exclusive_group(required=True)
    which.add_argument("--all", action="store_true")
    which.add_argument("--core", action="store_true")
    which.add_argument("--suite", choices=SUITES)
    which.add_argument("--case", action="append", default=[])
    mode = api.add_mutually_exclusive_group()
    mode.add_argument("--control", action="store_true")
    mode.add_argument("--binary", type=Path)
    api.add_argument("--cert", type=Path)
    api.add_argument("--key", type=Path)
    args = api.parse_args()
    cases = load_catalog(args.catalog)
    if set(args.case) - {c["id"] for c in cases}:
        api.error("unknown case")
    cases = [c for c in cases if args.all or (args.core and c["core_performance_case"])
             or args.suite == c["suite_id"] or c["id"] in args.case]
    if args.binary and len({c["suite_id"] for c in cases}) != 1:
        api.error("a candidate binary can only run one suite")
    binary = args.binary.resolve(strict=True) if args.binary else None
    failures = False
    for case in cases:
        try:
            if args.control or binary:
                row = exercise(case, binary, args.cert, args.key)
                failures |= not row["matched"]
            else:
                row = manifest(case, expand(case, cert=args.cert))
        except Unavailable as exc:
            row = {"id": case["id"], "status": "BLOCKED", "reason": str(exc)}
            failures = True
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            row = {"id": case["id"], "status": "INCONCLUSIVE", "reason": str(exc)}
            failures = True
        print(canonical(row).decode(), flush=True)
    return int(failures)


if __name__ == "__main__":
    raise SystemExit(main())
