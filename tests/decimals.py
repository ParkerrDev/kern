"""Bit-exact literals against the independent rational oracle on both targets."""
from fractions import Fraction
from pathlib import Path
import random
import shutil
import subprocess
import tempfile

from evaluation.numeric.oracle import Binary

root = Path(__file__).resolve().parents[1]
rng = random.Random(41)
with tempfile.TemporaryDirectory() as folder:
    source = Path(folder) / 'decimal.pig'
    output = Path(folder) / 'run'
    for bits, digits in ((32, 7), (64, 15)):
        cases = ['0.0', '-0.0', '0.1', '1.5', '-0.007', '12.125',
                 '1.6777216' if bits == 32 else '9.007199254740992']
        cases.extend(f'0.{rng.randrange(10**digits):0{digits}d}' for _ in range(64))
        model = Binary(bits)
        expected = [model.encode(Fraction(x), x == '-0.0') for x in cases]
        body = ''.join(f'number(1,to_bits({x}f{bits}));byte(1,10);' for x in cases)
        source.write_text('task { proc main() {' + body + 'return 0;} }')
        for cpu in ('x86_64', 'aarch64'):
            subprocess.run([root/'slop-cross','build',source,'--io','--target',cpu,
                            '--no-solver','-o',output], check=True)
            runner = [] if cpu == 'x86_64' else [shutil.which('qemu-aarch64-static') or 'qemu-aarch64']
            actual = subprocess.check_output([*runner,output]).splitlines()
            assert list(map(int,actual)) == expected
    for bad in ['0.1', '3.f32', '1.2f16', '1.2f321', '1.2f32x', '1.6777217f32',
                '9.007199254740993f64', '0.00000001f32', '0.0000000000000001f64',
                '10000000000000000000000000.1f32', '1.0f32+2.0f64', '1.0f32+1']:
        source.write_text(f'task {{ proc main() {{ number(1,to_bits({bad})); return 0; }} }}')
        result = subprocess.run([root/'slop','check',source,'--io'],capture_output=True)
        assert result.returncode != 0, bad
print('decimal literals: 142 rational cases per CPU and 12 rejection checks passed')
