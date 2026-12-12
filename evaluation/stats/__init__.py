"""Offline arithmetic for independently validated evaluator projections."""

import hashlib
import json
import math
from pathlib import Path

# User-supplied v0.1.0 package. A contract amendment requires a new version.
PINS = {
    "requirements.json": "3f38b074dd5f63a27210708b91f58ea922ba182995dd4982e7979006d55fb920",
    "benchmark_suites.json": "e8f324491908e5604f7be278d5cb8bdc5b35e78f604a03ace7aa54b08ec25e0d",
}


def require(predicate, reason):
    if not predicate:
        raise ValueError(reason)


def count(n):
    require(type(n) is int and n >= 0, "expected a nonnegative integer")
    return n


def positive(n):
    require(type(n) in (int, float) and math.isfinite(n) and n > 0, "invalid measurement")
    return n


def name(value):
    require(isinstance(value, str) and value.strip(), "missing identity")
    return value


def unique(rows, key):
    require(isinstance(rows, list), "expected an array of observations")
    index = {}
    for row in rows:
        require(isinstance(row, dict), "observation must be an object")
        identity = key(row)
        require(identity not in index, f"duplicate identity {identity}")
        index[identity] = row
    return index


def load(path, expected=None):
    data = Path(path).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    require(expected is None or digest == expected, f"{path} digest mismatch")

    def object_pairs(pairs):
        require(len(dict(pairs)) == len(pairs), "duplicate JSON key")
        return dict(pairs)

    def reject(value):
        raise ValueError(f"invalid JSON number {value}")

    def finite(value):
        number = float(value)
        require(math.isfinite(number), "nonfinite JSON number")
        return number

    obj = json.loads(data, object_pairs_hook=object_pairs, parse_constant=reject, parse_float=finite)
    require(isinstance(obj, dict), "expected a JSON object")
    return obj, digest


def contract(directory, filename):
    return load(Path(directory) / filename, PINS[filename])[0]
