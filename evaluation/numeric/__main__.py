"""Regenerate and check public numerical vectors without assigning acceptance credit."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from . import HERE, LOCK, PIN, VERSION, catalog, checked_fixtures, digest, inventory
from .candidate import Run, alarm_counts, unsupported
from .metrics import floating


def comparison(case, fixture, response):
    result = dict(observed_sha256=digest(response), observed_bytes=len(response))
    if "formats" in fixture.extra:
        result["external_floating"] = floating(fixture, response)
    if response != fixture.expected:
        limit = min(len(response), len(fixture.expected))
        i = next((j for j in range(limit) if response[j] != fixture.expected[j]), limit)
        return dict(result, public_control="mismatch", first_byte=i,
                    first_line=1 + fixture.expected.count(b"\n", 0, i),
                    expected_slice=fixture.expected[i:i + 24].hex(), actual_slice=response[i:i + 24].hex())
    if case["name"] == "rare_extreme_input":
        result["alarm_counts"] = alarm_counts(fixture.request, response)
    return dict(result, public_control="matched", matched_rows=fixture.expected.count(b"\n"))


def run(options, cases, work):
    candidate = None
    report = dict(version=VERSION, catalog_sha256=PIN, inventory_sha256=digest(LOCK.read_bytes()),
                  public_only=True, scored=False, acceptance_status="NOT_RUN", cases=[],
                  harness={f: digest((HERE / f).read_bytes())
                           for f in ("__main__.py", "candidate.py", "metrics.py")},
                  selected_templates=len(cases), registered_templates=len(catalog()),
                  excluded=[c["id"] for c in catalog() if c not in cases])
    if options.kern:
        candidate = Run(options.kern, options.target, options.emulate, work, options.opt)
        report["candidate"] = candidate.identity
    if options.check:
        report["observation_source"] = "external reply bytes only"
        files = {p.name for p in options.check.iterdir()}
        required = {c["id"] + ".out" for c in cases}
        if files != required:
            raise ValueError(f"missing or extra reply files: {sorted(files ^ required)}")
    if options.emit:
        options.emit.mkdir(parents=True, exist_ok=False)
    if options.save:
        options.save.mkdir(parents=True, exist_ok=False)
    failed = False
    for case, fixture in checked_fixtures(cases):
        cid = case["id"]
        gap = unsupported(case)
        record = dict(id=cid, name=case["name"], fixture_sha256=fixture.identity(case)["fixture_sha256"],
                      rows=fixture.expected.count(b"\n"), status="BLOCKED" if gap else "NOT_RUN",
                      public_control="not_requested")
        if gap:
            record["kern_limit"] = gap
        report["cases"].append(record)
        if options.emit:
            (options.emit / (cid + ".in")).write_bytes(fixture.request)
            (options.emit / (cid + ".expected")).write_bytes(fixture.expected)
        if candidate and gap:
            record["public_control"] = "blocked"
            continue
        if not (candidate or options.check):
            continue
        try:
            if candidate:
                result, metadata = candidate.observe(case, fixture)
                record.update(metadata)
                if options.save:
                    (options.save / (cid + ".out")).write_bytes(result)
            else:
                path = options.check / (cid + ".out")
                if path.is_symlink() or not path.is_file():
                    raise ValueError("expected regular reply file")
                if path.stat().st_size > len(fixture.expected) + 65536:
                    raise ValueError("reply exceeds fixture size and diagnostic allowance")
                result = path.read_bytes()
            record.update(comparison(case, fixture, result))
            if candidate and "external_floating" in record:
                record["floating"] = record.pop("external_floating")
            if record["public_control"] != "matched":
                failed = True
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            record.update(public_control="error", detail=str(exc))
            failed = True
    report["blocked_kern_templates"] = sum(r["status"] == "BLOCKED" for r in report["cases"])
    report["observed_rows_matching"] = sum(r.get("matched_rows", 0) for r in report["cases"])
    report["all_templates_supported"] = len(cases) == len(catalog()) and report["blocked_kern_templates"] == 0
    return report, failed


def main():
    cases = catalog()
    parser = argparse.ArgumentParser(description=__doc__)
    select = parser.add_mutually_exclusive_group()
    select.add_argument("--case", choices=[c["id"] for c in cases], action="append")
    select.add_argument("--supported", action="store_true", help="explicitly select only runnable Kern templates")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--inventory", action="store_true", help="print a fresh unapproved manifest")
    action.add_argument("--emit", type=Path, help="write public requests and reference replies to a new directory")
    action.add_argument("--check", type=Path, help="compare a directory of named .out replies")
    action.add_argument("--kern", type=Path, help="build and run the supported subset with this compiler")
    parser.add_argument("--target", choices=("x86_64", "aarch64"), default="x86_64")
    parser.add_argument("--opt", action="store_true", help="optimize task programs in a Kern run")
    parser.add_argument("--emulate", action="store_true")
    parser.add_argument("--save", type=Path, help="save Kern replies in a new directory")
    options = parser.parse_args()
    if (options.emulate or options.save or options.opt) and not options.kern:
        parser.error("--emulate, --save and --opt require --kern")
    if options.inventory:
        if options.case or options.supported:
            parser.error("--inventory always covers every numerical case")
        print(json.dumps(inventory(), sort_keys=True, indent=2))
        return 0
    if options.case:
        if len(set(options.case)) != len(options.case):
            parser.error("duplicate case")
        cases = [c for c in cases if c["id"] in options.case]
    if options.supported:
        cases = [c for c in cases if not unsupported(c)]
    try:
        with tempfile.TemporaryDirectory(prefix="kern-numeric-") as directory:
            report, failed = run(options, cases, Path(directory))
    except (ValueError, OSError) as exc:
        print(f"numerical fixture error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True, indent=2))
    if failed:
        return 1
    return 3 if options.kern and report["blocked_kern_templates"] else 0


if __name__ == "__main__":
    sys.exit(main())
