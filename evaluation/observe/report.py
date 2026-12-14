"""Rebuild a load report from all snapshots. Nothing is filtered on the outcome."""

import gzip
import hashlib
import json
from collections import defaultdict
from statistics import median


def delta(a, b):
    return b - a if a is not None and b is not None and b >= a else None


def busy(before, after):
    if len(before) != 8 or len(after) != 8:
        return None
    changes = [delta(x, y) for x, y in zip(before, after)]
    if None in changes or not sum(changes):
        return None
    return 100 * (1 - (changes[3] + changes[4]) / sum(changes))


def stats(values):
    valid = [v for v in values if v is not None]
    if not valid:
        return None
    return dict(n=len(valid), low=min(valid), median=median(valid), high=max(valid))


def drm_load(before, after, seconds):
    totals = defaultdict(float)
    for key, client in after.items():
        previous = before.get(key, {}).get("engines", {})
        for name, (ticks, capacity) in client["engines"].items():
            if name not in previous or previous[name][1] != capacity:
                continue
            duration = delta(previous[name][0], ticks)
            if duration is not None:
                totals[name] += 100 * duration / (seconds * 1e9 * capacity)
    return dict(totals)


def devices(a, b, seconds, add):
    for name, drive in b["disks"].items():
        prev = a["disks"].get(name, {})
        for key, unit, factor in (
            ("read_sectors", "read_mib_s", 1 / 2048),
            ("write_sectors", "write_mib_s", 1 / 2048),
            ("active_ms", "active_pct", 0.1),
            ("queued_ms", "average_queue", 0.001),
        ):
            change = delta(prev.get(key), drive[key])
            if change is not None:
                add(f"disk/{name}/{unit}", change * factor / seconds)
    for name, domain in b["domains"].items():
        change = delta(a["domains"].get(name, {}).get("uj"), domain["uj"])
        if change is not None:
            add(f"power/{name}/{domain['domain']}_w", change / 1e6 / seconds)
    for pci, device in b["gpu"].items():
        label = f"gpu/{device['driver']}/{pci}"
        previous = a["gpu"].get(pci, {})
        sleep = delta(previous.get("rc6_ms"), device.get("rc6_ms"))
        if sleep is not None:
            add(label + "/outside_rc6_pct", 100 - sleep / (10 * seconds))
        visible = drm_load(a["drm"].get(pci, {}), b["drm"].get(pci, {}), seconds)
        for engine, value in visible.items():
            add(label + "/visible_" + engine + "_pct", value)


def interval(a, b, add):
    seconds = (b["ns"] - a["ns"]) / 1e9
    if seconds <= 0:
        raise ValueError("invalid sample order")
    add("sample_spacing_ms", seconds * 1000)
    for name, ticks in b["ticks"].items():
        add(name + "/busy_pct", busy(a["ticks"].get(name, []), ticks))
    changed = 0
    for name, details in b["cores"].items():
        previous = a["cores"].get(name, {})
        count = delta(previous.get("throttles"), details["throttles"])
        if count is not None:
            add(name + "/throttles", count)
            changed += count > 0
    for key, v in b["pressure_us"].items():
        d = delta(a["pressure_us"].get(key), v)
        if d is not None:
            add("pressure/" + key + "_pct", d / (seconds * 1e4))
    for key in ("tasks_created", "context_switches"):
        add(key, delta(a[key], b[key]))
    for key, v in b["vm"].items():
        add(key, delta(a["vm"].get(key), v))
    devices(a, b, seconds, add)
    return changed


def sample_values(row, add):
    for key in ("stat_missing", "fd_missing", "io_missing", "pids_seen", "running", "blocked"):
        add(key, row[key])
    add("scan_wall_ms", (row["end_ns"] - row["begin_ns"]) / 1e6)
    add("scan_cpu_ms", row["scan_cpu_ns"] / 1e6)
    total = row["kib"].get("MemTotal")
    available = row["kib"].get("MemAvailable")
    if total and available is not None:
        add("ram/used_pct", 100 * (1 - available / total))
    for key, value in row["kib"].items():
        add("ram/" + key + "_kib", value)
    for key, value in row["temperatures_c"].items():
        add("temperature/" + key + "_c", value)
    for key, value in row["cores"].items():
        add(key + "/khz", value["khz"])
    for pci, gpu in row["gpu"].items():
        for k, v in gpu.items():
            if k not in ("rc6_ms", "state", "driver", "card"):
                add(f"gpu/{gpu['driver']}/{pci}/{k}", v)
    for name, bat in row["power"]["batteries"].items():
        for key in ("percent", "flow_w", "energy_uwh"):
            add(f"battery/{name}/{key}", bat[key])


def conditions(row):
    return dict(
        ac=row["power"]["ac"],
        profile=row["power_profile"],
        platform=row["platform_profile"],
        online=sorted(row["cores"]),
        cpu_policy={k: [v["governor"], v["policy"]] for k, v in row["cores"].items()},
    )


def process_changes(a, b):
    for key, row in b["processes"].items():
        old = a["processes"].get(key)
        if old is not None:
            yield key, row[1], delta(old[3], row[3]), delta(old[7], row[7]), delta(old[8], row[8]), row[4]


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def analyze(path, *, private=False):
    series = defaultdict(list)

    def add(key, v):
        series[key].append(v)

    changes, gaps, risks, windows = [], set(), set(), []
    count = 0
    prev = last = end = header = None
    consumers = {}
    with gzip.open(path, "rt") as file:
        for line in file:
            data = json.loads(line)
            if end is not None:
                raise ValueError("records after final marker")
            if header is None:
                if data.get("schema") != "kern.host.v1":
                    raise ValueError("missing trace header")
                header = data
                continue
            if "finished" in data:
                end = data
                continue
            row = data["sample"]
            if data["index"] != count or not row["begin_ns"] <= row["ns"] <= row["end_ns"]:
                raise ValueError("damaged sample sequence")
            count += 1
            sample_values(row, add)
            observed = conditions(row)
            if prev is None:
                initial = observed
                start = row["ns"]
            else:
                values = {}

                def collect(k, v):
                    add(k, v)
                    if (
                        k in ("cpu/busy_pct", "ram/MemAvailable_kib", "tasks_created")
                        or k.startswith(("pressure/", "disk/", "power/", "gpu/"))
                        or k.endswith("/busy_pct")
                        and k.split("/")[0] in targets
                    ):
                        values[k] = v

                targets = {f"cpu{c}" for c in header["target_cpus"]}
                throttled = interval(prev, row, collect)
                windows.append(
                    dict(
                        start_ns=prev["ns"],
                        stop_ns=row["ns"],
                        throttled_cpus=throttled,
                        ac=row["power"]["ac"],
                        profile=row["power_profile"],
                        available_kib=row["kib"]["MemAvailable"],
                        loads=values,
                    )
                )
                if throttled:
                    risks.add("cpu_throttle_counter_increased")
                for key, value in observed.items():
                    if value != last[key]:
                        changes.append(dict(sample=count - 1, field=key))
                        risks.add(key + "_changed")
                if private:
                    for key, name, ticks, read, write, rss in process_changes(prev, row):
                        item = consumers.setdefault(
                            key,
                            dict(
                                key=key,
                                comm=name,
                                observed_cpu_ms=0,
                                read_bytes=None,
                                write_bytes=None,
                                max_rss_kib=0,
                            ),
                        )
                        item["max_rss_kib"] = max(item["max_rss_kib"], rss)
                        if ticks is not None:
                            item["observed_cpu_ms"] += ticks * 1000 / header["ticks_s"]
                        for field, val in (("read_bytes", read), ("write_bytes", write)):
                            if val is not None:
                                item[field] = (item[field] or 0) + val
            if row["power"]["ac"] is None:
                gaps.add("ac_state_unknown")
            if not row["platform_profile"] and not row["power_profile"]:
                gaps.add("power_profile_unknown")
            if row["stat_missing"] or row["io_missing"] or row["fd_missing"]:
                gaps.add("process_access_partial")
            if not row["domains"] or any(v["uj"] is None for v in row["domains"].values()):
                gaps.add("energy_counters_missing_or_restricted")
            if not row["gpu"] or any(g["busy_pct"] is None for g in row["gpu"].values()):
                gaps.add("gpu_utilization_partial")
            if not row["disks"]:
                gaps.add("disk_load_unknown")
            last = observed
            prev = row
    if (
        count < 2
        or not end
        or end["finished"] != count
        or not start <= end["start_ns"] <= end["stop_ns"] <= prev["ns"]
    ):
        raise ValueError("incomplete or unbracketed host trace")
    measures = {key: stats(values) for key, values in sorted(series.items())}

    def peak(key):
        return (measures.get(key) or {}).get("high")

    if peak("pressure/cpu_some_pct") is None:
        gaps.add("cpu_pressure_unknown")
    for resource in ("cpu", "memory", "io"):
        if (peak(f"pressure/{resource}_some_pct") or 0) > 5:
            risks.add(resource + "_pressure_over_5pct")
    if peak("sample_spacing_ms") > header["interval_ms"] * 2:
        risks.add("sampling_gap")
    if header["target_cpus"] and set(header["target_cpus"]) & set(header["affinity"]):
        risks.add("observer_shares_target_cpu")
    if end["observer_core_pct"] > 10:
        risks.add("observer_over_10pct_of_one_core")
    if not end["completed"]:
        risks.add("command_failed_or_incomplete")
    for win in windows:
        win["overlap_ns"] = max(0, min(win["stop_ns"], end["stop_ns"]) - max(win["start_ns"], end["start_ns"]))
    if count < 4:
        gaps.add("few_samples")
    if any(k.endswith("/throttled") and v and v["high"] for k, v in measures.items()):
        risks.add("gpu_throttle_observed")
    gaps.update(("no_wall_power_meter", "short_lived_processes_can_escape_sampling"))
    result = dict(
        scope="local development",
        acceptance="NOT_RUN",
        review="incomplete"
        if not end["completed"]
        else "review_conditions"
        if risks
        else "limited_observation",
        risks=sorted(risks),
        gaps=sorted(gaps),
        samples=count,
        initial=initial,
        changes=changes,
        trace_sha256=digest(path),
        observer=header,
        window=end,
        metrics=measures,
        intervals=windows,
    )
    if private:
        result["processes"] = sorted(consumers.values(), key=lambda x: -x["observed_cpu_ms"])
    return result


def trial_digest(metadata, trials):
    payload = dict(
        metadata=metadata, trials=[{k: v for k, v in t.items() if k != "intervals"} for t in trials]
    )
    return hashlib.sha256(
        json.dumps(payload, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def audit(path, private=False):
    from bisect import bisect_right

    record = json.loads(path.read_text())
    raw = path.with_name(record["raw_file"])
    if digest(raw) != record["trace_sha256"]:
        raise ValueError("raw observation digest differs")
    actual = analyze(raw, private=private)
    # The raw samples determine conditions. Summaries from earlier schemas must be rebuilt explicitly.
    if any(record.get(k) != v for k, v in actual.items() if k != "processes"):
        raise ValueError("host summary disagrees with raw observations")
    if trial_digest(record["metadata"], record["trials"]) != record["window"]["trials_sha256"]:
        raise ValueError("trials or metadata changed")
    previous = record["window"]["start_ns"]
    boundaries = [part["stop_ns"] for part in actual["intervals"]]
    for trial in record["trials"]:
        if not previous <= trial["start_ns"] <= trial["stop_ns"] <= record["window"]["stop_ns"]:
            raise ValueError("trial outside observation window or out of order")
        previous = trial["stop_ns"]
        expected = [bisect_right(boundaries, trial[k]) for k in ("start_ns", "stop_ns")]
        if expected != trial["intervals"]:
            raise ValueError("incorrect host window for trial")
    if private:
        record["processes"] = actual["processes"]
    return record
