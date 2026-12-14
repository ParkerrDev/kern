"""Build Rune libraries with strict laws and run each target in turn."""

import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
TARGETS = (("x86_64", ()), ("aarch64", ("qemu-aarch64-static",)))


@dataclass(frozen=True)
class Program:
    arch: str
    command: tuple

    def _output(self, *args):
        return subprocess.check_output([*self.command, *map(str, args)], timeout=5)

    def value(self, *args):
        return int(self._output(*args))

    def check(self, name, cases):
        for args, expected in cases:
            result = self._output(*args)
            if result != f"{expected}\n".encode():
                raise AssertionError(
                    f"{self.arch} {name}{args} expected {expected}, got {result!r}"
                )


def programs(library, *, laws=None, main=None, build_timeout=30):
    if laws is None:
        laws = library.with_suffix(".laws.kn")
    if main is None:
        main = library.with_name("main.kn").read_bytes()
    with TemporaryDirectory() as tmp:
        source = Path(tmp) / library.name
        source.write_bytes(library.read_bytes() + main)
        for arch, runner in TARGETS:
            binary = source.with_suffix(f".{arch}")
            subprocess.run(
                [ROOT / "kern-cross", "build", source, "--target", arch,
                 "--strict", "--laws", laws, "-o", binary],
                check=True, timeout=build_timeout,
            )
            yield Program(arch, (*runner, binary))
