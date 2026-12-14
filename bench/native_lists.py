"""Build the same verified panel with frame arrays, lists and geometry."""
import argparse
import csv
import io
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path

from bench.recount import ENCODINGS
from forms import source

ROOT = Path(__file__).resolve().parents[1]
PANEL = ROOT / "forms/examples/panel.kn"
SPEC = PANEL.with_suffix(".spec.kn")
REPORT = ROOT / "docs/native-lists.csv"


def historical_panel(text):
    # These four measurements were added after this comparison. The
    # panel never calls them. Keep both earlier translations byte-exact.
    extra = ("fn panel_area2()", "fn panel_height()", "fn panel_volume_whole()", "fn panel_volume_half()")
    return "".join(line for line in text.splitlines(keepends=True) if not line.startswith(extra))


def arrays(assets, code):
    """Replay the initial array expansion from a705137 for this example."""
    declarations = []
    for name, asset in assets.items():
        if asset.kind == "list":
            declarations.append(f"fn {name}_count() = {len(asset.value)}\n")
        for suffix, value in source._fields(asset):
            fn = name + ("_" + suffix if suffix else "")
            if type(value) is int:
                declarations.append(f"fn {fn}() = {value}\n")
            else:
                cells = ",".join(map(str, value))
                declarations.append(f"fn {fn}(i) req 0<=i<{len(value)} = {{ let a=[{cells}]; a[i] }}\n")
    return historical_panel("".join(declarations)) + code


def build(folder, text, cpu):
    program, image = folder / "input.kn", folder / "panel"
    program.write_text(text)
    subprocess.run([ROOT / "kern-cross", "build", program, "--target", cpu,
                    "--spec", SPEC, "-o", image], check=True, timeout=20)
    subprocess.run([ROOT / "kern", "audit", image], check=True, capture_output=True, timeout=5)
    prefix = [] if cpu == "x86_64" else ["qemu-aarch64-static"]
    for i, expected in [(-(1 << 63), -1), (-1, -1), (0, 80), (1, 120), (2, 140),
                        (3, -1), ((1 << 63)-1, -1)]:
        result = subprocess.check_output([*prefix, image, str(i)], timeout=5)
        if result != f"{expected}\n".encode():
            raise ValueError(f"{cpu} panel({i}) returned {result!r}")
    return image.read_bytes()


def lists(assets, code):
    return historical_panel(source.lower(assets, code, native_geometry=False))


def measure():
    import tiktoken

    if tiktoken.__version__ != "0.14.0":
        raise ValueError("Use tiktoken 0.14.0")
    data = io.StringIO()
    writer = csv.writer(data, lineterminator="\n")
    writer.writerow(["cpu", "representation", "source_bytes", *ENCODINGS, "elf_bytes",
                     "source_sha256", "spec_sha256", "elf_sha256"])
    spec = sha256(SPEC.read_bytes()).hexdigest()
    inputs = source.read(PANEL)
    with tempfile.TemporaryDirectory() as directory:
        for kind, fn in (("frame arrays", arrays), ("native lists", lists), ("native geometry", source.lower)):
            text = fn(*inputs)
            size = len(text.encode())
            tokens = [len(tiktoken.get_encoding(e).encode(text)) for e in ENCODINGS]
            for cpu in ("x86_64", "aarch64"):
                image = build(Path(directory), text, cpu)
                writer.writerow([cpu, kind, size, *tokens, len(image), sha256(text.encode()).hexdigest(),
                                 spec, sha256(image).hexdigest()])
    return data.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = measure()
    if args.check:
        if REPORT.read_text() != result:
            raise SystemExit("Rebuild and review docs/native-lists.csv")
    else:
        REPORT.write_text(result)
    print(result, end="")
