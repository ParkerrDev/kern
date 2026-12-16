"""Count actual emitted text, including a distinct total for the shared driver."""

import argparse
import json

from .analysis import FAMILIES, geo, typical
from .build import HERE, sha
from .cases import TASKS
from .ports import LANGS, source, kernel

FILE = HERE / "tokens.json"
ENCODINGS = ("o200k_base", "cl100k_base", "p50k_base")


def compute():
    import tiktoken

    if tiktoken.__version__ != "0.14.0":
        raise ValueError("expected tiktoken 0.14.0")
    codecs = [tiktoken.get_encoding(name) for name in ENCODINGS]

    def count(code):
        return [len(encoder.encode_ordinary(code)) for encoder in codecs]

    records = {}
    for lang, ext in LANGS.items():
        full = source(lang)
        tasks = {}
        for i, task in enumerate(TASKS):
            text = kernel(lang, task, i)
            if full.count(text) != 1:
                raise ValueError((lang, task))
            tasks[task] = count(text)
        records[lang] = dict(
            sha256=sha(full.encode()), complete=count(full), tasks=tasks
        )
    return (
        json.dumps(
            dict(version=tiktoken.__version__, encodings=ENCODINGS, records=records),
            separators=(",", ":"),
        )
        + "\n"
    )


def extend(table):
    data = json.loads(FILE.read_text())
    if tuple(data["encodings"]) != ENCODINGS or set(data["records"]) != set(LANGS):
        raise ValueError("unexpected token data")
    for lang in table["overall"]:
        record = data["records"][lang]
        if sha(source(lang).encode()) != record["sha256"] or set(
            record["tasks"]
        ) != set(TASKS):
            raise ValueError("token sources changed")
        for task, values in record["tasks"].items():
            if len(values) != len(ENCODINGS) or not all(
                type(n) is int and n > 0 for n in values
            ):
                raise ValueError((task, lang))
            table["tasks"][task][lang].extend(values)
        for i in range(len(ENCODINGS)):
            typical_cost = []
            for family, members in FAMILIES.items():
                cost = geo(record["tasks"][task][i] for task in members)
                table["families"][family][lang].append(cost)
                typical_cost.append(cost)
            table["overall"][lang].append(typical(typical_cost))
    table["complete"] = {
        lang: data["records"][lang]["complete"] for lang in table["overall"]
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--check", action="store_true")
    if cli.parse_args().check:
        if FILE.read_text() != compute():
            raise SystemExit("stale matched source counts")
    else:
        FILE.write_text(compute())
