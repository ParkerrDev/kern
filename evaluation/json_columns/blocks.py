"""Compare packed string encoders with the preceding ljson and Blood bjq."""
import json
from random import Random

from evaluation.json_columns import run, strings

BASE = "121f37e04eda045714ddefdc72e494745bfceca0"
REVISION = "e8d4db9ab68867956aa125cd044ff34d63db0306"
SOURCE_SHA = "4fd776e29aeec576d39f1ab2c4d14045eb99c77cbc8db7d46f94fdeb939bab9a"
FIELDS = {**strings.FIELDS, "dense": "text", "ranges": "text", "mixed": "text"}
JOBS = {name+"-"+op: (name, op) for name in FIELDS for op in ("uri", "html", "base64")}
JOBS.update(raw=("escaped", "raw"), csv=("access", "csv"))


def commands(key):
    calls = strings.commands(key, JOBS, FIELDS)
    calls["previous"] = ["/previous", *calls["metal"][1:]]
    return calls


def fixture(name):
    if name in strings.FIELDS:
        return strings.fixture(name)
    if name == "dense":
        return b"".join(json.dumps({"text": "&'<>"*2048+"x"*(i % 3)}).encode()+b"\n"
                        for i in range(128))
    rng = Random(708162)
    data = bytearray()
    for i in range(8192 if name == "ranges" else 256):
        if name == "ranges":
            n = (63, 64, 65, 126, 127, 128, 129, 130, 255, 256, 257)[i % 11]
            value = rng.choices("azABCZ09-_.~", k=n)
            if i % 3:
                value[rng.randrange(n)] = rng.choice("&'<>\"/% \t")
        elif name == "mixed":
            value = rng.choices("abcdXYZ0123-_.~ \t\\\"\n?&<>%/éβ京🌍", k=rng.randrange(4096, 8193))
        else:
            raise ValueError(name)
        data += json.dumps(dict(id=i, text="".join(value)), ensure_ascii=i % 2 == 0,
                           separators=(",", ":")).encode()+b"\n"
    return data


def trial(work, blood, seed, source, compiler):
    if source is None:
        source = work/"blocks.kn"
        run.restore(source, REVISION, SOURCE_SHA)
    files = dict(compiler=compiler, source=source, timer=run.ROOT/"evaluation/distance/measure.c",
                 old=work/"previous.kn")
    run.restore(files["old"], strings.REVISION, strings.SOURCE_SHA)
    files, box = run.build(work, blood, files, FIELDS, fixture)
    calls = {key: commands(key) for key in JOBS}
    return run.measure(files, box, seed, BASE, JOBS, calls, run.HERE/"blocks1.json")


if __name__ == "__main__":
    run.main(__doc__, trial, series="blocks")
