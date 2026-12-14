"""Exercise Rune's Tab policy, streaming selection and complete keyboard walks."""

import sys
from itertools import product
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

ORDER_MAX = 2**31 - 1
STRIDE = 2**32
NONE, INVALID, TRAPPED, FORWARD, BACKWARD = -1, -2, -3, -4, -5
BITS = (0, 1)


def sort_key(order, node):
    return order if order > 0 else ORDER_MAX, node


def pack(pair):
    return NONE if pair is None else pair[0] * STRIDE + pair[1]


def choose(stops, anchor, back):
    order = sorted(stops, reverse=bool(back))
    if not order:
        return None, False
    if anchor is None:
        return order[0], False
    for key in order:
        if (back and key < anchor) or (not back and key > anchor):
            return key, False
    return order[0], True


def walk_cases():
    # Table in tab_always_tests.rs. Return activation alone grants no Tab stop.
    for current, back, full, preserve in product(range(-1, 7), BITS, BITS, BITS):
        row = 5 if current == 5 else 4
        stops = (0, 1, 2, 3, row, 6) if full else (0, 3, row, 6)
        target, wrapped = choose(stops, None if current == NONE else current, back)
        if wrapped and preserve:
            target = BACKWARD if back else FORWARD
        yield (current, back, full, preserve), target
    for args in ((-2, 0, 1, 0), (7, 1, 0, 1), (1, 0, 2, 1), (4, -1, 0, 1), (0, 1, 0, 2)):
        yield args, INVALID


def admission_cases():
    zeros = (0,) * 10
    yield zeros, 0
    yield (1,) * 10, 1
    for flag in range(10):
        for value in (1, 2, -1):
            yield (*zeros[:flag], value, *zeros[flag + 1:]), 1 if value == 1 else INVALID


def key_cases():
    for order, node in product(
        (-2**31, -1, 0, 1, ORDER_MAX), (0, 1, STRIDE - 1)
    ):
        yield (order, node), pack(sort_key(order, node))
    for args in ((-2**31 - 1, 0), (ORDER_MAX + 1, 0), (0, -1), (0, STRIDE)):
        yield args, INVALID


def pick_cases():
    keys = (None, (1, 7), (1, 8), (ORDER_MAX, STRIDE - 1))
    for anchor, back, x, y in product(keys, BITS, keys, keys):
        result, _ = choose([k for k in (x, y) if k is not None], anchor, back)
        yield (pack(anchor), back, pack(x), pack(y)), pack(result)
    for args in ((0, 0, -1, -1), (-1, 2, -1, -1), (-1, 0, -2, -1), (-1, 1, -1, STRIDE - 1)):
        yield args, INVALID


def invalid_scan_cases():
    for i, bad in enumerate((STRIDE - 1, -1, -2, 2**31, STRIDE, 2, -1)):
        args = [-1, 0, -1, 0, 1, 1, 0]
        args[i] = bad
        yield args, INVALID


def boundary_cases():
    # boundary_exit_tests.rs. Removing all stops has distinct modal, layer
    # and host outcomes. A stale pointer anchor is independent of focus.
    for back, preserve, modal, layer, focused in product(BITS, repeat=5):
        expected = NONE
        if modal:
            expected = TRAPPED
        elif preserve and focused and not layer:
            expected = BACKWARD if back else FORWARD
        yield (-1, back, -1, preserve, modal, layer, focused), expected
    for i, bad in enumerate((-2, 2, 0, -1, 2, -1, 2)):
        args = [-1, 0, STRIDE, 1, 0, 0, 1]
        args[i] = bad
        yield args, INVALID


def groups(member, group):
    # Pick a representative in document order, before sorting by Tab order.
    # Member 2 is disabled, 4 and 5 admit only programmatic focus.
    orders = (9, 0, 2, 1, -1, -1)
    for focused, selected in product(range(-1, 6), ((), (1,), (3, 1), (4, 2))):
        candidates = [0, 1, 3]
        first = next((i for i in candidates if i in selected), candidates[0])
        chosen = focused if focused in candidates else first
        negative = focused if focused in (4, 5) else NONE
        expected = sort_key(orders[chosen], negative if negative != NONE else chosen)
        best = NONE
        for i in reversed(range(len(orders))):
            best = member.value(best, orders[i], i, int(i != 2), int(i in selected), int(i == focused))
        if best % STRIDE != chosen:
            raise AssertionError((member.arch, focused, selected, best, chosen))
        group.check("representative", [((best, orders[chosen], negative), pack(expected))])
    member.check("member", [
        ((-1, -1, 5, 1, 1, 1), NONE),
        ((-2, 0, 1, 1, 0, 0), INVALID),
        ((-1, 0, STRIDE - 1, 1, 0, 0), 3 * STRIDE - 1),
    ])
    group.check("group", [
        ((-1, 0, 5), NONE),
        ((3 * STRIDE, 0, -1), INVALID),
        ((0, -1, -1), INVALID),
        ((0, 0, STRIDE), INVALID),
    ])


def scenes():
    # Rune's two-button scopes and three negative tab_index anchors.
    for orders in ((0, 0), (-1, 0, -1, 0, -1)):
        for current, back in product(range(len(orders)), BITS):
            nodes = [(order, i, 1, 1) for i, order in enumerate(orders)]
            yield nodes, current, back
    rng = Random(127)
    for _ in range(48):
        nodes = [
            (rng.choice((-1, 0, 0, 1, 2, ORDER_MAX)), i, rng.randrange(2), rng.randrange(2))
            for i in range(rng.randint(1, 7))
        ]
        yield nodes, rng.randrange(-1, len(nodes)), rng.randrange(2)


def replay(step, target):
    count = 0
    for nodes, current, back in scenes():
        start = None if current == NONE else sort_key(*nodes[current][:2])
        stops = [sort_key(t, i) for t, i, e, a in nodes if t >= 0 and e and a]
        expected, wrapped = choose(stops, start, back)
        best = NONE
        for node in reversed(nodes):
            best = step.value(pack(start), back, best, *node)
        if best != pack(expected):
            raise AssertionError((step.arch, nodes, current, back, best, expected))
        for preserve, modal, layer in ((0, 0, 0), (1, 0, 0), (1, 1, 0), (1, 0, 1)):
            result = expected[1] if expected else TRAPPED if modal else NONE
            if preserve and not (layer or modal) and (wrapped or (not stops and current != NONE)):
                result = BACKWARD if back else FORWARD
            args = pack(start), back, best, preserve, modal, layer, int(current != NONE)
            target.check("target", [(args, result)])
            count += 1
    return count


def builds(name, args):
    main = f"fn main({args}) = tab_{name}({args})\n".encode()
    return programs(HERE / "tab.kn", laws=HERE / f"{name}.laws.kn", main=main)


def test_focus():
    for name, args, cases in [
        ("key", "order,node", key_cases),
        ("admit", "full,app,option,input,native,keys,always,caret,list,group", admission_cases),
        ("pick", "anchor,back,best,stop", pick_cases),
    ]:
        for program in builds(name, args):
            program.check(name, cases())
    for program in programs(HERE / "tab.kn"):
        program.check("walk", walk_cases())
    members = builds("member", "best,order,node,eligible,selected,focused")
    choices = builds("group", "best,order,negative")
    for member, group in zip(members, choices, strict=True):
        groups(member, group)
    steps = builds("step", "anchor,back,best,order,node,eligible,admitted")
    targets = builds("target", "anchor,back,best,preserve,modal,layer,focused")
    for step, target in zip(steps, targets, strict=True):
        step.check("step", invalid_scan_cases())
        target.check("target", boundary_cases())
        count = replay(step, target)
        print(f"{step.arch} focus passed Tab laws, keyboard walks and {count} scope decisions")


if __name__ == "__main__":
    test_focus()
