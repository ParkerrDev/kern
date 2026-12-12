"""Bounded public robustness runs. Always unscored. No input programs are executed."""
from collections import Counter
from contextlib import contextmanager
import gzip
import hashlib
import json
from pathlib import Path
import platform
import resource
import subprocess
import sys
import tempfile
import time

from evaluation.contract import MANIFEST_SHA, canonical, catalog, digest, require
from evaluation.fuzz import language

ROOT = Path(__file__).resolve().parents[2]
TARGETS = {v["parameters"]["target"]: v for v in catalog()["cases"].values()
           if v["suite_id"] == "BS-FUZZ"}
require(len(TARGETS) == 6, "unrecognized campaign inventory")
SCOPE = dict(status="NOT_RUN", scored=False, public=True)
OUTCOMES = ("match", "disagreement", "signal", "timeout", "harness_error")
SCHEMA = "kern.public.fuzz.v1"


def implementation(target):
    if target in (language.FRONTEND, language.PROOF, language.DECODER):
        return language
    from evaluation.fuzz import cli
    return cli


def binaries(target):
    tools = {}
    if implementation(target) is language:
        tools["kern"] = ROOT / "kern"
        if target == language.PROOF:
            tools["z3"] = ROOT / ".venv/bin/z3"
    if target == language.DECODER or implementation(target) is not language:
        tools.update({name: ROOT / "build" / name for name in ("lgrep", "lls", "lfind", "lfetch")})
    return tools


def environment(target, tools):
    sources = [Path(__file__), Path(implementation(target).__file__), ROOT / "evaluation/contract.py",
               Path(__file__).with_name("__main__.py"), Path(__file__).with_name("__init__.py")]
    return dict(arch=platform.machine(), system=platform.system(), kernel=platform.release(),
                python=sys.version, inputs={k: digest(p.read_bytes()) for k, p in tools.items()},
                harness={str(s.relative_to(ROOT)): digest(s.read_bytes()) for s in sources})


@contextmanager
def stream(path, mode):
    with path.open(mode + "b") as raw:
        if path.name.endswith(".gz"):
            with gzip.GzipFile(filename="", mode="wb" if mode == "x" else "rb",
                               fileobj=raw, mtime=0) as f:
                yield f
        else:
            yield raw


def cpu_us():
    stats = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((stats.ru_utime + stats.ru_stime) * 1_000_000)


def classify(result, limit):
    if "failure" in result:
        require(result["failure"] in ("timeout", "harness_error"), "invalid failure")
        return result["failure"]
    require(type(result["matched"]) is bool and type(result["input_bytes"]) is int and
            0 <= result["input_bytes"] <= limit and "observed" in result and "expected" in result,
            "invalid observation")
    sig = result.get("signal")
    require(sig is None or type(sig) is int and sig >= 0, "invalid signal")
    if sig:
        require(not result["matched"], "signal reported as match")
        return "signal"
    return "match" if result["matched"] else "disagreement"


def observe(target, index, tools):
    driver = implementation(target)
    params = TARGETS[target]["parameters"]
    recipe = driver.case(target, params["seed"], index)
    with tempfile.TemporaryDirectory(prefix="kf-") as root:
        before, start = cpu_us(), time.monotonic_ns()
        try:
            result = driver.run(recipe, tools, Path(root))
            require(result["category"] == recipe["category"], "wrong input category")
            outcome = classify(result, params["maximum_input_bytes"])
            canonical(result)
        except (subprocess.TimeoutExpired, TimeoutError):
            outcome = "timeout"
            result = {"failure": outcome}
        except Exception as exc:
            outcome = "harness_error"
            result = {"failure": outcome, "exception": type(exc).__name__}
        elapsed, cpu = time.monotonic_ns() - start, cpu_us() - before
    return dict(kind="observation", index=index, recipe=recipe, recipe_sha256=digest(canonical(recipe)),
                outcome=outcome, wall_ns=elapsed, child_cpu_us=cpu, result=result, **SCOPE)


class Totals:
    def __init__(self):
        self.categories = Counter()
        self.counts = Counter({key: 0 for key in OUTCOMES})
        self.cpu = self.valid_cpu = self.wall = 0

    def add(self, row):
        category = row["recipe"]["category"]
        self.categories[category] += 1
        outcome = row["outcome"]
        self.counts[outcome] += 1
        self.cpu += row["child_cpu_us"]
        self.wall += row["wall_ns"]
        if outcome in ("match", "disagreement", "signal"):
            self.valid_cpu += row["child_cpu_us"]

    def summary(self, sha, stable):
        valid = self.counts["match"] + self.counts["disagreement"] + self.counts["signal"]
        return dict(kind="summary", preceding_sha256=sha, unchanged=stable, counts=dict(self.counts),
                    valid_executions=valid, valid_child_cpu_us=self.valid_cpu,
                    child_cpu_us=self.cpu, wall_ns=self.wall, category_coverage=dict(self.categories),
                    instruction_coverage=None, memory_instrumentation=None, **SCOPE)


def run(path, target, start, count):
    require(type(start) is int and type(count) is int and 0 <= start and count > 0, "empty campaign")
    tools = binaries(target)
    env = environment(target, tools)
    header = dict(kind="start", schema=SCHEMA, case=TARGETS[target], manifest_sha256=MANIFEST_SHA,
                  environment=env, start=start, count=count, **SCOPE)
    total = Totals()
    chain = hashlib.sha256()
    with stream(path, "x") as out:
        def emit(value):
            line = canonical(value) + b"\n"
            out.write(line)
            chain.update(line)
        emit(header)
        for index in range(start, start + count):
            row = observe(target, index, tools)
            emit(row)
            total.add(row)
            if row["outcome"] != "match" or (index + 1) % 256 == 0:
                out.flush()
        end = total.summary(chain.hexdigest(), env == environment(target, tools))
        emit(end)
    return end


def check(path):
    """Recompute recipe order, time accounting and integrity without executing log contents."""
    total = Totals()
    chain = hashlib.sha256()
    with stream(path, "r") as src:
        def read(kind):
            line = src.readline(8 << 20)
            require(line.endswith(b"\n"), "absent, oversized or truncated row")
            value = json.loads(line)
            require(canonical(value) + b"\n" == line and value["kind"] == kind, "unexpected row")
            require(value["status"] == "NOT_RUN" and value["scored"] is False and
                    value["public"] is True, "invalid scope")
            chain.update(line)
            return value
        head = read("start")
        target = head["case"]["parameters"]["target"]
        require(head["schema"] == SCHEMA and head["manifest_sha256"] == MANIFEST_SHA and
                canonical(head["case"]) == canonical(TARGETS[target]), "different catalog")
        start, count = head["start"], head["count"]
        require(type(start) is int and type(count) is int and start >= 0 and count > 0, "range")
        driver = implementation(target)
        params = TARGETS[target]["parameters"]
        for index in range(start, start + count):
            row = read("observation")
            expected = canonical(driver.case(target, params["seed"], index))
            require(type(row["index"]) is int and index == row["index"] and
                    row["recipe_sha256"] == digest(expected) and canonical(row["recipe"]) == expected,
                    "input or index changed")
            result = row["result"]
            require(row["outcome"] == classify(result, params["maximum_input_bytes"]), "outcome mismatch")
            require("failure" in result or result["category"] == row["recipe"]["category"], "category")
            require(all(type(row[k]) is int and row[k] >= 0 for k in ("wall_ns", "child_cpu_us")),
                    "invalid time")
            total.add(row)
        sha = chain.hexdigest()
        end = read("summary")
        require(type(end["unchanged"]) is bool and
                canonical(end) == canonical(total.summary(sha, end["unchanged"])), "invalid summary")
        require(not src.read(1), "trailing content")
    return target, end


def clean(summary):
    return summary["unchanged"] and summary["counts"]["match"] == sum(summary["counts"].values())
