"""Replay all 24 commands with five installed SlopLang utilities and five Blood tools."""
from pathlib import Path

from evaluation.cli import fields, joint, objects, space

ARCHIVE = Path("bench/cli-utilities.json")
REVISION = "f68054e3f0a93f8db613afcd5113472d93641e80"
PROGRAMS = {name: Path("utilities", name + (".pig" if name == "ldu" else ".kn"))
            for name in ("lgrep", "lfind", "ldu", "lfields", "ljson")}
FLAGS = {name: ["--io", "--workers", "--opt"] if name in ("lgrep", "lfind", "ldu")
         else ["--io", "--opt"] for name in PROGRAMS}


def commands():
    rows = joint.commands()
    # Keep the original operands and both peers' two-worker budgets.
    compressed = rows["compressed"]
    compressed["SlopLang"] = ["/lgrep", "-j2", "-z", "-h", "-F", "fn ", *compressed["Blood"][-40:]]
    rows["apparent"] = {k: v for k, v in space.commands()["source-bytes-2"].items() if k in joint.PEERS}
    for key, operation in zip(("sum", "first", "count", "regex", "status404"),
                              ("sum", "first", "count", "mask", "literal"), strict=True):
        args = fields.JOBS[operation][1]
        rows[key]["SlopLang"] = ["/lfields", "-d", ",", "-o", " ", *args]
    for key, operation in (("name", "name"), ("sorted", "ordered"), ("project", "select"),
                           ("compact", "compact"), ("entries", "entries")):
        rows[key]["SlopLang"] = ["/ljson", *objects.JOBS[operation][1]]
    return rows


PINS = {
    **joint.PINS,
    "commands": "e711de28cb30c698bd4bbc723f3b331970d892865318e5361fff71153946ba82",
    "binaries": "fe0d18e84139658710c9dc0fa0208184d37f625ab1b85509b6f213d307f55008",
    "sources": "530601fa9ed592441e7d4a5414e53674ce50aea0a26061ba47c57f8b661bf381",
}
DESIGN = joint.Design(ARCHIVE, REVISION, 60, PROGRAMS, FLAGS, commands, PINS)


if __name__ == "__main__":
    joint.main(DESIGN, __doc__)
