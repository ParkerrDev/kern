"""Observable synchronization for development-only filesystem mutation cases."""
import os
import signal

from common import Plan, paths, summary
from trees import Entry, tree

ITEMS = 8192
POINT = 4096


def base_names():
    return [f"entry{i:05d}".encode() for i in range(ITEMS)]


def plan(case, directory):
    scenario = case["parameters"]["scenario"]
    entries = [Entry(b"tree", "d")]
    if scenario == "too_deep":
        for _ in range(258):
            entries.append(Entry(entries[-1].path + b"/d", "d"))
        # Distinguish complete traversal from an explicit resource error.
        payload = entries[-1].path + b"\0"
        return Plan("lfind", ["-P", "tree", "-mindepth", "258", "-print0"],
                    tree(entries, directory), summary(paths(payload)), compare="paths",
                    auxiliary={"resource_failure": {"exit": 1, "stdout": summary(b"")}})
    if scenario == "descriptor_pressure":
        entries.append(Entry(b"tree/x"))
        return Plan("lfind", ["-P", "tree", "-mindepth", "1", "-print0"],
                    tree(entries, directory), summary(b""), 1,
                    auxiliary={"rlimit_nofile": 3, "requires_static_entry": True})
    names = base_names()
    entries += [Entry(b"tree/" + name) for name in names]
    entries.append(Entry(b"tree/target", "d" if scenario == "renamed_directory" else "f"))
    aux = {"after_bytes": POINT, "event": scenario}
    if scenario == "vanishing_entry":
        original = b"".join(row + b"\0" for row in [*names, b"target"])
        return Plan("lls", ["--zero", "--", "tree"], tree(entries, directory),
                    summary(original), auxiliary=aux)
    if scenario not in ("renamed_directory", "vanished_entry", "cancel_mid_walk"):
        raise ValueError(scenario)
    original = b"".join(b"tree/" + x + b"\0" for x in [*names, b"target"])
    return Plan("lfind", ["-P", "tree", "-mindepth", "1", "-print0"],
                tree(entries, directory), summary(paths(original)), compare="paths",
                status=1 if scenario == "cancel_mid_walk" else 0, auxiliary=aux)


def trigger(event, parent, child):
    if child.poll() is not None:
        raise ValueError("child exited before mutation")
    if event == "cancel_mid_walk":
        child.send_signal(signal.SIGINT)
    elif event == "renamed_directory":
        os.rename("target", "moved", src_dir_fd=parent, dst_dir_fd=parent)
    elif event in ("vanishing_entry", "vanished_entry"):
        os.unlink("target", dir_fd=parent)
    else:
        raise ValueError(event)


def check(event, data, status, diagnostic):
    """Quiescent entries must survive. Only the changed edge may differ."""
    if not data.endswith(b"\0") or status not in (0, 1):
        return False
    rows = data.split(b"\0")[:-1]
    if len(rows) != len(set(rows)):
        return False
    prefix = b"" if event == "vanishing_entry" else b"tree/"
    if not prefix and rows != sorted(rows):
        return False
    required = {prefix + n for n in base_names()}
    permitted = required | {prefix + b"target"}
    if event == "renamed_directory":
        permitted.add(prefix + b"moved")
    if not set(rows) <= permitted:
        return False
    if event == "cancel_mid_walk":
        return status == 1 and diagnostic and len(rows) < len(permitted)
    return required <= set(rows) and (status == 0 or bool(diagnostic))
