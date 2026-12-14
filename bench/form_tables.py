"""Lossless table inputs for the forms token pilot.

CSV gets the column types for free. Only integer columns allow null, encoded
as an empty field. Text columns keep empty strings and numeric-looking text.
Numbers fit JavaScript's safe integer range for the TOON reference codec.
JSON rows stores the header once as the first array. LF separates records.
"""
import csv
import io
import json
import subprocess
from pathlib import Path

from forms.table import Table, encode, parse, to_json

TOOLS = Path(__file__).resolve().parents[1] / "build/forms"
TOON = """
import {readFileSync} from "node:fs";
import {encode, decode} from "@toon-format/toon";
const cases = JSON.parse(readFileSync(0, "utf8"));
process.stdout.write(JSON.stringify(cases.map(rows => {
  const text = encode(rows);
  return [text, decode(text)];
})));
"""


def datasets():
    yield "single", Table(("x",), ((42,),))
    yield "prices", Table(("item", "cents"), (("apple", 45), ("pear", 61), ("lime", 32)))
    yield "indices", Table(("index",), tuple((i,) for i in range(100)))
    yield "wide", Table(tuple(f"channel_{i}" for i in range(32)),
                        tuple(tuple(32*r + i for i in range(32)) for r in range(4)))
    yield "dense", Table(("a", "b", "c", "d", "e", "f", "g", "h"),
                         tuple(tuple((i*29 + j*17) % 101 - 50 for j in range(8)) for i in range(64)))
    yield "missing", Table(("t", "pressure", "temp"),
                           tuple((i, None if i % 3 else 993+i, i-8 if i % 2 else None)
                                 for i in range(24)))
    yield "limits", Table(("offset", "code"),
                          tuple((n, str(n)) for n in (-(2**53-1), -1, 0, 1, 2**53-1)))
    yield "unicode", Table(("city", "unit"), (("Zürich", "°C"), ("東京", "円"),
                                               ("القاهرة", "جنيه"), ("Bogotá", "☀️")))
    yield "quoting", Table(("id", "note"),
                           ((1, 'say "yes"'), (2, "one,two"), (3, "two\nlines"),
                            (4, " padded "), (5, "a\\b"), (6, "a\tb")))
    yield "text", Table(("label",), tuple((s,) for s in
                        ("", "null", "true", "25", "007", "^", "~", "-1", "1e6", "a:b")))
    sales = tuple((region, "USD", qty) for qty in range(16) for region in ("north", "south"))
    columns = ("region", "currency", "quantity")
    yield "grouped", Table(columns, tuple(sorted(sales)))
    yield "alternating", Table(columns, sales)


def _json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _toon(records):
    package = TOOLS / "node_modules/@toon-format/toon/package.json"
    if json.loads(package.read_bytes())["version"] != "4.4.0":
        raise ValueError("Expected @toon-format/toon 4.4.0")
    data = subprocess.check_output(
        ["node", "--input-type=module", "-e", TOON], cwd=TOOLS,
        input=_json(records).encode("utf-8"), timeout=15,
    )
    return json.loads(data)


def _csv(table):
    if any(kind == "TEXT" and cell is None for row in table.rows
           for kind, cell in zip(table.types, row, strict=True)):
        raise ValueError("CSV cannot distinguish null text from an empty string")
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(table.columns)
    writer.writerows(table.rows)
    return stream.getvalue().removesuffix("\n")


def _read_csv(text, types):
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    columns = tuple(next(reader))

    def field(value, kind):
        if kind == "TEXT":
            return value
        return int(value) if value else None

    return Table(columns, tuple(tuple(field(v, t) for v, t in zip(row, types, strict=True))
                                for row in reader))


def _records(rows):
    columns = tuple(rows[0])
    if any(tuple(row) != columns for row in rows):
        raise ValueError("records changed column names or order")
    return Table(columns, tuple(tuple(row.values()) for row in rows))


def samples(inputs=None):
    """Yield one complete set of encodings only after every reader agrees."""
    cases = list(datasets() if inputs is None else inputs)
    records = [to_json(table) for _, table in cases]
    toon = _toon([json.loads(text) for text in records])
    for (name, table), text, (body, decoded) in zip(cases, records, toon, strict=True):
        formats = {
            "Kern": encode(table), "CSV": _csv(table), "JSON": text,
            "JSON rows": _json([table.columns, *table.rows]),
            "JSONL": "\n".join(map(_json, json.loads(text))), "TOON": body,
        }
        header, *rows = json.loads(formats["JSON rows"])
        readers = {
            "Kern": parse(formats["Kern"]), "CSV": _read_csv(formats["CSV"], table.types),
            "JSON": _records(json.loads(text)), "JSON rows": Table(tuple(header), tuple(map(tuple, rows))),
            "JSONL": _records([json.loads(line) for line in formats["JSONL"].split("\n")]),
            "TOON": _records(decoded),
        }
        for label, result in readers.items():
            if result != table:
                raise ValueError(f"{name} changed after a {label} round trip")
        yield name, formats
