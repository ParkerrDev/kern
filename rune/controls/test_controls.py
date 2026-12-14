"""Exercise the Rune headless control truth tables on both Kern targets."""

import sys
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

# Each row gives the role, default activation for idle/click/Space/Enter,
# and the state after a successful callback for each initial state.
# See Rune controls.rs and headless_button_toggle_switch_and_checkbox_aria_and_keyboard.
SWITCH, TOGGLE, CHECKBOX, BUTTON = range(4)
CONTROLS = {
    SWITCH: (0, (0, 1, 1, 1), (1, 0)),
    TOGGLE: (1, (0, 1, 1, 1), (1, 0)),
    CHECKBOX: (2, (0, 1, 1, 0), (1, 0, 1)),
    BUTTON: (1, (0, 1, 1, 1), (0, 1)),
}


def cases():
    for kind, (role, events, transitions) in CONTROLS.items():
        for state, disabled, aria, event in product(
            range(len(transitions)), range(2), range(2 if kind == BUTTON else 1), range(4)
        ):
            # A disabled button overrides aria_disabled. Both drop the handler.
            if disabled:
                row = (0, 0, state, 0, 0, role)
            elif aria:
                row = (1, 0, state, 0, 0, role)
            else:
                after = transitions[state] if events[event] else state
                row = (1, events[event], after, 1, events[3], role)
            for field, expected in enumerate(row):
                yield (kind, state, disabled, aria, event, field), expected


def invalid_cases():
    for index, limit in enumerate((3, 2, 1, 1, 3, 5)):
        for bad in (-(2**63), -1, limit + 1, 2**63 - 1):
            args = [CHECKBOX, 0, 0, 0, 1, 2]
            if index == 3:
                args[0] = BUTTON
            args[index] = bad
            yield tuple(args), -1
    for kind in (SWITCH, TOGGLE, BUTTON):
        yield (kind, 2, 0, 0, 1, 2), -1
    for kind in (SWITCH, TOGGLE, CHECKBOX):
        yield (kind, 0, 0, 1, 1, 1), -1


def test_controls():
    valid = list(cases())
    invalid = list(invalid_cases())
    for program in programs(HERE / "control.kn", laws=HERE / "controls.laws.kn"):
        program.check("control", valid + invalid)
        print(
            f"{program.arch} controls passed {len(valid)} field checks "
            f"and {len(invalid)} invalid cases"
        )


if __name__ == "__main__":
    test_controls()
