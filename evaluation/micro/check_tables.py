"""Check published comparison tables against independently replayed trial records."""
import csv
from . import compare, images
from ..contract import require


def check_rows(path,summary,dimensions):
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    unseen = set(summary["cells"])
    require(len(rows)==len(unseen)==summary["family_size"],"wrong comparison count")
    for row in rows:
        label = row.get("case",row.get("distribution"))
        key = "/".join((row["mode"],label,row["baseline"]))
        require(key in unseen,"unknown or repeated comparison")
        unseen.remove(key)
        cell = summary["cells"][key]
        lo,hi = cell["simultaneous95"]
        expected = dict(**dimensions[label],mode=row["mode"],baseline=row["baseline"],
                        kern_median_us=cell["candidate"]["median"]/1000,
                        baseline_median_us=cell["baseline"]["median"]/1000,
                        geometric_ratio=cell["ratio"],simultaneous95_low=lo,simultaneous95_high=hi,
                        paired_blocks=cell["candidate"]["n"],scored=summary["scored"])
        require(row=={k:str(v) for k,v in expected.items()},"changed published values for "+key)


def check_archive(revision,record,summary):
    dimensions = {c["id"]:dict(case=c["id"],operation=c["parameters"]["operation"],
                               input_bytes=c["parameters"]["size_bytes"])
                  for c in compare.CASES if c["id"] in compare.CORE}
    check_rows(compare.BENCH/f"micro-{revision}-results.csv",summary,dimensions)
    with (compare.BENCH/f"micro-{revision}-programs.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    sources = images.sources(revision)
    require([r["program"] for r in rows]==list(sources),"changed program inventory")
    for row in rows:
        name = row["program"]
        image = record["images"]["process"][name]
        # The published candidate path predates moving its source to history.
        original = images.SOURCES[name] if name=="Kern" else sources[name]
        require(row["source_path"]==str(original.relative_to(images.PROJECT)) and
                row["source_sha256"]==image["source"] and
                row["source_bytes"]==str(sources[name].stat().st_size) and
                row["elf_bytes"]==str(image["bytes"]) and row["elf_sha256"]==image["sha256"] and
                row["scored"]=="False","changed source or executable inventory for "+name)
