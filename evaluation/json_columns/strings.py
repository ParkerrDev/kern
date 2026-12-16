"""Replay string exports and compare ljson and Blood bjq on identical input."""
import json

from evaluation.json_columns import run as columns

BASE = "964cba691d36a5f0bda64e1c7a6b04d9682d7f76"
FIELDS = {"access": "path", "escaped": "name", "markup": "text", "blocks": "text"}
JOBS = {name+"-"+op: (name, op) for name in FIELDS for op in ("uri", "html", "base64")}
JOBS.update(raw=("escaped", "raw"), csv=("access", "csv"))


def commands(key):
    name, op = JOBS[key]
    if op in ("raw", "csv"):
        calls = columns.commands("raw" if op == "raw" else "access-csv")
        calls["previous"] = ["/previous", *calls["metal"][1:]]
        return calls
    path = FIELDS[name]
    return dict(metal=["/metal", op, path], blood=["/blood", "-r", f".{path} | @{op}"])


def fixture(name):
    if name in ("access", "escaped"):
        return columns.fixture(name)
    data = bytearray()
    for i in range(32768 if name == "markup" else 256):
        if name == "markup":
            text = f'<a href="/search?q={i}&lang=fr">L\'été & 東京</a>'
        elif name == "blocks":
            text = "abc-XYZ.9_~ /+%?"*512 + "x"*(i % 3)
        else:
            raise ValueError(name)
        data += json.dumps(dict(id=i, text=text), ensure_ascii=i % 2 == 0,
                           separators=(",", ":")).encode()+b"\n"
    return data


def trial(work, blood, seed, source, compiler):
    files = dict(compiler=compiler, source=source, timer=columns.ROOT/"evaluation/distance/measure.c",
                 old=work/"previous.kn")
    columns.restore(files["old"], columns.COLUMNS, columns.COLUMNS_SHA)
    files, box = columns.build(work, blood, files, FIELDS, fixture)
    calls = {key: commands(key) for key in JOBS}
    return columns.measure(files, box, seed, BASE, JOBS, calls, columns.HERE/"strings1.json")


if __name__ == "__main__":
    columns.main(__doc__, trial, strings=True)
