"""Exercise the installed command with an isolated Python on PATH."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as temp:
    directory = Path(temp)
    marker = directory / "called"
    python = directory / "python3"
    python.write_text('#!/bin/sh\nprintf "%s" "$1" > "$MARKER"\nexec "$PY" "$@"\n')
    python.chmod(0o755)
    env = dict(os.environ, PATH=temp, MARKER=str(marker), PY=sys.executable)
    cmd = [root / "metallang", "synth", "design", "--help"]
    subprocess.run(cmd, env=env, check=True, stdout=subprocess.PIPE)
    assert marker.read_text() == "-IB"
    python.unlink()
    result = subprocess.run(cmd, env=env, capture_output=True)
    assert result.returncode and not result.stdout
