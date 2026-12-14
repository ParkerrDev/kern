"""Shared animation preconditions and postconditions for Todo task procedures."""
from .program_logic import num


def within(t, value, low, high):
    return t("and", t("<=", num(low), value), t("<=", value, num(high)))


def progress(t, timed, pos, speed, goal, start, frame, now, busy):
    return t("and", within(t, timed, 0, 1), within(t, pos, -312000, 624000),
             within(t, speed, -12000000, 12000000),
             t("=>", t("=", timed, "1"), t("=", speed, "0")),
             within(t, goal, 0, 312000), within(t, start, -312000, 624000),
             within(t, frame, 0, 15), t(">", now, "0"), t(">=", busy, "0"),
             t("<=", busy, t("+", now, "15")))


def button(t, hover, size, origin, frame):
    return t("and", within(t, hover, 0, 1), within(t, size, 0, 10000),
             within(t, origin, 0, 10000), within(t, frame, 0, 15))


def animation(t, fields):
    timed, hover, pos, speed, goal, start, frame, size, origin, press, now, busy = fields
    return t("and", progress(t, timed, pos, speed, goal, start, frame, now, busy),
             button(t, hover, size, origin, press))
