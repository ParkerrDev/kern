"""Verify an evaluator's isolated policy bundle without running its contents."""
import argparse
from hashlib import file_digest
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile

from evaluation.contract import MANIFEST_SHA, canonical, catalog, digest, require

ROLES = {"specifications", "assumptions", "dependencies", "oracles", "runners", "baselines",
         "toolchains", "hardware", "profiles", "statistics", "agent_plans", "budgets",
         "exclusions", "amendments", "seeds"}


def snapshot(root):
    """Include every entry of an offline, read-only tree, even unreferenced files."""
    root = Path(root)
    require(root.is_dir() and not root.is_symlink(), "invalid custody root")
    result = {}
    def abort(exc):
        raise exc
    for directory, subdirs, names in os.walk(root, onerror=abort):
        for child in subdirs:
            require(not (Path(directory) / child).is_symlink(), "linked directory")
        for name in names:
            path = Path(directory) / name
            meta = path.lstat()
            require(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1, "non-regular or linked input")
            with path.open("rb") as stream:
                result[path.relative_to(root).as_posix()] = file_digest(stream, "sha256").hexdigest()
    return result


def validate_graph(plan, actual):
    """Require a finite declared dependency closure including every file."""
    graph = plan["artifacts"]
    require(set(graph) == set(actual), "added or missing input")
    require(set(plan["roles"]) == ROLES, "missing or unknown role")
    for name, item in graph.items():
        require(set(item) == {"sha256", "imports"} and actual[name] == item["sha256"],
                "stale or invalid input")
        imports = item["imports"]
        require(type(imports) is list and len(set(imports)) == len(imports)
                and set(imports) <= set(graph), "invalid import")
    roots = set()
    for items in plan["roles"].values():
        require(type(items) is list and items and set(items) <= set(graph), "unbound role")
        roots.update(items)
    remaining, visited = list(roots), set()
    while remaining:
        path = remaining.pop()
        if path not in visited:
            visited.add(path)
            remaining.extend(graph[path]["imports"])
    require(visited == set(graph), "unbound dependency")


def validate_cases(rows, artifacts):
    cases = catalog()["cases"]
    required = {key for key, c in cases.items() if c["scope"] != "RESEARCH"}
    require(required <= set(rows) <= set(cases), "incomplete or unknown case selection")
    for key, instances in rows.items():
        case = cases[key]
        suite = case["suite_id"]
        require(type(instances) is list and instances, f"{key} has no fixture")
        seen = set()
        for instance in instances:
            require(set(instance) == {"fixture", "oracle", "private", "kind"},
                    "invalid instance fields")
            fixture, oracle = instance["fixture"], instance["oracle"]
            require(fixture in artifacts and oracle in artifacts and
                    artifacts[fixture] != artifacts[oracle], "fixture or oracle not bound")
            require(artifacts[fixture] not in seen, "duplicate instance")
            seen.add(artifacts[fixture])
            require(type(instance["private"]) is bool, "invalid visibility")
            if suite in {"BS-ATTACK", "BS-AGENT"}:
                require(instance["private"], "agent oracle exposed")
            if suite == "BS-CONFORM":
                require(instance["kind"] in ("positive", "negative"), "missing polarity")
        if suite == "BS-CONFORM":
            for sign in ("positive", "negative"):
                lower = case["parameters"][f"minimum_{sign}_instances"]
                require(sum(x["kind"] == sign for x in instances) >= lower,
                        "insufficient conformance instances")
            require(5 * sum(x["private"] for x in instances) >= len(instances),
                    "insufficient withheld instances")


def validate(plan, root):
    require(set(plan) == {"format", "contract", "roles", "artifacts", "cases"},
            "unexpected plan keys")
    require(plan["format"] == "kern-evaluator-v1" and plan["contract"] == MANIFEST_SHA,
            "unexpected plan or contract revision")
    actual = snapshot(root)
    validate_graph(plan, actual)
    validate_cases(plan["cases"], actual)


def verify_signature(key, key_pin, payload, plan_pin, signature):
    require(digest(key) == key_pin and digest(payload) == plan_pin, "untrusted key or stale plan")
    with tempfile.TemporaryDirectory() as directory:
        base = Path(directory)
        for name, data in (("key", key), ("plan", payload), ("signature", signature)):
            (base / name).write_bytes(data)
        openssl = "/usr/bin/openssl"
        def run(*args):
            return subprocess.run([openssl, *args], check=True, cwd=base, timeout=15,
                                  env={"LC_ALL": "C"}, capture_output=True).stdout
        text = run("pkey", "-pubin", "-in", "key", "-noout", "-text_pub")
        require(text.splitlines()[0] == b"ML-DSA-65 Public-Key:", "expected ML-DSA-65")
        run("pkeyutl", "-verify", "-rawin", "-pubin", "-inkey", "key",
            "-in", "plan", "-sigfile", "signature")
    plan = json.loads(payload)
    require(canonical(plan) == payload, "noncanonical or duplicate plan fields")
    return plan


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "public-key", "manifest", "signature"):
        cli.add_argument("--" + name, type=Path, required=True)
    cli.add_argument("--key-sha256", required=True)
    cli.add_argument("--manifest-sha256", required=True)
    args = cli.parse_args()
    plan = verify_signature(args.public_key.read_bytes(), args.key_sha256,
                            args.manifest.read_bytes(), args.manifest_sha256,
                            args.signature.read_bytes())
    validate(plan, args.root)
    print("Signed inventory verified. Separate access, semantics and controller review still required.")


if __name__ == "__main__":
    main()
