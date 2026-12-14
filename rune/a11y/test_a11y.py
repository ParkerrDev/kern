"""Check Rune's accessibility properties for all mirrored control roles."""

import sys
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

OFF, ON, MIXED, ABSENT = range(4)

# Rune roles.rs and runtime/web/a11y.rs. Each row gives the destination
# attribute for checked(), leaf_control and named_from_content.
ROLES = (
    ("switch", "checked", 1, 1),
    ("button", "pressed", 1, 0),
    ("checkbox", "checked", 1, 0),
    ("radio", "checked", 1, 0),
    ("menuitem", "checked", 1, 0),
    ("menuitemcheckbox", "checked", 1, 1),
    ("menuitemradio", "checked", 1, 1),
    ("treeitem", "checked", 0, 1),
    ("tab", "selected", 1, 1),
    ("option", "selected", 1, 1),
    ("slider", None, 0, 0),
    ("combobox", None, 0, 0),
    ("scrollbar", None, 0, 0),
    ("spinbutton", None, 0, 0),
)


def cases():
    for role, (name, attr, leaf, content) in enumerate(ROLES):
        for checked, focus, group in product(range(4), range(2), range(2)):
            web = {"checked": ABSENT, "pressed": ABSENT, "selected": ABSENT}
            selected = ABSENT
            toggled = ABSENT
            if name in {"tab", "option", "treeitem"}:
                web["selected"] = focus
                if group or focus:
                    selected = focus
            if name == "radio" and checked == ABSENT:
                web["checked"] = toggled = focus
            elif checked != ABSENT:
                if attr == "selected":
                    web[attr] = selected = (OFF, ON, OFF)[checked]
                else:
                    toggled = checked
                    if attr:
                        web[attr] = checked
            row = (*web.values(), toggled, selected, leaf, content)
            for field, expected in enumerate(row):
                yield (role, checked, focus, group, field), expected


def invalid():
    for index, limit in enumerate((len(ROLES) - 1, ABSENT, 1, 1, 6)):
        for bad in (-(2**63), -1, limit + 1, 2**63 - 1):
            args = [0, OFF, 0, 0, 0]
            args[index] = bad
            yield tuple(args), -1


def test_a11y():
    valid = dict(cases())
    # Pinned web/a11y_roles_tests.rs and a11y/checked_tests.rs.
    # Lights uses the same state as Wrap before and after activation.
    fixtures = (
        ((0, OFF, 0, 0), (OFF, ABSENT, ABSENT, OFF, ABSENT, 1, 1)),
        ((0, ON, 0, 0), (ON, ABSENT, ABSENT, ON, ABSENT, 1, 1)),
        ((1, OFF, 0, 0), (ABSENT, OFF, ABSENT, OFF, ABSENT, 1, 0)),
        ((1, ON, 0, 0), (ABSENT, ON, ABSENT, ON, ABSENT, 1, 0)),
        ((2, MIXED, 0, 0), (MIXED, ABSENT, ABSENT, MIXED, ABSENT, 1, 0)),
        ((9, OFF, 1, 1), (ABSENT, ABSENT, OFF, ABSENT, OFF, 1, 1)),
    )
    for args, expected in fixtures:
        if tuple(valid[(*args, field)] for field in range(7)) != expected:
            raise AssertionError(f"Rune fixture and reference disagree for {args}")

    checks = [*valid.items(), *invalid()]
    for program in programs(HERE / "a11y.kn"):
        program.check("a11y", checks)
        print(f"{program.arch} accessibility passed {len(checks)} cases")


if __name__ == "__main__":
    test_a11y()
