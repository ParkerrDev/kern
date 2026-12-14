"""Check Todo interactions on both native modules from all six application kits."""
import argparse
import json
from pathlib import Path
import tempfile

from . import lean_replay, stream_replay
from .desktop_kits import kits
from .module_replay import require
from .program_replay import verify

ROOT = Path(__file__).resolve().parents[1]
TODO = ROOT / "rune/todo"
KIT_HASH = "93c9bf6f1f5992a3289d906b8b2e006ee6c738210e035280d891dfe2e349404b"


def check_lean():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        stream_replay.check_lean(work)
        lean_replay.prepare(work, ["Todo", "ByteCopy", "TodoRows"])
        for name in ("TodoFocus", "TodoNative", "TodoClock", "TodoStream", "TodoCanvas"):
            path = f"{name}.lean"
            (work / path).write_bytes((ROOT / "proofs" / path).read_bytes())
        choice = ("block_move", "native_shift", "shift_bytes", "shift_stored", "remove_rows",
                  "capture_key", "following_row", "Clock.elapsed_bounds", "Clock.bounded_motion",
                  "Stream.output_bounds", "Canvas.decimal", "Canvas.suffix", "Canvas.text_bounds",
                  "Canvas.lane", "Canvas.visible", "Canvas.frame_bound")
        standard = ("exact_period", "reachable", "stale_key", "copy_direction",
                    "append_stored", "toggle_stored", "unique_release", "retired_release",
                    "Clock.split_interval", "Stream.complete_prefix", "Canvas.place_bound",
                    "Canvas.pack", "Canvas.outside", "Canvas.unique_focus", "Canvas.list_bound")
        basic = ("Clock.advance_add", "Stream.prefix_append", "Stream.first_failure")
        lines = [line for module in ("TodoFocus", "TodoRows", "TodoNative", "TodoClock", "TodoStream", "TodoCanvas")
                 for line in lean_replay.check(work, module)]
        for theorem in (*standard, *choice, *basic):
            axioms = "propext, Classical.choice, Quot.sound" if theorem in choice else "propext, Quot.sound"
            if theorem in basic:
                axioms = "propext"
            require(f"'Kern.Todo.{theorem}' depends on axioms: [{axioms}]" in lines,
                    f"missing theorem or unexpected axioms for {theorem}")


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
    check_lean()
    report, _ = check_native(output)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queries", type=Path, help="save twenty SMT queries in a new directory")
    args = parser.parse_args()
    report = check(args.queries)
    print("Checked six Todo kits, both CPUs, five interaction laws and fifty-nine Lean theorems.")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
