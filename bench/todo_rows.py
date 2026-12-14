"""Compare whole Todo sources and native payloads on a fixed sequence of front deletions."""
import argparse
import csv
from hashlib import sha256
import io
from pathlib import Path
import struct
import subprocess
import tempfile

from .todo_text import ENCODINGS, app, build

REPORT = build.ROOT / "docs/todo-rows.csv"
MOVE = "    copyrows(rows,i,rows,i+1,n-i);"
LOOP = """    var j=i;
    while j<n {
      rows[j].id=rows[j+1].id;
      rows[j].checked=rows[j+1].checked;
      rows[j].born=rows[j+1].born;
      j=j+1;
    }"""
ROWS, DELETIONS = 8192, 1024


def workload():
    event = struct.Struct("<4i").pack
    # Start with three rows. Activate Add once and keep focus on Add.
    data = event(0, 0, 0, 0) + event(9, 6, 0, 0) + event(6, 0, 0, 0) * (ROWS - 4)
    return data + event(9, 1, 0, 0) * DELETIONS + event(11, 0, 0, 0)


def replay(work, source, cpu, events, expected):
    data, _, _ = build.module(work, source, cpu)
    exe = work / cpu
    build.build(source, exe, cpu + "-linux", input_limit=len(events), output_limit=4 << 20)
    if exe.read_bytes().count(data) != 1:
        raise ValueError("measured payload differs from executable")
    launch = [] if cpu == "x86_64" else ["qemu-aarch64-static"]
    reply = subprocess.run([*launch, exe], check=True, input=events, stdout=subprocess.PIPE,
                           timeout=60).stdout
    if not reply.endswith(expected):
        raise ValueError("unexpected rows after front deletions")
    return data, reply


def measure():
    import tiktoken
    if tiktoken.__version__ != "0.14.0":
        raise ValueError("use tiktoken 0.14.0")
    encoders = [tiktoken.get_encoding(name) for name in ENCODINGS]
    text = app.compose()
    if text.count(MOVE) != 1:
        raise ValueError("missing or ambiguous row move")
    events = workload()
    expected = b"".join(struct.pack("<IIq", i, 0, 0) for i in range(DELETIONS, ROWS))
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["version", "cpu", "source_bytes", *ENCODINGS, "module_bytes", "reply_bytes",
                     "source_sha256", "module_sha256", "requests_sha256", "reply_sha256"])
    first = None
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        source = work / "todo.kn"
        for version, code in [("loop", text.replace(MOVE, LOOP)), ("copyrows", text)]:
            source.write_text(code)
            tokens = [len(enc.encode_ordinary(code)) for enc in encoders]
            for cpu in build.CPUS:
                module, reply = replay(work, source, cpu, events, expected)
                if first is not None and first != reply:
                    raise ValueError("Todo replies differ")
                first = reply
                writer.writerow([version, cpu, len(code.encode()), *tokens, len(module), len(reply),
                                 *(sha256(b).hexdigest() for b in (code.encode(), module, events, reply))])
    return output.getvalue().encode()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    result = cli.parse_args()
    data = measure()
    if result.check:
        if REPORT.read_bytes() != data:
            cli.error("Todo row comparison changed")
    else:
        REPORT.write_bytes(data)
    print(data.decode(), end="")
