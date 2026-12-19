"""Reproducible compilation and launch commands for the wider field."""

import os
from pathlib import Path
import shlex
import shutil
import subprocess

from . import build as original
from . import catalogue, fire, functional_build, koru, omega
from .build import sha
from .ports import LANGS, ADDED, CATALOGUE, FUNCTIONAL, source, generated

NET = "dotnet build -c Release -o out --nologo -p:UseSharedCompilation=false -p:NuGetAudit=false"
BUILD = {
    **{ext: f"python3 -m evaluation.matched.functional_build {lang}" for lang, ext in FUNCTIONAL.items()},
    "fire": "python3 -m evaluation.matched.fire",
    "om": "python3 -m evaluation.matched.omega",
    "k": "python3 -m evaluation.matched.koru",
    "0": "zero import --out Suite.graph Suite.0 && zero build --profile release-fast --out suite Suite.graph",
    "zig": "zig build-exe Suite.zig -O ReleaseFast -lc -femit-bin=suite",
    "hs": "ghc -O2 -dynamic -o suite Suite.hs",
    "nim": "nim c -d:release --opt:speed -o:suite Suite.nim",
    "f90": "gfortran -O3 -ffree-line-length-none Suite.f90 -o suite",
    "m": "clang -O3 Suite.m -lobjc -o suite",
    "pas": "fpc -O3 -osuite Suite.pas",
    "vb": NET,
    "fs": NET,
    "ml": "ocamlopt -O3 -o suite Suite.ml",
    "lisp": """sbcl --no-userinit --no-sysinit --non-interactive --load Suite.lisp --eval '(sb-ext:save-lisp-and-die "suite" :executable t :toplevel (function main))'""",
    "scm": "guild compile -O2 -o suite.go Suite.scm",
    "vala": "valac -X -O3 -o suite Suite.vala",
    "adb": "gnatmake -O3 -o suite suite.adb",
    "cr": "crystal build --release -o suite Suite.cr",
    "kova": "kova build --release --out-dir=. suite.kova",
    "pmr": "pomar build Suite.pmr --release --cc=clang -o suite",
    "scala": "scalac Suite.scala",
}
RUN = {
    "bawk": "bawk -f Suite.awk --",
    "R": "Rscript --vanilla Suite.R",
    "awk": "gawk -f Suite.awk --",
    "tcl": "tclsh Suite.tcl",
    "sh": "bash Suite.sh",
    "vb": "dotnet out/Suite.dll",
    "fs": "dotnet out/Suite.dll",
    "scm": """guile --no-auto-compile -c '(load-compiled "./suite.go")'""",
    "scala": "java -cp .:scala-library.jar Suite",
}
NATIVE = {"Fire": fire, "Omega": omega, "Koru": koru}
VERSIONS = {
    "zig": "zig version",
    "R": "Rscript -e cat(R.version.string)",
    "pas": "fpc -iV",
    "ml": "ocamlopt -version",
    "scala": "scalac -version",
    "scm": "guile --version",
    "tcl": "tclsh",
}


def channel(lang, args):
    """Arguments and launch options for one run of an entry.

    A catalogue language that cannot read process arguments gets the same
    list on stdin or in MATCHED_ARGS, with its RUN_ENV, through this one path.
    """
    module = CATALOGUE.get(lang)
    if module is None:
        return args, dict(stdin=subprocess.DEVNULL)
    argv, data, extra = catalogue.deliver(getattr(module, "INPUT", "argv"), args)
    extra = {**extra, **catalogue.run_env(module, catalogue.tools(module))}
    options = dict(input=data) if data else dict(stdin=subprocess.DEVNULL)
    if extra:
        options["env"] = {**os.environ, **extra}
    return argv, options


SHORT = 8  # The first edition that measures Metal's short procedures.


def files(lang, edition=None):
    """The sources of one entry. An edition before 8 gets the Metal port it measured."""
    if lang == "Blood (bawk)":
        return files("AWK")
    if lang == "Metal" and (edition is None or edition >= SHORT):
        return {"Suite.kn": source(lang)}
    if lang not in ADDED:
        return original.files(lang)
    if lang in CATALOGUE:
        return CATALOGUE[lang].files()
    if lang == "Koru":
        return {"Suite.k": koru.source(), "Suite.kz": koru.FACET}
    ext = LANGS[lang]
    stem = "suite" if ext in ("adb", "kova") else "Suite"
    out = {f"{stem}.{ext}": source(lang)}
    if ext in ("vb", "fs"):
        project = original.PROJECT.replace(
            "</PropertyGroup>", "<RootNamespace>Suite</RootNamespace></PropertyGroup>"
        )
        if ext == "fs":
            project = project.replace(
                "</Project>",
                '<ItemGroup><Compile Include="Suite.fs" /></ItemGroup></Project>',
            )
        out["Suite." + ext + "proj"] = project
    return out


def plan(lang, edition=None):
    if lang == "Metal" and (edition is None or edition >= SHORT):
        return dict(
            original.plan(lang),
            sources={file: sha(text.encode()) for file, text in files(lang).items()},
        )
    if lang not in ADDED:
        return original.plan(lang)
    if lang in CATALOGUE:
        module = CATALOGUE[lang]
        return dict(
            build="python3 -m evaluation.matched.catalogue." + module.__name__.rsplit(".", 1)[1],
            run=" ".join(module.LAUNCH),
            sources={file: sha(text.encode()) for file, text in files(lang).items()},
        )
    ext = LANGS[lang]
    return dict(
        build=BUILD.get(ext),
        run=RUN.get(ext, "./suite"),
        sources={file: sha(text.encode()) for file, text in files(lang).items()},
    )


def metal(root):
    d = root / LANGS["Metal"]
    d.mkdir()
    info = plan("Metal")
    for path, text in files("Metal").items():
        (d / path).write_text(text)
    compiler = Path("metal").resolve()
    subprocess.run([str(compiler), *info["build"].split()[1:]], cwd=d, check=True, timeout=300)
    info["version"] = "sha256:" + sha(compiler.read_bytes())
    info["artifact"] = info["tool"] = sha((d / "suite").read_bytes())
    return info, [str(d / "suite")]


def build(root, lang):
    if lang == "Metal":
        return metal(root)
    if lang not in ADDED:
        return original.build(root, lang)
    ext = LANGS[lang]
    d = root / ext
    d.mkdir()
    info = plan(lang)
    for path, text in files(lang).items():
        (d / path).write_text(text)
    if lang in CATALOGUE:
        module = CATALOGUE[lang]
        kit = catalogue.tools(module)
        module.build(d, kit)
        cmd = catalogue.command(module, d, kit)
        info["version"] = f"{catalogue.display(module)} {module.VERSION}"
        info["artifact"] = sha((d / module.ARTIFACT).read_bytes())
        info["tool"] = sha(Path(cmd[0]).read_bytes())
        return info, cmd
    if lang in FUNCTIONAL or lang in NATIVE:
        native = NATIVE.get(lang)
        info["version"] = native.build(d) if native else functional_build.build(lang, d)
        info["artifact"] = info["tool"] = sha((d / "suite").read_bytes())
        return info, [str(d / "suite")]
    if ext == "kova":
        (d / "suite.kova").write_text(generated(lang))
        subprocess.run(["kova", "check", "suite.kova"], cwd=d, check=True, timeout=60)
        if (d / "suite.kova").read_text() != source(lang):
            raise ValueError("different Kova formatter")
    if ext == "scala":
        shutil.copyfile(os.environ["SCALA_LIB"], d / "scala-library.jar")
        info["library"] = sha((d / "scala-library.jar").read_bytes())
    command = info["build"]
    if command:
        for step in command.split(" && "):
            subprocess.run(shlex.split(step), cwd=d, check=True, timeout=300)
    version = VERSIONS.get(ext, (command or info["run"]).split()[0] + " --version")
    info["version"] = (
        subprocess.check_output(
            shlex.split(version),
            input="puts [info patchlevel]\n" if ext == "tcl" else "",
            text=True,
            stderr=subprocess.STDOUT,
        )
        .strip()
        .splitlines()[0]
    )
    args = shlex.split(info["run"])
    args[0] = str(d / args[0]) if args[0].startswith("./") else shutil.which(args[0])
    artifact = {
        "bawk": "Suite.awk",
        "scala": "Suite$.class",
        "vb": "out/Suite.dll",
        "fs": "out/Suite.dll",
        "scm": "suite.go",
    }.get(ext, "suite" if command else "Suite." + ext)
    info["artifact"] = sha((d / artifact).read_bytes())
    info["tool"] = sha(Path(args[0]).read_bytes())
    return info, args
