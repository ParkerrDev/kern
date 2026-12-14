"""Read the pinned GUI archives as data and match each embedded module to its receipt."""
from zipfile import ZipFile

from .module_replay import require
from .program_replay import digest

CPUS = ("x86_64", "aarch64")


def kits(folder, receipts, source, app, expected, view=None):
    sums = (folder / "SHA256SUMS").read_bytes()
    require(digest(sums) == expected, "unreviewed kit list")
    hashes = {name: value for value, name in (line.split() for line in sums.decode().splitlines())}
    modules = {}
    for cpu in CPUS:
        for system in ("linux", "macos", "windows"):
            target = f"{cpu}-{system}"
            name = f"{app}-{target}"
            path = folder / f"{name}.zip"
            require(digest(path.read_bytes()) == hashes[path.name], f"kit changed for {target}")
            with ZipFile(path) as archive:
                if view is not None:
                    require(archive.read(name + "/view.kn") == view and
                            archive.read(name + "/spec.kn") == source, f"source mismatch for {target}")
                if system == "windows":
                    payload = archive.read(name + f"/{app.title()}.exe")
                else:
                    payload = archive.read(name + "/bridge.o")
                    data = archive.read(name + "/module.kpm")
                    require(modules.setdefault(cpu, data) == data, "different CPU module")
            module = modules[cpu]
            require(payload.count(module) == 1, f"payload mismatch for {target}")
            matches = [row for row in receipts if row["target"] == target]
            require(len(matches) == 1 and
                    (view is None or matches[0]["source_sha256"] == digest(view)) and
                    matches[0]["scene"] == "passed" and
                    matches[0]["module_sha256"] == digest(module) and
                    matches[0]["spec_sha256"] == digest(source), f"receipt mismatch for {target}")
    return [modules[cpu] for cpu in CPUS]
