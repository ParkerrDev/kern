"""Write the 288 measured standalone files and fresh inputs for inspection."""
import argparse
import json
from pathlib import Path

from evaluation.field.run import sha
from .cases import LANGS, TASKS, fresh, program
from .report import load


def export(dest):
    first, second = load(1), load(2)
    files = {}
    for task in TASKS:
        rows = json.dumps(fresh(task)).encode()
        if not all(sha(rows) == s["inputs"][task] for s in (first, second)):
            raise ValueError(("input drift", task))
        files[Path(task)/"cases.json"] = rows
        for lang, ext in LANGS.items():
            text = program(task, lang).encode()
            if not all(sha(text) == s["sources"][task][lang] for s in (first, second)):
                raise ValueError(("source drift", task, lang))
            files[Path(task)/lang/("main."+ext)] = text
    dest.mkdir(parents=True, exist_ok=False)
    for path, content in files.items():
        (dest/path).parent.mkdir(parents=True, exist_ok=True)
        (dest/path).write_bytes(content)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path, help="new directory")
    export(parser.parse_args().dest)
