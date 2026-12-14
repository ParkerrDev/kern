"""Linux device counters. Values absent from the kernel remain unknown."""

import ctypes as ct
import re
import shutil
import subprocess


def read(path):
    try:
        return path.read_text(errors="replace").strip()
    except OSError:
        return None


def number(path):
    try:
        return int(read(path) or "")
    except ValueError:
        return None


def profile():
    # Avoid starting the full Python power-management CLI on each tick.
    if shutil.which("busctl"):
        try:
            p = subprocess.run(
                [
                    "busctl",
                    "--system",
                    "--auto-start=no",
                    "get-property",
                    "net.hadess.PowerProfiles",
                    "/net/hadess/PowerProfiles",
                    "net.hadess.PowerProfiles",
                    "ActiveProfile",
                ],
                text=True,
                capture_output=True,
                timeout=0.4,
            )
            if not p.returncode and p.stdout.startswith('s "'):
                return p.stdout.strip()[3:-1]
        except (OSError, subprocess.TimeoutExpired):
            pass
    try:
        p = subprocess.run(["powerprofilesctl", "get"], text=True, capture_output=True, timeout=0.5)
        return p.stdout.strip() or None if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def supplies(root):
    mains, battery = {}, {}
    for path in root.glob("*"):
        if read(path / "scope") == "Device":
            continue
        kind = read(path / "type")
        if kind in ("Mains", "USB", "USB_C", "USB_PD", "Wireless"):
            mains[path.name] = number(path / "online")
        elif kind == "Battery":
            watts = number(path / "power_now")
            source = "power_now"
            if watts is None:
                current, voltage = number(path / "current_now"), number(path / "voltage_now")
                if current is not None and voltage is not None:
                    watts = abs(current * voltage) / 1e6
                    source = "current_now * voltage_now"
            battery[path.name] = dict(
                status=read(path / "status"),
                percent=number(path / "capacity"),
                energy_uwh=number(path / "energy_now"),
                flow_w=None if watts is None else abs(watts) / 1e6,
                source=None if watts is None else source,
            )
    values = list(mains.values())
    ac = True if 1 in values else False if values and all(v == 0 for v in values) else None
    return dict(ac=ac, sources=mains, batteries=battery, wall_w=None)


def disks(root):
    result = {}
    for path in root.glob("*"):
        if (path / "partition").exists() or not (path / "device").exists():
            continue
        data = (read(path / "stat") or "").split()
        if len(data) >= 11:
            result[path.name] = dict(
                read_sectors=int(data[2]),
                write_sectors=int(data[6]),
                active_ms=int(data[9]),
                queued_ms=int(data[10]),
                inflight=int(data[8]),
            )
    return result


def energy(root):
    return {
        p.name: dict(
            domain=read(p / "name"), uj=number(p / "energy_uj"), range_uj=number(p / "max_energy_range_uj")
        )
        for p in root.glob("*:*")
        if (p / "energy_uj").exists()
    }


def temperatures(root):
    values = {}
    for device in root.glob("hwmon*"):
        name = read(device / "name")
        if name not in ("coretemp", "k10temp", "zenpower", "nvme", "amdgpu", "acpitz"):
            continue
        for path in device.glob("temp*_input"):
            label = read(path.with_name(path.name.replace("_input", "_label")))
            raw = number(path)
            if raw is not None:
                values[f"{name}/{device.name}/{label or path.name}"] = raw / 1000
    return values


class Nvidia:
    """Use the installed NVML in the observer process, without invoking a CLI per sample."""

    def __init__(self):
        self.lib = None
        try:
            lib = ct.CDLL("libnvidia-ml.so.1")
            if lib.nvmlInit_v2() == 0:
                self.lib = lib
        except (OSError, AttributeError):
            pass

    def sample(self, pci):
        if self.lib is None:
            return {}
        handle = ct.c_void_p()
        try:
            if self.lib.nvmlDeviceGetHandleByPciBusId_v2(pci.encode("ascii"), ct.byref(handle)):
                return {}
            util, power = (ct.c_uint * 2)(), ct.c_uint()
            memory, temp = (ct.c_ulonglong * 3)(), ct.c_uint()
            data = {}
            if self.lib.nvmlDeviceGetUtilizationRates(handle, ct.byref(util)) == 0:
                data.update(busy_pct=util[0], memory_busy_pct=util[1])
            if self.lib.nvmlDeviceGetPowerUsage(handle, ct.byref(power)) == 0:
                data["power_w"] = power.value / 1000
            if self.lib.nvmlDeviceGetMemoryInfo(handle, ct.byref(memory)) == 0:
                data.update(vram_bytes=memory[0], vram_used_bytes=memory[2])
            if self.lib.nvmlDeviceGetTemperature(handle, 0, ct.byref(temp)) == 0:
                data["temp_c"] = temp.value
            return data
        except AttributeError:
            return {}


class Graphics:
    def __init__(self):
        self.nvidia = None

    def sample(self, root):
        result = {}
        for card in root.glob("card[0-9]*"):
            if not re.fullmatch(r"card\d+", card.name):
                continue
            dev = card / "device"
            pci = dev.resolve().name
            driver = (dev / "driver").resolve().name
            state = read(dev / "power/runtime_status")
            data = dict(driver=driver, card=card.name, state=state, busy_pct=None, power_w=None)
            if state != "suspended":
                if driver == "nvidia":
                    if self.nvidia is None:
                        self.nvidia = Nvidia()
                    data.update(self.nvidia.sample(pci))
                if driver == "amdgpu":
                    data["busy_pct"] = number(dev / "gpu_busy_percent")
                    data["vram_used_bytes"] = number(dev / "mem_info_vram_used")
                    data["vram_bytes"] = number(dev / "mem_info_vram_total")
                    for path in (dev / "hwmon").glob("*/power1_average"):
                        raw = number(path)
                        if raw is not None:
                            data["power_w"] = raw / 1e6
                if driver == "i915":
                    data["rc6_ms"] = number(card / "power/rc6_residency_ms")
                    data["frequency_mhz"] = number(card / "gt_act_freq_mhz")
                    data["throttled"] = number(card / "gt/gt0/throttle_reason_status")
            result[pci] = data
        return result


def parse_drm(text):
    fields = {
        k: v.strip()
        for line in text.splitlines()
        if line.startswith("drm-")
        for k, _, v in [line.partition(":")]
    }
    if not fields.get("drm-client-id") or not fields.get("drm-pdev"):
        return None
    engines = {}
    for key, value in fields.items():
        if not key.startswith("drm-engine-") or not re.fullmatch(r"\d+ ns", value):
            continue
        name = key.removeprefix("drm-engine-")
        capacity = fields.get("drm-engine-capacity-" + name, "1")
        if capacity.isdigit() and int(capacity) > 0:
            engines[name] = [int(value.split()[0]), int(capacity)]
    return fields["drm-pdev"], fields["drm-client-id"], engines
