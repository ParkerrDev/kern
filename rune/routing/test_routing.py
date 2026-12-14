"""Replay Rune's held-press and phased gesture state machines on both CPUs."""
import sys
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

BEGIN, MOVE, END, WHEEL = range(4)
IGNORE, CHAIN, EMPTY, DECLINE, CLEAR = range(5)
INVALID, BLOCKED, IDLE = -3, -2, -1
LARGEST = 2**63 - 1


def builds(name, args):
    kind, prefix = ("capture", "held") if name in ("step", "read") else ("gesture", "gesture")
    main = f"fn main({args}) = {prefix}_{name}({args})\n".encode()
    return programs(HERE / f"{kind}.kn", laws=HERE / f"{name}.laws.kn", main=main)


def check(actual, expected, context):
    if actual != expected:
        raise AssertionError((context, actual, expected))


def presses(step, read):
    # Cache the complete native tables. Walk all histories against independent
    # flags instead of launching another process for every repeated prefix.
    edges = {(s, e): step.value(s, e) for s, e in product(range(10), range(6))}
    views = {(s, d): tuple(read.value(s, d, f) for f in range(6))
             for s, d in product(range(10), (0, 1))}
    count = 0
    for second in (False, True):
        for size in range(7):
            for history in product(range(6), repeat=size):
                state = int(second)
                inside, cancelled, left = True, False, False
                for event in history:
                    state = edges[state, event]
                    if event <= 1:
                        inside = event == 0
                    elif event <= 3:
                        cancelled = True
                    else:
                        left = event == 4
                live = inside and not (cancelled or left)
                for delay in (0, 1):
                    expected = (live, live and not delay, live and not second,
                                live and second, cancelled, left)
                    check(views[state, delay], expected, (second, history, delay))
                count += 1
    step.check("step", [((s, e), -1) for s, e in [(-1, 1), (10, 0), (0, -1), (9, 6)]])
    read.check("read", [((0, 1, 6), -1), ((-1, 0, 0), -1), ((1, 2, 0), -1)])
    return count


def summary(owner, queue):
    # Rune scans the whole channel queue to find the latest Begin or End.
    status = {IDLE: 0, BLOCKED: 2}.get(owner, 1)
    phased = False
    for phase, chain in queue:
        if phase != WHEEL:
            phased = True
        if phase == BEGIN:
            status = 1 if chain else 2
        elif phase == END:
            status = 0
    return status + 3 * phased


def queues(offer):
    table = {(s, p, c): (offer.value(s, p, c, 0), offer.value(s, p, c, 1))
             for s, p, c in product(range(6), range(4), range(2))}
    alphabet = list(product(range(4), range(2)))
    count = 0
    for initial, history in product((BLOCKED, IDLE, 7), product(alphabet, repeat=4)):
        queue = []
        owner = initial
        for phase, hit in history:
            before = summary(owner, queue)
            action, after = table[before, phase, hit]
            status = before % 3
            pending = before >= 3
            want = CHAIN if hit else IGNORE
            if phase == BEGIN and not hit:
                want = EMPTY if pending else DECLINE
            elif phase in (MOVE, END):
                if status == 1:
                    want = EMPTY
                elif status == 2:
                    want = IGNORE if phase == MOVE else EMPTY if pending else CLEAR
            check(action, want, (initial, history, queue))
            if action in (CHAIN, EMPTY):
                queue.append((phase, action == CHAIN))
            elif action == DECLINE:
                owner = BLOCKED
            elif action == CLEAR:
                owner = IDLE
            check(after, summary(owner, queue), (initial, history, queue))
        count += 1
    offer.check("offer", [(args, INVALID) for args in (
        (6, 0, 0, 0), (0, 4, 0, 1), (0, 0, -1, 1), (0, 0, 1, 2))])
    return table, count


def decisions(route, finish):
    owners = (BLOCKED, IDLE, 0, 1, 2, LARGEST)
    routes = {}
    results = {}
    for owner, phase in product(owners, range(4)):
        target = IDLE if phase in (BEGIN, WHEEL) else owner
        routes[owner, phase] = route.value(owner, phase)
        check(routes[owner, phase], target, (owner, phase))
        for taker in owners:
            if taker < IDLE or (target != IDLE and taker >= 0 and target != taker):
                expected = INVALID
            elif phase == BEGIN:
                expected = BLOCKED if taker == IDLE else taker
            elif phase == END:
                expected = IDLE
            elif phase == MOVE and owner >= 0 and taker == IDLE:
                expected = BLOCKED
            else:
                expected = owner
            result = finish.value(owner, phase, taker)
            check(result, expected, (owner, phase, taker))
            results[owner, phase, taker] = result
    route.check("route", [((-3, 0), INVALID), ((3, 4), INVALID)])
    finish.check("finish", [((-3, 0, 1), INVALID), ((0, -1, -1), INVALID)])
    return routes, results


def replay(offer, routes, results, frames):
    owner = IDLE
    log = []
    for frame in frames:
        state = summary(owner, ())
        queue = []
        for phase, candidates, accepts in frame:
            action, state = offer[state, phase, bool(candidates)]
            if action in (CHAIN, EMPTY):
                queue.append((phase, candidates if action == CHAIN else (), accepts))
            elif action == DECLINE:
                owner = BLOCKED
            elif action == CLEAR:
                owner = IDLE
        for phase, chain, accepts in queue:
            target = routes[owner, phase]
            if target != IDLE:
                chain = () if target == BLOCKED else (target,)
            taker = IDLE
            for node in chain:
                if node in accepts:
                    log.append((phase, node))
                    if accepts[node]:
                        taker = node
                        break
            owner = results[owner, phase, taker]
    return owner, log


def scenarios(offers, routes, results):
    def run(frames, expected):
        check(replay(offers, routes, results, frames), (IDLE, expected), frames)

    accept = {0: True, 1: True}
    nested = BEGIN, (0, 1), {0: False, 1: True}
    over = MOVE, (2,), {1: True, 2: True}
    away = END, (), accept
    run([[nested, over, over, over, away]], [(BEGIN, 0), (BEGIN, 1), *[(MOVE, 1)]*3, (END, 1)])
    run([[(BEGIN, (0,), {0: False}), over], [over, away]], [(BEGIN, 0)])
    run([[(BEGIN, (), {})], [over, away]], [])
    run([[nested], [(MOVE, (2,), {2: True}), over, away]], [(BEGIN, 0), (BEGIN, 1)])
    run([[nested], [(WHEEL, (0,), accept), over, away]],
        [(BEGIN, 0), (BEGIN, 1), (WHEEL, 0), (MOVE, 1), (END, 1)])
    run([[nested, away, (BEGIN, (), {}), over, away, over]],
        [(BEGIN, 0), (BEGIN, 1), (END, 1), (MOVE, 2)])


def test_routing():
    for step, read in zip(builds("step", "s,e"), builds("read", "s,d,f"), strict=True):
        count = presses(step, read)
        print(f"{step.arch} capture passed {count} held press histories")
    for offer, route, finish in zip(builds("offer", "s,p,c,f"), builds("route", "o,p"),
                                    builds("finish", "o,p,t"), strict=True):
        offers, count = queues(offer)
        scenarios(offers, *decisions(route, finish))
        print(f"{offer.arch} routing passed {count} queue histories and six dispatch scenarios")


if __name__ == "__main__":
    test_routing()
