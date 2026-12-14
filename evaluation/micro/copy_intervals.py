"""Compute simultaneous intervals for the complete repeated copy experiment."""
import argparse
import json
import math
from pathlib import Path

from . import copy_batch as batch, digest
from ..contract import require
from ..observe import write_report
from ..observe.report import audit
from ..stats import timings

DRAWS = 112000


def copy_bounds(point, draws, family_size):
    """Select the same four nearest ranks as timings.bounds in place."""
    def endpoints(denominator):
        return ((len(draws)-1)//denominator,
                (len(draws)*(denominator-1)-1)//denominator)

    pointwise = endpoints(40)
    simultaneous = endpoints(40*family_size)
    draws.partition(pointwise+simultaneous)
    return dict(ratio=math.exp(point),
                pointwise95=[math.exp(draws[i]) for i in pointwise],
                simultaneous95=[math.exp(draws[i]) for i in simultaneous])


def estimates(cells, keys):
    import numpy as np

    require(len(keys)==len(cells)>0 and set(keys)==set(cells), "incomplete family")
    require(DRAWS>=40*len(keys), "insufficient bootstrap draws")
    expected = [str(b) for b in range(batch.BLOCKS)]
    # Draw a complete block at a time. Each column is its multiplicity.
    # The same block indices are used for every size, layout and peer.
    rng = np.random.default_rng(timings.SEED)
    weights = rng.multinomial(batch.BLOCKS, [1/batch.BLOCKS]*batch.BLOCKS, size=DRAWS)
    weights = weights.astype(np.float64)
    result = {}
    for key in sorted(keys):
        require([r["block"] for r in cells[key]]==expected, "incomplete block sequence")
        logs, stats = timings.paired_logs(cells[key])
        draws = np.einsum("ij,j->i", weights, logs, optimize=False)/batch.BLOCKS
        # Use the same nearest ranks as the ordinary paired analysis.
        point = math.fsum(logs)/batch.BLOCKS
        result[key] = dict(**stats, **copy_bounds(point, draws, len(keys)))
    return dict(cells=result, seed=timings.SEED, draws=DRAWS, family_size=len(keys),
                direction="candidate / baseline", numpy=np.__version__,
                correction="two-sided percentile bootstrap with Bonferroni tails")


def analyze(folder):
    old = folder/"intervals.json"
    original = json.loads(old.read_bytes())
    require(batch.summarize(folder)==original, "replay failed")
    meta = audit(folder/"host.json")["metadata"]
    rows = (folder/"samples.txt").read_bytes().splitlines()
    cells = batch.pairs(meta["plan"]["seed"], rows, meta["plan"]["family"])
    result = estimates(cells, list(original["cells"]))
    for key, row in result["cells"].items():
        require(row["ratio"]==original["cells"][key]["ratio"], "changed estimate")
    return dict(**batch.MARKERS, units="ns/call", original=digest(old.read_bytes()),
                analysis=digest(Path(__file__).read_bytes()), **result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    report = analyze(args.folder)
    path = args.folder/"simultaneous.json"
    if path.exists():
        require(report==json.loads(path.read_bytes()), "changed intervals")
    else:
        write_report(path, report)
    print(f"{report['family_size']} simultaneous intervals, unscored. See {path}")


if __name__=="__main__":
    main()
