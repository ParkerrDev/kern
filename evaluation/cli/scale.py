"""Check ldu and bdu on 80 linked trees, with separate whole-group memory runs."""
from contextlib import contextmanager
from hashlib import sha256
import csv
import io
import json
import os
from pathlib import Path
import stat
from statistics import median
import subprocess

from evaluation.cli import listing, paired, space
from evaluation.stats.timings import ratios

SAMPLER = Path("evaluation/cli/history/scale_memory.py")
ARCHIVE = Path("bench/cli-scale.json")
NAMES = paired.NAMES
JOBS = {mode + str(n): ("big", mode, n) for mode in ("disk", "bytes") for n in (1, 2)}
GROUP = ("rss", "pss")
WORKERS = {k: jobs for k, (_, _, jobs) in JOBS.items()}


def commands():
    result = {}
    for key, (_, mode, n) in JOBS.items():
        flags = ["-s", "-j", str(n), *space.MODES[mode], "tree"]
        result[key] = {"source": "big", "SlopLang": ["/ldu", *flags], "Blood": ["/bdu", *flags]}
    return result


def walk(root):
    yield b".", os.lstat(root)
    pending = [(os.fsencode(root), b"")]
    while pending:
        path, prefix = pending.pop()
        with os.scandir(path) as entries:
            for entry in sorted(entries, key=lambda x: x.name):
                name = prefix + entry.name
                info = entry.stat(follow_symlinks=False)
                yield name, info
                if stat.S_ISDIR(info.st_mode):
                    pending.append((entry.path, name + b"/"))


def inputs(work):
    base = paired.search.WORK
    tree = base / "tree"
    root = base / "big"
    if root.is_symlink() or paired.search.tree_digest(tree) != paired.search.CORPUS:
        raise ValueError("wrong reference corpus")
    original = {path: (i.st_dev, i.st_ino) for path, i in walk(tree) if stat.S_ISREG(i.st_mode)}
    seen = set()
    allocated = size = dirs = files = symlinks = visits = 0
    manifest, snapshot = sha256(), sha256()
    for name, info in walk(root):
        identity = info.st_dev, info.st_ino
        snapshot.update(str((*identity, info.st_ctime_ns, info.st_mtime_ns)).encode())
        manifest.update(name + b"\0" + str(info.st_blocks).encode() + b"\0")
        if stat.S_ISDIR(info.st_mode):
            dirs += 1
            manifest.update(b"d")
        elif stat.S_ISLNK(info.st_mode):
            symlinks += 1
            manifest.update(b"s" + os.readlink(os.fsencode(root) + b"/" + name) + b"\0")
            size += info.st_size
        elif stat.S_ISREG(info.st_mode):
            files += 1
            manifest.update(b"f" + str(info.st_size).encode() + b"\0")
            if info.st_nlink > 1:
                if identity != original.get(name.partition(b"/")[2]):
                    raise ValueError("hard link outside the pinned source corpus")
                visits += 1
                if identity in seen:
                    continue
                seen.add(identity)
            elif info.st_size:
                raise ValueError("expected empty media file")
            size += info.st_size
        else:
            raise ValueError("unexpected file type")
        allocated += info.st_blocks * 512
    if (dirs, files, symlinks, visits, len(seen)) != (77601, 314000, 4000, 298000, 3725):
        raise ValueError("wrong fixture dimensions")
    info = dict(rows=dirs+files+symlinks, size=size, allocated=allocated, directories=dirs,
                files=files, symlinks=symlinks, linked=visits, identities=len(seen),
                original=paired.search.CORPUS[0], sha256=manifest.hexdigest())
    fixture = {}
    for key, (_, mode, _) in JOBS.items():
        total = size if mode == "bytes" else (allocated + 1023) // 1024
        fixture[key] = dict(count=1, sha256=sha256(b"%d\ttree\n" % total).hexdigest())
    return {"big": info}, fixture, snapshot.digest()


def check_memory(row, width):
    counts = row["counts"]
    if (not isinstance(counts, dict) or not set(counts) <= {str(i+1) for i in range(width)}
            or any(type(v) != int or v < 1 for v in counts.values())
            or counts.get(str(width), 0) < 10
            or any(type(row[k]) != int for k in ("missed", "starting", *GROUP))
            or row["missed"] < 0 or not 0 <= row["starting"] <= 100
            or not 0 < row["pss"] <= row["rss"]):
        raise ValueError("incomplete group memory sample")


def group_run(box, key, pair, name, expected, workers=WORKERS, check=paired.verify):
    cmd = [*box[:-1], "/usr/bin/python3", "-IB", "/sampler", *pair[name]]
    result = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    if result.returncode:
        raise ValueError((key, name, result.stderr[-512:]))
    check(result.stdout, key, expected)
    row = json.loads(result.stderr)
    check_memory(row, workers[key] + 1 if name == "SlopLang" else 1)
    return row


def memory_stats(data, workers=WORKERS):
    samples = data["memory"]
    order = [[(k, list(row)) for k, row in b.items()] for b in samples]
    if order != [list(b.items()) for b in listing.orders(tuple(workers), NAMES)]:
        raise ValueError("changed memory trial order")
    for block in samples:
        for k, pair in block.items():
            for name, row in pair.items():
                check_memory(row, workers[k]+1 if name == "SlopLang" else 1)
    rows = samples[data["warmup"]:]
    return {key: {name: {m: median(b[key][name][m] for b in rows) for m in GROUP}
                  for name in NAMES} for key in workers}


def memory_intervals(data, workers=WORKERS):
    cells = {}
    for key in workers:
        rows = [b[key] for b in data["memory"][data["warmup"]:]]
        for metric in GROUP:
            cells[f"{key}/{metric}"] = [
                dict(block=str(i), candidate=b["SlopLang"][metric], baseline=b["Blood"][metric],
                     first="candidate" if next(iter(b)) == "SlopLang" else "baseline",
                     candidate_ok=True, baseline_ok=True) for i, b in enumerate(rows)]
    return ratios(cells, list(cells), False)


class Scale(space.Space):
    verify = staticmethod(paired.verify)
    memory_workers = WORKERS
    sampler = SAMPLER

    def build(self, work, frozen):
        tools, pins, info = super().build(work, frozen)
        tools["sampler"] = self.sampler.resolve()
        pins[self.sampler] = info["sources"]["sampler"] = paired.digest(self.sampler)
        return tools, pins, info

    @contextmanager
    def prepare(self, work, tools, cpus):
        files, fixture, snapshot = self.inputs(work)
        boxes = {}
        for key, (_, mode, jobs) in self.jobs.items():
            box = paired.sandbox(tools, ",".join(map(str, cpus[:jobs])))
            box[-1:-1] = ["--ro-bind", str(paired.search.WORK / "big"), "/w/tree", "--chdir", "/w"]
            boxes[key] = box
            if jobs == 1:
                flag = "-b" if mode == "bytes" else "-k"
                raw = subprocess.check_output([*box[:-1], "/usr/bin/du", "-s", flag, "tree"], timeout=60)
                paired.verify(raw, key, fixture[key])
        yield files, fixture, boxes
        if self.inputs(work) != (files, fixture, snapshot):
            raise ValueError("large disk tree changed during measurement")

    def supplement(self, data, boxes, progress):
        data["memory"] = []
        for i, order in enumerate(listing.orders(tuple(self.memory_workers), NAMES)):
            block = {key: {name: group_run(boxes[key], key, data["commands"][key], name,
                                           data["fixture"][key], self.memory_workers, self.verify) for name in names}
                     for key, names in order.items()}
            data["memory"].append(block)
            print(json.dumps({"memory": block}, separators=(",", ":")), file=progress, flush=True)
            print("Checked memory block", i+1, flush=True)
        data["group_medians"] = memory_stats(data, self.memory_workers)
        data["group_intervals"] = memory_intervals(data, self.memory_workers)

    def checked(self, data):
        result = super().checked(data)
        if (memory_stats(data, self.memory_workers) != data["group_medians"]
                or data["group_intervals"]["family_size"] != len(self.memory_workers) * len(GROUP)):
            raise ValueError("changed aggregate memory result")
        return result

    def export(self):
        report, table = super().export()
        data = json.loads(self.archive.read_bytes())
        group = data["group_medians"]
        cells = data["group_intervals"]["cells"]
        output = io.StringIO()
        sheet = csv.writer(output, lineterminator="\n")
        # Memory runs compare the two released programs even when timing
        # includes a third executable. The two phases have separate counts.
        rounds = len(data["memory"]) - data["warmup"]
        baseline = ["Blood"] if len(self.names) > 2 else []
        for key in self.memory_workers:
            row = report["detail"][key]
            for metric, label in zip(GROUP, ("sumrss", "pss"), strict=True):
                cell = cells[f"{key}/{metric}"]
                row[label] = cell["simultaneous95"]
                for name in NAMES:
                    report["scores"][key][name][label] = group[key][name][metric]
                values = [group[key][name][metric] for name in NAMES]
                values.extend([cell["ratio"], *cell["simultaneous95"]])
                sheet.writerow([key, row["bytes"], row["rows"], f"sampled_group_{metric}_kib",
                                rounds, *baseline, *[format(x, ".12g") for x in values]])
        return report, table + output.getvalue()


REVISION = "f036a3533467345df8c3eb853262827a3fd8f84c"
PINS = {
    "compiler_image": "df5c28c8b05a202762a9a3a4e13586973de19d81e96e9c987da73e8c16b042a5",
    "sources": "f6c8741420e33d784ab67e3b0ee783cd94ca580b03fed0eb17ee9e38bc6e7759",
    "binaries": "9e3ca7337ea13e2b328424355dc2e7683add66b042c29a72c56ddcef4f2940ac",
    "inputs": "d7d8c01065ca6d0630bd8ed02d8fe23b973ec9d3fe2fa79409ed2db140d12927",
    "fixture": "f563cd19c6003f6f7a1c036df7a9975deed11c78c61c1b83de3b3a520bda2118",
    "commands": "4aa0baaf807f26f06ffd1c94516aef35323ad6b0d8b411e8e9ac8b44e57b3b09"
}

study = Scale(ARCHIVE, REVISION, PINS, "ldu", "bdu", JOBS, commands, inputs)
checked = study.checked
export = study.export

if __name__ == "__main__":
    study.run(__doc__)
