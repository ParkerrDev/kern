"""Recount the same passing source files with three pinned tokenizers."""
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import sys

ENCODINGS = ("o200k_base", "cl100k_base", "p50k_base")
REPORT = Path("docs/tokenizers.csv")
TASKS = ("clamp", "median", "between")


def recount():
    import tiktoken
    pilots = [json.loads(Path(f"bench/{file}.json").read_bytes()) for file in ("tokens", "peer-tokens")]
    first, second = pilots
    if first["briefs"] != second["briefs"] or first["scores"].keys() & second["scores"].keys():
        raise ValueError("Incompatible pilots")
    if not all(p["tiktoken"] == tiktoken.__version__ == "0.14.0" and p["encoding"] == ENCODINGS[0]
               for p in pilots):
        raise ValueError("Expected the original o200k_base pilot and tiktoken 0.14.0")
    table = io.StringIO()
    out = csv.writer(table, lineterminator="\n")
    out.writerow(["encoding", "implementation", "task", "source_tokens", "brief_tokens", "cases"])
    for name in ENCODINGS:
        encoding = tiktoken.get_encoding(name)
        for impl, row in (first["scores"] | second["scores"]).items():
            for key in TASKS:
                trial = row["tasks"][key]
                brief = first["briefs"][key]
                if not trial["passed"] or not trial["files"]:
                    raise ValueError(f"Incomplete submission for {impl}/{key}")
                source = 0
                for path, digest in trial["files"].items():
                    data = Path(path).read_bytes()
                    if sha256(data).hexdigest() != digest:
                        raise ValueError(f"Source changed at {path}")
                    source += len(encoding.encode(data.decode("utf-8")))
                cost = len(encoding.encode(brief["text"]))
                if name == ENCODINGS[0] and (source, cost) != (trial["source"], trial["brief"]):
                    raise ValueError(f"Original count changed for {impl}/{key}")
                out.writerow([name, impl, key, source, cost, brief["cases"]])
    return table.getvalue()


def charts(metrics):
    """Read a published recount without downloading any tokenizer data."""
    counts = {name: {impl: {} for impl in metrics} for name in ENCODINGS}
    briefs = {name: {} for name in ENCODINGS}
    cases = {"clamp": 10, "median": 51, "between": 51}
    for row in csv.DictReader(REPORT.read_text().splitlines()):
        name, impl, key = row["encoding"], row["implementation"], row["task"]
        target = counts[name][impl]
        cost, source = int(row["brief_tokens"]), int(row["source_tokens"])
        if (key in target or int(row["cases"]) != cases[key] or min(cost, source) <= 0
                or briefs[name].setdefault(key, cost) != cost):
            raise ValueError(f"Inconsistent token count for {name}/{impl}/{key}")
        target[key] = source
    for name, scores in counts.items():
        for impl, row in scores.items():
            if set(row) != set(TASKS):
                raise ValueError(f"Incomplete recount for {name}/{impl}")
            raw = sum(row.values())
            mean = (raw + sum(briefs[name].values())) / len(TASKS)
            row.update(program=raw/len(TASKS), task=mean, result=mean)
            if name == ENCODINGS[0] and any(metrics[impl][k] != v for k, v in row.items()):
                raise ValueError(f"Original and recounted scores disagree for {impl}")
    del counts[ENCODINGS[0]]
    return counts


if __name__ == "__main__":
    sys.stdout.write(recount())
