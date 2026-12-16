"""Offline validation of the two public development archives."""
import gzip
import io
import json
from pathlib import Path
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evaluation import deliver as d

downloads = ROOT / "docs/downloads"
evidence = ROOT / "evaluation/evidence" / ("conformance-" + d.RUN)
record = json.loads((evidence / "record.json").read_text())
d.require(record["scored"] is False and record["status"] == "NOT_RUN", "scope")
d.require(record["revision"] == d.REV and record["run"] == d.URL, "run")
d.require(record["logs_sha256"] == d.LOGS, "logs")
for mode in d.LOGS:
    d.conformance(gzip.decompress((evidence / (mode + ".jsonl.gz")).read_bytes()), mode)

archives = {}
bundles = {}
for arch in d.MACHINE:
    stem = "kern-linux-" + arch
    name = stem + ".tar.gz"
    data = archives[name] = (downloads / name).read_bytes()
    d.require(d.sha(data) == record["archives_sha256"][name], name)
    expected = {"bin/" + t for t in d.TOOLS} | {"receipts/" + t + ".json" for t in d.TOOLS}
    expected.update({"receipts/bearer.json", "receipts/libraries.txt", "receipts/tls-info.json", "README.txt", "SHA256SUMS"})
    files = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for member in tar:
            local = member.name.removeprefix(stem + "/")
            d.require(local in expected and member.name == stem + "/" + local, "member name")
            expected.remove(local)
            d.require(member.isfile() and member.size < 2**20, member.name)
            d.require(member.mode == (0o755 if local.startswith("bin/") else 0o644), member.name)
            files[local] = tar.extractfile(member).read()
    d.require(not expected, "incomplete archive")
    d.require(files.pop("SHA256SUMS") == d.checksums(files), "internal hashes")
    d.validate(files, arch)
    bundle = f"metallang-linux-{arch}.tar.gz"
    bundles[bundle] = d.metallang_archive(arch, files)
    d.require((downloads / bundle).read_bytes() == bundles[bundle], "Metal Lang distribution differs")
    d.check_debugger(record["debugger"][arch], arch)
    bearer = json.loads(files["receipts/bearer.json"])
    d.require(bearer == record["native"][arch]["bearer"], "bearer")
    for field, value in (("emulated", True), ("scored", True), ("transport_cases", 22),
                         ("compiler_negatives", 31), ("binary_sha256", "0" * 64)):
        modified = dict(files)
        modified["receipts/bearer.json"] = json.dumps({**bearer, field: value}).encode()
        try:
            d.validate(modified, arch)
        except ValueError:
            continue
        raise ValueError("changed bearer report accepted")
    for tool in d.TOOLS:
        d.require(json.loads(files[f"receipts/{tool}.json"]) == record["native"][arch][tool], tool)
        modified = dict(files)
        modified["bin/" + tool] += b"\0"
        try:
            d.validate(modified, arch)
        except ValueError:
            continue
        raise ValueError("changed binary accepted")
d.require((downloads / "SHA256SUMS").read_bytes() == d.checksums(archives), "external hashes")
d.require((downloads / "metallang-linux.sha256").read_bytes() == d.checksums(bundles), "Metal Lang hashes")
print("Two development archives, eight native images and three unscored conformance logs checked.")
