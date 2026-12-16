"""Summarize the balanced batches separately from the original field schedule."""
import argparse
import json
from statistics import median

from evaluation.arithmetic.summary import PHASES, SCALE, times
from .study import HERE
from .tables import BLOCKS, SETS, SIZES

PEERS = ("prior.kn", "fast.c", "fast.go")


def costs(data, group, size, name):
    values = {k: elapsed for g, n, k, tool, elapsed, *_ in data["batches"]
              if (g, n, tool) == (group, size, name) and k >= 0}
    return [values[k] for k in range(BLOCKS)]


def compare(data, group, size, peer):
    a, b = (costs(data, group, size, name) for name in ("fast.kn", peer))
    ordered = sorted(x/y for x, y in zip(a, b, strict=True))
    return median(ordered), ordered[16], ordered[-17], sum(v < 1 for v in ordered)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", choices=("tables", "shifts"), default="tables")
    study = parser.parse_args().study
    for session in (1, 2):
        data = json.loads((HERE / f"{study}{session}.json").read_text())
        print(session, "bytes build_ms startup_us single_us batch_us/input large_us/input")
        for name, item in data["programs"]["edit"].items():
            print(name, item["bytes"], *(round(median(times(data, "edit", phase, name))/SCALE[phase], 5)
                                        for phase in PHASES))
        print("group size current_us/input peer median 17th 32nd lower")
        for group in SETS:
            for size in SIZES:
                elapsed = median(costs(data, group, size, "fast.kn")) / (size * 1000)
                for peer in PEERS:
                    result = compare(data, group, size, peer)
                    print(group, size, round(elapsed, 5), peer, *(round(v, 5) for v in result))
