"""Session medians, paired spreads and first-invalid-zero controls."""
from .distribution import GROUPS, SIZES
from .run import TASKS, fresh
from .summary import paired, read, report


def compare(stem, tasks):
    sessions = [read(i, stem) for i in (1, 2)]
    for task in tasks:
        for phase in SIZES:
            for form in ("old", "new"):
                target = form+".kn"
                peers = [form+"."+ext for ext in ("c", "go", "pmr")]
                if form == "new":
                    peers.insert(0, "old.kn")
                for peer in peers:
                    values = [paired(d, task, phase, peer, target) for d in sessions]
                    print(task, phase, target, peer,
                          *(f"{m:.4f} ({lo:.4f} to {hi:.4f}) {w}" for m, lo, hi, w in values))


if __name__ == "__main__":
    rejected = sum(any(c == "0" and (not j or s[j-1] not in "12")
                       for j, c in enumerate(s)) for s, _ in fresh("decode"))
    print("Early exits among fresh inputs", rejected)
    report("advance", TASKS)
    compare("advance", TASKS)
    compare("dist", GROUPS)
    report("decimal", ("decode",))
    compare("decimal", ("decode", *GROUPS))
