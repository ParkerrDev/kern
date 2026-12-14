"""Replay the original extent index and window functions with one item per row."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def method(text, name):
    start = text.index("fn " + name + "(")
    return text[start:text.index("\n    }", start)+6]


def main(root):
    el = root / "crates/rune/src/el"
    code = (el / "virtual_list.rs").read_text()
    window = (el / "virtual_list/window.rs").read_text()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        shutil.copy(el / "virtual_list/extent_index.rs", path)
        shutil.copytree(el / "virtual_list/extent_index", path / "extent_index")
        src = path / "probe.rs"
        src.write_text(Path(__file__).with_name("oracle.rs").read_text()
                       + "\nimpl VirtualList {\n" + method(code, "max_offset")
                       + method(window, "visible_range") + method(window, "overscan") + "\n}")
        exe = path / "probe"
        subprocess.run(["rustc", "--edition=2024", "-Adead_code", src, "-o", exe], check=True)
        subprocess.run([exe], check=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
