"""Check the unscored SM89 archive and its link to this source revision."""
import gzip
import json
from pathlib import Path
import struct
import tempfile

import native
import trial as t

BASE = t.ROOT.parent / "evidence/sm89"


def read(name):
    return json.loads((BASE / name).read_bytes())


def code(image):
    start = struct.unpack_from("<Q", image, 40)[0]
    size, count = struct.unpack_from("<HH", image, 58)
    t.require(size == 64 and start+count*64 <= len(image), "bad section headers")
    text = []
    for row in range(start, start+size*count, size):
        flags, _, offset, length = struct.unpack_from("<QQQQ", image, row+8)
        if flags & 4:
            t.require(offset+length <= len(image), "bad text extent")
            text.append(image[offset:offset+length])
    t.require(len(text) == 1 and len(text[0]) == 512, "expected one literal code region")
    return text[0]


def check_jit(catalog):
    archive = BASE / "jit"
    report = read("jit/receipt.json")
    t.require(report["scored"] is False and report["acceptance"] == "NOT_RUN" and
              report["development_status"] == "OUTPUTS_MATCH" and report["observations"] == 1,
              "wrong JIT scope")
    for path, expected in (report["harness"] | report["source_digests"]).items():
        t.require(t.digest((native.TOP / path).read_bytes()) == expected, path)
    for path in ("device.cubin", "device.sass", "device.dis", "device.resources", "host.stderr"):
        t.require(t.digest((archive / path).read_bytes()) == report["artifacts"][path], path)
    image = (archive / "device.cubin").read_bytes()
    driver = gzip.decompress((archive / "jit.stderr.gz").read_bytes())
    t.require(t.digest(driver) == report["artifacts"]["jit.stderr"], "driver diagnostics")
    reply = gzip.decompress((archive / "host.stdout.gz").read_bytes())
    t.require(t.digest(reply) == report["artifacts"]["host.stdout"] and
              t.digest(image) == report["module_digest"] == report["artifacts"]["jit.stdout"], "JIT streams")
    failure = read("jit/inspection-error.json")
    t.require(failure["development_status"] == "ERROR" and failure["observations"] == 0 and
              failure["artifacts"]["device.cubin"] == report["module_digest"], "original inspector error")
    t.require(read("jit/occupied.json")["development_status"] == "BLOCKED", "initial JIT status")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        fixture = t.fixture(catalog["BS-GPU-0018"], out, None)
        t.require(fixture == report["fixture"], "JIT fixture drift")
        t.require(t.digest(native.stream(out, [fixture])) == report["artifacts"]["request.bin"], "JIT request")
        t.require(native.check_results(out, image, reply, [fixture]) == report["matches"], "JIT oracle")
    print("Replayed the JIT image echo and 65,536 vector sums with a fresh CPU oracle.")


def main():
    report = read("receipt.json")
    t.require(report["scored"] is False and report["development_status"] == "OUTPUTS_MATCH",
              "wrong receipt class")
    for path, expected in report["sources"].items():
        t.require(t.digest((native.TOP / path).read_bytes()) == expected, f"source drift: {path}")
    for name in ("direct", "device"):
        for ext in ("cubin", "sass", "resources"):
            key = f"{name}.{ext}"
            t.require(t.digest((BASE / key).read_bytes()) == report["artifacts"][key], key)
        t.require(report["modules"][name]["sha256"] == report["artifacts"][name+".cubin"],
                  "module digest mismatch")
    for name in ("diagnostics.log", "fixtures.json"):
        t.require(t.digest((BASE / name).read_bytes()) == report["artifacts"][name], name)
    raw = (BASE / "direct.cubin").read_bytes()
    old = (BASE / "initial/direct.cubin").read_bytes()
    failed = read("initial/invalid-image.json")
    t.require(failed["development_status"] == "ERROR" and "CUDA_ERROR_INVALID_IMAGE" in failed["reason"],
              "missing original rejection")
    t.require(t.digest(old) == failed["artifacts"]["direct.cubin"] and
              t.digest(raw) == native.DIRECT and raw != old and code(raw) == code(old),
              "image metadata repair changed the executable instructions")
    comparator = read("../gpu-comparator.json")
    fixtures = {r["case_id"]: r for r in read("fixtures.json")}
    catalog = {r["id"]: r for r in t.cases()}
    t.require(set(fixtures) == set(catalog), "missing public cases")
    for key, row in fixtures.items():
        t.require(t.digest(t.canonical(catalog[key])) == row["case_digest"], key)
        source = {k: v for k, v in row.items() if k != "fixture_digest"}
        t.require(t.digest(t.canonical(source)) == row["fixture_digest"], key)
    full = report["modules"]["device"]["matches"]
    extra = report["modules"]["direct"]["matches"]
    t.require(len(full) == 15 and full == comparator["matches"] and
              set(extra) == {"BS-GPU-0014"} and not set(extra) & set(full),
              "matched fixture coverage")
    for key, match in (full | extra).items():
        t.require(match["fixture_digest"] == fixtures[key]["fixture_digest"] and
                  match["actual_digest"] == fixtures[key]["expected_digest"] ==
                  report["artifacts"][key+".actual"], key)
    print("16 public result digests, 15 shared comparator fixtures, unchanged literal code.")
    check_jit(catalog)
    print("Local consistency only. No independent custody or score.")


if __name__ == "__main__":
    main()
