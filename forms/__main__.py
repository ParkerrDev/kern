"""Use Python 3.11 or later to build or export Metal Lang sources with forms."""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from native.desktop.build import ROOT, TARGETS, build

from . import icon, query, solid, storage, table
from .source import Asset, lower, read

TABLE_FORMATS = {"json": table.to_json, "csv": table.to_csv, "metallang": table.encode, "ktb": storage.encode}


def format_name(value):
    """Accept the original source format in existing export and query scripts."""
    return "metallang" if value in ("kern", "slop") else value


def export(asset, output):
    output = format_name(output)
    value = asset.value
    if asset.kind in ("table", "query"):
        writers = TABLE_FORMATS
    elif asset.kind == "list":
        writers = {"json": lambda n: json.dumps(n, separators=(",", ":")),
                   "metallang": lambda n: " ".join(map(str, n))}
    elif asset.kind == "icon":
        writers = {"svg": icon.svg, "metallang": icon.encode}
    elif asset.kind == "solid":
        writers = {"obj": solid.obj, "metallang": solid.encode}
    else:
        from . import path
        writers = {"gcode": path.gcode, "metallang": path.encode}
    if output not in writers:
        raise ValueError(f"cannot write {asset.kind} as {output}")
    result = writers[output](value)
    return result if isinstance(result, bytes) else result.encode("utf-8")


def stored_file(args):
    with args.source.open("rb") as stream:
        data = stream.read(storage.MAX_FILE + 1)
    if args.action == "recover":
        from .recovery import recover_to
        bit = recover_to(data, args.sha256, args.output)
        print(json.dumps({"output": str(args.output), "corrected_bit": bit}))
        return
    result = query.evaluate_stored(args.expression, data)
    sys.stdout.buffer.write(export(Asset("query", result), args.format))


def compile_source(args, source):
    with tempfile.TemporaryDirectory() as tmp:
        program = Path(tmp) / "program.kn"
        program.write_text(source, encoding="utf-8")
        if args.action == "build":
            if args.output.exists() and args.output.samefile(args.source):
                raise ValueError("output would overwrite the original source")
            build(program, args.spec, args.output, args.target)
            return 0
        cmd = [ROOT / "metallang-cross", "--json", "check", program]
        if args.spec:
            cmd.extend(["--spec", args.spec])
        return subprocess.run(cmd, timeout=60, check=False).returncode


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_subparsers(required=True, dest="action")
    for command in ("check", "build", "lower", "export"):
        parser = actions.add_parser(command)
        parser.add_argument("source", type=Path)
        if command in ("build", "check"):
            parser.add_argument("--spec", type=Path, required=command == "build")
        if command == "build":
            parser.add_argument("--target", choices=sorted(TARGETS), required=True)
            parser.add_argument("-o", type=Path, dest="output", required=True)
        if command == "export":
            parser.add_argument("name")
            parser.add_argument("format", type=format_name, choices=(*TABLE_FORMATS, "svg", "obj", "gcode"))
    parser = actions.add_parser("import-obj", help="check an integer extrusion and recover its solid body")
    parser.add_argument("source", type=Path)
    parser.add_argument("--format", type=format_name, choices=("metallang", "json"), default="metallang")
    parser.add_argument("--certificate", type=Path, help="verify canonical face indices and write a new Lean file")
    parser = actions.add_parser("query", help="query a stored KTB1 table named data")
    parser.add_argument("source", type=Path)
    parser.add_argument("expression", nargs="?", default="data *")
    parser.add_argument("--format", type=format_name, choices=TABLE_FORMATS, default="metallang")
    parser = actions.add_parser("recover", help="recover one flipped bit in a KTB1 file")
    parser.add_argument("source", type=Path)
    parser.add_argument("--sha256", required=True, help="trusted digest of the original file")
    parser.add_argument("-o", dest="output", type=Path, required=True, help="new copy")
    args = cli.parse_args()
    try:
        if args.action == "import-obj":
            from .mesh import MAX_BYTES
            with args.source.open("rb") as stream:
                text = stream.read(MAX_BYTES+1).decode("ascii")
            shape = solid.from_obj(text)
            if args.certificate:
                from .mesh_proof import certify
                certify(text, shape, args.certificate)
            body = solid.encode(shape)
            if args.format == "metallang":
                print(body)
            else:
                whole, half = divmod(shape.area2*shape.height, 2)
                print(json.dumps(dict(solid=body, area2=shape.area2, height=shape.height,
                                      volume_whole=whole, volume_half=half)))
            return 0
        if args.action in ("query", "recover"):
            return stored_file(args)
        assets, code = read(args.source)
        if args.action == "export":
            if args.name not in assets:
                raise ValueError(f"unknown form {args.name}")
            sys.stdout.buffer.write(export(assets[args.name], args.format))
        elif args.action == "lower":
            sys.stdout.buffer.write(lower(assets, code).encode("utf-8"))
        else:
            return compile_source(args, lower(assets, code))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        cli.exit(1, json.dumps({"file": str(args.source), "error": str(exc)}) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
