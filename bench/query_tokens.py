"""Count ten integer queries after checking ordered results against SQLite."""
import argparse
import csv
import io
import random
from contextlib import closing
from hashlib import sha256
from pathlib import Path

from bench.recount import ENCODINGS
from forms import query, table

REPORT = Path(__file__).resolve().parents[1] / "docs/query-tokens.csv"
BRIEF = ("Table t has integer columns id, dept, qty. Return values in source order "
         "unless sorted. Break ties by first occurrence. ")
CASES = (
    ("all", "Return all rows.", "*", "select * from t order by rowid"),
    ("size", "Count all rows.", "count()", "select count(*) from t"),
    ("sort", "Sort by quantity descending then department ascending.",
     "* -qty +dept", "select * from t order by qty desc,dept,rowid"),
    ("range", "Return id and qty for quantities from -2 through 3, highest quantity first.",
     "?qty>=-2 ?qty<4 id qty -qty", "select id,qty from t where qty between -2 and 3 order by qty desc,rowid"),
    ("exclude", "Return qty and dept outside department -1 where id is at most 10.",
     "?dept!=-1 ?id<=10 qty dept", "select qty,dept from t where dept!=-1 and id<=10 order by rowid"),
    ("match", "Return department 2 rows with id above 3.",
     "?id>3 ?dept=2 *", "select * from t where id>3 and dept=2 order by rowid"),
    ("counts", "Count rows and present quantities where id is negative.",
     "?id<0 count() count(qty)", "select count(*),count(qty) from t where id<0"),
    ("summary", "Return the sum, minimum, maximum and count of quantities, then row count.",
     "sum(qty) min(qty) max(qty) count(qty) count()",
     "select sum(qty),min(qty),max(qty),count(qty),count(*) from t"),
    ("departments", "Return each department, total quantity and row count, highest total first.",
     "dept sum(qty) count() -sum_qty",
     "select dept,sum(qty),count(*) from t group by dept order by 2 desc,min(rowid)"),
    ("groups", ("Group by department and quantity. Return minimum id, dept, qty, maximum id and row count. "
     "Order by count descending, dept ascending then qty descending."),
     "min(id) dept qty max(id) count() -count +dept -qty",
     "select min(id),dept,qty,max(id),count(*) from t group by dept,qty order by 5 desc,2,3 desc"),
)


def trials():
    rng = random.Random(5923)
    for size in (1, 2, 8, 22, 23, 91, 256):
        ids = [i - size//2 for i in range(size)]
        rng.shuffle(ids)
        data = table.Table(("id", "dept", "qty"), tuple(
            (i, rng.randrange(-3, 4), rng.randrange(-5, 5)) for i in ids))
        with closing(table.to_sqlite(data, "t")) as db:
            for name, _, expression, sql in CASES:
                body = "t " + expression
                rows = tuple(db.execute(sql))
                if query.evaluate(body, {"t": data}).rows != rows:
                    raise ValueError(f"ordered result mismatch in {name} at {size} rows")
                yield name, data, body, rows


def measure():
    import tiktoken

    if tiktoken.__version__ != "0.14.0":
        raise ValueError("Use tiktoken 0.14.0")
    outputs = {case[0]: sha256() for case in CASES}
    for name, data, _, rows in trials():
        outputs[name].update((table.encode(data) + "\n" + repr(rows) + "\n").encode())
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["case", "format", "source", *ENCODINGS, "brief", *("task_" + e for e in ENCODINGS),
                     "data_and_results_sha256"])
    encoders = [tiktoken.get_encoding(name) for name in ENCODINGS]
    for name, task, expression, sql in CASES:
        body = "t " + expression
        for label, text in (("Kern", body), ("Kern named", f"query q{{{body}}}"), ("SQLite", sql)):
            counts = [len(enc.encode(text)) for enc in encoders]
            totals = [cost + len(enc.encode(BRIEF + task)) for cost, enc in zip(counts, encoders, strict=True)]
            writer.writerow([name, label, text, *counts, BRIEF + task, *totals, outputs[name].hexdigest()])
    return buffer.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    result = measure()
    if parser.parse_args().check:
        if REPORT.read_text() != result:
            raise SystemExit("Review query texts, ordered values and tokenizer counts")
    else:
        REPORT.write_text(result)
