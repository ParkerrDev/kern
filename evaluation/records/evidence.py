"""Immutable contract input, evaluator plan and per-row evidence receipts."""
from hashlib import file_digest, sha256
import json
import math
import os
from pathlib import Path
import re
import stat

from jsonschema import Draft202012Validator

MANIFEST = "ee1a0a2ca3dbda4ee131182ba64e4d7ae2af86cab87f8956044b829b04535554"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_keys(items):
    result = {}
    for key, value in items:
        require(key not in result, f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def number(token):
    value = float(token)
    require(math.isfinite(value), "non-finite JSON number")
    require(value != 0 or not re.search(r"[1-9]", token.lower().split("e")[0]),
            "JSON number underflow")
    return value


def parse(data):
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique_keys,
                      parse_float=number, parse_constant=number)


def digest(data):
    return sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def check_hex(value):
    require(isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value),
            "expected lowercase SHA-256 digest")


class Contract:
    def __init__(self, root):
        data = (root / "package_manifest.json").read_bytes()
        require(digest(data) == MANIFEST, "unknown contract manifest")
        files = {}
        for spec in parse(data)["files"]:
            name = spec["file"]
            blob = (root / name).read_bytes()
            require(len(blob) == spec["bytes"] and digest(blob) == spec["sha256"],
                    f"contract file changed: {name}")
            files[name] = blob
        schema = parse(files["result_record.schema.json"])
        Draft202012Validator.check_schema(schema)
        self.validator = Draft202012Validator(schema)
        catalog = parse(files["benchmark_suites.json"])
        self.cases = {c["id"]: c for c in catalog["cases"]}
        self.categories = {s["id"]: s["metric_categories"] for s in catalog["suites"]}
        self.metrics = {m["id"]: m for m in parse(files["metrics.json"])["metrics"]}
        self.requirements = {r["id"] for r in parse(files["requirements.json"])["requirements"]}
        self.profiles = {p["id"]: p for p in parse(files["fault_profiles.json"])["profiles"]}


def policy(row):
    """Identify invariant inputs without precommitting generated outcomes."""
    exclude = {
        "candidate": {"binary_digest", "source_digest", "revision"},
        "environment": {"thermal_state"},
        "inputs": {"sample_index", "suite_manifest_digest", "warmup"},
    }
    obj = {k: {f: v for f, v in row[k].items() if f not in fields}
           for k, fields in exclude.items()}
    for k, fields in {
        "measurement": ("instrument", "instrument_version", "calibration_digest"),
        "oracle": ("expected_output_digest", "evidence_kind"),
        "provenance": ("runner_revision", "evaluator"),
        "agent": ("task_id", "model_id", "tokenizer_id", "sampling_settings_digest",
                  "task_snapshot_digest"),
        "fault": ("profile_id", "fixture_id", "trusted_components_digest"),
    }.items():
        if row.get(k) is not None:
            obj[k] = {f: row[k].get(f) for f in fields}
    return dict(obj, case_id=row["case_id"], metric_id=row["metric_id"])


def claim_digest(row):
    claim = dict(row, oracle=dict(row["oracle"], evidence_digest=None))
    return digest(canonical(claim))


class Store:
    """Read external blobs by digest only. Never execute supplied evidence."""
    def __init__(self, directory, plan, receipts, contract):
        self.directory = Path(directory)
        self.pin = plan
        index = self.read(receipts, decode=True)
        require(isinstance(index, dict) and set(index) == {"plan", "receipts"}
                and index["plan"] == plan, "wrong receipt index or plan")
        keys = index["receipts"]
        require(isinstance(keys, list) and keys, "empty receipt index")
        for key in keys:
            check_hex(key)
        self.receipts = set(keys)
        require(len(self.receipts) == len(keys), "duplicate receipt index entry")
        self.entries = set()
        obj = self.read(plan, decode=True)
        require(isinstance(obj, dict) and set(obj) == {"contract_digest", "cells", "dependencies"}
                and obj["contract_digest"] == MANIFEST, "wrong plan contract or fields")
        self.closure(obj["dependencies"])
        require(isinstance(obj["cells"], list) and obj["cells"], "empty plan")
        for entry in obj["cells"]:
            require(isinstance(entry, dict) and set(entry) == {"requirements", "policy"},
                    "invalid plan cell")
            ids = entry["requirements"]
            require(isinstance(ids, list) and ids and all(isinstance(i, str) and
                    i in contract.requirements for i in ids), "unknown requirement in plan")
            item = entry["policy"]
            require(isinstance(item, dict), "invalid plan policy")
            key = canonical(item)
            require(key not in self.entries, "duplicate plan cell")
            self.entries.add(key)

    def read(self, key, *, decode=False):
        check_hex(key)
        fd = os.open(self.directory / key, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            require(stat.S_ISREG(os.fstat(fd).st_mode), "expected regular evidence file")
            if decode:
                data = stream.read()
                require(digest(data) == key, f"wrong manifest digest {key}")
                return parse(data)
            require(file_digest(stream, "sha256").hexdigest() == key, f"changed blob {key}")

    def closure(self, keys):
        require(isinstance(keys, list) and keys, "missing dependency closure")
        for key in keys:
            self.read(key)

    def bind(self, row):
        require(row["inputs"]["suite_manifest_digest"] == self.pin, "wrong plan pin")
        require(canonical(policy(row)) in self.entries, "row outside evaluator plan")
        for section in row.values():
            if isinstance(section, dict):
                for field, key in section.items():
                    if field.endswith("_digest") and key is not None:
                        self.read(key)
        key = row["oracle"]["evidence_digest"]
        require(key in self.receipts, "unregistered receipt")
        receipt = self.read(key, decode=True)
        require(isinstance(receipt, dict) and set(receipt) == {"claim_digest", "dependencies"},
                "invalid receipt fields")
        require(receipt["claim_digest"] == claim_digest(row), "stale evidence receipt")
        self.closure(receipt["dependencies"])
