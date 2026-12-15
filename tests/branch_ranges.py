"""Check both projections of each branch against enumerated input pairs."""
import argparse
from itertools import product
import operator
from pathlib import Path
import subprocess
import tempfile


MIN, MAX = -2**63, 2**63-1
OPS = {"<": operator.lt, "<=": operator.le, ">": operator.gt,
       ">=": operator.ge, "==": operator.eq, "!=": operator.ne}
RANGES = [(-4, 4), (-4, -1), (0, 4), (-2, 2), (-4, -4), (4, 4), (1, 1)]


def cases(short):
    for (a, b), (c, d), (op, compare) in product(RANGES, RANGES, OPS.items()):
        prefix = f"fn main(i,j)={{let x=clamp(i,{a},{b}); let y=clamp(j,{c},{d}); "
        guard = f"x{op}y"
        for arm in (True, False):
            pairs = [(x, y) for x in range(a, b+1) for y in range(c, d+1) if compare(x, y) == arm]
            if not pairs:
                continue
            for index, name in enumerate('xy'):
                # Center each projection away from zero first, keeping both
                # the exact offset and its one-unit mutation representable.
                for shift, limit, step, choose in ((6, MAX, 1, max), (-6, MIN, -1, min)):
                    args = choose(pairs, key=operator.itemgetter(index))
                    offset = limit - args[index] - shift
                    def program(delta):
                        value = f"{name}{shift:+}{offset+delta:+}"
                        if short:
                            logic = "&&" if arm else "||"
                            return prefix + f"int({guard} {logic} {value}=={limit})}}"
                        body = "{"+value+"}"
                        return prefix + f"if {guard} " + (body+" else {0}" if arm else "{0} else "+body) + "}"
                    yield program(0), program(step), args, 1 if short else limit


def divisor_cases():
    # Each interval contains both signs. A bound of zero would make its
    # one-unit mutation an out-of-range literal instead of an overflow.
    spans = [(-2, 2), (-9, 3), (-3, 10), (-7, 7)]
    for (a, b), (c, d), k, op in product(spans, spans, (-1, -2), "/%"):
        results = {}
        for x, y in product(range(a, b+1), range(c, d+1)):
            if y <= k or y >= 1:
                q = abs(x)//abs(y) * (-1 if (x < 0) != (y < 0) else 1)
                results[q if op == "/" else x-y*q] = (x, y)
        guard = "y!=0" if k == -1 else "y!=0 && y!=-1"
        prefix = (f"fn main(i,j)={{let x=clamp(i,{a},{b}); let y=clamp(j,{c},{d}); "
                  f"if {guard} {{x{op}y")
        for edge, limit, step in ((min(results), MIN, -1), (max(results), MAX, 1)):
            def program(delta):
                # Keep MIN a signed literal, including in the one-unit edit.
                return prefix + f"+({limit-edge+delta})}} else {{0}}}}"
            yield program(0), program(step), results[edge], limit


def replay(solver, programs, expected_count):
    count = 0
    with tempfile.TemporaryDirectory(dir="build") as work:
        source, output = Path(work)/"guard.kn", Path(work)/"guard"
        build = ["./kern", "build", source, "-o", output]
        for good, bad, args, limit in programs:
            source.write_text(good)
            subprocess.run([*build, "--no-solver"], check=True, timeout=5)
            image = output.read_bytes()
            result = subprocess.check_output([output, *map(str, args)], timeout=5)
            if result != f"{limit}\n".encode():
                raise AssertionError((good, args, limit, result))
            source.write_text(bad)
            checks = [([*build, "--no-solver"], b"E47")]
            if solver:
                checks.append((build, b"E30"))
            for command, expected in checks:
                failure = subprocess.run(command, capture_output=True, timeout=8)
                if failure.returncode != 1 or expected not in failure.stderr or output.read_bytes() != image:
                    raise AssertionError((bad, args, expected, failure.returncode, failure.stderr))
            count += 1
    if count != expected_count:
        raise AssertionError(("changed endpoint coverage", count))
    print(f"{count} exact endpoints certified and executed, {count} one-unit overflows require proof")
    if solver:
        print(f"Solver rejected all {count} overflows and preserved each preceding executable")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solver", action="store_true", help="also require E30 on every one-unit edit")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--divisors", action="store_true", help="exercise both signs of a guarded divisor")
    mode.add_argument("--short", action="store_true", help="exercise && and || instead of if arms")
    args = parser.parse_args()
    if args.divisors:
        replay(args.solver, divisor_cases(), 128)
    else:
        replay(args.solver, cases(args.short), 1784)
