"""Independent file and directory ranking, including equal-size cutoffs."""
from collections import Counter
import json
import stat

from evaluation.cli import measure, paired, scale, subtree_inputs

# tree, workers, apparent bytes, limit, depth (None is unlimited), count aliases
JOBS = {
    "source-auto": ("source", 2, True, 20, None, False),
    "source-one": ("source", 1, True, 20, None, False),
    "source-disk": ("source", 2, False, 64, None, False),
    "source-deep": ("source", 2, True, 256, None, False),
    "source-level": ("source", 1, True, 12, 2, False),
    "mixed-bytes": ("mixed", 2, True, 20, None, False),
    "mixed-disk": ("mixed", 1, False, 16, None, False),
    "mixed-links": ("mixed", 2, True, 100, None, True),
    "big-bytes": ("big", 2, True, 20, None, False),
    "big-disk": ("big", 2, False, 20, None, False),
    "big-level": ("big", 2, True, 32, 2, False),
    "big-one": ("big", 1, True, 20, None, False),
}
PINS = {"inputs": subtree_inputs.PINS["inputs"],
        "fixture": "f2cd432cb2997a02d4d44cabeb4ba112d24ef7cc41e41d89f6d9cf3d47ad2b87",
        "commands": "7fbb13d2f513dc29e09189deab9f00f7c6bd237561a8731589c1e1cc683047fd"}


def commands():
    result = {}
    for key, (tree, width, apparent, limit, depth, links) in JOBS.items():
        flags = ["--json"]
        if key != "source-auto":
            flags += ["-j", str(width)]
        if apparent:
            flags.append("-a")
        if limit != 20:
            flags += ["--top", str(limit)]
        if depth is not None:
            flags += ["-d", str(depth)]
        if links:
            flags.append("-l")
        result[key] = {"source": tree, "SlopLang": ["/ldu", *flags, "tree"], "Blood": ["/bdu", *flags, "tree"]}
    return result


def inventory(root, links=False):
    # Store rows as (kind, allocated, apparent, descendants, depth).
    # Count all names in the tree, then choose which names carry bytes.
    dirs, owned, records = {}, {}, {}
    counts = Counter()
    for name, st in scale.walk(root):
        path = "" if name == b"." else name.decode("utf-8")
        depth = path.count("/") + 1 if path else 0
        disk = st.st_blocks * 512
        if path:
            dirs[path.rpartition("/")[0]][3] += 1
        if stat.S_ISDIR(st.st_mode):
            dirs[path] = ["dir", disk, 0, 0, depth]
            continue
        kind = "file" if stat.S_ISREG(st.st_mode) else "symlink" if stat.S_ISLNK(st.st_mode) else "other"
        counts[kind] += 1
        row = (kind, disk, st.st_size if kind != "other" else 0, 1, depth)
        if st.st_nlink == 1 or links:
            records[path] = row
        else:
            identity = st.st_dev, st.st_ino
            if identity not in owned or path < owned[identity][0]:
                owned[identity] = path, row
    records.update(owned.values())
    for path, row in records.items():
        parent = dirs[path.rpartition("/")[0]]
        parent[1] += row[1]
        parent[2] += row[2]
    for path in reversed(dirs):
        if path:
            parent = dirs[path.rpartition("/")[0]]
            for index in (1, 2, 3):
                parent[index] += dirs[path][index]
    summary = dict(root="tree", disk_bytes=dirs[""][1], apparent_bytes=dirs[""][2],
                   file_count=counts["file"], symlink_count=counts["symlink"], dir_count=len(dirs), error_count=0)
    del dirs[""]
    records.update(dirs)
    return summary, records


class Expected(dict):
    """Keep exact eligible rows in memory and pin their digest in the archive."""

    def __init__(self, summary, records, apparent, limit, depth):
        field = 2 if apparent else 1
        total = summary["apparent_bytes" if apparent else "disk_bytes"]
        kinds = {"top_dirs": [], "top_files": [], "entries": []}
        for row in records.values():
            if depth is None or row[4] <= depth:
                kinds["top_dirs" if row[0] == "dir" else "top_files"].append(row[field])
                kinds["entries"].append(row[field])
        totals = dict(summary, total_bytes=total, total_entries=len(kinds["entries"]))
        if totals["total_entries"] > limit:
            totals["truncated"] = True
        sizes = {k: sorted(values, reverse=True)[:limit] for k, values in kinds.items()}
        self.valid = {}
        for name, row in records.items():
            key = "top_dirs" if row[0] == "dir" else "top_files"
            if (depth is not None and row[4] > depth) or row[field] < sizes[key][-1]:
                continue
            share = (row[field] * 10000 + total // 2) // total if total else 0
            self.valid["tree/"+name] = dict(name=name.rpartition("/")[2], kind=row[0], bytes=row[field],
                disk_bytes=row[1], apparent_bytes=row[2], items=row[3], depth=row[4], share_pct=share / 100)
        super().__init__(summary=totals, sizes=sizes, sha256=paired.fingerprint(self.valid), count=len(sizes["entries"]))


def unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate JSON key")
    return result


def verify(raw, key, expected):
    report = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    elapsed = report.pop("scan_ms")
    if elapsed is not None and (type(elapsed) is not int or elapsed < 0):
        raise ValueError((key, "invalid scan time"))
    for group, sizes in expected["sizes"].items():
        rows = report.pop(group)
        if not isinstance(rows, list) or [row["bytes"] for row in rows] != sizes:
            raise ValueError((key, group, "incorrect rank sizes"))
        names = set()
        for row in rows:
            path = row.pop("path")
            if path in names or (group != "entries" and (row["kind"] == "dir") != (group == "top_dirs")):
                raise ValueError((key, path, "duplicate or wrong kind"))
            names.add(path)
            reference = expected.valid.get(path)
            if row != reference or any(type(row[k]) is not type(v) for k, v in reference.items()):
                raise ValueError((key, path, row, expected.valid.get(path)))
    if report != expected["summary"] or any(type(report[k]) is not type(v) for k, v in expected["summary"].items()):
        raise ValueError((key, report, expected["summary"]))


def inputs(work):
    roots = {"source": (measure.BASE / "tree").resolve(), "mixed": work / "mixed",
             "big": (paired.search.WORK / "big").resolve()}
    subtree_inputs.generate(roots["mixed"])
    files, snapshots = subtree_inputs.inspect(roots)
    fixture = {}
    for tree, root in roots.items():
        for links in (False, True):
            keys = [k for k, v in JOBS.items() if (v[0], v[5]) == (tree, links)]
            if keys:
                summary, records = inventory(root, links)
                for key in keys:
                    fixture[key] = Expected(summary, records, *JOBS[key][2:5])
    return roots, files, fixture, snapshots
