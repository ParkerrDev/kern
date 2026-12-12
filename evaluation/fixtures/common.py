"""Public development fixtures. Nothing in this directory grants acceptance."""
from dataclasses import dataclass, field
from hashlib import sha256
import json
from pathlib import Path


class Unavailable(Exception):
    """Setup is incomplete. Never interpret this as a successful execution."""


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()


def digest(data):
    return sha256(data).hexdigest()


def summary(data):
    return {"bytes": len(data), "sha256": digest(data)}


def paths(data):
    """Order-independent, length-framed path multiset. Retain duplicate paths."""
    if data.count(b"\0") > 65_536:
        raise ValueError("more records than any traversal fixture")
    if data and not data.endswith(b"\0"):
        raise ValueError("unterminated path")
    names = data.split(b"\0")[:-1]
    if b"" in names:
        raise ValueError("empty path")
    return b"".join(len(x).to_bytes(4, "big") + x for x in sorted(names))


@dataclass
class Plan:
    tool: str
    argv: list
    inputs: dict
    output: dict
    status: int = 0
    stdin: bytes | None = None
    compare: str = "bytes"
    pipe_error: bool = False
    auxiliary: dict = field(default_factory=dict)
    service: object = None

    def manifest(self):
        return dict(tool=self.tool, argv=self.argv, inputs=self.inputs, output=self.output,
                    status=self.status, stdin=summary(self.stdin) if self.stdin is not None else None,
                    compare=self.compare, pipe_error=self.pipe_error, auxiliary=self.auxiliary)

    def stdout_summary(self, file: Path):
        if self.compare == "paths":
            return summary(paths(file.read_bytes()))
        h = sha256()
        with file.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1 << 20), b""):
                h.update(chunk)
        return {"bytes": file.stat().st_size, "sha256": h.hexdigest()}
