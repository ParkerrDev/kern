"""Linux process traces, without host reconfiguration or cache manipulation."""

import base64
import os
from pathlib import Path
import platform
import select
import signal
import shutil
import subprocess
import sys
import tempfile
import time

from . import proof_edit
from . import sha

CLOCK = time.monotonic_ns
LIMITS = {"oracle": 120, "default": 30}
STREAM_LIMIT = 1 << 20


def optional(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


def host():
    if platform.system() != "Linux" or platform.machine() != "x86_64" or not hasattr(os, "pidfd_open"):
        raise ValueError("requires Linux x86-64 with pidfd_open and wait4")
    if os.geteuid() == 0:
        raise ValueError("use a regular user for the permission controls")
    info = (optional("/proc/cpuinfo") or "").split("\n\n")[0]
    fields = {}
    for line in info.splitlines():
        name, _, value = line.partition(":")
        if name.strip() in ("vendor_id", "model name", "cpu family", "model", "stepping", "microcode", "flags"):
            fields[name.strip()] = value.strip()
    affinity = sorted(os.sched_getaffinity(0))
    governors = {str(cpu): optional(f"/sys/devices/system/cpu/cpu{cpu}/cpufreq/scaling_governor")
                 for cpu in affinity}
    clock = time.get_clock_info("monotonic")
    return dict(role="unqualified development machine", os=platform.system(), kernel=platform.release(),
                machine=platform.machine(), cpu=fields, logical_cpus=os.cpu_count(), allowed_cpus=affinity,
                scaling_governors=governors, python=platform.python_version(), libc=platform.libc_ver(),
                clock=dict(kind=clock.implementation, resolution_s=clock.resolution,
                           monotonic=clock.monotonic, calibrated=False),
                usage="Linux wait4 per command and reaped descendants, maxrss KiB, block counters as reported",
                timeouts_s=LIMITS, perf_counters="unavailable", contention="uncontrolled")


def tool_paths(network):
    paths = {"python": Path(sys.executable)}
    if network:
        for name in ("as", "ld"):
            path = shutil.which(name, path=os.defpath)
            if not path:
                raise ValueError(f"missing {name}")
            paths[name] = Path(path)
    return paths


def fingerprint(path):
    if not path.is_file():
        raise ValueError(f"missing tool {path}")
    return dict(bytes=path.stat().st_size, sha256=sha(path.read_bytes()))


def tool_identity(paths):
    tools = {}
    for name, path in paths.items():
        version = subprocess.run([path, "--version"], env={"LC_ALL": "C", "PATH": os.defpath},
                                 capture_output=True, timeout=10, check=True)
        tools[name] = dict(**fingerprint(path), version=(version.stdout or version.stderr).decode().splitlines()[0])
    return tools


def environment(tree):
    return dict(PATH=os.defpath, HOME=str(tree / "home"), XDG_CACHE_HOME=str(tree / "cache"),
                TMPDIR=str(tree / "temp"), LC_ALL="C", TZ="UTC", SOURCE_DATE_EPOCH="0")


def transcript(stream):
    stream.seek(0)
    data = stream.read(STREAM_LIMIT + 1)
    if len(data) > STREAM_LIMIT:
        raise ValueError("process output exceeds trace limit")
    return data, dict(bytes=len(data), sha256=sha(data), base64=base64.b64encode(data).decode("ascii"))


def invoke(tree, tools, step, traces):
    phase, argv = step
    args = [tools.get(argv[0], argv[0]), *argv[1:]]
    timeout = LIMITS.get(phase, LIMITS["default"])
    record = dict(phase=phase, argv=argv, timeout_s=timeout)
    traces.append(record)
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        record["start_ns"] = CLOCK()
        with subprocess.Popen(args, cwd=tree, env=environment(tree), stdin=subprocess.DEVNULL,
                              stdout=out, stderr=err, start_new_session=True) as child:
            try:
                fd = os.pidfd_open(child.pid)
                try:
                    poll = select.poll()
                    poll.register(fd, select.POLLIN)
                    record["timeout"] = not poll.poll(timeout * 1000)
                finally:
                    os.close(fd)
                if record["timeout"]:
                    os.killpg(child.pid, signal.SIGKILL)
                _, status, usage = os.wait4(child.pid, 0)
                child.returncode = os.waitstatus_to_exitcode(status)
            except BaseException:
                if child.returncode is None:
                    try:
                        os.killpg(child.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                raise
            record.update(end_ns=CLOCK(), exit=child.returncode, user_s=usage.ru_utime,
                          system_s=usage.ru_stime, maxrss_kib=usage.ru_maxrss,
                          major_faults=usage.ru_majflt, minor_faults=usage.ru_minflt,
                          input_blocks=usage.ru_inblock, output_blocks=usage.ru_oublock,
                          voluntary_switches=usage.ru_nvcsw, involuntary_switches=usage.ru_nivcsw)
        stdout, record["stdout"] = transcript(out)
        stderr, record["stderr"] = transcript(err)
    expected = {"check": b"checked\n", "audit": b"CRC-32C matches\n"}.get(phase, b"")
    if record["timeout"] or child.returncode != 0 or stderr != expected:
        raise ValueError(f"{phase} failed, exit {child.returncode}, stderr {stderr[:160]!r}")
    if phase == "compiler_link" and stdout != b"build/kern.o\n":
        raise ValueError("unexpected compiler link inputs")
    if stdout and phase not in ("link", "oracle", "compiler_link", *proof_edit.STREAMS):
        raise ValueError(f"{phase} produced unexpected output")
    return stdout
