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

SENTINEL = b"prior artifact\n"
ENV = {"PATH": os.defpath, "LC_ALL": "C"}


def identity(compiler, emulate, arm=False):
    here = Path(__file__).resolve().parent
    files = [here.parent / "contract.py", *sorted(here.glob("*.py"))]
    paths = []
    if compiler is not None:
        compiler = Path(compiler).resolve(strict=True)
        solvers = [compiler.parent / ".venv/bin/z3", Path("/usr/bin/z3")]
        paths = [compiler, *[s for s in solvers if s.is_file()]]
    emulator = None
    if emulate:
        emulator = shutil.which("qemu-aarch64-static")
        require(emulator, "qemu-aarch64-static unavailable")
        paths.append(Path(emulator))
    return dict(compiler=str(compiler) if compiler else None, emulator=emulator,
                target="aarch64" if emulate or arm else "x86_64",
                host=platform.platform(), python=platform.python_version(),
                tools={str(s): digest(s.read_bytes()) for s in paths},
                harness={str(s.relative_to(here.parent)): digest(s.read_bytes()) for s in files})


def invoke(directory, command, trace, stdin=b"", interrupt=False, timeout=5):
    row = dict(command=command, stdin_hex=stdin.hex(), interrupt=interrupt, timeout_seconds=timeout)
    trace.append(row)
    with subprocess.Popen(command, cwd=directory, env=ENV, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, start_new_session=True) as p:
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
            row.update(status=p.returncode, stdout_hex=(marker+out).hex(), stderr_hex=err.hex())
            raise
    row.update(status=p.returncode, stdout_hex=(marker+out).hex(), stderr_hex=err.hex())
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


def compile_case(directory, env, source, flags, expected, trace, name="program"):
    (directory / "case.kn").write_text(source, encoding="ascii")
    output = directory / name
    output.write_bytes(SENTINEL)
    command = [env["compiler"], "--json", "build", "case.kn", "--target", env["target"], *flags, "-o", name]
    result = invoke(directory, command, trace, timeout=10)
    data = output.read_bytes()
    trace[-1].update(artifact_sha256=digest(data), source_sha256=digest(source.encode()))
    if expected:
        require(data == SENTINEL, "rejected source changed the previous output")
        diagnostic(result, expected, source)
        return None
    require(result == (0, b"", b""), "unexpected compiler result")
    arch = 183 if env["target"] == "aarch64" else 62
    require(data.startswith(b"\x7fELF\x02\x01") and int.from_bytes(data[18:20], "little") == arch
            and os.access(output, os.X_OK), "missing or wrong-target native executable")
    return data


def execute(directory, env, run, trace):
    prefix = [env["emulator"]] if env["emulator"] else []
    result = invoke(directory, [*prefix, "./program", *run["arguments"]], trace, run["stdin"].encode("latin1"),
                    run["interrupt"])
    expected = run["status"], run["stdout"].encode("latin1"), run["stderr"].encode("latin1")
    require(result == expected, "execution status or output mismatch")


def build(directory, env, recipe, trace):
    artifact = compile_case(directory, env, recipe["source"], recipe["flags"], recipe["diagnostic"], trace)
    if recipe["erased"]:
        other = compile_case(directory, env, recipe["erased"], recipe["flags"], None, trace, "bare")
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
