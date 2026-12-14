"""Reproduce the link between recorded compiler hashes and relocatable builds."""
import json
from pathlib import Path
import subprocess
import tempfile

from . import HERE, sha
from .prior_compiler import CROSS, build


def executable_digest(program):
    stripped = program.with_suffix(".stripped")
    subprocess.run(["objcopy", "--strip-debug", "--remove-section=.note.gnu.build-id",
                    program, stripped], check=True, timeout=15)
    return sha(stripped.read_bytes())


def recorded(revision):
    trial = "fold" if revision == "pool" else revision
    runs = json.loads((HERE.parent / f"evidence/micro-{trial}.json").read_bytes())
    hashes = {row["hashes"]["kern-cross"] for row in runs}
    if len(hashes) != 1:
        raise ValueError(f"{revision} needs a single recorded compiler")
    return hashes.pop()


def pair(revision):
    with tempfile.TemporaryDirectory() as tmp:
        original = Path(tmp)/"original"
        fixed = Path(tmp)/"fixed"
        flags = {revision: True}
        initial = build(original, cross=True, **flags)
        if initial != recorded(revision):
            raise ValueError(f"{revision} must be rebuilt in the original measurement directory")
        portable = build(fixed, cross=True, debug_root=".", **flags)
        content = executable_digest(original)
        if content != executable_digest(fixed):
            raise ValueError(f"{revision} changed outside debug information and build ID")
        return dict(recorded=initial, portable=portable, stripped=content)


def pinned(revision):
    data = (HERE/"history/startup-compilers.json").read_bytes()
    if sha(data) != "2269d7c2b3cd3cc308569da298479a5740875af97116e5323a6be605af70f185":
        raise ValueError("compiler identity file changed")
    identities = json.loads(data)
    if identities.keys() != CROSS.keys() or identities[revision]["recorded"] != recorded(revision):
        raise ValueError("recorded compiler changed")
    return identities[revision]


if __name__ == "__main__":
    print(json.dumps({name: pair(name) for name in CROSS}, sort_keys=True, indent=2))
