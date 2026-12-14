"""One local-only Linux sample. Never read argv, environment, file contents or maps."""

import os
import time
from pathlib import Path

from .devices import (
    Graphics,
    disks,
    energy,
    number,
    parse_drm,
    profile,
    read,
    supplies,
    temperatures,
)

PROC = Path("/proc")
SYS = Path("/sys")
CPU = SYS / "devices/system/cpu"
CLOCK = time.monotonic_ns
PAGE_KIB = os.sysconf("SC_PAGE_SIZE") // 1024
TICKS = os.sysconf("SC_CLK_TCK")
PROCESS = ["ppid", "comm", "state", "ticks", "rss_kib", "threads", "last_cpu", "read_bytes", "write_bytes"]


def pairs(text):
    return {
        v[0].rstrip(":"): int(v[1])
        for line in (text or "").splitlines()
        if len(v := line.split()) >= 2 and v[1].isdigit()
    }


def process(line, io):
    # comm can contain parentheses, spaces and newlines. starttime disambiguates PID reuse.
    pid, _, tail = line.partition("(")
    name, _, rest = tail.rpartition(")")
    fields = rest.split()
    if len(fields) < 37:
        raise ValueError("short stat")
    key = f"{int(pid)}:{int(fields[19])}"
    return key, [
        int(fields[1]),
        name,
        fields[0],
        int(fields[11]) + int(fields[12]),
        int(fields[21]) * PAGE_KIB,
        int(fields[17]),
        int(fields[36]),
        io.get("read_bytes"),
        io.get("write_bytes"),
    ]


def drm_paths(path):
    found = []
    for fd in os.listdir(path / "fd"):
        try:
            if os.readlink(path / "fd" / fd).startswith("/dev/dri/"):
                found.append(path / "fdinfo" / fd)
        except OSError:
            continue
    return found


class Processes:
    """Cache DRM descriptor lists briefly. Deduplicate shared DRM clients per PCI device."""

    def __init__(self):
        self.cache = {}
        self.next_scan = 0

    def snapshot(self):
        now = CLOCK()
        if now >= self.next_scan:
            self.cache.clear()
            self.next_scan = now + 10_000_000_000
        seen, clients = {}, {}
        paths = [PROC / pid for pid in os.listdir(PROC) if pid.isdecimal()]
        no_io = no_fds = 0
        for path in paths:
            try:
                io = pairs(read(path / "io"))
                key, row = process(read(path / "stat") or "", io)
            except (ValueError, OSError):
                continue
            seen[key] = row
            no_io += row[7] is None
            if key not in self.cache:
                try:
                    self.cache[key] = drm_paths(path)
                except OSError:
                    self.cache[key] = None
            if self.cache[key] is None:
                no_fds += 1
            for fd in self.cache[key] or ():
                parsed = parse_drm(read(fd) or "")
                if parsed:
                    pci, client, engines = parsed
                    entry = clients.setdefault(pci, {}).setdefault(client, dict(owners=[], engines=engines))
                    if key not in entry["owners"]:
                        entry["owners"].append(key)
        return dict(
            processes=seen,
            drm=clients,
            pids_seen=len(paths),
            stat_missing=len(paths) - len(seen),
            io_missing=no_io,
            fd_missing=no_fds,
            process_scan_ns=CLOCK() - now,
        )


def pressure():
    return {
        kind + "_" + line.split()[0]: int(line.split("total=")[-1])
        for kind in ("cpu", "memory", "io")
        for line in (read(PROC / "pressure" / kind) or "").splitlines()
        if "total=" in line
    }


def memory():
    mem = pairs(read(PROC / "meminfo"))
    vm = pairs(read(PROC / "vmstat"))
    return dict(
        kib={
            k: mem.get(k) for k in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree", "Dirty", "Writeback")
        },
        vm={k: vm.get(k) for k in ("pgmajfault", "pswpin", "pswpout")},
    )


def processors():
    raw = (PROC / "stat").read_text()
    times = {
        row[0]: list(map(int, row[1:9]))
        for line in raw.splitlines()
        if line.startswith("cpu") and (row := line.split())
    }
    cpus = {}
    for name in times.keys() - {"cpu"}:
        root = CPU / name
        scale = root / "cpufreq"
        cpus[name] = dict(
            khz=number(scale / "scaling_cur_freq"),
            governor=read(scale / "scaling_governor"),
            policy=read(scale / "energy_performance_preference"),
            throttles=number(root / "thermal_throttle/core_throttle_count"),
        )
    values = pairs(raw)
    return dict(
        ticks=times,
        cores=cpus,
        tasks_created=values.get("processes"),
        context_switches=values.get("ctxt"),
        running=values.get("procs_running"),
        blocked=values.get("procs_blocked"),
        loadavg=(read(PROC / "loadavg") or "").split()[:3],
    )


class Sampler:
    def __init__(self):
        self.proc = Processes()
        self.graphics = Graphics()

    def sample(self):
        start = CLOCK()
        cpu_start = time.process_time_ns()
        policy = profile()
        processes = self.proc.snapshot()
        cpu = processors()
        stamp = CLOCK()
        result = dict(
            ns=stamp,
            begin_ns=start,
            **processes,
            **cpu,
            platform_profile=read(SYS / "firmware/acpi/platform_profile"),
            power_profile=policy,
            pressure_us=pressure(),
            **memory(),
            power=supplies(SYS / "class/power_supply"),
            domains=energy(SYS / "class/powercap"),
            gpu=self.graphics.sample(SYS / "class/drm"),
            disks=disks(SYS / "class/block"),
            temperatures_c=temperatures(SYS / "class/hwmon"),
        )
        result.update(end_ns=CLOCK(), scan_cpu_ns=time.process_time_ns() - cpu_start)
        return result
