"""Inventory Rune's Cargo workspace at a fixed revision. No port status is inferred.

Run without arguments to regenerate. Use --check for offline integrity checks,
or --check --source .research/rune to replay from the upstream Git objects.
"""

import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
from posixpath import normpath
import subprocess
import tempfile
import tomllib

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "upstream.json"
REVISION = "6310d14246e7dc3955f74990ef5604388c18e086"
INVENTORY_SHA256 = "24a269a1f86210da828daae14fdb122f52ccd3896bdcab561d7e296987ef5a04"


def rust_counts(paths, members):
    counts = Counter()
    for path in paths:
        if not path.endswith(".rs"):
            continue
        source = PurePosixPath(path)
        if "target" in source.parts:
            continue
        # motion-bento/chaos is itself a member. Charge each file once.
        for parent in source.parents:
            if str(parent) in members:
                counts[str(parent)] += 1
                break
    return counts


def dependencies(path, manifest, shared, names, kind):
    """Resolve local paths, including inherited, optional and target-specific edges."""
    result = set()
    for table in (manifest, *manifest.get("target", {}).values()):
        for key, spec in table.get(kind, {}).items():
            inherited = isinstance(spec, dict) and spec.get("workspace")
            if inherited:
                spec = shared[key]
            if isinstance(spec, dict) and "path" in spec:
                target = normpath(spec["path"] if inherited else path + "/" + spec["path"])
                if target in names:
                    result.add(names[target])
    return sorted(result)


def inventory(git):
    entries = git("ls-tree", "-rtz", REVISION).decode().split("\0")
    objects = {}
    for entry in entries[:-1]:
        info, path = entry.split("\t", 1)
        objects[path] = info.split()[2]

    def manifest(path):
        return tomllib.loads(git("cat-file", "blob", objects[path]).decode())

    workspace = manifest("Cargo.toml")["workspace"]
    packages = {p: manifest(p + "/Cargo.toml") for p in sorted(workspace["members"])}
    names = {p: m["package"]["name"] for p, m in packages.items()}
    counts = rust_counts(objects, packages)
    members = []
    for path, package in packages.items():
        member = dict(name=names[path], path=path, tree=objects[path], rust_files=counts[path])
        for kind in ("dependencies", "build-dependencies", "dev-dependencies"):
            deps = dependencies(path, package, workspace["dependencies"], names, kind)
            if deps or kind == "dependencies":
                member[kind.replace("-", "_")] = deps
        members.append(member)
    return {
        "repository": "https://github.com/anomalyco/rune",
        "revision": REVISION,
        "license": workspace["package"]["license"],
        "license_file": "LICENSE",
        "license_sha256": sha256(git("cat-file", "blob", objects["LICENSE"])).hexdigest(),
        "rust_files": sum(counts.values()),
        "members": members,
    }


def replay(source):
    # Isolate lazy blob downloads when the reference is a sparse partial clone.
    command = ["git", "-C", source]
    objects = subprocess.check_output(
        [*command, "rev-parse", "--path-format=absolute", "--git-path", "objects"]
    ).decode().strip()
    with tempfile.TemporaryDirectory() as scratch:
        env = dict(os.environ, GIT_OBJECT_DIRECTORY=scratch, GIT_ALTERNATE_OBJECT_DIRECTORIES=objects)
        return inventory(lambda *args: subprocess.check_output([*command, *args], env=env))


def encode(data):
    # Keep each member on one line so a dependency change has a localized diff.
    header = {key: value for key, value in data.items() if key != "members"}
    rows = ",\n".join("    " + json.dumps(m) for m in data["members"])
    return (json.dumps(header, indent=2)[:-2] + ',\n  "members": [\n' + rows + "\n  ]\n}\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify without writing")
    parser.add_argument("--source", type=Path, help="replay from this Rune Git repository")
    args = parser.parse_args()
    if args.check:
        raw = OUTPUT.read_bytes()
        if sha256(raw).hexdigest() != INVENTORY_SHA256:
            parser.error("upstream.json differs from the pinned inventory")
        if args.source and raw != encode(replay(args.source)):
            parser.error("upstream.json differs from the pinned Git revision")
        data = json.loads(raw)
    else:
        data = replay(args.source or HERE.parent / ".research/rune")
    if sha256((HERE / "LICENSE").read_bytes()).hexdigest() != data["license_sha256"]:
        parser.error("rune/LICENSE differs from the upstream license")
    if not args.check:
        OUTPUT.write_bytes(encode(data))
    print(f"Rune {data['revision'][:12]}: {len(data['members'])} members, {data['rust_files']} Rust files")


if __name__ == "__main__":
    main()
