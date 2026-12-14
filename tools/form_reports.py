"""Validate the supplemental format measurements before publishing the site."""
import csv
import io
import json
from hashlib import sha256
from pathlib import Path
from statistics import median

DIGESTS = {
    "table-recovery.json": "fedddd9b6d34ef6bfbb7d61775f5d61b91511c268fa0c08e41645b0c5d949ba3",
    "query-tokens.csv": "46365e6a97ddbf1909bf8d0aa4694cca4fdc7097381340f9d5c09bcabf8170e4",
    "icon-optimized.csv": "c2fa23c86bab557631f7d4d3ca0aac83e893aa97adfa60d159f300f704936293",
    "table-storage.csv": "0c5242f23aabb24cac4cd55c66d1a10cb7b622587c69cdcfd95f4534ecb2527b",
    "table-decode.csv": "85417d1b6b107230154388b65f5751b9e891865dc86dbca849b9810227b21263",
    "table-reader.csv": "61cc7c99ef5648399c56eba0daba6e9b1f8b03e1fd5307e302d40ab32f47021c",
}


def report(name):
    data = (Path("docs") / name).read_bytes()
    if sha256(data).hexdigest() != DIGESTS[name]:
        raise ValueError(f"Repeat and review the format comparison for {name}")
    return csv.DictReader(io.StringIO(data.decode()))


def optimized(icons, encodings):
    for row in report("icon-optimized.csv"):
        scores = icons[row["case"]]
        tokens = [int(row[key]) for key in encodings]
        if row["format"] == "SVGO":
            scores["SVGO"] = tokens
        elif scores[row["format"]] != tokens:
            raise ValueError(f"icon baselines changed for {row['case']}")


def recovery():
    from bench.recovery import run

    path = Path("docs/table-recovery.json")
    saved = json.loads(path.read_bytes())
    if (run.digest(path) != DIGESTS[path.name]
            or run.report(run.plan(), run.HERE / "trials.csv.gz", saved["process"]) != saved):
        raise ValueError("Repeat and review the KTB1 recovery measurements")
    operations = ("query", "verified_query", "repair_then_query")
    return [{"id": f["id"], "bytes": f["bytes"], "counts": f["counts"],
             "times": [[f["ns"][op][metric] for op in operations] for metric in ("median", "p95")]}
            for f in saved["fixtures"]]


def storage():
    tables, hashes = {}, {}
    sizes = report("table-storage.csv")
    times = report("table-decode.csv")
    for size, timing in zip(sizes, times, strict=True):
        name, label = size["case"], size["format"]
        if (name, label) != (timing["case"], timing["format"]):
            raise ValueError("table timings and sizes disagree")
        runs = [int(timing[f"run_{i}_ns"]) for i in range(1, 8)]
        ns = int(timing["median_ns"])
        if min(runs) <= 0 or ns != median(runs):
            raise ValueError(f"invalid timings for {name} {label}")
        entry = tables.setdefault(name, {"rows": int(size["rows"]), "columns": int(size["columns"]), "scores": {}})
        entry["scores"][label] = [int(size["bytes"]), ns]
        if label == "KTB1":
            hashes[name] = size["sha256"]
    groups = {}
    for row in report("table-reader.csv"):
        name, query, label = row["case"], row["query"], row["reader"]
        if hashes.setdefault(name, row["sha256"]) != row["sha256"]:
            raise ValueError(f"reader input changed for {name}")
        runs = [int(row[f"run_{i}_ns"]) for i in range(1, 11)]
        ns, peak = median(runs), int(row["peak_python_bytes"])
        if min(runs) <= 0 or float(row["median_ns"]) != ns or peak <= 0:
            raise ValueError(f"invalid reader measurements for {name}")
        group = groups.setdefault((name, query), {})
        if label in group:
            raise ValueError(f"duplicate {label} for {name} {query}")
        group[label] = [ns, peak]
    queries = []
    for (name, query), scores in groups.items():
        if query:
            if set(scores) != {"previous", "full", "projected"}:
                raise ValueError(f"missing query results for {name} {query}")
            queries.append({"case": name, "query": query, "scores": scores})
        else:
            if set(scores) != {"previous", "current"}:
                raise ValueError(f"missing reader results for {name}")
            tables[name]["paired"] = [scores[key][0] for key in ("previous", "current")]
    if any("paired" not in entry for entry in tables.values()):
        raise ValueError("incomplete reader comparisons")
    return {"storage": tables, "storedQueries": queries, "recovery": recovery()}


def integer_queries(encodings):
    result = {}
    for row in report("query-tokens.csv"):
        name = row["case"]
        item = result.setdefault(name, {"brief": row["brief"], "scores": {}, "source": {}})
        label = row["format"]
        if label in item["scores"] or row["brief"] != item["brief"]:
            raise ValueError(f"inconsistent query comparison for {name}")
        item["source"][label] = row["source"]
        item["scores"][label] = [int(row[prefix + key]) for prefix in ("", "task_") for key in encodings]
    for name, item in result.items():
        if set(item["scores"]) != {"Kern", "Kern named", "SQLite"}:
            raise ValueError(f"missing query sources for {name}")
    return result
