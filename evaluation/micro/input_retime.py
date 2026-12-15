"""Retime the pinned programs in a new directory, independent of compiler debug paths."""
import argparse
import gzip
import json
from pathlib import Path

from . import comparison_wall, digest, images, input_pages as plan, single_search, two_fields
from . import window_comparisons as windows
from ..contract import require
from ..observe import write_report


def process(root,study,inputs):
    reports = []
    for seed in study.SEEDS:
        rows = json.loads(gzip.decompress((root/str(seed)/"samples.gz").read_bytes()))
        samples,_ = comparison_wall.wall_pairs(rows,inputs,seed)
        reports.append(two_fields.estimate(samples,seed))
    paired = {k:[s[k] for s in reports] for k in reports[0]}
    return dict(measurements=paired,verdicts={k:two_fields.verdict(v) for k,v in paired.items()})


def build(root,prior):
    root.mkdir(parents=True)
    programs = {}
    for key in two_fields.NAMES:
        target = root/"prepared"/key
        windows.build(target,"prepared",key,prior)
        image = digest((target/"program").read_bytes())
        require(image==plan.IMAGES[key],"different executable for "+key)
        programs["prepared/"+key] = dict(image=image,source=digest(windows.source(key,"prepared").encode()))
    return programs


def run(folder,prior,cpu):
    programs = build(folder,prior)
    compilers = {"Prior":digest(prior.read_bytes()),
                 "Kern":digest((images.PROJECT/"slop-cross").read_bytes())}
    for name,study in plan.STUDIES.items():
        inputs = study.programs()
        root = folder/name
        root.mkdir()
        (root/"prepared").symlink_to(folder/"prepared",target_is_directory=True)
        meta = dict(programs=programs,compilers=compilers,tools=images.tool_info(),
                    runner=digest(Path(__file__).read_bytes()),study=digest(Path(plan.__file__).read_bytes()),
                    libc=digest(Path("/usr/lib/libc.so.6").read_bytes()),
                    cases={k:[digest(v.packet),digest(answer)] for (_,k),(v,answer) in inputs.items()})
        single_search.run(root,inputs,study.SEEDS,meta,cpu)
        write_report(root/"process.json",process(root,study,inputs))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    cli.add_argument("--prior",type=Path,required=True)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--cpu",type=int)
    mode.add_argument("--build-only",action="store_true")
    args = cli.parse_args()
    if args.build_only:
        print(build(args.folder.resolve(),args.prior.resolve()))
    else:
        run(args.folder.resolve(),args.prior.resolve(),args.cpu)
