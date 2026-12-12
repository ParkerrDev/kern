"""External, unscored OpenSSL provider controls and public ACVP replay."""
import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import resource
import struct
import subprocess
import sys
import tempfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from contract import PUBLIC, digest, files, require

BUILD = ROOT / "build"
CACHE = BUILD / "acvp"
LOCK = ROOT / "acvp.json"
LOCK_HASH = "0d5e672fdd10bf42f55ef0b4f384307f7754bf4f464cfc6f1e26d3a6920ac382"
VERSION = "OpenSSL 4.1.1 1 Dec 2026"
ENV = {"PATH": "/usr/bin:/bin", "OPENSSL_CONF": "/dev/null", "LC_ALL": "C"}
# FIPS 203 table 3, FIPS 204 table 2 and FIPS 205 table 2.
# Public key, expanded private key, ciphertext or signature sizes in bytes.
SIZES = {
    "ML-KEM-512": (800, 1632, 768), "ML-KEM-768": (1184, 2400, 1088),
    "ML-KEM-1024": (1568, 3168, 1568),
    "ML-DSA-44": (1312, 2560, 2420), "ML-DSA-65": (1952, 4032, 3309),
    "ML-DSA-87": (2592, 4896, 4627),
}
for family in ("SHA2", "SHAKE"):
    for label, size in [("128s", 7856), ("128f", 17088), ("192s", 16224),
                        ("192f", 35664), ("256s", 29792), ("256f", 49856)]:
        n = int(label[:3]) // 8
        SIZES[f"SLH-DSA-{family}-{label}"] = (2 * n, 4 * n, size)


def inventory():
    rows = json.loads(files(PUBLIC, False)["benchmark_suites.json"])["cases"]
    registered = [r for r in rows if r["suite_id"] == "BS-PQ"]
    require(len(registered) == 25, "PQ catalog mismatch")
    names = {r["name"].replace("/", "-"): r["id"] for r in registered[:18]}
    require(names.keys() == SIZES.keys(), "missing parameter set")
    return registered, names


def read_file(root, name, pin, commit, fetch):
    path = root / name
    if not path.exists() and fetch:
        url = f"https://raw.githubusercontent.com/usnistgov/ACVP-Server/{commit}/gen-val/json-files/{name}"
        with urlopen(url, timeout=120) as reply:
            require(reply.geturl() == url, "unexpected ACVP redirect")
            body = reply.read(pin["bytes"] + 1)
        require(len(body) == pin["bytes"] and digest(body) == pin["sha256"], "untrusted download")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(body)
    data = path.read_bytes()
    require(len(data) == pin["bytes"] and digest(data) == pin["sha256"],
            f"changed vector file {name}")
    return json.loads(data)


def message(group, test, expected):
    def raw(name):
        return bytes.fromhex(test[name] if name in test else expected[name])
    fn = group.get("function")
    if fn == "encapsulation":
        return 2, [raw("ek"), raw("m"), raw("c"), raw("k")]
    if fn == "decapsulation":
        return 3, [raw("dk"), raw("c"), raw("k")]
    if fn in {"decapsulationKeyCheck", "encapsulationKeyCheck"}:
        private = fn == "decapsulationKeyCheck"
        return (4 if private else 5), [raw("dk" if private else "ek"), bytes([expected["testPassed"]])]
    if "signature" in test:
        return (6 if expected["testPassed"] else 7), [raw("pk"), raw("message"),
                                                      raw("signature"), raw("context")]
    if "z" in test:
        return 1, [raw("d") + raw("z"), raw("ek"), raw("dk")]
    seed = raw("seed") if "seed" in test else raw("skSeed") + raw("skPrf") + raw("pkSeed")
    return 1, [seed, raw("pk"), raw("sk")]


def field(data):
    return struct.pack("<I", len(data)) + data


def vectors(fetch):
    data = LOCK.read_bytes()
    require(digest(data) == LOCK_HASH, "ACVP receipt changed")
    lock = json.loads(data)
    groups, skipped = defaultdict(list), Counter()
    directories = sorted({name.split("/")[0] for name in lock["files"]})
    for directory in directories:
        prompt, answers = [read_file(CACHE, key, lock["files"][key], lock["commit"], fetch)
                           for key in [directory + "/prompt.json", directory + "/expectedResults.json"]]
        for key in ("vsId", "algorithm", "mode", "revision"):
            require(prompt[key] == answers[key], "ACVP metadata differ")
        for g, ref in zip(prompt["testGroups"], answers["testGroups"], strict=True):
            require(g["tgId"] == ref["tgId"], "ACVP group mismatch")
            if prompt["mode"] == "sigVer" and (g["signatureInterface"] != "external" or
                                               g.get("preHash") != "pure"):
                skipped[directory] += len(g["tests"])
                continue
            for test, expected in zip(g["tests"], ref["tests"], strict=True):
                require(test["tcId"] == expected["tcId"], "ACVP test mismatch")
                kind, fields = message(g, test, expected)
                frame = struct.pack("<I", kind) + b"".join(field(d) for d in fields + [b""] * (4-len(fields)))
                label = f"{directory}/{g['tgId']}/{test['tcId']}"
                groups[g["parameterSet"]].append((label, frame))
    require(groups.keys() == SIZES.keys(), "ACVP profile coverage mismatch")
    require(sum(map(len, groups.values())) == 648, "ACVP case count changed")
    return groups, skipped


def command(argv, data=b""):
    proc = subprocess.run(argv, env=ENV, input=data, capture_output=True, timeout=120)
    if proc.returncode != 0:
        raise RuntimeError(f"{Path(argv[0]).name} exited {proc.returncode}: "
                           f"{proc.stderr.decode(errors='replace')[:250]}")
    return proc.stdout.decode().strip()


def provider():
    output = command(["openssl", "version"])
    require(output == f"{VERSION} (Library: {VERSION})", "wrong OpenSSL version")
    providers = command(["openssl", "list", "-providers"])
    require("OpenSSL Default Provider" in providers and "version: 4.1.1" in providers and
            "status: active" in providers, "default provider unavailable")
    return dict(name="default", version=VERSION, openssl_sha256=digest(Path("/usr/bin/openssl").read_bytes()),
                libcrypto_sha256=digest(Path("/usr/lib/libcrypto.so.4").read_bytes()))


def build(out):
    probe = out / "probe"
    command(["g++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror",
             str(ROOT / "probe.cpp"), "-o", str(probe), "-lcrypto"])
    return str(probe)


def check_set(probe, name, rows):
    observed = tuple(map(int, command([probe, "local", name]).split()))
    require(observed == SIZES[name], f"{name} unexpected wire or key sizes")
    result = dict(sizes=observed, local="CHECKED", vectors="NOT_RUN",
                  checks=["key_generation", "raw_key_sizes", "short_and_long_public_keys",
                          "malformed_der", "empty_entropy_source", "short_and_long_output",
                          "altered_output", "round_trip"])
    result["checks"].append("implicit_rejection" if name.startswith("ML-KEM")
                            else "altered_message")
    if rows:
        packet = struct.pack("<I", len(rows)) + b"".join(frame for _, frame in rows)
        actual = int(command([probe, "vectors", name], packet))
        require(actual == len(rows), "incomplete vector run")
        result.update(vectors="CHECKED_SUBSET", vector_ids=[label for label, _ in rows])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vectors", action="store_true", help="use cached public ACVP data")
    parser.add_argument("--fetch", action="store_true", help="fetch missing pinned ACVP JSON and replay")
    parser.add_argument("--artifact", type=Path, help="ELF file to sign and test without executing it")
    args = parser.parse_args()
    require(sys.byteorder == "little", "little-endian host required")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.umask(0o077)
    BUILD.mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="trial-", dir=BUILD))
    print(f"Artifacts in {out}", flush=True)
    registered, names = inventory()
    results = {c["id"]: dict(name=c["name"], local="NOT_RUN") for c in registered}
    report = dict(scored=False, candidate_run=False, scope="external_provider_controls",
                  sources={p: digest((ROOT / p).read_bytes()) for p in ["check.py", "probe.cpp", "acvp.json"]},
                  cases=results)
    failures = []
    try:
        report["provider"] = provider()
        probe = build(out)
        report["probe_digest"] = digest(Path(probe).read_bytes())
        groups, skipped = vectors(args.fetch) if args.fetch or args.vectors else ({}, {})
        report["omitted_signature_verification_vectors"] = dict(skipped)
        for name, ident in names.items():
            try:
                results[ident].update(check_set(probe, name, groups.get(name)))
                print(f"{name} self-check and {len(groups.get(name, []))} ACVP cases", flush=True)
            except (RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
                results[ident].update(local="ERROR", error=str(exc))
                failures.append(ident)
                print(ident, exc, file=sys.stderr, flush=True)
        if args.artifact:
            with args.artifact.open("rb") as artifact:
                data = artifact.read(4194305)
            require(4 <= len(data) <= 4194304 and data.startswith(b"\x7fELF"), "need ELF <= 4 MiB")
            results["BS-PQ-0025"].update(local="ERROR", artifact_digest=digest(data))
            command([probe, "artifact", "ML-DSA-65"], field(data))
            results["BS-PQ-0025"].update(local="CHECKED",
                                         subcases=registered[-1]["parameters"]["required_subcases"])
            print("Disposable ML-DSA-65 artifact checks completed")
    finally:
        (out / "receipt.json").write_text(json.dumps(report, indent=2) + "\n")
    if failures:
        raise SystemExit("Provider checks failed: " + ", ".join(failures))
    print("External controls only. No M1 results.")


if __name__ == "__main__":
    main()
