"""Compile Rune's offset and reveal functions against synthetic shaped geometry."""
from pathlib import Path
import subprocess
import sys
import tempfile


def function(source, name):
    start = source.index("fn " + name + "(")
    return source[start:source.index("\n}", start)+2]


def main(root):
    runtime = root / "crates/rune/src/runtime"
    layout = (runtime / "commit/text_layout.rs").read_text()
    paint = (runtime / "paint/helpers.rs").read_text()
    edge = (runtime / "scroll/edge.rs").read_text()
    with tempfile.TemporaryDirectory() as folder:
        src = Path(folder) / "probe.rs"
        text = Path(__file__).with_name("oracle.rs").read_text()
        (src.parent / "center.rs").write_text("pub(crate) " + function(paint, "caret_center_offset_px"))
        src.write_text(text
                       + function(layout, "single_line_scroll")
                       + function(layout, "single_line_offset")
                       + function(edge, "reveal"))
        exe = src.with_suffix("")
        subprocess.run(["rustc", "--edition=2024", src, "-o", exe], check=True)
        subprocess.run([exe], check=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
