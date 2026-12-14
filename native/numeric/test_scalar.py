"""Compare the same numeric procedure through a checked stream and direct calls."""
import ctypes as c
import math
from pathlib import Path
import random
import struct
import subprocess
import tempfile

from build import build
from scalar import Scalar, compile_header, exp_kernel

root = Path(__file__).resolve().parent
compiler = root.parents[1]/"kern"
source = root/"decay.kn"
wave = source.read_text()
for bad in ("while t>0.0 { return 1; }", "emitValue(32,x);", "let i=9+1;",
            "if 0.0<t<1.0 { return 1; }"):
    try:
        Scalar(wave.replace("let a=", bad + " let a="))
    except ValueError:
        pass
    else:
        raise AssertionError(bad)

try:
    exp_kernel(-1)
except ValueError:
    pass
else:
    raise AssertionError("negative radius")

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    module = tmp/"decay.ksm"
    build(compiler, Scalar(wave).task(), module)
    storage, entry = struct.unpack_from("<II", module.read_bytes(), 8)
    cpp = tmp/"direct.cpp"
    cpp.write_text('''#include "direct.hpp"
extern "C" int direct(double x, double t, double *out) {
    double result[2]{};
    int status = kern_scalar::decay(x,t,result);
    if (!status) { out[0]=result[0]; out[1]=result[1]; }
    return status;
}
''')
    subprocess.run(["cc", "-fPIC", "-c", "-O2", "-Wall", "-Werror",
                    f"-DNUMERIC_STORAGE={storage}", f"-DNUMERIC_ENTRY={entry}",
                    f'-DNUMERIC_MODULE="{module}"', root/"bridge.S", root/"host.c"],
                   cwd=tmp, check=True)
    rng = random.Random(611)
    for radius in (0, 96):
        compile_header(compiler, [source], tmp/"direct.hpp", radius)
        shared = tmp/f"decay{radius}.so"
        subprocess.run(["c++", "-std=c++23", "-O3", "-fPIC", "-ffp-contract=off", "-shared",
                        cpp, tmp/"bridge.o", tmp/"host.o", "-lm", "-o", shared], check=True)
        lib = c.CDLL(str(shared))
        lib.numeric_run.argtypes = (c.c_void_p, c.c_size_t, c.c_void_p, c.c_size_t)
        lib.direct.argtypes = (c.c_double, c.c_double, c.c_void_p)
        cases = [-1.0, math.nan, 0.0, 1e-80, math.nextafter(0.5, 0), 0.5,
                 math.nextafter(0.5, 1), 7, 700] + [rng.random() for _ in range(20000)]
        for t in cases:
            pair = c.c_double * 2
            args, direct, stream = pair(1.0, t), pair(), pair()
            ok = lib.numeric_run(args, 16, stream, 16)
            assert ok == int(t >= 0) == 1 - lib.direct(1.0, t, direct)
            if ok:
                if not radius:
                    assert bytes(direct) == bytes(stream)
                else:
                    assert abs(direct[1] - stream[1]) <= math.ulp(stream[1])
                    assert direct[0] == direct[1]
    invalid = tmp/"bad.kn"
    invalid.write_text(wave.replace("exp(-t)", "exp(f32(t))"))
    try:
        compile_header(compiler, [invalid], tmp/"bad.hpp")
    except subprocess.CalledProcessError:
        assert not (tmp/"bad.hpp").exists()
    else:
        raise AssertionError("ill-typed input reached the scalar backend")
