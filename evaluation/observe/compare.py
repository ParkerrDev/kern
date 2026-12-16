"""Matched local contrasts. Never promote development results into acceptance scores."""

import re
from statistics import median

from evaluation.leaderboard.publish import check_sample
from evaluation.leaderboard.run import HERE, build
from evaluation.stats import load
from evaluation.stats.timings import ratios

from .report import audit, digest


def matched(data, host, peer):
    n = data["rounds"]
    if type(n) is not int or not 15 <= n <= 1000:
        raise ValueError("invalid block count")
    controls = "Tuned C gcc" in data["entries"]
    binary_gcd = any(name.startswith("Tuned C binary") for name in data["entries"])
    strided = any(name.startswith("Tuned C strided") for name in data["entries"])
    periodic = any(name.startswith("Tuned C periodic") for name in data["entries"])
    batched = any(name.startswith("Tuned C batched") for name in data["entries"])
    flags = dict(controls=controls, binary_gcd=binary_gcd, strided=strided, periodic=periodic, batched=batched)
    classic = not ({"Pomarlang", "Kova"} & data["entries"].keys())
    check_sample(data, n, classic=classic, zed="Zed" in data["entries"], **flags)
    if controls:
        for name, (_, source, command, run) in build(**flags).items():
            if name.startswith("Tuned C "):
                entry = data["entries"][name]
                if (entry["source"], entry["build"], entry["command"]) != (str(HERE / source), command, run):
                    raise ValueError("unexpected tuned control")
    if peer == "Kern" or (peer != "all" and peer not in data["entries"]):
        raise ValueError("choose a different implementation from the measured field")
    if not host["window"]["completed"] or host["observer"]["target_cpus"] != [data["cpu"]]:
        raise ValueError("wrong CPU or incomplete trial")
    # Older runs recorded only the timer source. When a binary digest
    # exists, require it on both sides of the observation.
    if "meter_sha256" in data or "meter_sha256" in host["metadata"]:
        meter = data.get("meter_sha256")
        if (not isinstance(meter, str) or not re.fullmatch("[0-9a-f]{64}", meter)
                or meter != host["metadata"].get("meter_sha256")):
            raise ValueError("observation mismatch for meter_sha256")
    for key in ("kern_sha256", "timer_sha256", "inputs", "entries", "rounds", "warmup", "seed"):
        if host["metadata"][key] != data[key]:
            raise ValueError(f"observation mismatch for {key}")
    jobs = [t for t in host["trials"] if t["group"] != "build"]
    if len(jobs) != len(data["runs"]):
        raise ValueError("different number of jobs")
    field = {}
    for position, (trial, row) in enumerate(zip(jobs, data["runs"])):
        block, task, name, wall, cpu, rss = row
        if not trial["completed"] or [
            trial["block"],
            trial["group"],
            trial["case"],
            trial["wall_ms"],
            trial["cpu_ms"],
            trial["peak_kib"],
        ] != [block, data["tasks"][task], name, wall, cpu, rss]:
            raise ValueError("raw measurement disagrees with the timed job")
        if block >= 0:
            field[block, task, name] = (position, row)
    if peer == "all":
        return {
            f"{name}/{key}": rows
            for name in data["entries"] if name != "Kern"
            for key, rows in pairs(data, field, name).items()
        }
    return pairs(data, field, peer)


def pairs(data, field, peer):
    n = data["rounds"]
    cells = {}
    for i, task in enumerate(data["tasks"]):
        for j, unit in enumerate(("wall_ms", "cpu_ms", "peak_kib"), 3):
            rows = []
            for b in range(n):
                a, x = field[b, i, "Kern"]
                z, y = field[b, i, peer]
                rows.append(
                    dict(
                        block=str(b),
                        candidate=x[j],
                        baseline=y[j],
                        candidate_ok=True,
                        baseline_ok=True,
                        first="candidate" if a < z else "baseline",
                    )
                )
            cells[task + "/" + unit] = rows
    return cells


def compare(path, peer):
    data, _ = load(path)
    side = path.with_name(path.name + ".host.json")
    if data.get("host_observation", {}).get("sha256") != digest(side):
        raise ValueError("missing or changed conditions report")
    host = audit(side)
    cells = matched(data, host, peer)
    result = dict(
        scope="development only",
        acceptance="NOT_RUN",
        peer=peer,
        blocks=data["rounds"],
        risks=host["risks"],
        gaps=host["gaps"],
        review=host["review"],
        sources=data["entries"] if peer == "all" else {k: data["entries"][k] for k in ("Kern", peer)},
        direction="Kern cost divided by peer cost",
        median_ratios={
            k: median(t["candidate"] for t in rows) / median(t["baseline"] for t in rows)
            for k, rows in cells.items()
        },
    )
    # Extended simultaneous comparisons need more than 10,000 draws to even
    # represent a single sample in each Bonferroni tail. Keep older runs stable.
    draws = 30_000 if len(cells) > 250 else 10_000
    result["paired_geometric"] = ratios(cells, list(cells), False, draws=draws) if data["rounds"] >= 30 else None
    result["limits"] = (
        "Conditional on one build, host, and fixed input mix. Repeated seeds and machine drift "
        "can correlate blocks. Simultaneous intervals cover only the selected comparison family. "
        "Below 30 paired blocks only medians are shown."
    )
    return result
