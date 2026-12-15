"""Blood's five published bjq commands plus two controls on generated inputs."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from evaluation.cli import listing, paired, queries

ARCHIVE = Path("bench/cli-objects.json")
REVISION = "1af03714f76751c17779774f0787a7b02b72defc"
PREVIOUS = "8af2d5788bb0721995e6825865321c4efdbb5903"
NAMES = listing.NAMES
JOBS = {
    "name": queries.JOBS["name"],
    "ordered": ("access", ["raw-sorted", "user.name"], ["-S", "-r", ".user.name"]),
    "select": queries.JOBS["select"],
    "compact": ("access", ["compact"], ["-c", "."]),
    "entries": ("entries", ["entries"], ["-c", "from_entries"]),
    "sorted": ("access", ["sorted"], ["-S", "-c", "."]),
    "repeat": ("repeat", ["entries"], ["-c", "from_entries"]),
}


def commands():
    return {key: dict(stdin=source, SlopLang=["/ljson", *args], Blood=["/bjq", *query],
                      Previous=["/previous", *args]) for key, (source, args, query) in JOBS.items()}


def emit(value, sort=False):
    return json.dumps(value, ensure_ascii=False, sort_keys=sort, separators=(",", ":")).encode()


def entries(path):
    path.write_bytes(emit([{"key": f"k{i}", "value": i} for i in range(5000)]))
    return 5000


def repeat(path):
    # Every key occurs twice, first with a Unicode escape and then as UTF-8.
    rows = []
    for i in range(5000):
        k = i % 2500
        row = {"key": f"group-{k}é", "value": dict(t=i, active=i % 5 > 0, fields=[k % 17, str(i)])}
        if i % 3 == 1:
            row = dict(reversed(row.items()))
        rows.append(json.dumps(row, ensure_ascii=i < 2500))
    path.write_bytes(("[" + ",".join(rows) + "]").encode())
    return len(rows)


def inputs(work):
    files = {}
    for key, generator in (("access", queries.access), ("entries", entries), ("repeat", repeat)):
        path = work / key
        rows = generator(path)
        files[key] = dict(rows=rows, size=path.stat().st_size, sha256=paired.digest(path))
    fixture = {}
    for key in ("entries", "repeat"):
        array = json.loads((work / key).read_bytes())
        obj = {item["key"]: item["value"] for item in array}
        fixture[key] = dict(count=1, sha256=sha256(emit(obj) + b"\n").hexdigest())
    access = work / "access"
    checks = queries.oracle(access, "access")
    fixture.update(name=checks["name"], ordered=checks["name"], select=checks["select"])
    hashes = {"compact": sha256(), "sorted": sha256()}
    with access.open("rb") as stream:
        for line in stream:
            record = json.loads(line)
            for key, h in hashes.items():
                h.update(emit(record, key == "sorted") + b"\n")
    for key, h in hashes.items():
        fixture[key] = dict(count=files["access"]["rows"], sha256=h.hexdigest())
    return files, fixture


def check_jq(work, fixture):
    """Independent preflight, outside the timed runner."""
    for key, pair in commands().items():
        with (work / pair["stdin"]).open("rb") as stream:
            raw = subprocess.check_output(["jq", *pair["Blood"][1:]], stdin=stream, timeout=60)
        paired.verify(raw, key, fixture[key])


class Objects(paired.Study):
    def build(self, work, frozen):
        tools, pins, info = super().build(work, frozen)
        compiler = frozen / "previous" / "slop"
        source = frozen / "previous" / "utilities" / "ljson.kn"
        if paired.digest(source) != info["sources"]["ljson"]:
            raise ValueError("expected identical SlopLang source in both builds")
        old = work / "previous"
        image = work / "previous.bin"
        pins.update({p: paired.digest(p) for p in (source, compiler)})
        subprocess.run([compiler, "build", source, *paired.FLAGS, "-o", old], check=True)
        subprocess.run(["objcopy", "-O", "binary", compiler, image], check=True)
        tools["previous"] = old
        pins[old] = paired.digest(old)
        info["binaries"]["previous"] = [pins[old], old.stat().st_size]
        info["previous"] = dict(revision=PREVIOUS, compiler_image=paired.digest(image))
        return tools, pins, info


PINS = {
    "compiler_image": "180a7870a5e27c59ed358fc72fe94aa275dac512723cf9ea408c8cbb2def7e5c",
    "sources": "df7f5800e05fbe42d40e153aa0e3ad8e4f39353bfdd019c972b67311c261a194",
    "binaries": "6bd46288b34463aa29215c047945e77e1bb687e0065ce225b4c30ea040feb1e6",
    "previous": "1a4639a5dadd8a8632d308ea7e6b6ad119662f0f4d3bb7ca804139cbaed5065f",
    "inputs": "c4b845b8fc7c66ae88925de70729fa7d2304b461359793d249584ce96c8281e4",
    "fixture": "d69f001c6171671fb49942a9575bab66e5dc1075c7a2a0adcb592c1f5c66b356",
    "commands": "f6ff5f324d6a8e8f21a5754d24fe1537f406606eee13937c6c24a6bc10bd5c53"
}
study = Objects(ARCHIVE, REVISION, PINS, "ljson", "bjq", JOBS, commands, inputs, NAMES)
checked = study.checked
export = study.export

if __name__ == "__main__":
    study.run(__doc__)
