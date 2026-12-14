"""Replay the motion test and one native animation step over the full input range."""
from dataclasses import replace

from .module_replay import require
from .program_logic import num
from .task_execution import TaskExecution
from .todo_invariants import animation
from .todo_edits import BAR, GLOBALS
from .todo_pointer import FRAME, HOVER, ORIGIN, SIZE, TIMED

STEP = {"x86_64": (0x33cf, 0x3603), "aarch64": (0x4d14, 0x50d0)}
NOW, BUSY, _ = GLOBALS[-3:]
ANIMATION = (TIMED, HOVER, *BAR, SIZE, ORIGIN, FRAME, NOW, BUSY)
# The three curves used by tick, in ten-thousandths, from the external
# interaction specification. Saturate at the final sample.
PROGRESS = (0, 1131, 2194, 3202, 4157, 5060, 5907, 6696, 7422, 8080, 8661, 9157, 9555, 9839, 9986)
PRESS = (0, 2603, 4883, 6846, 8438, 9555)
RELEASE = (0, 1896, 3618, 5184, 6587, 7807, 8812, 9555, 9959)


class Motion(TaskExecution):
    def __init__(self, task, model):
        super().__init__(task, model, len(ANIMATION))
        self.start, self.end = STEP[model.cpu]
        require(self.end <= self.entry and BUSY+8 <= self.storage, "short motion code or arena")
        self.moving = self.decoder.block(self.r.end, self.start, 0)
        self.tick = self.decoder.block(self.start, self.end, 1)
        self.globals = dict(zip(ANIMATION, self.q.names, strict=True))

    def call(self, s, pc, op, nested):
        _, target, n = op
        require(0 < n <= len(s.stack), "invalid animation call")
        result = self.pure(target, s.stack[-n:], s.path)
        return replace(s, a=result, b=None, stack=s.stack[:-n])

    def rate(self, frame, curve):
        t, result = self.t, "10000"
        for i, level in enumerate(curve):
            result = t("ite", t("=", frame, num(i)), num(level), result)
        return result

    def spring(self, pos, speed, goal):
        t = self.t
        delta = t("-", pos, goal)
        offset = t("+", t("*", "970219338", delta), t("*", "13461792", speed))
        velocity = t("-", t("*", "631887592", speed), t("*", "3321564150", delta))
        new = t("+", goal, t("quot", offset, "1000000000"))
        v = t("quot", velocity, "1000000000")
        return (t("imax", num(-312000), t("imin", "624000", new)),
                t("imax", num(-12000000), t("imin", "12000000", v)))

    def expected(self):
        t = self.t
        timed, hover, pos, speed, goal, start, frame, size, origin, press, now, busy = self.q.names

        def tween(first, last, rate):
            return t("+", first, t("quot", t("*", t("-", last, first), rate), "10000"))

        bar = t("or", t("distinct", pos, goal), t("distinct", speed, "0"))
        ease = t("and", bar, t("=", timed, "1"))
        index = t("ite", ease, t("imin", "15", t("+", frame, "1")), frame)
        point, velocity = self.spring(pos, speed, goal)
        curve = tween(start, goal, self.rate(index, PROGRESS))
        position = t("ite", bar, t("ite", ease, curve, point), pos)
        new_speed = t("ite", t("and", bar, t("not", ease)), velocity, speed)
        button = t("<", press, "15")
        sample = t("ite", button, t("+", press, "1"), press)
        rate = t("ite", t("=", hover, "1"), self.rate(sample, PRESS), self.rate(sample, RELEASE))
        width = tween(origin, t("*", hover, "10000"), rate)
        values = (timed, hover, position, new_speed, goal, start, index,
                  t("ite", button, width, size), origin, sample, t("+", now, "1"), busy)
        return t("or", bar, button, t("<", now, busy)), values

    def returns(self, value):
        t = self.t
        return t("and", t("or", *(p for p, _ in self.finished)),
                 *(t("=>", p, t("=", a, value)) for p, a in self.finished))

    def queries(self):
        t, q = self.t, self.q
        timed, hover, pos, _, goal, _, frame, _, _, press, now, busy = q.names
        domain = t("and", animation(t, q.names), t("<", now, "9223372036854775807"))
        moving, expected = self.expected()
        bar = t("distinct", pos, goal)
        cases = {
            "idle": t("not", moving),
            "deadline": t("and", t("=", pos, goal), t("=", press, "15"), t("<", now, busy)),
            "spring": t("and", bar, t("=", timed, "0")),
            "timed": t("and", bar, t("=", timed, "1"), t("=", frame, "14")),
            "press": t("and", t("=", hover, "1"), t("<", press, "6")),
            "release": t("and", t("=", hover, "0"), t("<", press, "9")),
        }
        scripts = {"domain-"+name: q.script("false", t("and", domain, predicate))
                   for name, predicate in cases.items()}
        # The predicate must be read only. Check tick even if called at rest.
        self.run(self.moving, (), "true", 0, 0)
        guard = self.returns(t("bit", moving))
        self.finished.clear()
        self.writable = set(ANIMATION[2:]) - {BAR[2], BAR[3], ORIGIN, BUSY}
        self.run(self.tick, (), "true", 1, 0)
        actual = [self.globals[k] for k in ANIMATION]
        checks = [t("=", a, b) for a, b in zip(actual, expected, strict=True)]
        q.lines.append(f"(define-fun answer () Int {self.globals[NOW]})")
        scripts["safety"] = q.script(t("and", *q.safety), domain)
        scripts["motion"] = q.script(t("and", guard, self.returns("0"), *checks), domain)
        scripts["invariant"] = q.script(animation(t, actual), domain)
        return scripts


def verify(task, model, output=None):
    motion = Motion(task, model)
    checks = motion.verify("clock", output)
    return dict(moving_entry=motion.r.end, tick_entry=motion.start, end=motion.end, **checks)
