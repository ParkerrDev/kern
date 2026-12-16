"""Replay string exports and compare ljson and Blood bjq on identical input."""
import json

from evaluation.json_columns import run as columns

BASE = "964cba691d36a5f0bda64e1c7a6b04d9682d7f76"
REVISION = "f5e7054ea7b097772ca3c8447f517d569c5aa7da"
SOURCE_SHA = "9ef44ec3899ed1da41ac5ad0b21b4ec82e8f1b71f2eccc43752b0b1388d069ff"
FIELDS = {"access": "path", "escaped": "name", "markup": "text", "blocks": "text"}
JOBS = {name+"-"+op: (name, op) for name in FIELDS for op in ("uri", "html", "base64")}
JOBS.update(raw=("escaped", "raw"), csv=("access", "csv"))


def commands(key, jobs=JOBS, fields=FIELDS):
    name, op = jobs[key]
    if op in ("raw", "csv"):
        calls = columns.commands("raw" if op == "raw" else "access-csv")
        calls["previous"] = ["/previous", *calls["metal"][1:]]
        return calls
    path = fields[name]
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
    if source is None:
        source = work/"strings.kn"
        columns.restore(source, REVISION, SOURCE_SHA)
    files = dict(compiler=compiler, source=source, timer=columns.ROOT/"evaluation/distance/measure.c",
                 old=work/"previous.kn")
    columns.restore(files["old"], columns.COLUMNS, columns.COLUMNS_SHA)
    files, box = columns.build(work, blood, files, FIELDS, fixture)
    calls = {key: commands(key) for key in JOBS}
    return columns.measure(files, box, seed, BASE, JOBS, calls, columns.HERE/"strings1.json")


if __name__ == "__main__":
    columns.main(__doc__, trial, series="strings")
