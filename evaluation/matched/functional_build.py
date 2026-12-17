"""Build native suites with the pinned Alien and Gig compilers."""

import argparse
from hashlib import sha256
import os
from pathlib import Path
import subprocess

ALIEN = "90471fcc6b95c74dc9554c997d45f861368291c5"
GIG = "bbb382f10a7083cca665469a4387e30e14e0767f"
STAGE0 = "30ad53fd80f83e3f69599c89874145fa9f9874be413bd4f08bea48c7cfdb7a76"
COMPILER = "75d7a3936c8bbd254bdac662b05f92e6b0668afdeea5907b2139327b41ac8a64"
COMPILE = (
    '(write-file "alien.hex" (xa-chunks-to-hex-safe (cdr '
    '(xa-compile-air-m4b-elf-o2 (xa-obj-read-forms-loop (list "Suite.aln") nil)))))'
)


def required(env):
    if not os.environ.get(env):
        raise ValueError(f"set {env} to the checkout described in edition3.md")
    return Path(os.environ[env]).resolve(strict=True)


def alien(folder):
    root = required("ALIEN_ROOT")
    vm = root / "tools/bootstrap/stage0_vm.c"
    compiler = root / "src/xa_compiler_all.aln"
    for path, digest in ((vm, STAGE0), (compiler, COMPILER)):
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"expected {path.name} from Alien {ALIEN}")
    subprocess.run(
        ["cc", "-O2", "-std=c11", "-Wall", "-Wextra", "-o", "stage0", vm, "-lm"],
        cwd=folder,
        check=True,
        timeout=90,
    )
    subprocess.run(["./stage0", compiler, COMPILE], cwd=folder, check=True, timeout=600)
    elf = bytes.fromhex((folder / "alien.hex").read_text())
    if not elf.startswith(b"\x7fELF"):
        raise ValueError("expected native Alien executable")
    (folder / "suite").write_bytes(elf)
    (folder / "suite").chmod(0o700)
    return f"Alien {ALIEN[:8]} (native O2)"


def gig(folder):
    root = required("GIG_ROOT")
    binary = root / "zig-out/bin/gig"
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True)
    version = subprocess.check_output([binary, "version"], text=True).strip()
    if head.strip() != GIG or version != "0.1.0-dev":
        raise ValueError(f"expected Gig 0.1.0-dev from {GIG}")
    subprocess.run(
        ["git", "diff", "--quiet", "HEAD", "--", "lib", "src", "build.zig"],
        cwd=root,
        check=True,
    )
    subprocess.run(
        [
            binary,
            "build-exe",
            "--zig-lib-dir",
            root / "lib",
            "-O",
            "ReleaseFast",
            "-femit-bin=suite",
            "Suite.gig",
        ],
        cwd=folder,
        check=True,
        timeout=300,
    )
    return f"Gig {version} ({GIG[:8]})"


def build(lang, folder):
    return {"Alien": alien, "Gig": gig}[lang](folder)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("language", choices=["Alien", "Gig"])
    print(build(cli.parse_args().language, Path.cwd()))
