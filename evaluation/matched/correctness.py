"""Exercise the published builds on fresh cases without collecting timings."""
import argparse
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import random
import subprocess
from types import SimpleNamespace
from unittest.mock import patch

from . import cases as frame
from .build import sha
from .run import ENV, LANGS
from .startup import existing
from .toolchains import channel

SEED = "audit-v1/"


def examples(task):
    source = frame.field if task in frame.field.TASKS else frame
    old = {s for s, _ in frame.cases(task)}
    # Give just the frozen generator a different seed. Keep the official frame intact.
    alternate = SimpleNamespace(Random=lambda seed: random.Random(SEED + seed))
    with patch.object(source, "random", alternate):
        inputs = list(dict.fromkeys(s for s in source.inputs(task) if s not in old))
    if not inputs:
        raise ValueError(f"No additional cases for {task}")
    oracle = source.answer if source is frame.field else source.reference
    return inputs, "".join(f"{oracle(task, s)}\n" for s in inputs).encode()


def run(root, tools, archive=None):
    report = dict(seed=SEED, archive=archive, checks={})
    for i, task in enumerate(frame.TASKS):
        inputs, expected = examples(task)
        results = {}
        for name, (_, cmd) in tools.items():
            argv, options = channel(name, [str(i), *inputs])
            p = subprocess.run(
                [*cmd, *argv], cwd=root / LANGS[name], capture_output=True,
                timeout=180, **options,
            )
            if p.returncode or p.stderr or p.stdout != expected:
                raise ValueError(f"Additional input check failed for {name} on {task}")
            results[name] = sha(p.stdout)
        report["checks"][task] = dict(inputs=inputs, results=results)
        if (i + 1) % 12 == 0:
            print(f"Verified {i + 1}/{len(frame.TASKS)} programs", flush=True)
    report["finished"] = datetime.now(timezone.utc).isoformat()
    return report


def validate(raw, batch, archive):
    data = json.loads(gzip.decompress(raw))
    checks = data["checks"]
    finish = datetime.fromisoformat(data["finished"])
    if (data["archive"] != archive or data["seed"] != SEED
            or set(checks) != set(frame.TASKS) or finish.tzinfo != timezone.utc
            or finish < datetime.fromisoformat(batch["finished"] if archive else batch["started"])):
        raise ValueError("Additional checks do not match the study")
    count = 0
    for task, row in checks.items():
        inputs, expected = examples(task)
        if row["inputs"] != inputs or row["results"] != dict.fromkeys(batch["entries"], sha(expected)):
            raise ValueError(f"Incomplete or mismatched additional checks for {task}")
        count += len(inputs)
    return dict(inputs=count, outputs=count * len(batch["entries"]), finished=data["finished"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    args = cli.parse_args()
    root = args.folder.resolve()
    raw = (root / "trial.json.gz").read_bytes()
    batch = json.loads(gzip.decompress(raw))
    os.environ.update(ENV)
    tools = existing(root, batch["entries"])
    report = run(root, tools, sha(raw))
    result = gzip.compress(json.dumps(report, separators=(",", ":")).encode(), mtime=0)
    print(validate(result, batch, sha(raw)))
    with (root / "correctness.json.gz").open("xb") as f:
        f.write(result)
