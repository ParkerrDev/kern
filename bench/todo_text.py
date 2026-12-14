"""Count tokens with decimal and quoted captions, requiring identical stream modules."""
import argparse
import csv
from hashlib import sha256
import io
from pathlib import Path
import re
import tempfile

from forms import source
from native.stream import build
from rune.todo.app import build as app

REPORT = build.ROOT / "docs/todo-text.csv"
ENCODINGS = ("o200k_base", "cl100k_base", "p50k_base")


def variants():
    text = app.compose()
    start = text.index("list captions {")
    end = text.index("\n}", start) + 2
    quoted = text[start:end]
    decimal = re.sub(r'"([^"]+)"', lambda m: " ".join(map(str, m[1].encode())), quoted)
    if quoted == decimal or source.parse(quoted) != source.parse(decimal):
        raise ValueError("caption inputs differ")
    return {"decimal": (decimal, text[:start] + decimal + text[end:]), "quoted": (quoted, text)}


def measure():
    import tiktoken
    if tiktoken.__version__ != "0.14.0":
        raise ValueError("use tiktoken 0.14.0")
    encoders = [tiktoken.get_encoding(name) for name in ENCODINGS]
    files = variants()
    modules = {}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for cpu in build.CPUS:
            for _, program in files.values():
                path = work / "todo.kn"
                path.write_text(program)
                data, _, _ = build.module(work, path, cpu)
                if modules.setdefault(cpu, data) != data:
                    raise ValueError(f"different {cpu} code or tables")
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["spelling", "scope", "bytes", *ENCODINGS, "source_sha256",
                     *(cpu+"_sha256" for cpu in modules)])
    for spelling, pair in files.items():
        for scope, text in zip(("captions", "program"), pair, strict=True):
            data = text.encode()
            writer.writerow([spelling, scope, len(data),
                             *(len(enc.encode_ordinary(text)) for enc in encoders),
                             sha256(data).hexdigest(), *(sha256(m).hexdigest() for m in modules.values())])
    return output.getvalue().encode()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    result = measure()
    if args.check:
        if REPORT.read_bytes() != result:
            cli.error("caption counts or modules changed")
    else:
        REPORT.write_bytes(result)
    print(result.decode(), end="")
