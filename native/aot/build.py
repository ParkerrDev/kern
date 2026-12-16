#!/usr/bin/env python3
"""Compile a checked Metal Lang stream to a relocatable Linux ELF object."""
import argparse
from pathlib import Path
import subprocess
import tempfile
from lower import Lower

HERE = Path(__file__).resolve().parent


def build(source, cpu, output):
    wide = cpu == 'x86_64-avx2'
    cpu = 'x86_64' if wide else cpu
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        folder = Path(tmp)
        # Check and lower the very same bytes, including when the editor saves.
        snapshot = folder / 'input.mlang'
        snapshot.write_bytes(source.read_bytes())
        subprocess.run([HERE.parents[1]/'metallang-cross','build',snapshot,'--io',
                        '--stream','--target',cpu,'--no-solver','-o',folder/'ref.ksm'],
                       check=True)
        code = (HERE/'runtime.h').read_text() + '\n' + Lower(snapshot.read_text(), 8 if wide else 4).program()
        obj = folder / 'task.o'
        subprocess.run(['clang','--target='+cpu+'-linux-gnu','-x','c','-std=c11',
                        *(['-mavx2','-Dslop_run=slop_run_avx2',
                           '-Dslop_storage=slop_storage_avx2',
                           '-Dmetallang_storage=metallang_storage_avx2'] if wide else []),
                        '-mllvm','-inline-threshold=1400','-Wno-error=pass-failed',
                        '-O3','-ffp-contract=off','-fno-math-errno','-fPIC',
                        '-ffreestanding','-fvisibility=hidden','-Werror',
                        '-c','-','-o',obj], input=code.encode(), check=True)
        obj.replace(output)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source',type=Path)
    cli.add_argument('--target',choices=('x86_64','x86_64-avx2','aarch64'),required=True)
    cli.add_argument('-o',type=Path,required=True)
    args = cli.parse_args()
    try:
        build(args.source,args.target,args.o)
    except (ValueError,KeyError,IndexError,RecursionError,OSError,subprocess.CalledProcessError) as exc:
        cli.error(f'cannot lower stream: {exc}')
