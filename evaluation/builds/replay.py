"""Replay the two scale studies with their original bootstrap inputs."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from . import CHECKS, HERE, PINS, ROOT, project_files, read
from .prior_compiler import startup_sources


def stage(root):
    paths = {"packaging/manifest", "bench/clamp.c", "bench/rust/src/main.rs"}
    for program in CHECKS:
        paths.update(project_files(program))
    paths.update(f"evaluation/catalog/{name}" for name in PINS)
    paths.update(str(p.relative_to(ROOT)) for p in (HERE.parent/"stats").glob("*.py"))
    paths.update(f"evaluation/builds/{name}" for name in (
        "__init__.py", "__main__.py", "runner.py", "trace.py", "verify.py", "cold.py",
        "proof_edit.py", "lfetch.smt2", "plans.json", "scale.py", "prior_compiler.py",
    ))
    archive = startup_sources()
    for path in paths | archive.keys():
        file = root/path
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_bytes(archive[path].encode() if path in archive else read(path))


def projects():
    # Resolve the original driver's root in a separate interpreter. The live
    # collector continues to require an exact inventory of the working tree.
    with tempfile.TemporaryDirectory() as folder:
        stage(Path(folder))
        code = ("from evaluation.builds.scale import projects; "
                "import json; print(json.dumps(projects()))")
        return json.loads(subprocess.check_output(
            [sys.executable, "-B", "-E", "-c", code], cwd=folder, timeout=60))
