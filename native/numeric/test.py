"""Exercise native code, rejected input and failure recovery."""
import ctypes as c
import math
from pathlib import Path
import struct
import subprocess
import tempfile

from build import build, lower

root = Path(__file__).resolve().parent
wave = (root/"wave.kn").read_text()
comments = '''# sin(0.4)
"cos(3.0)"
'''
assert lower(comments) == comments
try:
    lower("let x=1.2e999;")
except ValueError:
    pass
else:
    raise AssertionError("infinite constant accepted")

def exercise(source, work):
    module = Path(work)/"wave.ksm"
    build(root.parents[1]/"kern", source, module)
    storage, entry = struct.unpack_from("<II", module.read_bytes(), 8)
    lib = Path(work)/"wave.so"
    subprocess.run(["cc", "-fPIC", "-shared", "-O2", "-Wall", "-Werror",
                    f"-DNUMERIC_STORAGE={storage}", f"-DNUMERIC_ENTRY={entry}",
                    f'-DNUMERIC_MODULE="{module}"', root/"bridge.S", root/"host.c",
                    "-lm", "-o", lib], check=True)
    run = c.CDLL(str(lib)).numeric_run
    run.argtypes = (c.c_void_p,c.c_size_t,c.c_void_p,c.c_size_t)
    x, y = c.c_double(), c.c_double()
    assert not run(None, 8, c.byref(y), 8)
    assert not run(c.byref(x), 8, None, 8)
    assert not run(c.byref(x), 8, None, 0)
    for n, size in [(7,8),(8,7),(8,9)]:
        assert not run(c.byref(x), n, c.byref(y), size)
    for v in [-1e6, -0.0, 0.01, 50, 1e14]:
        x.value = v
        assert run(c.byref(x), 8, c.byref(y), 8)
        assert y.value == math.sin(v)+0.125


for text in (wave, wave.replace("data[8]", "data[1048576]"), " ".join(wave.split())):
    with tempfile.TemporaryDirectory() as work:
        exercise(text, work)

with tempfile.TemporaryDirectory() as work:
    try:
        build(root.parents[1]/"kern", (root/"wave.kn").read_text().replace("sin(x)", "sin(f32(x))"),
              Path(work)/"bad.ksm")
    except subprocess.CalledProcessError:
        assert not (Path(work)/"bad.ksm").exists()
    else:
        raise AssertionError("wrong precision accepted")
