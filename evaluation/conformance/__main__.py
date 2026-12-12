"""Emit public source recipes and collect unscored local development observations."""
import argparse
from collections import Counter
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
import platform
import sys

from evaluation.contract import canonical, digest, require
from . import GAPS, families, fixtures
from .bundle import read_bundle, selection
from .runner import identity, observe


def inventory():
    counts = Counter((r["recipe"]["family"], r["recipe"]["polarity"]) for r in fixtures())
    for family, case in families()[0].items():
        yield dict(case=case["id"], family=family, template_sha256=digest(canonical(case)),
                   positive=counts[(family, "positive")], negative=counts[(family, "negative")],
                   gap=GAPS.get(family), status="NOT_RUN", purpose="public-development", scored=False)


def run(cases, compiler, emulate, stream, mode="run", bundle=None):
    state = dict(status="NOT_RUN", purpose="public-development", scored=False)
    network = any("--net" in case["recipe"]["flags"] for case in cases)
    env = identity(compiler, emulate, mode != "run", network)
    replay, build_sha = None, None
    if mode == "replay":
        require(emulate or platform.machine() == "aarch64", "native replay requires AArch64")
        replay, build_sha = read_bundle(bundle, cases, env["harness"])
        cases = [c for c in cases if c["recipe"]["runs"]]
    receipt = sha256()
    require(len(cases) > 0, "empty public development run")

    def emit(row):
        data = canonical(row) + b"\n"
        receipt.update(data)
        stream.write(data)
        stream.flush()

    emit(dict(kind="start", mode=mode, environment=env, count=len(cases), selection_sha256=selection(cases),
              build_log_sha256=build_sha, **state))
    mismatches = 0
    steps = 0
    for case in cases:
        row = observe(case, env, export=bundle if mode == "export" else None, replay=replay)
        mismatches += int(not row["matched"])
        steps += len(row["trace"])
        emit(dict(kind="observation", **row))
    stable = identity(compiler, emulate, mode != "run", network) == env
    summary = dict(kind="end", count=len(cases), mismatches=mismatches, subprocesses=steps,
                   environment_unchanged=stable, preceding_bytes_sha256=receipt.hexdigest(), **state)
    emit(summary)
    print(canonical(summary).decode(), file=sys.stderr)
    return int(mismatches > 0 or not stable)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("inventory", help="list all catalog families and gaps")
    emit = actions.add_parser("emit", help="expand the public recipes without invoking a compiler")
    execute = actions.add_parser("run", help="invoke a trusted local compiler and execute public controls")
    export = actions.add_parser("export", help="compile all cases for later AArch64 execution")
    replay = actions.add_parser("replay", help="execute trusted AArch64 artifacts from export")
    for p in (export, replay):
        p.add_argument("directory", type=Path)
    export.add_argument("--compiler", type=Path, default=Path("./kern-cross"))
    for p in (emit, execute):
        p.add_argument("--family", choices=sorted(families()[1]))
    execute.add_argument("--compiler", type=Path, help="default ./kern, or ./kern-cross with emulation")
    for p in (execute, replay):
        p.add_argument("--emulate", action="store_true", help="supplemental AArch64 via qemu-aarch64-static")
        p.add_argument("--log", type=Path, help="create a new JSONL receipt instead of writing to stdout")
    args = parser.parse_args(argv)
    if args.action in ("inventory", "emit"):
        for row in inventory() if args.action == "inventory" else fixtures(args.family):
            print(canonical(row).decode())
        return 0
    if args.action == "export":
        args.directory.mkdir(mode=0o700)
        with (args.directory / "build.jsonl").open("xb") as stream:
            return run(list(fixtures()), args.compiler, False, stream, args.action, args.directory)
    compiler = None
    if args.action == "run":
        compiler = args.compiler or Path("./kern-cross" if args.emulate else "./kern")
    cases = list(fixtures(getattr(args, "family", None)))
    target = args.log.open("xb") if args.log else nullcontext(sys.stdout.buffer)
    with target as stream:
        return run(cases, compiler, args.emulate, stream, args.action, getattr(args, "directory", None))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit("conformance collection failed: " + str(exc))
