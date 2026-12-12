"""Collect local, nonidentifying discovery evidence. Never change machine settings."""
import json
from pathlib import Path
import platform
import shutil
import subprocess
import os


def command(*args):
    if shutil.which(args[0]) is None:
        return None
    p = subprocess.run(args, capture_output=True, text=True, timeout=12)
    return p.stdout.strip() if p.returncode == 0 else None


def read(path):
    file = Path(path)
    return file.read_text().strip() if file.is_file() else None


def inventory():
    if platform.system() != "Linux":
        raise ValueError("Run on the proposed Linux host")
    cpu = dict(line.split(":", 1) for line in Path("/proc/cpuinfo").read_text().split("\n\n")[0].splitlines() if ":" in line)
    cpu = {k.strip(): v.strip() for k, v in cpu.items()}
    ram = Path("/proc/meminfo").read_text().splitlines()[0].split()[1]
    base = "/sys/devices/system/cpu"
    packages = set()
    allowed = sorted(os.sched_getaffinity(0))
    for n in allowed:
        directory = f"{base}/cpu{n}/topology/"
        pair = tuple(read(directory + part) for part in ("physical_package_id", "core_id"))
        if None not in pair:
            packages.add(pair)
    features = "name,compute_cap,driver_version,memory.total,vbios_version,power.limit,power.default_limit"
    return dict(kernel=platform.release(), arch=platform.machine(), os=platform.system(),
                cpu=cpu.get("model name", cpu.get("CPU implementer")), microcode=cpu.get("microcode"),
                affinity=allowed, physical_cores_available=len(packages) or None, ram_kib=int(ram),
                smt_active=read(base + "/smt/active"),
                governor=read(base + "/cpu0/cpufreq/scaling_governor"),
                filesystem=command("findmnt", "-n", "-o", "FSTYPE", "--target", "."),
                gpu=command("nvidia-smi", "--query-gpu=" + features, "--format=csv"),
                cuda=command("nvcc", "--version"), role="discovery_only")


if __name__ == "__main__":
    print(json.dumps(inventory(), indent=2))
