"""Repack public Linux development artifacts. No release signing or scoring."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

RUN = "49012512862"
REV = "0ec860c232bfdf66e64b96246dec4a44a676637c"
URL = "https://github.com/ParkerrDev/kern/actions/runs/" + RUN
LOGS = {
    "run": "171c84cf793e6f5df3d66812a9a33f7a27de08d740478a357708fb56509ab637",
    "export": "555f28dc05a6bf580ed7a904358371c8df6ac8a5a5624c8498f955b2b3bb7f05",
    "replay": "187ccca6d4868abc0cc940e8c1f81b7eed68eef288db006f8c5cea8fa2919c7d",
}
TOOLS = {"lgrep": 122, "lls": 56, "lfind": 240, "lfetch": 88}
MACHINE = {"x86_64": 62, "aarch64": 183}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def checksums(files):
    return "".join(f"{sha(data)}  {name}\n" for name, data in sorted(files.items())).encode()


def compress(data):
    sink = io.BytesIO()
    with gzip.GzipFile(fileobj=sink, mode="wb", mtime=0, compresslevel=9) as output:
        output.write(data)
    return sink.getvalue()


def conformance(data, mode):
    require(sha(data) == LOGS[mode], "wrong run or changed conformance log")
    raw = data.splitlines(keepends=True)
    start, *rows, end = map(json.loads, raw)
    require(start["mode"] == mode and start["environment"]["emulator"] is None, mode)
    require(start["build_log_sha256"] == (LOGS["export"] if mode == "replay" else None), mode)
    require(end["preceding_bytes_sha256"] == sha(b"".join(raw[:-1])), mode)
    require(end["mismatches"] == 0 and end["environment_unchanged"] is True, mode)
    require(all(r["scored"] is False and r["status"] == "NOT_RUN" for r in (start, *rows, end)), mode)
    require(all(r["kind"] == "observation" and r["matched"] is True for r in rows), mode)
    indexed = {r["id"]: (r["fixture_sha256"], r.get("artifact_sha256")) for r in rows}
    require(len(rows) == len(indexed) == end["count"] == start["count"], mode)
    return indexed


def validate(files, arch):
    for tool, count in TOOLS.items():
        report = json.loads(files[f"receipts/{tool}.json"])
        image = files[f"bin/{tool}"]
        require(image[:7] == b"\177ELF\2\1\1" and int.from_bytes(image[18:20], "little") == MACHINE[arch], tool)
        require(report["host"] == arch and report["mode"] == "host" and report["scored"] is False, tool)
        require(report["checks"] == count and report["failed"] == [], tool)
        require(report["binary_sha256"] == sha(image), tool)
        if tool != "lfetch":
            require(report["permission_covered"] is True, tool)
            require(report["descriptor_limits_covered" if tool == "lfind" else "full"] is True, tool)
    tls = json.loads(files["receipts/tls-info.json"])
    require(tls["emulated"] is False and tls["scored"] is False, "TLS mode")
    require({row["version"] for row in tls["negotiations"]} == {"TLSv1.2", "TLSv1.3"}, "TLS versions")


def archive(arch, files):
    validate(files, arch)
    contents = dict(files, SHA256SUMS=checksums(files))
    tar = io.BytesIO()
    with tarfile.open(fileobj=tar, mode="w", format=tarfile.USTAR_FORMAT) as stream:
        for name, data in sorted(contents.items()):
            header = tarfile.TarInfo(f"kern-linux-{arch}/{name}")
            header.size = len(data)
            header.mode = 0o755 if name.startswith("bin/") else 0o644
            stream.addfile(header, io.BytesIO(data))
    return compress(tar.getvalue())


def package(root, out):
    x86 = root / "kern-images/x86_64"
    cross = root / "kern-images/aarch64"
    arm = root / "kern-arm-receipt"
    paths = {"run": x86 / "conformance.jsonl", "export": cross / "programs/build.jsonl",
             "replay": arm / "conformance.jsonl"}
    raw = {key: path.read_bytes() for key, path in paths.items()}
    runs = {mode: conformance(data, mode) for mode, data in raw.items()}
    for mode in ("run", "export"):
        require({k: v[0] for k, v in runs[mode].items()} ==
                {k: v[0] for k, v in runs["run"].items()}, "target recipe mismatch")
    runnable = {key: v for key, v in runs["export"].items() if v[1] is not None}
    require(runnable == runs["replay"], "different ARM programs")
    for case, (_, digest) in runnable.items():
        require(sha((cross / "programs" / (case + ".elf")).read_bytes()) == digest, case)
    record = {"revision": REV, "run": URL, "logs_sha256": LOGS, "scored": False,
              "status": "NOT_RUN", "native": {}}
    downloads = {}
    for arch, log, images in (("x86_64", x86, x86), ("aarch64", arm, cross)):
        files = {}
        for tool in TOOLS:
            source = "search" if tool == "lgrep" else tool
            files[f"receipts/{tool}.json"] = (log / (source + ".json")).read_bytes()
            files[f"bin/{tool}"] = ((log if tool == "lfetch" else images) / tool).read_bytes()
        for path in ("libraries.txt", "tls-info.json"):
            files["receipts/" + path] = (log / path).read_bytes()
        files["README.txt"] = (
            f"Experimental Linux {arch} utilities from {REV}\n{URL}\n\n"
            "Public development checks only. Unsigned. No M1 or security certification.\n"
            "Run sha256sum -c SHA256SUMS in this directory, then bin/lgrep --help.\n"
            "lfetch needs glibc, libssl.so.3, libcrypto.so.3 and a CA store for HTTPS.\n"
            f"Sources and limitations at https://github.com/ParkerrDev/kern/tree/{REV}\n"
        ).encode()
        downloads[f"kern-linux-{arch}.tar.gz"] = archive(arch, files)
        record["native"][arch] = {t: json.loads(files[f"receipts/{t}.json"]) for t in TOOLS}
    record["archives_sha256"] = {name: sha(data) for name, data in downloads.items()}
    downloads["SHA256SUMS"] = checksums(downloads)
    evidence = out / "evaluation/evidence" / ("conformance-" + RUN)
    dest = out / "docs/downloads"
    for directory in (evidence, dest):
        directory.mkdir(exist_ok=True, parents=True)
    for name, data in downloads.items():
        (dest / name).write_bytes(data)
    for mode, data in raw.items():
        (evidence / (mode + ".jsonl.gz")).write_bytes(compress(data))
    (evidence / "record.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    package(args.artifacts, args.out)
