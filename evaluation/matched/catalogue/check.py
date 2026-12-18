"""Build one catalogue entry and check every answer under the collector's launch rules.

python3 -m evaluation.matched.catalogue.check <module> [--extra] [--only TASK]

The launch matches run.py: the built folder is the working directory, stdin is
empty, the process gets 20 seconds, stdout must match exactly and stderr must
stay empty. The environment is stricter than collection: only the collector's
fixed variables and the module's RUN_ENV, so hidden dependencies show up here.
"""

from importlib import import_module
from pathlib import Path
import shutil
import subprocess
import sys
import time

from ..cases import TASKS, cases
from ..run import ENV
from . import command, deliver, run_env, source, tools


def prepare(module, folder):
    kit = tools(module)

    def norm(cmd):
        return [str((folder / c).resolve()) if (folder / c).exists() else str(c) for c in cmd]

    built = norm(module.build(folder, kit))
    if not hasattr(module, "LAUNCH"):
        if not Path(built[0]).is_absolute():
            raise ValueError("the launched executable must be an absolute path")
        return built, {**ENV, **run_env(module, kit)}
    cmd = command(module, folder, kit)
    if norm(cmd) != built:
        raise ValueError(f"build returned {built}, LAUNCH gives {cmd}")
    return cmd, {**ENV, **run_env(module, kit)}


def launch(cmd, env, folder, i, inputs, timeout, channel="argv"):
    argv, data, extra = deliver(channel, [str(i), *inputs])
    start = time.monotonic()
    proc = subprocess.run(
        [*cmd, *argv],
        cwd=folder,
        env={**env, **extra},
        capture_output=True,
        input=data,
        timeout=timeout,
    )
    return proc, time.monotonic() - start


def compare(task, i, inputs, want, proc):
    if proc.returncode == 0 and not proc.stderr and proc.stdout == want:
        return None
    got = proc.stdout.decode(errors="replace").splitlines()
    exp = want.decode().splitlines()
    at = next((j for j in range(len(exp)) if j >= len(got) or got[j] != exp[j]), None)
    return (
        f"FAIL q{i} {task} rc={proc.returncode} line={at} "
        f"input={inputs[at] if at is not None else ''!r:.60} "
        f"got={got[at] if at is not None and at < len(got) else None} "
        f"want={exp[at] if at is not None else None} "
        f"stderr={proc.stderr[:300]!r}"
    )


def batches(extra):
    for i, task in enumerate(TASKS):
        data = cases(task)
        inputs = [str(s) for s, _ in data] * 4
        want = "".join(f"{e}\n" for _, e in data) * 4
        yield i, task, inputs, want.encode(), 20
        if extra:
            from ..correctness import examples

            more, expected = examples(task)
            yield i, task, list(more), expected, 180


def shape(module):
    kernels = module.kernels()
    if list(kernels) != list(TASKS):
        raise ValueError("kernels() must cover every task in order")
    text = source(module)
    for task, kernel in kernels.items():
        if text.count(kernel) != 1:
            raise ValueError(f"kernel for {task} must appear exactly once in the source")


def main():
    name = sys.argv[1]
    extra = "--extra" in sys.argv
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    module = import_module(f"{__package__}.{name}")
    shape(module)
    folder = Path(tools(module)).parent.parent / "build" / module.KEY
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    for file, text in module.files().items():
        (folder / file).write_text(text)
    began = time.monotonic()
    cmd, env = prepare(module, folder)
    print(f"built in {time.monotonic() - began:.1f}s: {' '.join(cmd)}", flush=True)
    bad = total = 0
    slowest = (0.0, "")
    for i, task, inputs, want, timeout in batches(extra):
        if only and task != only:
            continue
        try:
            proc, took = launch(cmd, env, folder, i, inputs, timeout, getattr(module, "INPUT", "argv"))
        except subprocess.TimeoutExpired:
            print(f"FAIL q{i} {task} timed out after {timeout}s", flush=True)
            bad += 1
            continue
        slowest = max(slowest, (took, task))
        total += len(inputs)
        problem = compare(task, i, inputs, want, proc)
        if problem:
            bad += 1
            print(problem, flush=True)
    print(f"{bad} failing launches, {total} answers checked, slowest launch {slowest[0]:.2f}s ({slowest[1]})")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
