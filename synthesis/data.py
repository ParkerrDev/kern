"""Kern data declarations. The compiler parses and evaluates all element values."""

from pathlib import Path
import re
import subprocess
import tempfile

KERN = Path(__file__).resolve().parent.parent / "kern"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path, limit=1 << 20):
    with path.open("rb") as f:
        data = f.read(limit + 1)
    require(len(data) <= limit, f"{path} exceeds {limit} bytes")
    return data


def run(*args, data=b"", timeout=60):
    result = subprocess.run(args, input=data, capture_output=True, timeout=timeout)
    if result.returncode:
        error = result.stderr.decode(errors="replace").strip()
        raise ValueError(error or f"{Path(args[0]).name} exited {result.returncode}")
    return result.stdout


def words(values):
    return " ".join(map(str, values))


def vector(name, values):
    return f"list {name} {{ {words(values)} }}\n"


def table(name, columns, rows):
    body = "\n".join("  " + words(row) for row in rows)
    return f"table {name} {{\n  {words(columns)}\n{body}\n}}\n"


def record(name, fields):
    return table(name, fields, [fields.values()])


def chunks(name, columns, rows):
    return "".join(table(name if i == 0 else f"{name}_{i//256}", columns, rows[i:i+256])
                   for i in range(0, len(rows), 256))


def materialize(source, body, pure=False):
    # Only the fixed data reader receives I/O authority. Reject tasks, raw
    # instructions and invalid proofs in a computed source before appending it.
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "data.kn"
        exe = Path(tmp) / "reader"
        if pure:
            path.write_text(source)
            run(KERN, "check", path)
        path.write_text(source + "\ntask {\nproc main() {\n" + body + "\nreturn 0;\n}\n}\n")
        run(KERN, "build", path, "--io", "-o", exe)
        return [tuple(map(int, line.split())) for line in run(exe).splitlines()]


# Discover names and header order only. Accept no expressions or executable
# declarations in a data file. The compiler checks shape, values and carets.
DECL = re.compile(r"\s*(list|table)\s+([a-z][a-z0-9_]*)\s*\{([^{}]*)\}")
COLUMN = re.compile("[a-z][a-z0-9_]{0,63}")


def load(data):
    text = re.sub(r"(?:#|//)[^\n]*", "", data.decode("ascii")).strip()
    schema, body = {}, ["var itemIndex=0;"]
    pos = 0
    while pos < len(text):
        match = DECL.match(text, pos)
        require(match and len(schema) < 512, "expected Kern list or table declarations")
        kind, name, contents = match.groups()
        require(name not in schema, f"duplicate declaration {name}")
        columns = ()
        if kind == "table":
            heading, _, contents = contents.strip().partition("\n")
            columns = tuple(heading.split())
            require(1 <= len(columns) <= 64 and all(COLUMN.fullmatch(c) for c in columns),
                    "invalid table header")
        require(re.fullmatch(r"[\s0-9^-]+", contents), "expected integer data")
        schema[name] = columns
        # The task variable has a capital letter, outside the accepted data names.
        sources = [f"{name}_{c}" for c in columns] if columns else [name]
        body.append(f"number(1,len({name})); byte(1,10);")
        body.append(f"itemIndex=0; while itemIndex<len({name}) {{")
        for col in sources:
            body.append(f"number(1,{col}[itemIndex]); byte(1,32);")
        body.append("byte(1,10); itemIndex=itemIndex+1; }")
        pos = match.end()
    require(schema, "empty data file")
    rows = materialize(text, "\n".join(body))
    result = {}
    pos = 0
    for name, columns in schema.items():
        require(pos < len(rows) and len(rows[pos]) == 1, "missing declaration length")
        n, = rows[pos]
        block = rows[pos+1:pos+n+1]
        require(len(block) == n and all(len(r) == (len(columns) or 1) for r in block),
                "invalid data dimensions")
        result[name] = [dict(zip(columns, row)) for row in block] if columns else tuple(r[0] for r in block)
        pos += n+1
    require(pos == len(rows), "trailing data")
    return result


def single(data, key):
    rows = data[key]
    require(isinstance(rows, list) and len(rows) == 1, f"expected one row in {key}")
    return rows[0]


def samples(data):
    if re.search(rb"\bfn\s+sample\s*\(", re.sub(rb"(?:#|//)[^\n]*", b"", data)):
        return materialize(data.decode("ascii"), """
    let n=sampleCount();
    let w=inputCount();
    if n<1 || n>4096 || w<1 || w>8 { fail("synth: invalid sample shape"); }
    var i=0;
    while i<n {
      var j=0;
      while j<=w { number(1,sample(i,j)); byte(1,32); j=j+1; }
      byte(1,10);
      i=i+1;
    }""", pure=True)
    blocks = load(data)
    rows, names = [], None
    for block in blocks.values():
        require(isinstance(block, list), "expected a Kern table of examples")
        for row in block:
            names = names or tuple(row)
            require(tuple(row) == names, "inconsistent example columns")
            rows.append(tuple(row.values()))
    return rows
