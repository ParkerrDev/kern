"""Replay the limited opcode model against both native control receipts."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

from native import functions, MODES
from evaluation.contract import digest, require
from evaluation.micro import catalog, fixture, manifest

EVIDENCE = Path("evaluation/evidence/cpu-49005071284")
PINS = {
    "x86_64": "c279371c457307aeaffc1769322a9b2a8d79ea46ae0a8f58b6218ed567f8fb41",
    "aarch64": "baf7f9c79ef6df1cca61b1a2da865ad071c0587f484c115062c529a9b9bd17cd",
}
PROOF = Path("proofs/Native.lean").resolve()


def expected(arch):
    result = {}
    for case in catalog():
        if case["suite_id"] == "BS-ASM" and case["parameters"]["target"] == arch+"-linux-gnu":
            vectors = fixture(case)
            result[case["id"]] = {
                "recipe": manifest(case, vectors)["recipe_sha256"],
                "outputs": {v.label: digest(out) for v, out in vectors},
            }
    return result


def extract(root, arch, artifacts):
    data = (EVIDENCE / f"{arch}.json").read_bytes()
    require(digest(data) == PINS[arch], "unexpected reference receipt")
    report = json.loads(data)
    require(report["mode"] == "host_isa" and report["arch"] == report["host"] == arch,
            "wrong execution evidence")
    source = Path(f"native/cpu/{arch}.s")
    require(digest(source.read_bytes()) == report["source_sha256"], "source has changed")
    require(expected(arch) == report["cases"], "native vector or recipe has changed")
    require(set(report["functions"]) == set(MODES), "wrong symbol inventory")
    if artifacts:
        executable = artifacts / f"native-controls-{arch}" / "kernels"
        require(digest(executable.read_bytes()) == report["elf_sha256"], "changed ELF")
        require(functions(executable, arch) == report["functions"], "symbol mapping differs")
    for name, meta in report["functions"].items():
        code = bytes.fromhex(meta["code"])
        require(len(code) == meta["size"] and digest(code) == meta["sha256"], "bad instruction bytes")
        (root / f"{arch}.{name}").write_bytes(code)


def check(root, negative=False):
    r = subprocess.run(["lean", str(PROOF)], cwd=root, capture_output=True, text=True, timeout=45)
    text = r.stdout + r.stderr
    if negative:
        require(r.returncode == 1 and "error:" in text and "sorryAx" in text,
                "unexpected mutation verdict: " + text[:400])
    else:
        require(r.returncode == 0 and "sorry" not in text and "error:" not in text, text[:800])
        matches = re.findall(r"'Native\.(\w+)' depends on axioms: \[(.*?)\]", text)
        require({n for n, _ in matches} == {"add_correct", "scan_correct", "copy_correct"},
                "missing theorem or axiom inventory")
        for _, values in matches:
            require(set(values.split(", ")) <= {"propext", "Quot.sound"}, "unapproved axiom")
        print(text.strip())


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--artifacts", type=Path, help="download directory from native workflow 49005071284")
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for arch in PINS:
            extract(root, arch, args.artifacts)
        check(root)
        for file in sorted(root.iterdir()):
            original = file.read_bytes()
            file.write_bytes(bytes([original[0] ^ 1]) + original[1:])
            check(root, negative=True)
            file.write_bytes(original)
        print("Rejected all six instruction mutations. Restricted model only.")


if __name__ == "__main__":
    main()
