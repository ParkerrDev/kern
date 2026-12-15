"""Compare disk summaries with bdu on a source tree and a sparse hard-link tree."""
from contextlib import contextmanager
from hashlib import sha256
import os
from pathlib import Path
import stat
import subprocess

from evaluation.cli import measure, paired

ARCHIVE = Path("bench/cli-space.json")
NAMES = paired.NAMES
MODES = {"disk": (), "bytes": ("-b",), "local": ("-x",)}
JOBS = {f"{name}-{mode}-{jobs}": (name, mode, jobs)
        for name in ("source", "mixed") for mode in MODES for jobs in (1, 2)}


def commands():
    result = {}
    for key, (name, mode, jobs) in JOBS.items():
        flags = ["-s", "-j", str(jobs), *MODES[mode], "tree"]
        result[key] = {"source": name, "SlopLang": ["/ldu", *flags], "Blood": ["/bdu", *flags]}
    return result


def generate(root):
    root.mkdir()
    anchors = []
    for i in range(64):
        directory = root / f"d{i:02}"
        directory.mkdir()
        # Sparse lengths avoid writing gigabytes to the host.
        for j in range(32):
            with (directory / f"file{j:02}").open("wb") as file:
                file.truncate(1024 + 177 * i + 11 * j)
        anchor = directory / ".allocated"
        with anchor.open("wb") as file:
            file.write(sha256(bytes([i])).digest() * 256)
            file.flush()
            os.fsync(file.fileno())
        anchors.append(anchor)
        (root / f"first{i}").hardlink_to(anchor)
        (directory / "parent").symlink_to("..")
        (directory / "missing").symlink_to("missing-target")
    for i, anchor in enumerate(anchors):
        for j in range(32):
            (anchor.parent / f"alias{j:02}").hardlink_to(anchors[(i+j+1) % len(anchors)])
    with (root / "hole").open("wb") as file:
        file.truncate(32 * 2**30 + 17)


def describe(root):
    seen = {}
    root_device = root.lstat().st_dev
    disk = logical = links = dirs = symlinks = 0
    manifest = sha256()
    snapshot = sha256()
    for path in [root, *sorted(root.rglob("*"))]:
        name = os.fsencode(path.relative_to(root))
        meta = path.lstat()
        identity = meta.st_dev, meta.st_ino
        snapshot.update(str((identity, meta.st_ctime_ns, meta.st_mtime_ns)).encode())
        if meta.st_dev != root_device:
            raise ValueError("expected a single device")
        if identity in seen:
            links += 1
            manifest.update(b"h\0" + name + b"\0" + seen[identity] + b"\0")
            continue
        seen[identity] = name
        disk += meta.st_blocks * 512
        if stat.S_ISDIR(meta.st_mode):
            dirs += 1
            kind = b"d"
        elif stat.S_ISLNK(meta.st_mode):
            symlinks += 1
            logical += meta.st_size
            kind = b"s" + os.readlink(os.fsencode(path))
        elif stat.S_ISREG(meta.st_mode):
            logical += meta.st_size
            kind = b"f" + str(meta.st_size).encode()
        else:
            raise ValueError("unsupported entry")
        manifest.update(kind + b"\0" + name + b"\0" + str(meta.st_blocks).encode() + b"\0")
    return dict(rows=len(seen)+links, size=logical, allocated=disk, directories=dirs,
                symlinks=symlinks, aliases=links, sha256=manifest.hexdigest()), snapshot.digest()


def inspect(roots):
    if paired.search.tree_digest(roots["source"]) != paired.search.CORPUS:
        raise ValueError("wrong source tree")
    files = {}
    snapshots = {}
    fixture = {}
    for name, root in roots.items():
        files[name], snapshots[name] = describe(root)
    for key, (name, mode, jobs) in JOBS.items():
        info = files[name]
        total = info["size"] if mode == "bytes" else (info["allocated"] + 1023) // 1024
        fixture[key] = dict(count=1, sha256=sha256(b"%d\ttree\n" % total).hexdigest())
    return files, fixture, snapshots


def inputs(work):
    roots = {"source": (measure.BASE / "tree").resolve(), "mixed": work / "mixed"}
    generate(roots["mixed"])
    files, fixture, snapshots = inspect(roots)
    return roots, files, fixture, snapshots


class Space(paired.Study):
    flags = [*paired.FLAGS, "--workers"]
    suffix = ".pig"

    @contextmanager
    def prepare(self, work, tools, cpus):
        roots, files, fixture, snapshots = self.inputs(work)
        boxes = {}
        for key, (name, mode, jobs) in self.jobs.items():
            box = paired.sandbox(tools, ",".join(map(str, cpus[:jobs])))
            box[-1:-1] = ["--ro-bind", str(roots[name]), "/w/tree", "--chdir", "/w"]
            boxes[key] = box
            if jobs == 1:
                flags = ["-b"] if mode == "bytes" else ["-k", *MODES[mode]]
                result = subprocess.run([*box[:-1], "/usr/bin/du", "-s", *flags, "tree"],
                                        check=True, capture_output=True, timeout=60)
                paired.verify(result.stdout, key, fixture[key])
        yield files, fixture, boxes
        if inspect(roots) != (files, fixture, snapshots):
            raise ValueError("disk inputs changed during measurement")


REVISION = "2fae236d14819897abf9efc9dfc8d951dc3e58df"
PINS = {
    "compiler_image": "9006c32529a37f4ac5d5a4521ce106c256e65f26139026141a1a1413948ce51d",
    "sources": "7f43a63b54581c335ff5466efde2ba06764638d4e3090cd9260336ab3e8d0f27",
    "binaries": "beb0441d4114fb7898d7b5b95790441c095effdae0b5ac53e4312d2dbf05dce1",
    "inputs": "495fb3af66ef5fda5c894000ec5a1f2348e760482b547fd8800c413f55fa74c2",
    "fixture": "9b67d9bee358b9d987a9701a9d0801a524a33bafaf7c401f0c744ef92167ec82",
    "commands": "fa96d385c52ece7b609a898b129b1663d5d4bd7d119759c8934290b782c4b4ba"
}

study = Space(ARCHIVE, REVISION, PINS, "ldu", "bdu", JOBS, commands, inputs)
checked = study.checked
export = study.export

if __name__ == "__main__":
    study.run(__doc__)
