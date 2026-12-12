"""Byte-valued immutable tree plans for listing and traversal."""
from dataclasses import dataclass
from hashlib import sha256
import os
import stat

from common import Plan, Unavailable, canonical, paths, summary

EPOCH = 1_700_000_000
UID, GID = 1000, 1000


@dataclass(frozen=True)
class Entry:
    path: bytes
    kind: str = "f"
    size: int = 0
    target: bytes = b""
    permissions: int | None = None

    @property
    def mode(self):
        if self.permissions is not None:
            return self.permissions
        return {"d": 0o755, "f": 0o644, "s": 0o777, "h": 0o644}[self.kind]

    def data(self):
        return sha256(self.path).digest()[:self.size]


def tree(entries, directory):
    logical = sha256()
    if directory:
        root = os.fsencode(directory)
        if (os.geteuid(), os.getegid()) != (UID, GID):
            raise Unavailable(f"test owner must be uid {UID}, gid {GID}")
    for entry in entries:
        if entry.path.startswith(b"/") or b".." in entry.path.split(b"/"):
            raise ValueError("nonlocal entry")
        contents = entry.data() if entry.kind == "f" else entry.target
        logical.update(canonical([entry.path.hex(), entry.kind, entry.mode, contents.hex()]) + b"\n")
        if not directory:
            continue
        item = root + b"/" + entry.path
        if entry.kind == "d":
            os.mkdir(item)
        elif entry.kind == "s":
            os.symlink(entry.target, item)
        elif entry.kind == "h":
            # The hard-link target names an existing sibling of the new entry.
            if not entry.target or b"/" in entry.target or entry.target in (b".", b".."):
                raise ValueError("expected a sibling hard-link target")
            os.link(os.path.join(os.path.dirname(item), entry.target), item)
        else:
            with open(item, "xb") as stream:
                stream.write(contents)
        if os.lstat(item).st_gid != GID:
            raise Unavailable("unexpected group inheritance")
        if entry.kind != "d":
            if entry.kind != "s":
                os.chmod(item, entry.mode)
            os.utime(item, (EPOCH, EPOCH), follow_symlinks=False)
    if directory:
        for entry in reversed(entries):
            if entry.kind == "d":
                item = root + b"/" + entry.path
                os.utime(item, (EPOCH, EPOCH))
                os.chmod(item, entry.mode)
    return {"tree_sha256": logical.hexdigest(), "owner": [UID, GID],
            "mtime": EPOCH, "entries_including_root": len(entries)}


def escape(raw):
    return b"".join(bytes([ch]) if 32 <= ch < 127 and ch != 92
                    else f"\\x{ch:02x}".encode() for ch in raw)


def long_row(entry, name):
    if entry.kind not in ("s", "f"):
        raise ValueError("long rows require a file or symlink")
    link = entry.kind == "s"
    file_type = stat.S_IFLNK if link else stat.S_IFREG
    mode = stat.filemode(file_type | entry.mode)
    size = len(entry.target) if link else entry.size
    suffix = b" -> " + escape(entry.target) if link else b""
    return f"{mode} 1 {UID} {GID} {size} {EPOCH} ".encode() + escape(name) + suffix


def listing(case, work=None):
    p = case["parameters"]
    entries = [Entry(b"tree", "d")]
    mode = p.get("mode", "names")
    name = p.get("scenario")
    flags = {"names": ["-1"], "metadata": ["-l", "-n"], "nul_names": ["--zero"]}[mode]
    status = 0
    pipe = False
    explicit = None
    if "entries" in p:
        for i in range(p["entries"]):
            key = sha256(f'{p["seed"]}:{i}'.encode()).hexdigest().encode()
            prefix = b"." if (i + 1) % 10 == 0 else b"f"
            raw = prefix + key[:p["name_bytes"] - 9] + f"{i:08d}".encode()
            entries.append(Entry(b"tree/" + raw, size=i % 32))
    elif name == "raw_nonutf8_names":
        entries += [Entry(b"tree/" + x) for x in (b"\xff", b"A", b"\x80x")]
        flags = ["--zero"]
    elif name == "newlines_tabs_escape_names":
        entries += [Entry(b"tree/" + x) for x in (b"one\ntwo", b"x\ty", b"\\x0a", b"\x1b")]
    elif name == "leading_dash_names":
        entries += [Entry(b"tree/-z"), Entry(b"tree/--help")]
    elif name in ("hidden_entries", "all_and_almost_all"):
        entries += [Entry(b"tree/.a"), Entry(b"tree/b"), Entry(b"tree/..c")]
        flags = ["-1", "-a" if name == "all_and_almost_all" else "-A"]
    elif name == "files_and_directories":
        entries += [Entry(b"tree/a"), Entry(b"tree/b", "d"), Entry(b"tree/c")]
        explicit = b"tree/a\n\ntree:\na\nb\nc\n"
    elif name in ("numeric_metadata", "symlinks_and_broken_links"):
        entries += [Entry(b"tree/a", size=8), Entry(b"tree/b", size=27, permissions=0o750)]
        if name == "symlinks_and_broken_links":
            entries += [Entry(b"tree/link", "s", target=b"a"),
                        Entry(b"tree/broken", "s", target=b"missing")]
        flags = ["-l", "-n"]
    elif name == "recursive_listing":
        entries += [Entry(b"tree/dir", "d"), Entry(b"tree/dir/file"), Entry(b"tree/top")]
        flags += ["-R", "-a"]
        explicit = b"tree:\n.\n..\ndir\ntop\n\ntree/dir:\n.\n..\nfile\n"
    elif name in ("permission_denied", "metadata_failure"):
        denied = name == "permission_denied"
        entries = [Entry(b"tree", "d", permissions=0 if denied else 0o444), Entry(b"tree/item")]
        flags = ["-l", "-n"]
        status, explicit = (2 if denied else 1), b""
    elif name == "broken_pipe":
        entries.append(Entry(b"tree/item"))
        pipe, status, explicit = True, 1, b""
    else:
        raise Unavailable(f"{name} needs a deterministic namespace mutation hook")
    if explicit is None:
        visible = {e.path[5:]: e for e in entries[1:]
                   if not e.path[5:].startswith(b".") or "-a" in flags or "-A" in flags}
        if "-a" in flags:
            visible.update({b".": None, b"..": None})
        rows = []
        for raw, item in sorted(visible.items()):
            if "-l" in flags:
                rows.append(long_row(item, raw) + b"\n")
            elif "--zero" in flags:
                rows.append(raw + b"\0")
            else:
                rows.append(escape(raw) + b"\n")
        explicit = b"".join(rows)
    argv = flags + ["--"] + (["tree/a"] if name == "files_and_directories" else []) + ["tree"]
    return Plan("lls", argv, tree(entries, work), summary(explicit), status, pipe_error=pipe)


def generated_walk(p):
    n, depth = p["entries"], p["max_depth"]
    ndirs = {"wide": 0, "deep": min(n - 1, depth - 1), "balanced": n // 10}[p["shape"]]
    dirs = [b"tree"]
    entries = [Entry(b"tree", "d")]
    for i in range(ndirs):
        parent = dirs[-1] if p["shape"] == "deep" else dirs[i // 8]
        dirs.append(parent + f"/d{i:03}".encode())
        entries.append(Entry(dirs[-1], "d"))
    for i in range(n - ndirs):
        parent = dirs[(i + p["seed"]) % len(dirs)]
        key = sha256(f'{p["seed"]}:{i}'.encode()).digest()
        suffix = ".txt" if key[0] % 3 == 0 else ".bin"
        path = parent + f"/f{i:05}{suffix}".encode()
        entries.append(Entry(path, size=key[1] % 32))
    test = p["predicate"]
    flags = ["-P", "tree", "-maxdepth", str(depth)]
    if test == "all":
        return entries, flags, [e.path for e in entries]
    if test == "name":
        return entries, flags + ["-name", "*.txt"], [e.path for e in entries if e.path.endswith(b".txt")]
    if test != "type_and_size":
        raise ValueError(test)
    eligible = [e.path for e in entries if e.kind == "f" and e.size > 15]
    return entries, flags + ["-type", "f", "-size", "+15c"], eligible


def walk(case, work=None):
    p = case["parameters"]
    flags = ["-P", "tree"]
    entries = [Entry(b"tree", "d"), Entry(b"tree/a", "d"), Entry(b"tree/a/f", size=3),
               Entry(b"tree/x", size=1), Entry(b"tree/b", "d")]
    selected = [e.path for e in entries]
    status = 0
    name = p.get("scenario")
    if "entries" in p:
        entries, flags, selected = generated_walk(p)
    elif name == "symlink_cycle":
        flags[0] = "-L"
        entries.append(Entry(b"tree/a/link", "s", target=b".."))
        status = 1
    elif name in ("symlink_chain", "P_no_follow", "L_follow"):
        entries.append(Entry(b"tree/alias", "s", target=b"a"))
        selected.append(b"tree/alias")
        if name != "P_no_follow":
            flags[0] = "-L"
            selected.append(b"tree/alias/f")
        if name == "symlink_chain":
            entries.append(Entry(b"tree/link2", "s", target=b"alias"))
            selected.extend([b"tree/link2", b"tree/link2/f"])
    elif name == "broken_symlink":
        entries.append(Entry(b"tree/bad", "s", target=b"missing"))
        flags += ["-type", "l"]
        selected = [b"tree/bad"]
    elif name == "hardlink_distinct_paths":
        entries.append(Entry(b"tree/copy", "h", target=b"x"))
        flags += ["-type", "f"]
        selected = [b"tree/a/f", b"tree/x", b"tree/copy"]
    elif name in ("maxdepth_zero", "mindepth"):
        if name == "maxdepth_zero":
            flags += ["-maxdepth", "0"]
            selected = [b"tree"]
        else:
            flags += ["-mindepth", "2"]
            selected = [b"tree/a/f"]
    elif name == "boolean_precedence":
        flags += ["(", "-name", "x", "-o", "-type", "d", "-a", "!", "-name", "a", ")"]
        selected = [b"tree/x", b"tree/b", b"tree"]
    elif name == "glob_classes":
        flags += ["-path", "tree/[a-c]/?"]
        selected = [b"tree/a/f"]
    elif name in ("nul_output", "raw_names"):
        raw = b"tree/new\nline" if name == "nul_output" else b"tree/\xff\x80"
        entries.append(Entry(raw))
        selected.append(raw)
    elif name == "permission_denied":
        entries[1] = Entry(b"tree/a", "d", permissions=0)
        selected.remove(b"tree/a/f")
        status = 1
    else:
        raise Unavailable(f"{name} needs a controlled mutation, cancellation or resource hook")
    expected = b"".join(item + b"\0" for item in selected)
    return Plan("lfind", flags + ["-print0"], tree(entries, work), summary(paths(expected)),
                status, compare="paths", auxiliary={"selected": len(selected)})
