"""Compare compiler sessions without pooling programs, workloads or sizes."""
import json
from statistics import median

from evaluation.arithmetic.summary import PHASES, SCALE, compare, times
from .registers import DRIVERS, HERE, TASKS


def ratios(data, name, mode):
    rows = {(k, version): elapsed for k, driver, job, _, version, elapsed, *_ in data["drivers"]["runs"]
            if (driver, job) == (name, mode) and k >= 0}
    values = sorted(rows[k, "current"]/rows[k, "prior"] for k in range(18))
    return median(values), values[1], values[-2], sum(v < 1 for v in values)


if __name__ == "__main__":
    for session in (1, 2):
        data = json.loads((HERE / f"registers{session}.json").read_text())
        print(session, "bytes build_ms startup_us single_us batch_us/input large_us/input")
        for name, item in data["programs"]["edit"].items():
            print(name, item["bytes"], *(round(median(times(data, "edit", phase, name))/SCALE[phase], 5)
                                        for phase in PHASES))
        print("current/peer median second penultimate lower")
        for phase in PHASES:
            for peer in ("prior.kn", "fast.c", "fast.go"):
                result = compare(data, "edit", phase, "fast.kn", peer)
                print(phase, peer, *(round(x, 5) for x in result))
        for driver in DRIVERS:
            for mode, job in enumerate(TASKS):
                print(driver, job, *(round(x, 5) for x in ratios(data, driver, mode)))
