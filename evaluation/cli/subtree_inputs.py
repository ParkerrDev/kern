"""Directory reports with an independent, bytewise hard-link ownership rule."""
from hashlib import sha256
import os
import stat

from evaluation.cli import measure, paired, scale, space

PINS = {
    "inputs": "c89a9ea65fa153150113bcadedab53d2941d70b29c88ca8759f4125a4dab43f7",
    "fixture": "f977f2f83d346657a1b2e81d7b80133e142433b12ad18599bd245818dd8d0378",
    "commands": "87165ea566ea6c35f695f0b60658accda89eb218ee681fd74738047635f7e29a"
}
MODES = {"bytes": ["-b"], "disk": ["-k"], "links": ["-b", "-l"]}
JOBS = {
    "source-root": ("source", "bytes", 1),
    "source-disk": ("source", "disk", 4),
    "source-all": ("source", "bytes", 4095),
    "mixed-bytes": ("mixed", "bytes", 3),
    "mixed-disk": ("mixed", "disk", 3),
    "mixed-links": ("mixed", "links", 3),
    "big-bytes": ("big", "bytes", 2),
    "big-disk": ("big", "disk", 1),
    "big-links": ("big", "links", 2),
    "big-all": ("big", "bytes", 4095),
}


def commands():
    result = {}
    for key, (name, mode, depth) in JOBS.items():
        flags = ["-j", "1", *MODES[mode], "-d", str(depth), "tree"]
        result[key] = {"source": name, "SlopLang": ["/ldu", *flags], "Blood": ["/bdu", *flags]}
    return result


def generate(root):
    space.generate(root)
    # Change enumeration order, ancestry and punctuation around '/'.
    for directory in ("zz", "a/inner", "a-sibling", "elsewhere"):
        (root / directory).mkdir(parents=True)
    for size, paths in ((9, ("zz/out", "a/inner/x", "y")),
                        (57, ("a/f", "a-sibling/g")), (101, ("0", "elsewhere/name"))):
        first = root / paths[0]
        with first.open("xb") as file:
            file.truncate(size)
        for name in paths[1:]:
            (root / name).hardlink_to(first)


def directory_totals(root):
    # Work in relative path bytes. Select the minimum complete filename
    # for each identity, then credit that entry to each containing directory.
    totals = {}
    owners = {}

    def credit(directory, disk, size, links):
        while True:
            row = totals[directory]
            row[0] += disk
            row[1] += size
            row[2] += links
            if not directory:
                break
            directory = directory.rpartition(b"/")[0]

    for path, info in scale.walk(root):
        disk = info.st_blocks * 512
        if stat.S_ISDIR(info.st_mode):
            name = b"" if path == b"." else path
            totals[name] = [0, 0, 0]
            credit(name, disk, 0, 0)
            continue
        size = info.st_size if stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode) else 0
        parent = path.rpartition(b"/")[0]
        if info.st_nlink == 1:
            credit(parent, disk, size, size)
            continue
        credit(parent, 0, 0, size)
        identity = info.st_dev, info.st_ino
        if identity not in owners or path < owners[identity][0]:
            owners[identity] = path, disk, size
    for path, disk, size in owners.values():
        credit(path.rpartition(b"/")[0], disk, size, 0)
    return totals


def expected(totals, mode, depth):
    rows = []
    for path, (disk, size, links) in totals.items():
        if path and path.count(b"/") + 1 > depth:
            continue
        value = {"disk": (disk+1023)//1024, "bytes": size, "links": links}[mode]
        name = b"tree/" + path if path else b"tree"
        if b"\n" in name:
            raise ValueError("ambiguous report line")
        rows.append(b"%d\t%s" % (value, name))
    # Only the multiset of complete path and size pairs is specified.
    raw = b"\n".join(sorted(rows)) + b"\n"
    return dict(count=len(rows), sha256=sha256(raw).hexdigest(), unordered=True)


def inspect(roots):
    if paired.search.tree_digest(roots["source"]) != paired.search.CORPUS:
        raise ValueError("unexpected source tree")
    large, _, snapshot = scale.inputs(None)
    files, snapshots = dict(large), {"big": snapshot}
    for name in ("source", "mixed"):
        files[name], snapshots[name] = space.describe(roots[name])
    return files, snapshots


def inputs(work):
    roots = {"source": (measure.BASE / "tree").resolve(), "mixed": work / "mixed",
             "big": (paired.search.WORK / "big").resolve()}
    generate(roots["mixed"])
    files, snapshots = inspect(roots)
    fixture = {}
    for name, root in roots.items():
        totals = directory_totals(root)
        info = files[name]
        if totals[b""][:2] != [info["allocated"], info["size"]] or len(totals) != info["directories"]:
            raise ValueError("directory reports disagree with independent whole-tree walk")
        for key, (source, mode, depth) in JOBS.items():
            if source == name:
                fixture[key] = expected(totals, mode, depth)
    return roots, files, fixture, snapshots
