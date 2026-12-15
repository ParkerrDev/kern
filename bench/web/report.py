"""Regenerate or check the published tables. Never select runs or drop outliers."""
import argparse
import hashlib
import json
import math
import re
from pathlib import Path
from statistics import median

from build import CASES, OUT, SRC
from allocation import COPIES, LAYOUTS, groups, LABELS as CONTROLS
from counter_memory import identity, prepare, verify_pair, sources as counter_sources
import count_matched as matched
import normalize_report
import events_report
import signs_report
import rows_report
import carry_report
import arrays_report
import unroll_report
import delivery_report
import vectors_report
import pixels_report
import canvas_report
import check_halfwords
import swizzle_report
import q15_report
import hoist_report
import stack_frames_report
import palette_report
import six_report
import fills_report
import suffix_report
import radii_report
import groups_report
import repeated_report
import tiles_report
import broadcast_report
import frame_buffer_report
from prior_sdk import before_arrays
import record_report
import field_report
import scan_report
import span_report
import sum_report
import bound_report
import scan_vector_report
import placement_report
import long_report
import block_report
import reduce_report
import exit_report
import filter_report
import pair_report
import triple_report
import channel_report
import byte_report
import predicate_report
import shuffle_report
import weight_report
import point_report
import wide_report
import refill_report
import rolling_report
import window_report
import cursor_report
import reject_report
import transition_report
import window_span_report
import window_order_report
import window_resume_report
import window_sparse_report
import window_pairs_report
import window_triples_report
from count_pair import PREVIOUS, previous_driver
from count_control import CASES as SWAPS, SLOTS
from files import LABELS, hashes as file_hashes
from footprint import BASE, COLUMNS as COLUMN_MODULES, FILTERS as FILTER_MODULES, POINTS, WINDOWS, verify as verify_sdk
from paired import BEFORE, TASKS
from transport import ENGINES, hashes

LANGUAGES = ("Kern", "C", "C++", "Rust", "Zig", "AssemblyScript")
RUNTIMES = dict(node="Node", chromium="Chromium", firefox="Firefox", webkit="WebKit")
START = "<!-- web results -->"
END = "<!-- end web results -->"
PRIVATE = "fa835b3"


def read(name):
    data = json.loads((SRC / name).read_text())
    if "conditions" not in data or data.get("missing"):
        raise ValueError(f"Missing host or compiler coverage in {name}")
    return data


def require_keys(mapping, keys):
    if set(mapping) != set(keys):
        raise ValueError(f"Unexpected coverage {list(mapping)}. Expected {list(keys)}")


def check(row, rounds, path=None):
    if len(row["ms"]) != rounds or not all(math.isfinite(x) and x > 0 for x in row["ms"]):
        raise ValueError(f"Missing or invalid measurement in {row}")
    if not re.fullmatch("[0-9a-f]{64}", row["sha256"]) or row["bytes"] <= 0:
        raise ValueError("Invalid module identity")
    if path:
        code = path.read_bytes()
        if len(code) != row["bytes"] or hashlib.sha256(code).hexdigest() != row["sha256"]:
            raise ValueError(f"Rebuilt bytes differ from the recorded module in {path}")


def table(labels, rows):
    def line(values):
        return "| " + " | ".join(map(str, values)) + " |"
    return "\n".join([line(labels), line(["---"] + ["---:"] * (len(labels)-1)),
                      *[line(row) for row in rows]])


def costs(identities):
    builds, startup = read("cost.json"), read("startup.json")
    if builds["versions"] != startup["versions"]:
        raise ValueError("Tool versions changed between builds and startup")
    for suite, rounds, mode in ((builds, 15, "build"), (startup, 31, "startup")):
        require_keys(suite["samples"], LANGUAGES)
        if suite["mode"] != mode or suite["rounds"] != rounds or len(suite["order"]) != rounds:
            raise ValueError(f"Unexpected {mode} protocol")
        for order in suite["order"]:
            if sorted(order) != sorted(LANGUAGES):
                raise ValueError(f"Incomplete {mode} block")
        for name, sample in suite["samples"].items():
            if len(sample["runs"]) != rounds or sample["leaf"] != identities["ripples", name][1]:
                raise ValueError(f"Incomplete or mismatched {name} {mode} records")
            for row in sample["runs"]:
                if any(type(v) is not int or v < 0 for v in row.values()):
                    raise ValueError(f"Invalid {mode} cost for {name}")
                if mode == "startup" and row["total_ns"] != sum(
                        row[k] for k in ("module_ns", "instance_ns", "call_ns")):
                    raise ValueError(f"Inconsistent startup total for {name}")
    build_rows, cold_rows = [], []
    for name in LANGUAGES:
        code, first = (suite["samples"][name] for suite in (builds, startup))
        if not all(code[k] == first[k] for k in ("sha256", "gzip", "bytes")):
            raise ValueError(f"Startup used a different artifact for {name}")
        ms = [row["ns"] / 1e6 for row in code["runs"]]
        cpu = [row["cpu_us"] / 1e3 for row in code["runs"]]
        rss = [row["maxrss_kib"] / 1024 for row in code["runs"]]
        build_rows.append([name, f"{median(ms):.2f}", f"{min(ms):.2f} to {max(ms):.2f}",
                           f"{median(cpu):.2f}", f"{median(rss):.1f}", code["bytes"], code["gzip"]])
        us = [row["total_ns"] / 1e3 for row in first["runs"]]
        cold_rows.append([name, f"{median(us):.2f}", f"{min(us):.2f} to {max(us):.2f}",
                          first["runs"][0]["exported_memory_bytes"]])
    return ["## Build and download for one pixel function",
            table(["Language", "Build ms", "Range ms", "CPU ms", "Peak MiB", "Bytes", "Gzip bytes"], build_rows),
            f"## First pixel on Node {startup['versions']['node']}",
            table(["Language", "Median µs", "Range µs", "Exported memory bytes"], cold_rows)]


def check_input(drivers, data, rebuilt):
    if data["sources"] != counter_sources():
        raise ValueError("Counter harness changed")
    require_keys(drivers, data["modules"])
    for label, driver in drivers.items():
        module = data["modules"][label]
        for item in (driver, driver["code"]):
            if item["bytes"] <= 0 or not re.fullmatch("[0-9a-f]{64}", item["sha256"]):
                raise ValueError(f"Invalid driver identity for {label}")
        if driver["bytes"] != module["bytes"] + 13 or driver["code"]["bytes"] >= module["bytes"]:
            raise ValueError(f"Invalid import size for {label}")
        if rebuilt:
            base = OUT / "count" / f"{label}.driver.wasm"
            common = base.with_suffix(".input.wasm")
            same_binary(module, dict(bytes=base.stat().st_size,
                                     sha256=hashlib.sha256(base.read_bytes()).hexdigest()))
            if driver != verify_pair(base.read_bytes(), common.read_bytes()):
                raise ValueError(f"Changed input driver for {label}")


def check_layout(trial, names, layout="common", reverse=False, occupied=0):
    order = list(names)
    if reverse:
        order.reverse()
    expected = dict(layout=layout, construction=order, occupied=occupied,
                    memories=1 if layout == "common" else len(order))
    if trial["allocation"] != expected:
        raise ValueError("Changed allocation order or memory layout")


def count_trial(file, rebuilt, *, legacy=False, vary=False, common=False):
    data = read(file)
    variants = ("", " SIMD", " wide") if legacy else ("", " SIMD", " wide", " aligned")
    labels = ["Kern", "Kern SIMD", *(base + v for base in ("C", "C++") for v in variants),
              "Rust", "Zig", "Zig SIMD", "AssemblyScript", "AssemblyScript SIMD"]
    passes = ({"64": 524288, "1021": 131072, "65536": 4096, "524309": 512} if vary else
              {"4093": 65536, "1048576": 256})
    validation = 9946 if legacy else 16926 if vary else 11550
    inputs = (65536, 15, 0x5ec1b9d3) if vary else (65539, 0, 0x41424344)
    require_keys(data["engines"], RUNTIMES)
    require_keys(data["modules"], labels)
    if common:
        check_input(data["drivers"], data, rebuilt)
    for engine, trial in data["engines"].items():
        if common:
            check_layout(trial, data["modules"])
        if not legacy and (trial["pointer"], trial["mask"], trial["startSeed"]) != inputs:
            raise ValueError(f"Wrong byte count input in {engine}")
        if (trial["rounds"], trial["validationChecks"], trial["passes"]) != (15, validation, passes):
            raise ValueError(f"Incomplete byte count protocol in {engine}")
        if trial["checks"] != validation + 18 * len(labels) * sum(passes.values()):
            raise ValueError(f"Wrong number of byte count checks in {engine}")
        require_keys(trial["samples"], passes)
        require_keys(trial["order"], passes)
        for size, rows in trial["samples"].items():
            order = trial["order"][size]
            if len(order) != 15 or any(sorted(block) != sorted(labels) for block in order):
                raise ValueError(f"Missing byte count implementation in {engine}")
            require_keys(rows, labels)
            for name, values in rows.items():
                module = data["modules"][name]
                path = OUT / "count" / f"{name}.driver.wasm" if rebuilt else None
                check(dict(module, ms=values), 15, path)
                if rebuilt:
                    original = name if name.startswith("Kern") else name.split()[0]
                    binary = (OUT / "count" / f"{original}.wasm").read_bytes()
                    if hashlib.sha256(binary).hexdigest() != module["original_sha256"]:
                        raise ValueError(f"Changed {name} source module")
    return labels, data


def allocation_tables(reference, prefix=""):
    control = read(prefix + "allocation.json")
    require_keys(control["engines"], RUNTIMES)
    if control["copies"] != COPIES:
        raise ValueError("Expected eight copies of each control")
    for field in ("versions", "system", "machine", "sources"):
        if control[field] != reference[field]:
            raise ValueError(f"Changed {field} in allocation study")
    for field in ("drivers", "modules"):
        if control[field] != {k: reference[field][k] for k in CONTROLS}:
            raise ValueError(f"Changed {field} in allocation study")
    samples = []
    for key, title in RUNTIMES.items():
        trials = control["engines"][key]
        require_keys(trials, LAYOUTS)
        fixed = reference["engines"][key]
        for layout, settings in LAYOUTS.items():
            trial = trials[layout]
            check_layout(trial, COPIES, *settings)
            for attr in ("version", "rounds", "passes", "pointer", "mask", "startSeed"):
                if trial[attr] != fixed[attr]:
                    raise ValueError(f"Different {attr} in allocation study")
            if trial["validationChecks"] != 12832 or trial["checks"] != 12832 + 18*16*sum(fixed["passes"].values()):
                raise ValueError("Incomplete allocation checks")
            if trial["order"] != trials["common"]["order"]:
                raise ValueError("Allocation study changed timing order")
            require_keys(trial["order"], fixed["passes"])
            require_keys(trial["samples"], fixed["passes"])
            for size, results in trial["samples"].items():
                order = trial["order"][size]
                if len(order) != 15 or any(sorted(block) != sorted(COPIES) for block in order):
                    raise ValueError("Incomplete allocation rounds")
                require_keys(results, COPIES)
                for name, values in results.items():
                    check(dict(control["drivers"][COPIES[name]], ms=values), 15)
            samples.append([title, layout, *(f"{v:.3f}" for name in CONTROLS
                             for v in groups(trial, "1048576", name))])
    return ["## Does allocation order matter?",
            "Median milliseconds per 256 calls on 1 MiB. Each half contains four copies of each "
            "implementation, with 15 rounds per copy. First and last refer to construction order. "
            "All five runs use the same timed order. [Both sizes and every round](allocation.json).",
            table(["Engine", "Layout", "Kern first", "Kern last", "C first", "C last"], samples)]


def count_pairs(reference, rotating, baseline, rebuilt):
    names = (PREVIOUS, "Kern")
    drivers = {k: d["drivers"]["Kern SIMD"] for k,d in zip(names, (baseline, reference))}
    native = json.loads((SRC / "v8.json").read_text())["tasks"]["common"]
    require_keys(native, names)
    for name in names:
        same_binary(native[name], drivers[name])
        if native[name]["instruction_bytes"] <= 0:
            raise ValueError("Missing optimized counter disassembly")
    if rebuilt:
        if prepare(previous_driver())[1] != drivers[PREVIOUS]:
            raise ValueError("Previous SIMD implementation changed")
    trials = [read(f"count-pair{suffix}.json") for suffix in ("", "2", "3")]
    for data in trials:
        if data["drivers"] != drivers or data["runner"] != identity((SRC / "count_pair.py").read_bytes()):
            raise ValueError("Counter trial used a different runner or driver")
        for attr in ("machine", "system", "sources"):
            if data[attr] != reference[attr]:
                raise ValueError(f"Changed {attr} during paired trials")
        require_keys(data["engines"], RUNTIMES)
        for key, runs in data["engines"].items():
            require_keys(runs, ("0-fixed", "0-rotating", "8-fixed", "8-rotating"))
            for mode, trial in runs.items():
                vary = mode.endswith("rotating")
                source = (rotating if vary else reference)["engines"][key]
                check_layout(trial, names, occupied=int(mode[0]))
                for attr in ("version", "rounds", "passes", "pointer", "mask", "startSeed"):
                    if source[attr] != trial[attr]:
                        raise ValueError(f"Paired counter changed {attr}")
                checks = 2372 if vary else 1604
                if trial["validationChecks"] != checks or trial["checks"] != checks + 36 * sum(source["passes"].values()):
                    raise ValueError("Incomplete paired counter checks")
                require_keys(trial["samples"], source["passes"])
                require_keys(trial["order"], source["passes"])
                for size, results in trial["samples"].items():
                    order = trial["order"][size]
                    if len(order) != 15 or any(sorted(block) != sorted(names) for block in order):
                        raise ValueError("Missing paired counter")
                    require_keys(results, names)
                    for name, values in results.items():
                        check(dict(drivers[name], ms=values), 15)
    return [*count_pair_tables(trials, names), *swap_tables(reference, rotating, drivers)]


def swap_tables(reference, rotating, drivers):
    data = read("count-control.json")
    if data["drivers"] != drivers or data["runner"] != identity((SRC / "count_control.py").read_bytes()):
        raise ValueError("Unexpected driver or runner in swap control")
    for field in ("system", "machine", "sources"):
        if data[field] != reference[field]:
            raise ValueError(f"Changed {field} in swap control")
    require_keys(data["engines"], ("webkit", "firefox"))
    rows = []
    for engine, trials in data["engines"].items():
        pairs = [(t["left"], t["right"]) for t in trials]
        if sorted(pairs) != sorted(SWAPS):
            raise ValueError("Missing counter swap")
        for record in trials:
            row = [RUNTIMES[engine], record["left"], record["right"]]
            for mode, source, validation, size in (("rotating", rotating, 2372, "64"),
                                                  ("fixed", reference, 1604, "1048576")):
                trial = record[mode]
                check_layout(trial, SLOTS)
                fixed = source["engines"][engine]
                for attr in ("version", "pointer", "mask", "startSeed", "passes"):
                    if fixed[attr] != trial[attr]:
                        raise ValueError(f"Counter swap changed {attr}")
                expected = validation + 48 * len(SLOTS) * sum(fixed["passes"].values())
                if (trial["rounds"], trial["validationChecks"], trial["checks"]) != (45, validation, expected):
                    raise ValueError("Incomplete swap control")
                if trial["order"] != trials[0][mode]["order"]:
                    raise ValueError("Timing schedule changed between swaps")
                require_keys(trial["order"], fixed["passes"])
                require_keys(trial["samples"], fixed["passes"])
                for n, results in trial["samples"].items():
                    order = trial["order"][n]
                    if len(order) != 45 or any(sorted(pair) != list(SLOTS) for pair in order):
                        raise ValueError("Unexpected swap schedule")
                    require_keys(results, SLOTS)
                    for slot in SLOTS:
                        check(dict(drivers[record[slot]], ms=results[slot]), 45)
                row.extend(f"{median(trial['samples'][size][slot]):.3f}" for slot in SLOTS)
            rows.append(row)
    return ["## Counter swap controls",
            "Each pair uses one input and an identical shuffled schedule across 45 rounds. "
            "The last four columns show block medians in milliseconds. "
            "The [full record](count-control.json) retains all six sizes.",
            table(["Engine", "Left", "Right", "64 B left", "64 B right", "1 MiB left", "1 MiB right"], rows)]


def count_pair_tables(trials, names):
    for occupied in (0, 8):
        rows = []
        for key, engine in RUNTIMES.items():
            for size in ("64", "1021", "4093", "65536", "524309", "1048576"):
                mode = f"{occupied}-" + ("fixed" if size in ("4093","1048576") else "rotating")
                records = [sample["engines"][key][mode]["samples"][size] for sample in trials]
                pairs = [(round(a,3),round(b,3)) for record in records
                         for a,b in zip(*(record[name] for name in names), strict=True)]
                old, new = (median(column) for column in zip(*pairs))
                rows.append([engine, f"{int(size):,}", f"{old:.3f}", f"{new:.3f}", f"{100*(new/old-1):+.1f}%",
                             sum(a>b for a,b in pairs), sum(a==b for a,b in pairs), sum(a<b for a,b in pairs)])
        yield f"## Paired counters with {occupied} prior memories"
        yield ("Block medians in milliseconds over three trials of 15 rounds each. Both versions use "
               "the same memory. Faster and slower compare the current compiler with its predecessor "
               "in each round. Times are rounded to the nearest microsecond.")
        yield table(["Engine", "Bytes", PREVIOUS, "Current", "Change", "Faster", "Equal", "Slower"], rows)


def matched_tables(fixed, rotating, rebuilt):
    data = read("count-matched.json")
    drivers = data["drivers"]
    require_keys(drivers, matched.PEERS)
    require_keys(data["engines"], RUNTIMES)
    require_keys(data["versions"], ("clang", "clang++", "wasm-ld"))
    for name, version in data["versions"].items():
        if version != fixed["versions"][name]:
            raise ValueError(f"Changed matched compiler {name}")
    if (data["sources"] != matched.fingerprints() or data["affinity"] != data["conditions"]["affinity"]
            or len(data["affinity"]) != 1 or data["conditions"]["samples"] < 2):
        raise ValueError("Unexpected matched counter sources or host record")
    if any(data[key] != fixed[key] for key in ("machine", "system")):
        raise ValueError("Different matched counter platform")
    native = json.loads((SRC / "v8.json").read_text())["tasks"]["matched"]
    require_keys(native, drivers)
    for label, driver in drivers.items():
        same_binary(native[label], driver)
    for label in matched.PEERS[:3]:
        if drivers[label] != fixed["drivers"][label]:
            raise ValueError(f"Changed reference counter {label}")
    if drivers["C paired"] != drivers["C++ paired"] or drivers["C paired"] in fixed["drivers"].values():
        raise ValueError("Expected one new, identical pair of Clang drivers")
    if rebuilt:
        versions, current, _ = matched.prepare_study()
        if current != drivers or versions != data["versions"]:
            raise ValueError("Rebuilt matched drivers changed")
    rows = []
    for engine, trials in data["engines"].items():
        require_keys(trials, matched.ORDERS)
        by_size = {}
        for mode, ref in (("rotating", rotating), ("fixed", fixed)):
            source = ref["engines"][engine]
            for order, labels in matched.ORDERS.items():
                require_keys(trials[order], ("fixed", "rotating"))
                check_matched_trial(trials[order][mode], labels, drivers, source)
            for size in source["passes"]:
                pair = [trials[key][mode] for key in matched.ORDERS]
                mirror = dict(zip(matched.PEERS, reversed(matched.PEERS)))
                expected = [[mirror[n] for n in row] for row in pair[0]["order"][size]]
                if pair[1]["order"][size] != expected:
                    raise ValueError("Timing slots did not mirror")
                a, b = pair
                values = [f"{median(a['samples'][size][n] + b['samples'][size][n]):.3f}"
                          for n in matched.PEERS]
                by_size[int(size)] = values
        rows.extend([RUNTIMES[engine], f"{size:,}", *by_size[size]] for size in sorted(by_size))
    return ["## Matched reduction in Kern and Clang",
            "Median milliseconds per block across two runs of 21 rounds each. "
            "The second schedule mirrors the first. C paired and C++ paired use identical bytes. "
            "Their difference gives one indication of timing noise. "
            "[All rounds and check counts](count-matched.json) include the call counts for each size.",
            table(["Engine", "Bytes", "Kern", "C aligned", "AssemblyScript", "C paired", "C++ paired"], rows)]


def check_matched_trial(trial, labels, drivers, source):
    check_layout(trial, labels)
    for field in ("version", "pointer", "mask", "startSeed", "passes"):
        if trial[field] != source[field]:
            raise ValueError(f"Changed matched counter {field}")
    rounds = matched.ROUNDS
    # Every original here is a driver, so each validation invokes the same public ABI.
    validation = len(labels) * (1186 if source["mask"] else 802)
    checks = validation + (rounds + 3) * len(labels) * sum(source["passes"].values())
    if (trial["rounds"], trial["validationChecks"], trial["checks"]) != (rounds, validation, checks):
        raise ValueError("Incomplete matched counter checks")
    require_keys(trial["samples"], source["passes"])
    require_keys(trial["order"], source["passes"])
    for size, results in trial["samples"].items():
        require_keys(results, labels)
        order = trial["order"][size]
        if len(order) != rounds or any(sorted(block) != sorted(labels) for block in order):
            raise ValueError("Missing matched counter")
        for name, values in results.items():
            check(dict(drivers[name], ms=values), rounds)


def counts(rebuilt):
    labels, final = count_trial("count.json", rebuilt, common=True)
    _, varied = count_trial("count-offsets.json", rebuilt, vary=True, common=True)
    _, baseline = count_trial(f"history/{PREVIOUS}/count.json", False, common=True)
    _, standard = count_trial(f"history/{PREVIOUS}/count-offsets.json", False, vary=True, common=True)
    _, private = count_trial(f"history/{PRIVATE}/count.json", False)
    _, rotating = count_trial(f"history/{PRIVATE}/count-offsets.json", False, vary=True)
    if final["drivers"] != varied["drivers"] or baseline["drivers"] != standard["drivers"]:
        raise ValueError("Input drivers changed between counter runs")
    allocation_tables(baseline, f"history/{PREVIOUS}/")
    _, prior = count_trial(f"history/{BASE}/count.json", False)
    _, prior_offsets = count_trial(f"history/{BASE}/count-offsets.json", False, vary=True)
    _, previous = count_trial(f"history/{BEFORE}/count.json", False)
    _, offsets = count_trial(f"history/{BEFORE}/count-offsets.json", False, vary=True)
    old_labels, paired = count_trial("count-paired.json", False, legacy=True)
    _, first = count_trial("count-first.json", False, legacy=True)
    _, busy = count_trial("count-contention.json", False, legacy=True)
    for field in ("modules", "versions", "system", "machine"):
        if not private[field] == rotating[field] == baseline[field] == standard[field]:
            raise ValueError(f"Changed {field} in memory comparison")
        if field != "modules" and final[field] != baseline[field]:
            raise ValueError(f"Changed {field} during counter optimization")
        if (busy[field] != paired[field] or varied[field] != final[field] or
                offsets[field] != previous[field] or prior_offsets[field] != prior[field]):
            raise ValueError(f"Byte counter repeat changed {field}")
    for label in labels:
        if label != "Kern SIMD" and previous["modules"][label] != prior["modules"][label]:
            raise ValueError(f"Unexpected change to {label} counter")
        same_binary(baseline["modules"][label], prior["modules"][label])
        if label != "Kern SIMD" and (final["modules"][label] != baseline["modules"][label] or
                                     final["drivers"][label] != baseline["drivers"][label]):
            raise ValueError(f"Unexpected change to {label} during SIMD tuning")
        if not label.startswith("Kern") and final["modules"][label] != prior["modules"][label]:
            raise ValueError(f"Changed {label} module between linker trials")
    for key in RUNTIMES:
        if any(other["engines"][key]["version"] != final["engines"][key]["version"]
               for other in (busy, first, paired, varied, previous, offsets, prior, prior_offsets,
                             private, rotating, baseline, standard)):
            raise ValueError(f"Different {key} versions across byte count runs")
        if busy["engines"][key]["order"] != paired["engines"][key]["order"]:
            raise ValueError(f"Different run order in {key}")
    if any(v["versions"] != final["versions"] for v in (first, paired, previous, prior)):
        raise ValueError("Different compilers between byte counter runs")
    for label in old_labels:
        if label == "Kern SIMD":
            if len({d["modules"][label]["sha256"] for d in (first, paired, previous, baseline, final)}) != 5:
                raise ValueError("Expected five different SIMD implementations")
        elif (first["modules"][label] != paired["modules"][label] or
              paired["modules"][label]["sha256"] != final["modules"][label]["sha256"]):
            raise ValueError(f"The {label} byte counter changed between runs")
    summaries = []
    for revision, runs in ((BASE, (prior, prior_offsets)), (PRIVATE, (private, rotating)),
                           (PREVIOUS, (baseline, standard)), ("Current", (final, varied))):
        for key, title in RUNTIMES.items():
            # Chromium can report the same timer tick as 3.699999999 and
            # 3.700000003. Compare at the precision printed in the tables.
            pairs = [(round(median(rows["Kern SIMD"]), 3), min(round(median(v), 3) for n,v in rows.items()
                                                               if not n.startswith("Kern")))
                     for run in runs for rows in run["engines"][key]["samples"].values()]
            summaries.append([revision, title, sum(x < y for x,y in pairs),
                              sum(x == y for x,y in pairs), sum(x > y for x,y in pairs)])
        rows = summaries[-len(RUNTIMES):]
        summaries.append([revision, "Total", *(sum(col) for col in list(zip(*rows))[2:])])
    return ["## Repeating the same byte counters",
            "Each row compares six size medians to the best peer median. The two earlier runs allocated "
            "a private memory for each driver. The last two runs give all drivers the same memory. "
            "The Wasm function bodies are identical across the first three runs. Only Kern SIMD "
            "changed in the last run. Times are rounded to the "
            "nearest microsecond before comparison so floating point residue cannot decide a tie.",
            table(["Run", "Engine", "Faster", "Equal", "Slower"], summaries),
            *matched_tables(final, varied, rebuilt), *allocation_tables(final),
            *count_pairs(final, varied, baseline, rebuilt),
            *count_tables(final, labels, "fixed start"), *count_tables(varied, labels, "rotating starts")]


def count_tables(data, labels, mode):
    for size, passes in data["engines"]["node"]["passes"].items():
        rows = []
        for label in labels:
            module = data["modules"][label]
            row = [label, "yes" if module["vector"] else "no", data["drivers"][label]["bytes"]]
            for key in RUNTIMES:
                samples = data["engines"][key]["samples"][size][label]
                row.append(f"{median(samples):.3f}")
            rows.append(row)
        yield f"## Byte count at {int(size):,} bytes, {mode}"
        yield f"Median milliseconds for {passes:,} calls. Lower is faster."
        yield table(["Implementation", "Vector", "Driver bytes", *RUNTIMES.values()], rows)


def same_binary(row, expected):
    if any(row[k] != expected[k] for k in ("sha256", "bytes")):
        raise ValueError("The measurement refers to a different binary")


def check_pair(data, key, reference, originals):
    labels = (BEFORE, "Kern")
    scalar, count = (data["engines"][key][k] for k in ("scalar", "count"))
    version = reference["engines"][key]["version"]
    if (scalar["version"], scalar["rows"], scalar["passes"], scalar["rounds"]) != (version,32768,768,15):
        raise ValueError(f"Unknown scalar protocol in {key}")
    require_keys(scalar["samples"], TASKS)
    for task, peers in scalar["samples"].items():
        require_keys(peers, labels)
        for label, row in peers.items():
            check(row, 15)
            same_binary(row, originals[label][task]["Kern"])
    baseline = reference["engines"][key]
    for field in ("passes", "pointer", "mask", "startSeed", "rounds", "version"):
        if count[field] != baseline[field]:
            raise ValueError(f"Changed paired counter protocol in {key}")
    if count["validationChecks"] != 2372 or count["checks"] != 2372 + 36 * sum(count["passes"].values()):
        raise ValueError(f"Unexpected paired counter checks in {key}")
    require_keys(count["order"], count["passes"])
    require_keys(count["samples"], count["passes"])
    for size, peers in count["samples"].items():
        require_keys(peers, labels)
        order = count["order"][size]
        if len(order) != 15 or any(sorted(b) != sorted(labels) for b in order):
            raise ValueError(f"Bad paired round in {key}")
        for label, values in peers.items():
            check(dict(data["modules"][label], ms=values), 15)
    return {**{task: [row[label]["ms"] for label in labels] for task, row in scalar["samples"].items()},
            **{size: [row[label] for label in labels] for size, row in count["samples"].items()}}


def paired_tables():
    paths = {BEFORE: f"history/{BEFORE}/", "Kern": ""}
    originals = {k: read(p + "samples.json")["engines"]["node"]["samples"] for k,p in paths.items()}
    counters = {BEFORE: read(f"history/{BEFORE}/count-offsets.json"),
                "Kern": read(f"history/{PREVIOUS}/count-offsets.json")}
    trials = [read(f"paired{suffix}.json") for suffix in ("", "2", "3")]
    for data in trials:
        require_keys(data["modules"], paths)
        require_keys(data["engines"], RUNTIMES)
        for label, module in data["modules"].items():
            same_binary(module, counters[label]["modules"]["Kern SIMD"])
    native = json.loads((SRC / "v8.json").read_text())
    if native["node"] != counters["Kern"]["engines"]["node"]["version"]:
        raise ValueError("Changed V8 runtime")
    for task in (*TASKS, "count"):
        current = read("count.json")["modules"] if task == "count" else originals["Kern"][task]
        old = trials[0]["modules"][BEFORE] if task == "count" else originals[BEFORE][task]["Kern"]
        require_keys(native["tasks"][task], [BEFORE, *current])
        for label, item in {BEFORE: old, **current}.items():
            same_binary(native["tasks"][task][label], item)
    rows = []
    for key, name in RUNTIMES.items():
        repeats = [check_pair(t, key, counters["Kern"], originals) for t in trials]
        for task in repeats[0]:
            pairs = [p for run in repeats for p in zip(*run[task], strict=True)]
            old, new = (median(column) for column in zip(*pairs))
            wins = sum(a > b for a,b in pairs)
            ties = sum(a == b for a,b in pairs)
            label = task.capitalize() if task in TASKS else f"Count {int(task):,} B"
            rows.append([name, label, f"{old:.3f}", f"{new:.3f}", f"{100*(new/old-1):+.1f}%",
                         wins, ties, len(pairs)-wins-ties])
    return ["## Same-run comparison with the previous compiler",
            "Each row pools three runs of 15 paired rounds. Times are block medians in milliseconds. "
            "The percentage compares medians. The last three columns count individual rounds for the new compiler.",
            table(["Engine", "Task", BEFORE, PREVIOUS, "Change", "Faster", "Equal", "Slower"], rows)]


def transport(rebuilt):
    modes = ("local", "clone", "transfer", "buffer", "stream", "blob")
    rows = []
    for filename in ("transport-first.json", f"history/{BEFORE}/transport.json",
                     f"history/{BASE}/transport.json", f"history/{PREVIOUS}/transport.json", "transport.json"):
        current = filename == "transport.json"
        reference = f"history/{BEFORE}/count.json" if filename == "transport-first.json" else filename.replace(
            "transport.json", "count.json")
        identity = read(reference)["modules"]["Kern SIMD"]["original_sha256"]
        data = read(filename)
        names = modes[:-1] if filename == "transport-first.json" else modes
        require_keys(data["engines"], ENGINES)
        if data["setup"] != dict(length=8 << 20, calls=4, seed=0x7b41ac53, rounds=15):
            raise ValueError("Unexpected transport protocol")
        if data["sha256"] != identity:
            raise ValueError("Transport test used a different counter")
        if current and rebuilt and data["sources"] != before_arrays(hashes()):
            raise ValueError("The transport benchmark or SDK changed")
        path = OUT / "count" / "Kern SIMD.wasm" if current and rebuilt else None
        for key in ENGINES:
            trial = data["engines"][key]
            if "blob" in names and trial["sourceReads"] != (72 if key == "webkit" else 0):
                raise ValueError(f"Review which thread read the Blob in {key}")
            if trial["checks"] != 18 * 4 * len(names) or trial["expected"] != [32744, 32660, 32897, 32953]:
                raise ValueError(f"Invalid transport check count or reference for {key}")
            if len(trial["order"]) != 15 or any(sorted(x) != sorted(names) for x in trial["order"]):
                raise ValueError(f"Missing transport measurement for {key}")
            require_keys(trial["samples"], names)
            row = [f"{RUNTIMES[key]} {trial['version']}"]
            for mode in names:
                values = trial["samples"][mode]
                check(dict(sha256=identity, bytes=data["bytes"], ms=values), 15, path)
                row.append(f"{median(values):.2f}")
            if current:
                rows.append(row)
    return ["## Browser input time in milliseconds",
            "Median for four consecutive 8 MiB inputs, including computation and output. Lower is faster.",
            table(["Browser", "Local", "Clone", "Transfer", "Buffer Blob", "Stream chunks", "Send Blob"], rows)]


def check_file_trial(data, previous, current, rebuilt, *, archived=False):
    wasm = LABELS if current else tuple(label for label in LABELS if label != "Kern consume")
    if previous:
        wasm = tuple(label for label in wasm if label != "Kern read")
    block = data["fixture"]["block"]
    calls = data["fixture"]["bytes"] // block
    if current:
        sources = before_arrays(file_hashes())
        if archived:
            sources["chunks.mjs"] = normalize_report.archived_sdk()
        if data["sources"] != sources:
            raise ValueError("File runner or SDK changed")
        same_binary(data["modules"]["Kern consume"], data["modules"]["Kern SIMD"])
    labels = (*wasm, "JavaScript")
    modes = ("file", "resident")
    require_keys(data["engines"], RUNTIMES)
    require_keys(data["modules"], wasm)
    if data["rounds"] != 15:
        raise ValueError("Expected 15 file rounds")
    for key, trial in data["engines"].items():
        if trial["checks"] != 18 * 5 * len(labels):
            raise ValueError(f"Incomplete file checks in {key}")
        require_keys(trial["memory"], wasm)
        for label, size in trial["memory"].items():
            copied = label == "Kern read" or (previous and label == "Kern SIMD")
            if size != (3 if copied and block == 65536 else 2) * 65536:
                raise ValueError(f"Unexpected Wasm capacity for {label} in {key}")
        for field in ("order", "samples", "chunks"):
            require_keys(trial[field], modes)
        for mode in modes:
            order = trial["order"][mode]
            if len(order) != 15 or any(sorted(x) != sorted(labels) for x in order):
                raise ValueError(f"Incomplete file order in {key}")
            require_keys(trial["samples"][mode], labels)
            require_keys(trial["chunks"][mode], labels)
            for label, values in trial["samples"][mode].items():
                counts = trial["chunks"][mode][label]
                if len(counts) != 15 or any(type(n) is not int or n < calls or
                        n > (16 << 20) or (mode == "resident" and n != 4*calls) for n in counts):
                    raise ValueError(f"Invalid chunk history for {label} in {key}")
                if label == "JavaScript":
                    if len(values) != 15 or not all(math.isfinite(x) and x > 0 for x in values):
                        raise ValueError(f"Incomplete JS measurements in {key}")
                    continue
                if label.startswith("Kern"):
                    binary = OUT / ("copied.wasm" if previous or label == "Kern read" else "linecount.wasm")
                else:
                    binary = OUT / "count" / (label.split()[0] + ".wasm")
                check(dict(data["modules"][label], ms=values), 15, binary if rebuilt else None)


def file_tables(rebuilt):
    first = read("files-first.json")
    previous = read(f"history/{BEFORE}/files.json")
    prior = read(f"history/{BASE}/files.json")
    control = read(f"history/{PREVIOUS}/files.json")
    control_small = read(f"history/{PREVIOUS}/files-4k.json")
    data = read("files.json")
    small = read("files-4k.json")
    reference = read("count.json")
    fixture = dict(bytes=16 << 20, expected=65971, block=65536,
                   sha256="082e90ba55b4d537889c3985655591c91d7ff8be26a457882cd064bb6c859689")
    if small["modules"] != data["modules"] or control["modules"] != control_small["modules"]:
        raise ValueError("Chunk size comparison requires identical modules")
    for name, module in data["modules"].items():
        if not name.startswith("Kern") and control["modules"][name] != module:
            raise ValueError(f"Changed {name} file implementation between counter runs")
    last = read(normalize_report.HISTORY + "files.json")
    last_small = read(normalize_report.HISTORY + "files-4k.json")
    if last["modules"] != data["modules"] or last_small["modules"] != small["modules"]:
        raise ValueError("Changed file counter during slice optimization")
    for trial in (first, previous, prior, control, control_small, last, last_small, data, small):
        is_small = trial is small or trial is control_small or trial is last_small
        expected = dict(fixture, block=4096) if is_small else fixture
        if trial["fixture"] != expected or trial["versions"] != reference["versions"]:
            raise ValueError("Changed file input or toolchain")
        current = trial is data or trial is small
        archived = trial is control or trial is control_small or trial is last or trial is last_small
        check_file_trial(trial, trial is first, current or archived, rebuilt and current, archived=archived)
        for key in RUNTIMES:
            if trial["engines"][key]["version"] != reference["engines"][key]["version"]:
                raise ValueError(f"Changed engine in file trial for {key}")
    for label, module in first["modules"].items():
        current = "Kern read" if label == "Kern SIMD" else label
        if previous["modules"][current] != module:
            raise ValueError(f"Changed {current} in file comparison")
        if current != "Kern read" and (prior["modules"][current] != module or data["modules"][current] != module or
                module["sha256"] != reference["modules"][label]["original_sha256"]):
            raise ValueError(f"Changed {current} file implementation")
    if rebuilt:
        raw = (OUT / "lines.dat").read_bytes()
        if (len(raw), raw.count(b"\n"), hashlib.sha256(raw).hexdigest()) != (
                fixture["bytes"], fixture["expected"], fixture["sha256"]):
            raise ValueError("Rebuilt file differs from recorded input")
    yield "## Calls with no output"
    yield ("Both paths use the same checked counter. Each row compares 15 shuffled rounds. "
           "Faster, equal and slower refer to `consume` versus `push` in the same round. "
           "Times are medians in milliseconds.")
    comparisons = []
    for trial in (data, small):
        for mode in ("resident", "file"):
            for key, engine in RUNTIMES.items():
                samples = trial["engines"][key]["samples"][mode]
                push, consume = samples["Kern SIMD"], samples["Kern consume"]
                pairs = list(zip(consume, push, strict=True))
                comparisons.append([engine, mode, trial["fixture"]["block"] // 1024,
                                    f"{median(push):.3f}", f"{median(consume):.3f}",
                                    sum(x < y for x,y in pairs), sum(x == y for x,y in pairs),
                                    sum(x > y for x,y in pairs)])
    yield table(["Engine", "Input", "KiB", "push", "consume", "Faster", "Equal", "Slower"], comparisons)
    for trial in (data, small):
        yield from file_modes(trial)


def file_modes(data):
    for mode, title in (("file", "One 16 MiB file"), ("resident", "Four resident 16 MiB inputs")):
        rows = []
        for label in (*LABELS, "JavaScript"):
            capacity = data["engines"]["node"]["memory"].get(label)
            row = [label, str(capacity // 1024) if capacity else "n/a"]
            for key in RUNTIMES:
                values = data["engines"][key]["samples"][mode][label]
                row.append(f"{median(values):.3f}")
            rows.append(row)
        yield f"## {title} with {data['fixture']['block']//1024} KiB chunks"
        yield "Median milliseconds per block. Lower is faster."
        yield table(["Implementation", "Wasm KiB", *RUNTIMES.values()], rows)


def paint(rebuilt):
    data = read("paint.json")
    prior = read(f"history/{BASE}/paint.json")
    require_keys(data["modules"], ("paint", "linear"))
    require_keys(data["engines"], RUNTIMES)
    for key, module in data["modules"].items():
        if any(module[k] != prior["modules"][key][k] for k in ("source_sha256", "source_bytes")):
            raise ValueError(f"Different {key} source across linker trials")
        for suffix, prefix in ((".wasm", ""), (".kn", "source_")):
            expected = module[prefix + "sha256"]
            size = module[prefix + "bytes"]
            if not re.fullmatch("[0-9a-f]{64}", expected) or size <= 0:
                raise ValueError(f"Invalid {key} identity")
            if rebuilt:
                raw = (OUT / (key + suffix)).read_bytes()
                if hashlib.sha256(raw).hexdigest() != expected or len(raw) != size:
                    raise ValueError(f"Different {key}{suffix} in rebuild")
    scenes = ("mark", "transforms", "blur", "images", "backdrop")
    rows = []
    for key, label in RUNTIMES.items():
        trial = data["engines"][key]
        if (trial["checks"], trial["rejects"], trial["bytes"], trial["rounds"]) != (560, 125, 5262380, 15):
            raise ValueError(f"Incomplete paint replay for {key}")
        if trial["worker"] != (key != "node") or trial["storage"] != data["engines"]["node"]["storage"]:
            raise ValueError(f"Wrong transport or memory layout for {key}")
        require_keys(trial["samples"], scenes)
        row = [f"{label} {trial['version']}"]
        for name in scenes:
            values = trial["samples"][name]
            if len(values) != 15 or not all(math.isfinite(x) and x > 0 for x in values):
                raise ValueError(f"Incomplete {name} replay for {key}")
            row.append(f"{median(values):.2f}")
        rows.append(row)
    module = data["modules"]["paint"]
    return ["## Rune Paint worker round trips in milliseconds",
            f"The renderer uses {module['bytes']:,} bytes ({module['gzip']:,} bytes gzipped). "
            "Both programs together passed 560 cases per engine. Node ran on the calling thread. Browsers used a worker.",
            table(["Runtime", "Geometry", "Transforms", "Blur", "Images", "Backdrop"], rows)]


def optimized(previous, current):
    data = json.loads((SRC / "sdk-v8.json").read_text())
    require_keys(data["runs"], (BASE, "current"))
    for revision, modules in ((BASE, previous), ("current", current)):
        run = data["runs"][revision]
        require_keys(run, modules)
        for name, module in modules.items():
            if (module["sha256"] != run[name]["sha256"] or
                any(type(run[name][k]) is not int or run[name][k] < 1
                    for k in ("instruction_bytes", "no_inlining", "functions"))):
                raise ValueError(f"Invalid native measurements for {revision} {name}")
    rows = []
    for name in current:
        old = data["runs"][BASE].get(name, {})
        new = data["runs"]["current"][name]
        rows.append([name, *(r.get(field, 0) for field in ("functions", "instruction_bytes", "no_inlining")
                             for r in (old, new))])
    rows.append(["Total", *(sum(col) for col in list(zip(*rows))[1:])])
    return ["## Machine code in the SDK",
            f"Node {data['node']} on {data['machine']} with V8 {data['v8']}. Each pair shows {BASE} "
            "then the current SDK. Bytes cover the optimized instruction regions of all defined "
            "functions. The last two columns repeat the measurement with Wasm inlining disabled.",
            table(["Module", "Functions before", "After", "Bytes before", "After",
                   "No inlining before", "After"], rows)]


def footprint():
    previous, current = verify_sdk()
    archive = SRC / "history" / PREVIOUS
    measured = json.loads((archive / "footprint.json").read_text())["current"]["modules"]
    saved = json.loads((archive / "sdk-v8.json").read_text())["runs"]["current"]
    before = normalize_report.read(f"history/{normalize_report.FIRST}/footprint.json")["current"]["modules"]
    compact = normalize_report.read(normalize_report.HISTORY + "footprint.json")["current"]["modules"]
    last = normalize_report.read(f"history/{normalize_report.COMPACT}/footprint.json")["current"]["modules"]
    pair = normalize_report.read(f"history/{normalize_report.PAIR}/footprint.json")["current"]["modules"]
    require_keys(current, compact.keys() | COLUMN_MODULES | FILTER_MODULES | POINTS | WINDOWS | {"rolling.wasm", "rolling-i32.wasm",
                                            "colors-batch.wasm", "rolling-batch.wasm",
                                            "vectors.wasm", "vectors-batch.wasm", "vectors-batch-simd.wasm",
                                            "ripples-simd.wasm", "ripples-relaxed.wasm"})
    counted = sum_report.previous_sdk(current)
    field_report.check_sdk(before, counted)
    # The field study predates the new sums. The earlier studies use
    # the original SIMD pair from before that field study.
    prior = {**counted, **{k:before[k] for k in field_report.fields.SDK}}
    converters = {k: prior[k] for k in compact}
    for a, b in ((last, compact), (compact, converters)):
        require_keys(a, b)
        for name in a:
            if name not in ("normalize-chunks.wasm", "normalize-chunks-vector.wasm") and a[name] != b[name]:
                raise ValueError(f"Unexpected change in {name} during converter optimization")
    require_keys(last, pair.keys() | {"colors.wasm"})
    for name in pair:
        if name != "normalize-chunks-vector.wasm" and pair[name] != last[name]:
            raise ValueError(f"Unexpected change in {name} during pair optimization")
    require_keys(before, measured)
    for name, row in measured.items():
        if name != "normalize-chunks.wasm" and before[name] != pair[name]:
            raise ValueError(f"Unexpected change in {name} during conversion study")
        if saved[name]["sha256"] != row["sha256"]:
            raise ValueError(f"Unmatched archived V8 measurement for {name}")
        if name not in ("count-vector.wasm", "linecount-chunks-vector.wasm") and before[name] != row:
            raise ValueError(f"Unexpected change in {name} during counter optimization")
    old = read(f"history/{PREVIOUS}/count.json")["modules"]["Kern SIMD"]
    if measured["count-vector.wasm"]["sha256"] != old["original_sha256"]:
        raise ValueError("Unmatched previous SDK counter")
    same_binary(measured["linecount-chunks-vector.wasm"],
                read(f"history/{PREVIOUS}/files.json")["modules"]["Kern SIMD"])
    same_binary(json.loads((archive / "v8.json").read_text())["tasks"]["count"]["Kern SIMD"], old)
    for prefix, rows in ((f"history/{BASE}/", previous), ("", prior)):
        counters = read(prefix + "count.json")["modules"]
        for label, file in (("Kern", "count.wasm"), ("Kern SIMD", "count-vector.wasm")):
            if rows[file]["sha256"] != counters[label]["original_sha256"]:
                raise ValueError(f"SDK differs from measured {label} counter")
        same_binary(rows["linecount-chunks-vector.wasm"], read(prefix + "files.json")["modules"]["Kern SIMD"])
        same_binary(rows["paint.wasm"], read(prefix + "paint.json")["modules"]["paint"])
    rows = []
    for name, new in current.items():
        old = previous.get(name, {"bytes": 0, "gzip": 0})
        rows.append([name, old["bytes"], new["bytes"], new["bytes"]-old["bytes"], old["gzip"], new["gzip"]])
    rows.append(["Total", *(sum(col) for col in list(zip(*rows))[1:])])
    return ["## SDK module sizes",
            "Bytes per Wasm module, including every export. Gzip uses level 9 on each module separately. Zero means the earlier SDK omitted the module.",
            table(["Module", BASE, "Current", "Change", "Previous gzip", "Current gzip"], rows),
            *optimized(previous, current)]


def render(rebuilt):
    check_halfwords.published()
    swizzle_report.published()
    q15_report.published()
    hoist_report.published()
    stack_frames_report.published()
    palette_report.published()
    six_report.published()
    fills_report.published()
    suffix_report.published()
    radii_report.published()
    groups_report.published()
    repeated_report.published()
    tiles_report.published()
    broadcast_report.published()
    field_report.published()
    scan_report.published()
    span_report.published()
    sum_report.published()
    bound_report.published()
    scan_vector_report.published()
    placement_report.published()
    long_report.published()
    block_report.published()
    reduce_report.published()
    exit_report.published()
    filter_report.published()
    pair_report.published()
    triple_report.published()
    channel_report.published()
    byte_report.published()
    predicate_report.published()
    shuffle_report.published()
    weight_report.published()
    point_report.published()
    wide_report.published()
    refill_report.published()
    rolling_report.published()
    window_report.published()
    cursor_report.published()
    reject_report.published()
    transition_report.published()
    window_span_report.published()
    window_order_report.published()
    window_resume_report.published()
    window_sparse_report.published()
    window_pairs_report.published()
    window_triples_report.published()
    frame_buffer_report.published()
    kernels = read("samples.json")
    frames = read("frames.json")
    batch = read("batch.json")
    if kernels["versions"] != frames["versions"]:
        raise ValueError("Compiler versions changed between suites")
    for suite in (kernels, frames):
        require_keys(suite["engines"], RUNTIMES)
    sizes, times, full = [], [], []
    identities = {}
    for key, name in RUNTIMES.items():
        trial = kernels["engines"][key]
        frame = frames["engines"][key]
        if (trial["rows"], trial["passes"], trial["rounds"]) != (32768, 768, 15):
            raise ValueError(f"Unexpected scalar protocol in {key}")
        if (frame["width"], frame["height"], frame["passes"], frame["rounds"]) != (960, 400, 12, 15):
            raise ValueError(f"Unexpected renderer protocol in {key}")
        if trial["version"] != frame["version"]:
            raise ValueError(f"Engine version changed in {key}")
        require_keys(trial["samples"], CASES)
        observations = []
        for task in CASES:
            peers = trial["samples"][task]
            require_keys(peers, LANGUAGES)
            for lang in LANGUAGES:
                row = peers[lang]
                check(row, 15, OUT / f"{task}-{lang}.driver.leaf.wasm" if rebuilt else None)
                identity = (row["bytes"], row["sha256"])
                if identities.setdefault((task, lang), identity) != identity:
                    raise ValueError(f"Different {lang} {task} module in {key}")
            if key == "node":
                sizes.append([task.capitalize(), *[peers[i]["bytes"] for i in LANGUAGES]])
            observations.append([task.capitalize(), *[f"{median(peers[i]['ms']):.3f}" for i in LANGUAGES]])
        times.extend([f"### {name} {trial['version']}", table(["Task", *LANGUAGES], observations)])
        require_keys(frame["samples"], LANGUAGES)
        values = [name]
        for lang in LANGUAGES:
            row = frame["samples"][lang]
            path = OUT / f"frame-{lang}.wasm" if rebuilt else None
            check(row, 15, Path("docs/web/ripples.wasm") if lang == "Kern" else path)
            if row["leaf"] != identities["ripples", lang][1] or row["memoryBytes"] != 1572864:
                raise ValueError(f"Unexpected {lang} shader or memory in {key}")
            if identities.setdefault(("frame", lang), row["sha256"]) != row["sha256"]:
                raise ValueError(f"Different {lang} renderer in {key}")
            values.append(f"{median(row['ms']) / frame['passes']:.3f}")
        full.append(values)
    require_keys(batch["tasks"], ["clamp", "median", "between", "mask"])
    if (batch["rounds"], batch["rows"]) != (31, 524289):
        raise ValueError("Unexpected SIMD protocol")
    simd = []
    for task, peers in batch["tasks"].items():
        require_keys(peers, ["scalar", "simd"])
        for variant, row in peers.items():
            check(row, 31, OUT / f"{task}.{variant}.wasm" if rebuilt else None)
        pair = (peers["scalar"], peers["simd"])
        simd.append([task.capitalize(), *[f"{median(v['ms']):.3f}" for v in pair],
                     *[v["bytes"] for v in pair]])
    return "\n\n".join([START, "## Frame compute time in milliseconds",
                        table(["Runtime", *LANGUAGES], full), *costs(identities),
                        "## Normalized module size in bytes", table(["Task", *LANGUAGES], sizes),
                        "## Scalar time in milliseconds per block", *times,
                        f"## Kern batch time in milliseconds on Node {batch['runtime']}",
                        table(["Task", "Scalar", "SIMD", "Scalar bytes", "SIMD bytes"], simd),
                        *footprint(), *canvas_report.tables(table, RUNTIMES, rebuilt),
                        *pixels_report.tables(table, RUNTIMES, rebuilt),
                        *vectors_report.tables(table, RUNTIMES, rebuilt),
                        *delivery_report.tables(table, RUNTIMES),
                        *unroll_report.tables(table, RUNTIMES, rebuilt),
                        *arrays_report.tables(table, RUNTIMES),
                        *carry_report.tables(table, RUNTIMES, rebuilt),
                        *rows_report.tables(table, RUNTIMES, rebuilt),
                        *signs_report.tables(table, RUNTIMES, rebuilt),
                        *events_report.number_tables(table, RUNTIMES, rebuilt),
                        *events_report.tables(table, RUNTIMES, rebuilt),
                        *paint(rebuilt), *transport(rebuilt), *file_tables(rebuilt),
                        *normalize_report.tables(table, RUNTIMES, rebuilt),
                        *record_report.tables(table, RUNTIMES, rebuilt), *counts(rebuilt),
                        *paired_tables(), END])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--rebuilt", action="store_true", help="also compare freshly built module bytes")
    args = cli.parse_args()
    doc = SRC / "README.md"
    raw = doc.read_text()
    before, rest = raw.split(START)
    _, after = rest.split(END)
    expected = before + render(args.rebuilt) + after
    if args.write:
        doc.write_text(expected)
    elif expected != raw:
        raise SystemExit("Results changed. Review them and run python3 bench/web/report.py --write")
    print("Verified 4 runtimes, 6 languages, 7 scalar tasks, 1 shared renderer, 4 SIMD pairs, "
          f"90 builds, 186 first calls, {len(verify_sdk()[1])} SDK modules, 132 canvas rounds, 132 frame buffer rounds, 66 bitmap probe rounds, 352 halfword rounds, 352 swizzle rounds, 352 Q15 rounds, 352 constant placement rounds, 352 stack renderer rounds, 352 palette rounds, 704 six-language rounds, 168 fill probe rounds, 560 compiled suffix rounds, 352 signed distance rounds, 288 cache loop rounds, 720 repeated row rounds, 432 row probe rounds, 864 broadcast rounds, 288 initial broadcast rounds, 352 loop rounds, 352 lane rounds, 352 quotient rounds, 352 span rounds, 88 longer span rounds, 352 column rounds, 264 earlier column rounds, 176 pixel rounds, 88 vector rounds, 88 library worker rounds, 176 copy diagnostics, 88 grouped rounds, 88 array rounds, 88 scalar caching rounds, 88 named batch rounds and their pilot, 88 private total rounds, 88 direct entry rounds, 88 signed comparison rounds, 88 rolling sum rounds, 88 Number rounds, "
          "19872 conversion checks, 2240 paint checks, 6264 transport checks, "
          "27720 file counts, six byte count sizes, 40 allocation controls, 3420 paired rounds, "
          "1008 matched rounds, 24 record trials, 448 short field probe rounds, 440 compiled field rounds, "
          "560 source loop probe rounds, 1560 compiled loop rounds, "
          "1456 span probe rounds, 1664 compiled span rounds, 280 sum probe rounds, 1664 compiled sum rounds, "
          "672 bounds probe rounds, 1664 compiled bounds rounds, "
          "1176 vector probe rounds, 2496 compiled vector rounds, "
          "784 placement probe rounds, 2496 compiled placement rounds, "
          "1344 long count probe rounds and 3744 compiled long count rounds, "
          "1008 inline block probe rounds, 4576 compiled inline block rounds and 8 warmup processes, "
          "1008 reduction probe rounds, 4576 compiled reduction rounds and 8 reduction warmup processes, "
          "1792 vector exit probe rounds, 6240 compiled vector exit rounds, 780 WebKit review rounds and 8 vector exit warmup processes, "
          "1280 named integer rounds with 10 implementations and controls, "
          "144 median and mask probe rounds, 1280 filter comparison rounds and 192 expanded median rounds, "
          "384 triple input probe rounds, 1280 full filter rounds and 768 expanded triple rounds, "
          "352 channel probe rounds, 1280 full filter rounds and 256 expanded channel rounds, 1152 packed byte rounds, "
          "1344 byte predicate rounds, 2112 byte shuffle rounds, 768 byte weight rounds, 1280 point rounds, 3616 wide float rounds (192 unscored, 96 diagnostic), 512 input reuse rounds, 1572 rolling rounds (612 unscored), 2432 conditional window rounds (512 unscored), 3840 byte cursor rounds (704 unscored), 4800 rejection rounds (768 unscored), 6656 transition rounds (1024 unscored), 12544 window span rounds (3904 unscored), 7968 window order rounds (2208 unscored), 9024 window resume rounds (1664 unscored), 10944 sparse window rounds (960 unscored), 14048 paired window rounds (2912 unscored), 23616 adjacent triple rounds (3136 unscored)")
