"""Sampler subprocess. Failure to complete the trace invalidates the observation."""

import gzip
import json
import os
import platform
import resource
import select
import sys
import time
from datetime import datetime, timezone

from .sample import CLOCK, CPU, PROCESS, TICKS, Sampler, read


def placement(exclude):
    allowed = os.sched_getaffinity(0)
    mask = set()
    for core in exclude:
        names = read(CPU / f"cpu{core}/topology/thread_siblings_list") or str(core)
        for token in names.split(","):
            a, _, b = token.partition("-")
            mask.update(range(int(a), int(b or a) + 1))
    if allowed - mask:
        os.sched_setaffinity(0, allowed - mask)
    return sorted(os.sched_getaffinity(0))


def usage():
    own = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(cpu_ms=sum(u.ru_utime + u.ru_stime for u in (own, children)) * 1000, peak_kib=own.ru_maxrss)


def record(out, period, exclude):
    def emit(**data):
        out.write((json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n").encode())

    affinity = placement(exclude)
    starts = [CLOCK() for _ in range(2049)]
    ticks = [b - a for a, b in zip(starts, starts[1:]) if b > a]
    emit(
        schema="kern.host.v1",
        interval_ms=period,
        ticks_s=TICKS,
        process_columns=PROCESS,
        observer_pid=os.getpid(),
        affinity=affinity,
        target_cpus=exclude,
        kernel=platform.release(),
        arch=platform.machine(),
        utc=datetime.now(timezone.utc).isoformat(),
        clock=time.get_clock_info("monotonic").implementation,
        clock_resolution_ns=time.get_clock_info("monotonic").resolution * 1e9,
        smallest_observed_step_ns=min(ticks, default=None),
    )
    sampler = Sampler()
    emit(index=0, sample=sampler.sample())
    time.sleep(period / 1000)
    emit(index=1, sample=sampler.sample())
    count = 2
    before = usage()
    start = CLOCK()
    print("ready", flush=True)
    deadline = start + period * 1_000_000
    while not select.select([sys.stdin], [], [], max(0, (deadline - CLOCK()) / 1e9))[0]:
        emit(index=count, sample=sampler.sample())
        count += 1
        deadline = max(deadline + period * 1_000_000, CLOCK() + 1_000_000)
    line = sys.stdin.readline()
    if not line:
        return
    window = json.loads(line)
    stop = CLOCK()
    after = usage()
    emit(index=count, sample=sampler.sample())
    spent = after["cpu_ms"] - before["cpu_ms"]
    emit(
        finished=count + 1,
        **window,
        cpu_ms=spent,
        observer_core_pct=spent * 1e8 / (stop - start),
        observer_peak_kib=after["peak_kib"],
        startup_cpu_ms=before["cpu_ms"],
    )


if __name__ == "__main__":
    with gzip.GzipFile(
        filename="", mode="wb", fileobj=os.fdopen(int(sys.argv[1]), "wb"), compresslevel=1
    ) as f:
        record(f, int(sys.argv[2]), list(map(int, sys.argv[3:])))
