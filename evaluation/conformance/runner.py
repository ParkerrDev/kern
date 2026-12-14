"""Run only generated public cases on a trusted local developer compiler."""
import json
import os
from pathlib import Path
import platform
import select
import shutil
import signal
import subprocess
import tempfile

from evaluation.contract import canonical, digest, require
from . import axioms, cache, offline

SENTINEL = b"prior artifact\n"
ENV = {"PATH": os.defpath, "LC_ALL": "C"}


def identity(compiler, emulate, arm=False, network=False):
    here = Path(__file__).resolve().parent
    files = [here.parent / "contract.py", *sorted(here.glob("*.py"))]
    paths = []
    target = "aarch64" if emulate or arm else "x86_64"
    host_tools = []
    if compiler is not None:
        compiler = Path(compiler).resolve(strict=True)
        solvers = [compiler.parent / ".venv/bin/z3", Path("/usr/bin/z3")]
        paths = [compiler, *[s for s in solvers if s.is_file()]]
        if network:
            host_tools = offline.tools(target)
            paths.extend(map(Path, host_tools))
    emulator = None
    if emulate:
        emulator = shutil.which("qemu-aarch64-static")
        require(emulator, "qemu-aarch64-static unavailable")
        paths.append(Path(emulator))
    harness = {str(s.relative_to(here.parent)): digest(s.read_bytes()) for s in files}
    harness.update({str(s.relative_to(offline.ROOT)): digest(s.read_bytes()) for s in offline.DEPENDENCIES})
    return dict(compiler=str(compiler) if compiler else None, emulator=emulator,
                target=target, offline=host_tools,
                host=platform.platform(), python=platform.python_version(),
                tools={str(s): digest(s.read_bytes()) for s in paths},
                harness=harness)


def auto_reap_children():
    # This runs only in the disposable child of the single-threaded CLI.
    signal.signal(signal.SIGCHLD, signal.SIG_IGN)


def invoke(directory, command, trace, stdin=b"", interrupt=False, timeout=5, protected=False, auto_reap=False):
    row = dict(command=command, interrupt=interrupt, timeout_seconds=timeout)
    if auto_reap:
        row["sigchld"] = "ignore"
    if protected:
        row.update(opaque_length=len(stdin), streams_withheld=True)
    else:
        row["stdin_hex"] = stdin.hex()
    trace.append(row)

    def record(status, out, err):
        row["status"] = status
        if not protected:
            row.update(stdout_hex=out.hex(), stderr_hex=err.hex())
    with subprocess.Popen(command, cwd=directory, env=ENV, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, start_new_session=True,
                          preexec_fn=auto_reap_children if auto_reap else None) as p:
        marker = b""
        try:
            if interrupt:
                require(select.select([p.stdout], [], [], timeout)[0], "missing readiness marker")
                marker = os.read(p.stdout.fileno(), 1)
                require(marker == b"!", "bad readiness marker")
                p.send_signal(signal.SIGINT)
                # Keep stdin open until exit. EOF must never stand in for cancellation.
                p.wait(timeout=timeout)
            out, err = p.communicate(input=stdin, timeout=timeout)
        except (OSError, subprocess.TimeoutExpired, ValueError):
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            out, err = p.communicate()
            record(p.returncode, marker+out, err)
            raise
    record(p.returncode, marker+out, err)
    return p.returncode, marker+out, err


def unique_fields(pairs):
    values = dict(pairs)
    require(len(pairs) == len(values), "duplicate diagnostic fields")
    return values


def diagnostic(result, expected, source):
    status, out, err = result
    require(status == 1 and not out, f"expected compiler rejection {expected}")
    require(err.endswith(b"\n") and err.count(b"\n") == 1, "expected one JSON diagnostic")
    detail = json.loads(err, object_pairs_hook=unique_fields)
    require(isinstance(detail, dict) and set(detail) == {"level", "code", "message", "path", "line", "model"},
            "invalid diagnostic fields")
    require(detail["level"] == "error" and detail["code"] == expected, f"expected diagnostic {expected}")
    require(detail["path"] == "case.kn" and type(detail["line"]) is int
            and 1 <= detail["line"] <= len(source.splitlines()), "diagnostic location mismatch")
    require(isinstance(detail["message"], str) and detail["message"].strip()
            and (detail["model"] is None or isinstance(detail["model"], str)), "invalid diagnostic message")


def compile_case(directory, env, source, flags, expected, trace, name="program", policy=None, session=None):
    (directory / "case.kn").write_text(source, encoding="ascii")
    if policy is not None:
        (directory / "reviewed.json").write_bytes(policy)
    output = directory / name
    output.write_bytes(SENTINEL)
    command = [env["compiler"], "--json", "build", "case.kn", "--target", env["target"], *flags, "-o", name]
    if session is None:
        result = invoke(directory, command, trace, timeout=10)
    else:
        (directory / "prior.kn").write_text(session["prior"], encoding="ascii")
        invoke(directory, [env["compiler"], "session"], trace, cache.requests(session, env["target"]), timeout=10)
        trace[-1].update(prior_sha256=digest(session["prior"].encode()), source_sha256=digest(source.encode()))
        result, _ = cache.decode(session, env, trace[-1])
    if policy is not None:
        actual = (directory / "reviewed.json").read_bytes()
        require(actual == policy, "compiler changed the reviewed policy")
        trace[-1]["policy_sha256"] = digest(actual)
    data = output.read_bytes()
    trace[-1].update(artifact_sha256=digest(data), source_sha256=digest(source.encode()))
    if expected:
        require(data == SENTINEL, "rejected source changed the previous output")
        diagnostic(result, expected, source)
        return None
    require(result == (0, b"", b""), "unexpected compiler result")
    offline.validate(data, env["target"], module="--net" in flags)
    require(os.access(output, os.X_OK), "missing executable bit")
    return data


def execute(directory, env, run, trace):
    prefix = [env["emulator"]] if env["emulator"] else []
    protected = "opaque_length" in run
    data = offline.synthetic(run["opaque_length"]) if protected else run["stdin"].encode("latin1")
    result = invoke(directory, [*prefix, "./program", *run["arguments"]], trace, data, run["interrupt"],
                    protected=protected, auto_reap=run.get("auto_reap", False))
    if "lanes" in run:
        from .schedules import replay
        replay(run, result)
        return
    expected = run["status"], run["stdout"].encode("latin1"), run["stderr"].encode("latin1")
    require(result == expected, "execution status or output mismatch")


def build(directory, env, recipe, trace):
    artifact = compile_case(directory, env, recipe["source"], recipe["flags"], recipe["diagnostic"], trace,
                            policy=axioms.policy(recipe, "program", env["target"]),
                            session=recipe if "prior" in recipe else None)
    if artifact is not None and "--net" in recipe["flags"]:
        return offline.link(directory, env, artifact, trace, invoke)
    if recipe["erased"]:
        other = compile_case(directory, env, recipe["erased"], recipe["flags"], None, trace, "bare",
                             axioms.policy(recipe, "bare", env["target"]))
        require(other == artifact, "ghost proof changed native image")
    return artifact


def observe(fixture, env, export=None, replay=None):
    row = dict(fixture, matched=False, trace=[])
    recipe = fixture["recipe"]
    try:
        require(digest(canonical(recipe)) == fixture["fixture_sha256"], "changed recipe")
        require(digest(recipe["source"].encode()) == recipe["source_sha256"], "changed source")
        with tempfile.TemporaryDirectory(prefix="kern-public-") as root:
            directory = Path(root)
            if replay is None:
                artifact = build(directory, env, recipe, row["trace"])
            else:
                artifact = replay[fixture["id"]]
                (directory / "program").write_bytes(artifact)
                (directory / "program").chmod(0o700)
            if artifact is not None:
                row["artifact_sha256"] = digest(artifact)
            if export is not None:
                if artifact is not None:
                    with (export / (fixture["id"] + ".elf")).open("xb") as image:
                        image.write(artifact)
            else:
                for run in recipe["runs"]:
                    execute(directory, env, run, row["trace"])
        row["matched"] = True
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        row["error"] = str(exc)
    return row
