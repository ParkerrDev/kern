"""Report per-command costs and paired wall-time ratios for checked offsets."""
from statistics import median

from .offset import BLOCKS, SETS, SIZES
from .run import TASK
from .summary import SIZES as PHASES, archive, times


def paired(data, group, size, peer):
    costs = {(k, name): ns for g, n, k, name, ns, *_ in data["batches"]
             if (g, n) == (group, size) and k >= 0}
    ratios = sorted(costs[k, "fast.kn"]/costs[k, peer] for k in range(BLOCKS))
    return median(ratios), ratios[16], ratios[-17], sum(x < 1 for x in ratios)


if __name__ == "__main__":
    sessions = [archive("offset", i) for i in (1, 2)]
    for name, item in sessions[0]["programs"][TASK].items():
        costs = []
        for phase, size in PHASES.items():
            values = [median(times(d, TASK, phase, name).values())/size/1000 for d in sessions]
            costs.append(" / ".join(f"{v:.3f}" for v in values))
        print("|", name, "|", item["tokens"], "|", item["bytes"], "|", " | ".join(costs), "|")
    for group in SETS:
        for size in SIZES:
            for peer in ("prior.kn", "fast.c", "fast.go"):
                results = [paired(d, group, size, peer) for d in sessions]
                print(group, size, peer, *(f"{m:.4f} ({a:.4f} to {b:.4f}) {w}"
                                         for m, a, b, w in results))
