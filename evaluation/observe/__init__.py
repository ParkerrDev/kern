"""Collect local benchmark conditions without changing system policy or caller affinity."""

import json
import os
import platform
import select
import subprocess
import sys
import time
from bisect import bisect_right
from contextlib import contextmanager
from pathlib import Path

from .report import analyze, trial_digest

ROOT = Path(__file__).resolve().parents[2]


def new_file(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb")


def write_report(path, data):
    encoded = (json.dumps(data, allow_nan=False, sort_keys=True) + "\n").encode()
    with new_file(path) as stream:
        stream.write(encoded)


def notice(report):
    risks = ", ".join(report["risks"]) or "no flagged changes"
    print(
        f"Local observation, {report['samples']} samples, {risks}. "
        f"See {report['samples_file']} for gaps. Acceptance NOT_RUN.",
        file=sys.stderr,
    )


class Capture:
    """Bracket trials with one worker per suite, not one process scan per microbenchmark."""

    def __init__(self, path, *, period=1000, exclude=()):
        if platform.system() != "Linux" or not 250 <= period <= 60_000:
            raise ValueError("use Linux and a sampling interval of 250 to 60000 ms")
        self.path = Path(path)
        self.raw = self.path.with_name(self.path.name + ".processes.jsonl.gz")
        self.period = period
        self.exclude = exclude
        self.trials = []
        self.report = None
        self.metadata = {}
        self.initial_affinity = os.sched_getaffinity(0)

    def __enter__(self):
        if self.path.exists():
            raise FileExistsError(self.path)
        with new_file(self.raw) as f:
            self.child = subprocess.Popen(
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "evaluation.observe.worker",
                    str(f.fileno()),
                    str(self.period),
                    *map(str, self.exclude),
                ],
                cwd=ROOT,
                pass_fds=(f.fileno(),),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
            )
        if (
            not select.select([self.child.stdout], [], [], 15 + self.period / 1000)[0]
            or self.child.stdout.readline() != "ready\n"
        ):
            self.child.kill()
            self.child.communicate()
            raise RuntimeError("host sampler failed to start")
        self.start_unix = time.time_ns()
        self.start = time.monotonic_ns()
        return self

    @contextmanager
    def trial(self, group, case, block):
        row = dict(group=group, case=case, block=block, start_ns=time.monotonic_ns(), completed=False)
        try:
            yield row
            row["completed"] = True
        finally:
            row["stop_ns"] = time.monotonic_ns()
            self.trials.append(row)

    def __exit__(self, typ, error, tb):
        window = dict(
            start_ns=self.start,
            stop_ns=time.monotonic_ns(),
            start_unix_ns=self.start_unix,
            stop_unix_ns=time.time_ns(),
            completed=typ is None,
            trials_sha256=trial_digest(self.metadata, self.trials),
        )
        if os.sched_getaffinity(0) != self.initial_affinity:
            os.sched_setaffinity(0, self.initial_affinity)
        try:
            self.child.communicate(json.dumps(window) + "\n", timeout=30)
        except subprocess.TimeoutExpired:
            self.child.kill()
            self.child.communicate()
            raise RuntimeError("host sampler timeout") from None
        if self.child.returncode:
            raise RuntimeError("host sampler failed, no valid measurements")
        report = analyze(self.raw)
        report.update(
            metadata=self.metadata, samples_file=self.path.name, raw_file=self.raw.name, trials=self.trials
        )
        boundaries = [part["stop_ns"] for part in report["intervals"]]
        for trial in self.trials:
            trial["intervals"] = [bisect_right(boundaries, trial[key]) for key in ("start_ns", "stop_ns")]
        write_report(self.path, report)
        self.report = report
        notice(report)
