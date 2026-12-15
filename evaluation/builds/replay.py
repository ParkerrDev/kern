"""Replay the build and scale studies with their original bootstrap inputs."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from . import CHECKS, HERE, PINS, ROOT, SOLVER_SHA, project_files, read, sha
from .archive import recorded_input
from .prior_compiler import startup_sources


def stage(root):
    paths = {"bench/clamp.c", "bench/rust/src/main.rs"}
    for program in CHECKS:
        paths.update(project_files(program))
    paths.update(f"evaluation/catalog/{name}" for name in PINS)
    paths.update(str(p.relative_to(ROOT)) for p in (HERE.parent/"stats").glob("*.py"))
    paths.update(f"evaluation/builds/{name}" for name in (
        "__init__.py", "__main__.py", "runner.py", "trace.py", "verify.py", "cold.py",
        "proof_edit.py", "lfetch.smt2", "plans.json", "scale.py", "prior_compiler.py",
    ))
    manifest = read("evaluation/builds/history/startup-manifest")
    if sha(manifest) != "a836ea5bbf05b4ad8ccae839436db6ed784aa4d7380e3184c7b39872206ff220":
        raise ValueError("startup manifest changed")
    archive = startup_sources()
    archive["packaging/manifest"] = manifest.decode()
    for path in paths | archive.keys():
        file = root/path
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_bytes(archive[path].encode() if path in archive else recorded_input(path))


def projects():
    # Resolve the original driver's root in a separate interpreter. The live
    # collector continues to require an exact inventory of the working tree.
    with tempfile.TemporaryDirectory() as folder:
        stage(Path(folder))
        code = ("from evaluation.builds.scale import projects; "
                "import json; print(json.dumps(projects()))")
        return json.loads(subprocess.check_output(
            [sys.executable, "-B", "-E", "-c", code], cwd=folder, timeout=60))


def stage_controls(root):
    """Restore the fixture used for builds, tool transitions and timing reports."""
    stage(root)
    makefile = read("evaluation/builds/history/startup-Makefile")
    if sha(makefile) != "e5a3e0f08f3f8956d198a92a61b3a736bedae3f47892d74a33024eabcb497213":
        raise ValueError("startup Makefile changed")
    (root / "Makefile").write_bytes(makefile)
    # The switch study predates the CLI rename. The order tests also
    # compare the live timing driver against its pinned historical copy.
    locate = recorded_input("native/locate/locate.s")
    (root/"native/locate").mkdir(parents=True,exist_ok=True)
    (root/"native/locate/locate.s").write_bytes(locate)
    timing = "evaluation/stats/timings.py"
    (root/timing).write_bytes(read(timing))
    for pattern in (
        "evaluation/*.py", "evaluation/builds/**/*", "evaluation/conformance/*.py",
        "evaluation/cli/archive/*.kn", "evaluation/blood/archive/**/*.kn", "evaluation/evidence/*/profile-tools.json",
        "evaluation/evidence/cache.json", "evaluation/evidence/order.json", "evaluation/evidence/micro-*.json",
        "bench/*.kn", "bench/rust/Cargo.lock", "bench/rust/Cargo.toml", "bench/*-builds.json",
        "bench/chain-process.json", "bench/chain-startup.json",
        "native/net/*.s", "native/locate/locate.s", "examples/*.kn", "utilities/*.kn",
        "evaluation/distance/measure.c",
    ):
        for source in ROOT.glob(pattern):
            name = source.relative_to(ROOT)
            if "__pycache__" in name.parts or not source.is_file() or (root/name).exists():
                continue
            (root/name).parent.mkdir(exist_ok=True, parents=True)
            (root/name).write_bytes(read(name))
    solver = read(".venv/bin/z3")
    if sha(solver) != SOLVER_SHA:
        raise ValueError("wrong Z3 build")
    provider = root/".venv/bin/z3"
    provider.parent.mkdir(parents=True)
    provider.write_bytes(solver)
    provider.chmod(0o700)


def controls():
    # Only assemble the archived compiler after validating the complete inventory.
    # The collection CLI stays bound to the current checkout.
    with tempfile.TemporaryDirectory(prefix="kern-build-replay-") as folder:
        root = Path(folder)
        stage_controls(root)
        python = [sys.executable, "-B", "-E", "-m"]
        subprocess.run([*python, "evaluation.builds", "--verify", "evaluation/builds/development.json"],
                       cwd=root, check=True, timeout=60)
        subprocess.run(["make", "-j1", "kern", "kern-cross"], cwd=root, check=True, timeout=60)
        subprocess.run([*python, "unittest", "discover", "-s", "evaluation/builds", "-v"],
                       cwd=root, check=True, timeout=360)


if __name__ == "__main__":
    controls()
