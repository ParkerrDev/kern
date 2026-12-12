"""Authenticated input loading for the public M0 catalog and full v0.1.0 package."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "catalog"
ZIP_SHA = "fbbbeb73b0556619c543f9ed085f4139ee70f77450b87b3447bfaca8a082aa6f"
MANIFEST_SHA = "ee1a0a2ca3dbda4ee131182ba64e4d7ae2af86cab87f8956044b829b04535554"
MACHINE = ("requirements.json", "benchmark_suites.json", "metrics.json",
           "fault_profiles.json", "result_record.schema.json")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(blob):
    return sha256(blob).hexdigest()


def canonical(data):
    return json.dumps(data, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode()


def manifest(data):
    require(digest(data) == MANIFEST_SHA, "wrong contract manifest")
    return {f["file"]: f for f in json.loads(data)["files"]}


def verify(blob, spec):
    require(len(blob) == spec["bytes"] and digest(blob) == spec["sha256"],
            "changed input: " + spec["file"])
    return blob


def files(root, full):
    root = Path(root)
    spec = manifest((root / "package_manifest.json").read_bytes())
    blobs = {key: verify((root / key).read_bytes(), spec[key])
             for key in (spec if full else MACHINE)}
    if full:
        metrics = list(csv.DictReader(io.StringIO(blobs["benchmark_catalog.csv"].decode())))
        require(metrics == json.loads(blobs["metrics.json"])["metrics"], "metric mirror differs")
    return blobs


def unpack(archive, dest):
    raw = archive.read_bytes()
    require(digest(raw) == ZIP_SHA, "not the original v0.1.0 archive")
    with ZipFile(io.BytesIO(raw)) as z:
        prefix = "language_goal_v0_1/"
        data = z.read(prefix + "package_manifest.json")
        spec = manifest(data)
        blobs = {name: verify(z.read(prefix + name), entry) for name, entry in spec.items()}
    dest.mkdir(parents=True, exist_ok=False)
    for name, blob in {**blobs, "package_manifest.json": data}.items():
        (dest / name).write_bytes(blob)
    files(dest, True)


def index(rows, count, key="id"):
    result = {row[key]: row for row in rows}
    require(len(rows) == len(result) == count, f"wrong number of distinct {key} values")
    return result


def law_index(data):
    matches = list(re.finditer(r"^### (LAW-\d{3}) . (.+)$", data, re.M))
    return [{"id": m[1], "name": m[2], "heading_offset": len(data[:m.start()].encode())}
            for m in matches]


def catalog(root=PUBLIC, full=False):
    raw = files(root, full)
    r, b, m, f = [json.loads(raw[name]) for name in MACHINE[:4]]
    suites = index(b["suites"], 17)
    cases = index(b["cases"], 553)
    require(all(c["suite_id"] in suites for c in cases.values()), "unknown suite")
    require(sum(c["core_performance_case"] for c in cases.values()) == 47, "core selection")
    law_bytes = (ROOT / "laws.json").read_bytes()
    require(digest(law_bytes) == "4b81393f878b54062d588b93ded9275c37d81a3a81f77060b5c4e61704149a28",
            "law index changed")
    law_data = json.loads(law_bytes)
    if full:
        require(law_index(raw["formal_laws.md"].decode()) == law_data, "law index differs")
    laws = index(law_data, 24)
    require({c["parameters"].get("law_id") for c in cases.values()} - {None} == set(laws),
            "proof cases and laws differ")
    return dict(requirements=index(r["requirements"], 149), targets=index(r["targets"], 29),
                metrics=index(m["metrics"], 264), suites=suites, cases=cases,
                faults=index(f["profiles"], 10), laws=laws,
                comparators=index(b["comparison_inventory"], 24, "name"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--unpack", type=Path, help="user-supplied v0.1.0 ZIP")
    cli.add_argument("--full", type=Path, help="check the complete external directory")
    args = cli.parse_args()
    if args.unpack:
        if not args.full:
            cli.error("specify a new --full directory")
        unpack(args.unpack, args.full)
    groups = catalog(args.full or PUBLIC, bool(args.full))
    print(" ".join(f"{key}={len(items)}" for key, items in groups.items()))
    print("Verified input digests only. No freeze or candidate verdict.")
