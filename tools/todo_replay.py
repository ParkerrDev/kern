"""Check Todo interactions on both native modules from all six application kits."""
import argparse
import json
from pathlib import Path
import tempfile

from . import lean_replay
from .desktop_kits import kits
from .module_replay import require
from .program_replay import verify

ROOT = Path(__file__).resolve().parents[1]
TODO = ROOT / "rune/todo"
KIT_HASH = "93c9bf6f1f5992a3289d906b8b2e006ee6c738210e035280d891dfe2e349404b"


def check_focus():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        lean_replay.prepare(work, ["Todo", "ByteCopy"])
        (work / "TodoFocus.lean").write_bytes((ROOT / "proofs/TodoFocus.lean").read_bytes())
        lines = lean_replay.check(work, "TodoFocus")
        for name in ("exact_period", "reachable", "stale_key"):
            require(f"'Kern.Todo.{name}' depends on axioms: [propext, Quot.sound]" in lines,
                    "missing theorem or unexpected axioms")
        rows = (ROOT / "proofs/TodoRows.lean").read_text()
        lean_replay.verify(work, rows, ["Kern.Todo." + name for name in
                                      ("shift_bytes", "shift_stored", "remove_rows")])


def references(rule):
    receipts = json.loads((ROOT / "docs/todo-replay.json").read_bytes())["results"]
    return kits(ROOT / "docs/downloads/todo", receipts, rule, "todo", KIT_HASH,
                (TODO / "view.kn").read_bytes())


def check_native(output=None):
    rule = (TODO / "spec.kn").read_bytes()
    laws = (TODO / "interaction.laws.kn").read_bytes()
    modules = references(rule)
    report = verify(rule, modules, laws=laws, output=output)
    expected = json.loads((ROOT / "docs/proofs/Todo.json").read_bytes())
    require(report == expected, "published Todo checks differ")
    return report, modules


def check(output=None):
    check_focus()
    report, _ = check_native(output)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queries", type=Path, help="save twenty SMT queries in a new directory")
    args = parser.parse_args()
    report = check(args.queries)
    print("Checked six Todo kits, both CPUs, five interaction laws and six Lean theorems.")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
