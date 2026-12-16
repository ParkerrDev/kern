"""Run a bounded Metal Lang search from a trusted Linux checkout."""
import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time


def interrupt(signum, frame):
    raise KeyboardInterrupt


def execute(command, job, deadline, log):
    """Keep compiler and solver children in one cancellable process group."""
    with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log,
                          stderr=subprocess.STDOUT, start_new_session=True) as proc:
        try:
            while proc.poll() is None:
                if (job / "stop").exists():
                    return "cancelled"
                if time.monotonic() >= deadline:
                    return "timed-out"
                time.sleep(0.1)
            return proc.returncode
        finally:
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass


def shortlist(files, job, deadline):
    """Try a fixed list in order. Only a counterexample rules out a candidate."""
    spec, *candidates = files
    result = job / "result"
    result.mkdir()
    shutil.copyfile(spec, result / "spec.kn")
    for i, candidate in enumerate(candidates, 1):
        trial = result / f"trial{i}.kn"
        shutil.copyfile(candidate, trial)
        command = ["./metallang", "--json", "check", str(trial), "--spec", str(result / "spec.kn")]
        with (result / f"trial{i}.log").open("w+") as log:
            code = execute(command, job, deadline, log)
            if isinstance(code, str):
                return code
            log.seek(0)
            reply = json.load(log)
        if not isinstance(reply, dict):
            return "failed"
        if code == 0 and reply.get("success") is True:
            shutil.copyfile(trial, result / "winner.kn")
            return "finished"
        if code <= 0 or reply.get("code") != "E34":
            return "failed"
    return "no-match"


def run(args, job):
    os.nice(15)
    deadline = time.monotonic() + args.seconds
    if args.mode == "check":
        return shortlist(args.inputs, job, deadline)
    command = ["./metallang", "synth", args.mode, *args.inputs, "-o", str(job / "result")]
    with (job / "run.log").open("w") as log:
        code = execute(command, job, deadline, log)
    if isinstance(code, str):
        return code
    return "finished" if code == 0 and (job / "result/run.kn").is_file() else "failed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--background", action="store_true")
    parser.add_argument("--seconds", type=int, default=120)
    parser.add_argument("mode", choices=["solve", "search", "refine", "design", "shape", "improve", "evolve", "check"])
    parser.add_argument("inputs", nargs=argparse.REMAINDER,
                        help="native arguments with --budget N, or SPEC CANDIDATE... for check")
    args = parser.parse_args()
    if not 1 <= args.seconds <= 3600:
        parser.error("use a time limit of 1 to 3600 seconds")
    if not os.access("./metallang", os.X_OK):
        parser.error("run from the Metal Lang checkout after make metallang")
    if args.mode == "check":
        if len(args.inputs) < 2:
            parser.error("check needs SPEC CANDIDATE...")
    else:
        if any(s.startswith(("-o", "--o", "--a")) for s in args.inputs):
            parser.error("the runner chooses the output directory and uses exact mode")
        try:
            if int(args.inputs[args.inputs.index("--budget") + 1]) < 1:
                raise ValueError
        except (IndexError, ValueError):
            parser.error("include --budget N with a positive integer N")

    os.umask(0o077)
    Path("build").mkdir(exist_ok=True)
    job = Path(tempfile.mkdtemp(prefix="synth-", dir="build")).resolve()
    (job / "status").write_text("running\n")
    (job / "args.json").write_text(json.dumps(vars(args)) + "\n")
    print(job, flush=True)
    if args.background:
        if os.fork():
            return 0
        os.setsid()
        with open(os.devnull, "r+") as null:
            for fd in (0, 1, 2):
                os.dup2(null.fileno(), fd)
    state = "failed"
    try:
        signal.signal(signal.SIGTERM, interrupt)
        state = run(args, job)
    except KeyboardInterrupt:
        state = "cancelled"
    except (OSError, ValueError) as error:
        (job / "error.log").write_text(f"{error}\n")
    finally:
        (job / "status.tmp").write_text(state + "\n")
        (job / "status.tmp").replace(job / "status")
    return 0 if state == "finished" else 1


if __name__ == "__main__":
    sys.exit(main())
