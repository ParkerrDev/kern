"""Verify the weighted byte comparison, the two searches and their controls."""
import argparse
from hashlib import sha256
from pathlib import Path

from build import SRC
import footprint
import shuffle_report as common
import weight_bias as s
import weight_build as b
import weight_probes as p

ROOT = SRC/"history/byte-weights"
MARK = "<!-- weight results -->\n\n"
STUDIES = ((p,("probe","again")),(s,("split","more")),(b,("first","second")))
SELECTED = "Shift late"


def previous():
    path = p.PREVIOUS/"compiled-builds.json"
    if sha256(path.read_bytes()).hexdigest()!="e990b617a28c4298a30342e6f62b98112fe85c6d73f70fc15e291bf794eb1d94":
        raise ValueError("Changed 098ef52 builds")
    return common.old.prior.read(path)


def validate(root=ROOT,rebuilt=False):
    sdk = footprint.verify()[1]["filters-batch-u8-simd.wasm"]
    return common.check_runs(root,rebuilt,previous(),sdk,STUDIES,SELECTED)


def render(root=ROOT,rebuilt=False):
    return common.tables(validate(root,rebuilt),STUDIES,SELECTED,ROOT,root==ROOT,"Results for intensity")


def published():
    parts = (SRC/"byte-weights.md").read_text().split(MARK)
    if len(parts)!=2 or render()+"\n"!=parts[1]:
        raise ValueError("Weight results changed")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=ROOT)
    cli.add_argument("--archive",action="store_true",help="collect the six named runs into a new directory")
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    if args.archive:
        common.archive(args.input,STUDIES)
    print(render(args.input,args.rebuilt))
