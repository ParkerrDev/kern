"""Repack public Linux development artifacts. No release signing or scoring."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

RUN = "49016310363"
REV = "d117ab57e7ccc301837bf08388658860ea97b5f6"
URL = "https://github.com/ParkerrDev/kern/actions/runs/" + RUN
LOGS = {
    "run": "6ecd826bb2f8f1e07a1237c70833c37482a8c32cc77dcbf77cc0eff7cddaa0cf",
    "export": "c99ec1cbe088566e5db0130d239ed140ac71c30380e377b79ba7d22197798987",
    "replay": "95a378deb56821624f8bcd160643b9b7adb182c0d82ffeb3626183a614c5d705",
}
TOOLS = {"lgrep": 122, "lls": 56, "lfind": 240, "lfetch": 90}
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
    bearer = json.loads(files["receipts/bearer.json"])
    require(bearer["emulated"] is False and bearer["scored"] is False, "bearer scope")
    require(bearer["transport_cases"] == 23 and
            bearer["compiler_negatives"] == (32 if arch == "x86_64" else 0), "bearer controls")
    require(bearer["binary_sha256"] == sha(files["bin/lfetch"]), "bearer binary")
    tls = json.loads(files["receipts/tls-info.json"])
    require(tls["emulated"] is False and tls["scored"] is False, "TLS mode")
    require({row["version"] for row in tls["negotiations"]} == {"TLSv1.2", "TLSv1.3"}, "TLS versions")


def check_debugger(debug, arch):
    require(debug["emulated"] is False and debug["arch"] == arch, "debugger target")
    require(debug["scored"] is False and debug["status"] == "NOT_RUN", "debugger scope")
    callee, caller = debug["stack"]
    require((callee["proc"], callee["line"], callee["x"], callee["value"]) ==
            ("twice", 4, 21, 42), "debugger callee")
    require((caller["proc"], caller["line"], debug["exit"]) == ("main", 7, 42), "debugger caller")


def archive(arch, files, *, project="kern"):
    validate(files, arch)
    contents = dict(files, SHA256SUMS=checksums(files))
    tar = io.BytesIO()
    with tarfile.open(fileobj=tar, mode="w", format=tarfile.USTAR_FORMAT) as stream:
        for name, data in sorted(contents.items()):
            header = tarfile.TarInfo(f"{project}-linux-{arch}/{name}")
            header.size = len(data)
            header.mode = 0o755 if name.startswith("bin/") else 0o644
            stream.addfile(header, io.BytesIO(data))
    return compress(tar.getvalue())


def metallang_archive(arch, files):
    # Retain all binary images and original receipts, including the source revision.
    note = files["README.txt"].replace(b"ParkerrDev/kern/", b"ParkerrDev/metal-lang/")
    return archive(arch, {**files, "README.txt": b"Metal Lang\n\n" + note}, project="metallang")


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
              "status": "NOT_RUN", "native": {}, "debugger": {}}
    downloads = {}
    bundles = {}
    for arch, log, images in (("x86_64", x86, x86), ("aarch64", arm, cross)):
        files = {}
        for tool in TOOLS:
            source = "search" if tool == "lgrep" else tool
            files[f"receipts/{tool}.json"] = (log / (source + ".json")).read_bytes()
            files[f"bin/{tool}"] = ((log if tool == "lfetch" else images) / tool).read_bytes()
        for path in ("libraries.txt", "tls-info.json", "bearer.json"):
            files["receipts/" + path] = (log / path).read_bytes()
        files["README.txt"] = (
            f"Experimental Linux {arch} utilities from {REV}\n{URL}\n\n"
            "Public development checks only. Unsigned. No M1 or security certification.\n"
            "Run sha256sum -c SHA256SUMS in this directory, then bin/lgrep --help.\n"
            "lfetch needs glibc, libssl.so.3, libcrypto.so.3 and a CA store for HTTPS.\n"
            f"Sources and limitations at https://github.com/ParkerrDev/kern/tree/{REV}\n"
        ).encode()
        downloads[f"kern-linux-{arch}.tar.gz"] = archive(arch, files)
        bundles[f"metallang-linux-{arch}.tar.gz"] = metallang_archive(arch, files)
        record["native"][arch] = {t: json.loads(files[f"receipts/{t}.json"]) for t in (*TOOLS, "bearer")}
        debug = json.loads((log / "gdb.json").read_bytes())
        check_debugger(debug, arch)
        record["debugger"][arch] = debug
    record["archives_sha256"] = {name: sha(data) for name, data in downloads.items()}
    downloads["SHA256SUMS"] = checksums(downloads)
    downloads["metallang-linux.sha256"] = checksums(bundles)
    downloads.update(bundles)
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
