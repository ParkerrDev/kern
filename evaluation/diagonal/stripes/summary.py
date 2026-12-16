"""Print command medians and paired elapsed ratios for each session."""
import json
from statistics import median

from evaluation.arithmetic.summary import PHASES, SCALE, compare, times
from .study import HERE, NAMES, TASK


if __name__ == "__main__":
    for session in (1, 2):
        data = json.loads((HERE / f"run{session}.json").read_text())
        print(session, "tokens bytes build_ms startup_us single_us batch_us/input large_us/input")
        for name in NAMES:
            item = data["programs"][TASK][name]
            print(name, item["tokens"], item["bytes"],
                  *(round(median(times(data, TASK, p, name))/SCALE[p], 5) for p in PHASES))
        print("phase stripe.kn/peer median second penultimate lower")
        for phase in PHASES:
            for peer in NAMES:
                if peer != "stripe.kn":
                    result = compare(data, TASK, phase, "stripe.kn", peer)
                    print(phase, peer, *(round(x, 5) for x in result))
