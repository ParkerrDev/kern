"""Count only round-tripped form representations, with and without the declaration."""
import argparse
import csv
import io
import json
from hashlib import sha256
from pathlib import Path

from bench import form_tables, recount
from forms import icon, path, solid, source, table

HERE = Path(__file__).resolve().parents[1]
REPORT = HERE / "docs/form-tokens.csv"
KINDS = {"table": table, "icon": icon, "solid": solid, "path": path}


def check_obj(text, mesh):
    vertices, triangles = [], []
    for line in text.splitlines():
        op, x, y, z = line.split()
        if op == "v":
            vertices.append(tuple(map(int, (x, y, z))))
        elif op == "f":
            triangles.append(tuple(int(i)-1 for i in (x, y, z)))
        else:
            raise ValueError(f"unknown mesh record {op}")
    if (tuple(vertices), tuple(triangles)) != (mesh.vertices, mesh.faces):
        raise ValueError("OBJ changed the mesh")


def samples():
    for name, formats in form_tables.samples():
        yield "table", name, formats
    for file in sorted((HERE / "forms/icons").glob("*.svg")):
        drawing = icon.from_svg(file.read_text())
        xml = icon.svg(drawing)
        if icon.from_svg(xml) != drawing:
            raise ValueError(f"{file} changed during SVG normalization")
        yield "icon", file.stem, {"Kern": icon.encode(drawing), "SVG": xml}
    for file in sorted((HERE / "forms/solids").glob("*.solid")):
        mesh = solid.parse(file.read_text())
        text = solid.obj(mesh)
        check_obj(text, mesh)
        yield "solid", file.stem, {"Kern": solid.encode(mesh), "OBJ": text}
    for file in sorted((HERE / "forms/paths").glob("*.path")):
        trace = path.parse(file.read_text())
        commands = path.gcode(trace)
        if path.from_gcode(commands) != trace:
            raise ValueError(f"{file} changed in G-code")
        yield "path", file.stem, {"Kern": path.encode(trace), "G-code": commands}


def representations():
    for kind, case, formats in samples():
        body = formats["Kern"]
        codec = KINDS[kind]
        original = codec.parse(body)
        named = f"{kind} a{{{body}}}"
        forms, rest = source.parse(named)
        if rest or forms["a"].value != original or codec.encode(original) != body:
            raise ValueError(f"{kind} {case} did not round trip")
        yield kind, case, {**formats, "Kern named": named}


def report():
    import tiktoken
    if tiktoken.__version__ != "0.14.0":
        raise ValueError("use tiktoken 0.14.0")
    module = HERE / "build/forms/node_modules/@toon-format/toon/package.json"
    if json.loads(module.read_bytes())["version"] != "4.4.0":
        raise ValueError("use the pinned TOON implementation")
    encoders = [tiktoken.get_encoding(name) for name in recount.ENCODINGS]
    result = io.StringIO()
    writer = csv.writer(result, lineterminator="\n")
    writer.writerow(["kind", "case", "format", "bytes", "sha256", *recount.ENCODINGS])
    for kind, name, options in representations():
        for label, text in options.items():
            data = text.encode()
            counts = [len(enc.encode_ordinary(text)) for enc in encoders]
            writer.writerow([kind, name, label, len(data), sha256(data).hexdigest(), *counts])
    return result.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = report()
    if args.check:
        if data != REPORT.read_text():
            parser.error("stale form measurements")
    else:
        REPORT.write_text(data)


if __name__ == "__main__":
    main()
