"""Verify that the byte comparison changed only the ordered-triple map."""
import argparse
from pathlib import Path

from build import SRC
import byte_report as previous
import predicate_build as study
from scan_report import table

ROOT = SRC/"history/byte-predicates"
MARK = "<!-- predicate results -->\n\n"
KEY = "ascending"


def check_delta(current,old):
    if current.get("baseline")!=study.BASE or current["versions"]!=old["versions"]:
        raise ValueError("Changed compiler or peer toolchain")
    modules = current["modules"]
    for name in ("Scalar",*previous.b.fb.PEERS):
        if modules[name]!=old["modules"][name]:
            raise ValueError("Changed peer")
    if modules["Prior"]!=old["modules"]["Slop"]:
        raise ValueError("Changed previous module")
    for key,entry in modules["Slop"]["maps"].items():
        before = modules["Prior"]["maps"][key]
        if key!=KEY and entry!=before:
            raise ValueError("Unrelated filter changed")
        if key==KEY and any(entry[f]==before[f] for f in ("wat","listing")):
            raise ValueError("Ordered-triple implementation did not change")


def validate(root=ROOT,rebuilt=False):
    old,_ = previous.prior.read_archive(previous.ROOT,previous.FILES,previous.b.COMPILED,False)
    modules,trials,versions = previous.validate(root,rebuilt,study)
    check_delta(previous.prior.read(root/"builds.json"),old)
    return modules,trials,versions


def render(root=ROOT,rebuilt=False):
    _,trials,_ = validate(root,rebuilt)
    rows = []
    for engine,name in previous.LABELS.items():
        group = list(previous.windows(trials,engine,KEY))
        for m in group:
            if m["Prior"]<=0:
                raise ValueError("Cannot compare to a zero median")
        gains = [100*(1-m["Slop"]/m["Prior"]) for m in group]
        rows.append([name,previous.verdict(group,["Prior"],study),
                     f"{min(gains):.1f}% to {max(gains):.1f}%",
                     previous.verdict(group,previous.b.fb.PEERS,study)])
    return ("## Ordered triples\n\n"+table(
        ["Engine","Against 02fe899","Time saved across schedules","Against peers"],rows)
        +"\n\n"+previous.render(root,rebuilt,study))


def published():
    parts = (SRC/"byte-predicates.md").read_text().split(MARK)
    if len(parts)!=2 or render()+"\n"!=parts[1]:
        raise ValueError("Byte predicate results changed")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=ROOT)
    cli.add_argument("--archive",nargs=2,type=Path,metavar=("FIRST","SECOND"))
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    if args.archive:
        previous.archive(args.input,args.archive,study)
    print(render(args.input,args.rebuilt))
