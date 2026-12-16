"""Compare JSON escape decoding with the packed writer and Blood bjq."""
import json

from evaluation.json_columns import blocks, run, strings

BASE = "f336e50c8e34ec5fea4a85aa5b7b7e28945f7062"
TEXT = {"simple": '\n\t\\\r"', "escapes": "🎼α☀青é"}
FIELDS = {**blocks.FIELDS, **dict.fromkeys(TEXT, "text")}
JOBS = dict(blocks.JOBS)
JOBS.update({name+"-"+op: (name, op) for name in TEXT for op in ("uri", "html", "base64")})


def commands(key):
    calls = strings.commands(key, JOBS, FIELDS)
    calls["previous"] = ["/previous", *calls["metal"][1:]]
    return calls


def fixture(name):
    if name not in TEXT:
        return blocks.fixture(name)
    return (json.dumps({"text": TEXT[name]*1024}).encode()+b"\n")*128


def trial(work, blood, seed, source, compiler, series="decode"):
    if source is None:
        source = run.ROOT/"utilities/ljson.kn"
    files = dict(compiler=compiler, source=source, timer=run.ROOT/"evaluation/distance/measure.c",
                 old=work/"previous.kn")
    run.restore(files["old"], blocks.REVISION, blocks.SOURCE_SHA)
    files, box = run.build(work, blood, files, FIELDS, fixture)
    calls = {key: commands(key) for key in JOBS}
    return run.measure(files, box, seed, BASE, JOBS, calls, run.HERE/f"{series}1.json")


if __name__ == "__main__":
    run.main(__doc__, trial, series="decode")
