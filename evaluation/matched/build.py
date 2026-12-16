"""Emit the complete set of kernels for each toolchain, then build once."""

from pathlib import Path
import hashlib
import shutil
import subprocess

from .emit import HERE, LANGS, source

BUILD = dict(
    kn="./metal build Suite.kn --io --opt -o suite",
    c="gcc -O3 Suite.c -o suite",
    cpp="g++ -O3 Suite.cpp -o suite",
    rs="cargo build --locked --release --offline",
    go="go build -o suite Suite.go",
    java="javac Suite.java",
    kt="kotlinc Suite.kt -include-runtime -d suite.jar",
    cs="dotnet build -c Release -o out --nologo -p:UseSharedCompilation=false",
    swift="swiftc -O -j 1 Suite.swift -o suite",
    d="dmd -O -release -of=suite Suite.d",
    dart="dart compile exe Suite.dart -o suite",
    lean="lean -j1 -c Suite.c Suite.lean && leanc -O3 Suite.c -o suite",
)
RUN = dict(
    rs="./target/release/suite",
    php="php Suite.php",
    rb="ruby Suite.rb",
    js="node Suite.js",
    ts="node Suite.ts",
    py="python3 Suite.py",
    pl="perl Suite.pl",
    lua="lua Suite.lua",
    java="java -cp . Suite",
    kt="java -jar suite.jar",
    cs="dotnet out/Suite.dll",
)
VERSIONS = dict(
    rs="rustc --version",
    go="go version",
    lua="lua -v",
    java="javac -version",
    kt="kotlinc -version",
    pl="perl -e print($^V)",
)
PROJECT = '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework></PropertyGroup></Project>'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def files(lang):
    ext = LANGS[lang]
    out = {"Suite." + ext: source(lang)}
    if ext == "rs":
        out["Cargo.toml"] = (
            HERE / "Cargo.toml.in"
        ).read_text() + '\n[[bin]]\nname="suite"\npath="Suite.rs"\n'
        out["Cargo.lock"] = (HERE / "Cargo.lock.in").read_text()
        out["clippy.toml"] = (HERE / "clippy.toml").read_text()
    if ext == "cs":
        out["Suite.csproj"] = PROJECT
    return out


def plan(lang):
    ext = LANGS[lang]
    return dict(
        build=BUILD.get(ext),
        run=RUN.get(ext, "./suite"),
        sources={file: sha(text.encode()) for file, text in files(lang).items()},
    )


def build(root, lang):
    ext = LANGS[lang]
    d = root / ext
    d.mkdir()
    info = plan(lang)
    for file, text in files(lang).items():
        (d / file).write_text(text)
    command = info["build"]
    if command:
        for step in command.split(" && "):
            args = step.split()
            if ext == "kn":
                args[0] = str(Path("metal").resolve())
            subprocess.run(args, cwd=d, check=True, timeout=300)
    if ext == "kn":
        info["version"] = "sha256:" + sha(Path("metal").read_bytes())
    else:
        first = (command or info["run"]).split()[0]
        version = VERSIONS.get(ext, first + " --version").split()
        info["version"] = (
            subprocess.check_output(version, stderr=subprocess.STDOUT, text=True)
            .strip()
            .splitlines()[0]
        )
    args = info["run"].split()
    if args[0].startswith("./"):
        args[0] = str(d / args[0])
    else:
        args[0] = shutil.which(args[0])
    binary = dict(
        java="Suite.class",
        kt="suite.jar",
        cs="out/Suite.dll",
        rs="target/release/suite",
    ).get(ext, "suite" if command else "Suite." + ext)
    info["artifact"] = sha((d / binary).read_bytes())
    info["tool"] = sha(Path(args[0]).read_bytes())
    return info, args
