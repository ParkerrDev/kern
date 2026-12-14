"""Check the Lights modules in the six application kits without running them."""
import argparse
import json
from pathlib import Path
import tempfile
from zipfile import ZipFile

from . import lean_replay
from .module_replay import require
from .program_decode import decode
from .program_logic import Query, num
from .program_replay import Execution, digest, solve, solver_path, verify

ROOT = Path(__file__).resolve().parents[1]
CPUS = ("x86_64", "aarch64")
KIT_HASH = "095479d20ac988a14aa5a3d6778c356cff505fc33aea5237ad5d19f82614605c"


def kits(folder, receipts, source):
    sums = (folder / "SHA256SUMS").read_bytes()
    require(digest(sums) == KIT_HASH, "unreviewed kit list")
    hashes = {name: value for value, name in (line.split() for line in sums.decode().splitlines())}
    modules = {}
    for cpu in CPUS:
        for system in ("linux", "macos", "windows"):
            target = f"{cpu}-{system}"
            name = f"lights-{target}"
            path = folder / f"{name}.zip"
            require(digest(path.read_bytes()) == hashes[path.name], f"kit changed for {target}")
            with ZipFile(path) as archive:
                if system == "windows":
                    payload = archive.read(name + "/Lights.exe")
                else:
                    payload = archive.read(name + "/bridge.o")
                    data = archive.read(name + "/module.kpm")
                    require(modules.setdefault(cpu, data) == data, "different CPU module")
            module = modules[cpu]
            require(payload.count(module) == 1, f"payload mismatch for {target}")
            matches = [row for row in receipts if row["target"] == target]
            require(len(matches) == 1 and matches[0]["scene"] == "passed" and
                    matches[0]["module_sha256"] == digest(module) and
                    matches[0]["spec_sha256"] == digest(source), f"receipt mismatch for {target}")
    return [modules[cpu] for cpu in CPUS]


def motion(module):
    """Connect fields 0, 1 and 2 from a common snapshot to the Lights.tick equations."""
    program = decode(module, 7)
    q = Query(7)
    t = q.term
    on, x, v, event, _, mx, my = q.names
    machine = Execution(program, q)
    fields = [machine.run(program.entry, (on, x, v, event, num(i), mx, my), "true") for i in range(3)]
    new_on, new_x, new_v = fields
    q.lines.append(f"(define-fun answer () Int {new_x})")

    def between(value, lo, hi):
        return t("and", t("<=", num(lo), value), t("<=", value, num(hi)))

    valid = t("and", between(on, 0, 1), between(event, 0, 4), between(x, 0, 160000),
              between(v, -2000000, 2000000),
              between(t("+", t("*", "201", x), t("*", "8", v)), -640, 32160640))
    target = t("ite", t("=", on, "1"), "160000", "0")
    delta = t("-", x, target)
    displacement = t("+", t("*", "933315589590", delta), t("*", "10963062814", v))
    speed = t("-", t("*", "382251948050", v), t("*", "6924869951690", delta))
    idle = t("and", t("=", on, new_on),
             t("=", new_x, t("+", target, t("quot", displacement, "1000000000000"))),
             t("=", new_v, t("quot", speed, "1000000000000")))
    action = t("and", between(new_on, 0, 1), t("=", x, new_x), t("=", v, new_v))
    relation = t("ite", t("=", event, "0"), idle, action, boolean=True)
    return q.script(t("and", *q.safety, t("=>", valid, relation))), q.names


def check_lean():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "Lights.lean").write_bytes((ROOT / "proofs/Lights.lean").read_bytes())
        lines = lean_replay.check(work, "Lights")
        for theorem in ("after_events", "settles", "stays"):
            require(f"'Lights.{theorem}' depends on axioms: [propext, Classical.choice, Quot.sound]"
                    in lines, "unexpected Lean dependencies")
        require("'Lights.sharp' does not depend on any axioms" in lines, "missing lower bound")


def check_motion(modules, report, output=None):
    for index, (row, module) in enumerate(zip(report["modules"], modules, strict=True)):
        require(row["cpu"] == CPUS[index], "unexpected module order")
        query, names = motion(module)
        solve(solver_path(), query, "motion", names)
        name = f"{index}-{row['cpu']}-motion.smt2"
        row["queries"][name] = digest(query.encode())
        if output:
            (output / name).write_text(query)


def check(output=None):
    source = (ROOT / "rune/hello/spec.kn").read_bytes()
    receipts = json.loads((ROOT / "docs/lights-replay.json").read_bytes())["results"]
    modules = kits(ROOT / "docs/downloads/lights", receipts, source)
    report = verify(source, modules, output=output)
    expected = json.loads((ROOT / "docs/proofs/Lights.json").read_bytes())
    check_motion(modules, report, output)
    for row in expected["modules"]:
        del row["linux_sha256"]
    require(report == expected, "published Lights checks differ")
    check_lean()
    if output:
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queries", type=Path, help="save the eight SMT queries in a new directory")
    args = parser.parse_args()
    report = check(args.queries)
    print("Checked six application kits and both architectures. Idle frame 37 is sufficient and sharp.")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
