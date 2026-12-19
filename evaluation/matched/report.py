"""Validate every archived session and refresh both sites from the latest finish."""

import argparse
import csv
from datetime import datetime, timezone
from functools import cache
import gzip
import io
import json
from pathlib import Path
import re
import zipfile

from . import correctness, kit, research, robustness, score, startup, volume
from .tokens import ENCODINGS, extend
from .analysis import fold, FAMILIES, METRICS
from .build import sha
from .ports import CATALOGUE
from .toolchains import files, plan, LANGS
from .catalog import directory, SITE, utilities, historical
from .pages import headline
from . import fire, koru, omega
from .functional_build import ALIEN, GIG
from .run import EDITION, field_for, ENV, FIELDS, TASKS, BLOCKS, protocol, schedule

RUNS = SITE / "matched-runs"
STARTUP = SITE / "matched-startup"
VOLUME = SITE / "matched-volume"
CHECKS = SITE / "matched-checks"
ASSET = re.compile(
    r'((?:href|src)="((?:\.\./)?[\w./-]+\.(?:js|css|svg))\?v=)[0-9a-f]{12}"'
)


@cache
def specification(edition):
    field = field_for(edition)
    return protocol(edition), {name: plan(name, edition) for name in field}


def require(ok, what):
    if not ok:
        raise ValueError(f"invalid matched archive: {what}")


def validate(data):
    edition = data["protocol"].get("edition", 1)
    require(type(edition) is int and edition in (1, 2, 3, 4, 5, 6, 7, EDITION), "edition")
    manifest, plans = specification(edition)
    require(data["protocol"] == manifest and data["env"] == ENV, "protocol")
    require(set(data["entries"]) == set(plans), "implementation set")
    for name, spec in plans.items():
        info = data["entries"][name]
        require(all(info[k] == v for k, v in spec.items()), name)
        require(
            info["version"]
            and all(
                re.fullmatch("[a-f0-9]{64}", info[k]) for k in ("artifact", "tool")
            ),
            name,
        )
    if edition >= 2:
        require(
            data["entries"]["ZeroLang"]["version"].startswith("zero 0.3.4 "),
            "ZeroLang source compiler",
        )
        require(
            data["entries"]["Blood (bawk)"]["version"].startswith("bawk "),
            "Blood interpreter",
        )
        require(
            re.fullmatch("[a-f0-9]{64}", data["entries"]["Scala"]["library"]),
            "Scala library",
        )
    if edition >= 3:
        for lang, version in (
            ("Gig", f"Gig 0.1.0-dev ({GIG[:8]})"),
            ("Alien", f"Alien {ALIEN[:8]} (native O2)"),
        ):
            info = data["entries"][lang]
            require(info["version"] == version and info["tool"] == info["artifact"], lang)
    if edition >= 4:
        info = data["entries"]["Fire"]
        version = f"Fire {fire.VERSION} (native, system dialect)"
        require(info["version"] == version and info["tool"] == info["artifact"], "Fire")
    if edition >= 5:
        for lang, version in (
            ("Omega", f"Omega {omega.VERSION} (native, OM-2)"),
            ("Koru", f"Koru {koru.VERSION} ({koru.COMMIT[:9]}, Zig {koru.ZIG}, ReleaseFast)"),
        ):
            info = data["entries"][lang]
            require(info["version"] == version and info["tool"] == info["artifact"], lang)
    if edition >= 6:
        for lang, module in CATALOGUE.items():
            if lang in plans:
                require(data["entries"][lang]["version"] == f"{lang} {module.VERSION}", lang)
    if edition >= 8:
        require(re.fullmatch("[a-f0-9]{64}", data.get("peak", "")), "memory launcher")
        require(data["entries"]["Metal"]["tool"] == data["entries"]["Metal"]["artifact"], "Metal")
    require(re.fullmatch("[a-f0-9]{40}", data["revision"]), "revision")
    require("observer_shares_target_cpu" not in data["host"]["risks"], "sampler placement")
    require(data["host"]["samples"] > 0 and data["model"] and data["cpu"] >= 0, "host")
    start, finish = (datetime.fromisoformat(data[k]) for k in ("started", "finished"))
    require(
        start.tzinfo == finish.tzinfo == timezone.utc and finish > start, "UTC window"
    )
    rows = iter(data["rows"])
    for session, task, block, order, _, wanted in schedule(edition):
        digest = sha(wanted)
        for lang in order:
            row = next(rows, [])
            require(
                len(row) == len(FIELDS) and row[:4] == [session, task, block, lang],
                (session, task, block, lang),
            )
            require(row[-1] == digest, "output digest")
            require(
                all(type(v) is int and v >= 0 for v in row[4:-1]) and min(row[4:7]) > 0,
                "meter",
            )
    require(next(rows, None) is None, "extra trial")
    return finish.strftime("%Y%m%dT%H%M%S%fZ.json.gz")


def read(raw):
    data = json.loads(gzip.decompress(raw))
    return validate(data), data


def history_key(name, history):
    return (history[name]["edition"], name)


def latest(paths):
    found = {}
    selected = None
    for path in paths:
        raw = path.read_bytes()
        name, data = read(raw)
        require(path.name == name and name not in found, "archive filename")
        found[name] = dict(
            finished=data["finished"],
            revision=data["revision"],
            sha256=sha(raw),
            edition=data["protocol"].get("edition", 1),
            implementations=len(data["entries"]),
        )
        if found[name]["edition"] >= 2:
            found[name]["metal_vs_c"] = rounded(
                fold(data["rows"], field_for(found[name]["edition"]))["tests"]["Metal"]
            )
        if selected is None or history_key(name, found) > history_key(
            selected[0], found
        ):
            selected = name, data
    require(selected, "empty history")
    name, data = selected
    return data, {
        k: found[k]
        for k in sorted(found, key=lambda item: history_key(item, found), reverse=True)
    }


def source_bundle():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for lang, ext in LANGS.items():
            for path, text in files(lang).items():
                info = zipfile.ZipInfo(f"{ext}/{path}")
                info.create_system = 3
                archive.writestr(info, text)
    return buf.getvalue()


def overall_csv(payload):
    """Export the exact ordered field, its scope and every primary claim."""
    buf = io.StringIO()
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(
        [
            "rank",
            "implementation",
            "version",
            *score.HEADERS,
            "startup_ms",
            "elapsed_rank",
            *METRICS,
            *ENCODINGS,
            "median_ratio_to_C",
            "interval_low",
            "interval_high",
            "wins",
            "ties",
            "p",
            "holm_p",
            "session_1",
            "session_2",
            "leave_one_out_min",
            "leave_one_out_max",
            "direction",
        ]
    )
    for name, rank in payload["ranks"].items():
        row = [
            rank,
            name,
            payload["versions"][name],
            *score.cells(payload["index"], name),
            payload["startup"]["ms"][name] if payload["startup"] else None,
            payload["elapsedRanks"][name],
            *payload["overall"][name],
        ]
        if name == "C":
            out.writerow([*row, 1, *([None] * 10), "baseline"])
        else:
            result = payload["tests"][name]
            out.writerow(
                [
                    *row,
                    result["ratio"],
                    *result["interval"],
                    result["wins"],
                    result["ties"],
                    result["p"],
                    result["adjusted"],
                    *result["sessions"],
                    *result["omit"],
                    result["direction"],
                ]
            )
    return buf.getvalue().encode()


def positions(overall):
    # Use the same precision and tie rule as the published table.
    field = sorted(overall, key=lambda name: (overall[name][0], name))
    times = [overall[name][0] for name in field]
    return {name: times.index(cost) + 1 for name, cost in zip(field, times)}


def csv_bytes(tasks):
    buf = io.StringIO()
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(["family", "task", "language", *METRICS, *ENCODINGS])
    for task, field in tasks.items():
        for name, cost in field.items():
            out.writerow([TASKS[task], task, name, *cost])
    return buf.getvalue().encode()


def js(name, data):
    text = json.dumps(data, separators=(",", ":"), allow_nan=False)
    return f"const {name} = {text};\n".encode()


def rounded(obj):
    if isinstance(obj, dict):
        return {k: rounded(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [rounded(v) for v in obj]
    if isinstance(obj, float):
        return float(f"{obj:.10g}")
    return obj


def outputs():
    data, history = latest(RUNS.glob("*.json.gz"))
    require(data["protocol"].get("edition") == EDITION, "missing current field")
    table = fold(data["rows"], compare_all=True)
    pairs = rounded(table.pop("pairs"))
    extend(table)
    tools = utilities()
    archive = historical()
    excluded = json.loads((Path(__file__).parent / "catalogue/excluded.json").read_text())
    groups = directory(
        ["Blood" if name == "Blood (bawk)" else name for name in LANGS]
        + [entry["name"] for entry in excluded],
        tools,
        archive,
    )
    n = len(TASKS)
    count = 2 * BLOCKS * n * len(LANGS)
    batch = len(next(schedule())[4]) - 1
    payload = dict(
        **rounded(table),
        groups=groups,
        encodings=ENCODINGS,
        programs=FAMILIES,
        history=history,
        measured=count,
        batch=batch,
        launches=len(data["rows"]),
        cpu=data["cpu"],
        model=data["model"],
        versions={n: info["version"] for n, info in data["entries"].items()},
        host=data["host"],
        notes={name: module.NOTE for name, module in CATALOGUE.items()},
        excluded=excluded,
    )
    payload["elapsedRanks"] = positions(payload["overall"])
    payload["index"] = score.index(table["tasks"])
    payload["ranks"] = score.positions(payload["index"]["overall"])
    name = next(iter(history))
    probe = STARTUP / name
    payload["startup"] = (
        startup.validate(probe.read_bytes(), data, history[name]["sha256"])
        if probe.is_file()
        else None
    )
    payload["robustness"] = robustness.ranks(data["rows"], table["tasks"])
    yield SITE / "matched-sensitivity.csv", robustness.spreadsheet(payload["ranks"], payload["robustness"])
    checks = CHECKS / name
    if checks.is_file():
        payload["correctness"] = correctness.validate(checks.read_bytes(), data, history[name]["sha256"])
    companion = VOLUME / name
    if companion.is_file():
        study = volume.validate(companion.read_bytes(), data, history[name]["sha256"])
        payload["volume"] = study
        yield VOLUME / (name.removesuffix(".json.gz") + ".csv"), volume.spreadsheet(study["costs"])
    yield from kit.outputs(data)
    yield SITE / "matched-pairs.js", js("matchedPairs", pairs)
    yield SITE / "matched-overall.csv", overall_csv(payload)
    yield SITE / "matched-data.js", js("matchedData", payload)
    yield (
        SITE / "matched-utilities.js",
        js("matchedUtilities", tools) + js("matchedArchive", archive),
    )
    yield SITE / "matched.csv", csv_bytes(table["tasks"])
    totals = io.StringIO()
    out = csv.writer(totals, lineterminator="\n")
    out.writerow(["language", *ENCODINGS])
    out.writerows([lang, *values] for lang, values in table["complete"].items())
    yield SITE / "matched-source.csv", totals.getvalue().encode()
    yield SITE / "matched-sources.zip", source_bundle()
    for page in sorted(SITE.rglob("*.html")):

        def stamp(match):
            content = (page.parent / match[2]).read_bytes()
            return match[1] + sha(content)[:12] + '"'

        html = page.read_text()
        if page in (SITE / "index.html", SITE / "leaderboard.html"):
            html = headline(page, html, payload)
        if page in (SITE / "status.html", SITE / "research.html"):
            html = research.render(html, payload, status=page.name == "status.html")
        if ASSET.search(html):
            html = ASSET.sub(stamp, html)
            yield page, html.encode()


def publish(check):
    for path, raw in outputs():
        if path.exists() and path.read_bytes() == raw:
            continue
        if check:
            raise SystemExit(f"Stale {path}. Run make site.")
        path.write_bytes(raw)
        print("refreshed", path)


def main():
    cli = argparse.ArgumentParser()
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--import-run", type=Path)
    opt = cli.parse_args()
    if opt.import_run:
        raw = opt.import_run.read_bytes()
        name, data = read(raw)
        companions = (
            ("volume", VOLUME, volume.validate),
            ("correctness", CHECKS, correctness.validate),
            ("startup", STARTUP, startup.validate),
        )
        pending = {}
        for key, folder, validate in companions:
            source = opt.import_run.with_name(key + ".json.gz")
            if not source.is_file():
                continue
            result = source.read_bytes()
            validate(result, data, sha(raw))
            target = folder / name
            if target.exists():
                require(target.read_bytes() == result, f"conflicting {key} trials")
            else:
                pending[target] = result
        for target, result in pending.items():
            target.parent.mkdir(exist_ok=True)
            with target.open("xb") as f:
                f.write(result)
        RUNS.mkdir(exist_ok=True)
        path = RUNS / name
        if path.exists():
            require(path.read_bytes() == raw, "conflicting run")
        else:
            with path.open("xb") as f:
                f.write(raw)
    publish(opt.check)


if __name__ == "__main__":
    main()
