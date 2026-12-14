"""Use Python 3.11 or later to build or export Kern sources with forms."""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from native.desktop.build import ROOT, TARGETS, build

from . import icon, solid, table
from .source import lower, read


def export(asset, output):
    value = asset.value
    if asset.kind in ("table", "query"):
        writers = {"json": table.to_json, "csv": table.to_csv, "kern": table.encode}
    elif asset.kind == "list":
        writers = {"json": lambda n: json.dumps(n, separators=(",", ":")),
                   "kern": lambda n: " ".join(map(str, n))}
    elif asset.kind == "icon":
        writers = {"svg": icon.svg, "kern": icon.encode}
    elif asset.kind == "solid":
        writers = {"obj": solid.obj, "kern": solid.encode}
    else:
        from . import path
        writers = {"gcode": path.gcode, "kern": path.encode}
    if output not in writers:
        raise ValueError(f"cannot write {asset.kind} as {output}")
    return writers[output](value)


def compile_source(args, source):
    with tempfile.TemporaryDirectory() as tmp:
        program = Path(tmp) / "program.kn"
        program.write_text(source, encoding="utf-8")
        if args.action == "build":
            if args.output.exists() and args.output.samefile(args.source):
                raise ValueError("output would overwrite the original source")
            build(program, args.spec, args.output, args.target)
            return 0
        cmd = [ROOT / "kern-cross", "--json", "check", program]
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
            parser.add_argument("format", choices=("kern", "json", "csv", "svg", "obj", "gcode"))
    args = cli.parse_args()
    try:
        assets, code = read(args.source)
        if args.action == "export":
            if args.name not in assets:
                raise ValueError(f"unknown form {args.name}")
            sys.stdout.buffer.write(export(assets[args.name], args.format).encode("utf-8"))
        elif args.action == "lower":
            sys.stdout.buffer.write(lower(assets, code).encode("utf-8"))
        else:
            return compile_source(args, lower(assets, code))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        cli.exit(1, json.dumps({"file": str(args.source), "error": str(exc)}) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
