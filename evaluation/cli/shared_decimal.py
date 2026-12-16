"""Compare one shared decimal loop against the previous runtime and Blood bawk."""
from pathlib import Path

from evaluation.cli import short_digits, thresholds

ARCHIVE = Path("bench/cli-shared-decimal.json")
BASE = "fe48345cbc7312fb71718f0c0d660533d2397d64"
FIRST = {
    **{key: thresholds.PINS[key] for key in ("inputs", "fixture", "commands")},
    "sources": "821691dc3061395de3692b40f8676b5b2bddeadd954c49d006a7b38983719017",
    "compiler_image": "49fcd2d4652b918661920d99c96c0d2368ccd4102572a723289e1bcb98284e40",
    "binaries": "ef8ab81b1985aad756cd821d396f34f39cf52ed597252791a0ddf79298543ce6",
}
PINS = {
    **FIRST,
    "compiler_image": "cb2c4c69a590d2411d7dad3b03f7de69e3681cb989417746ed7923c7d3e1772a",
    "binaries": "fcaa8825a9614e4b0e6496eb09d7658dc89fbe3ac21dec4f452d6ffd04f52237",
}
first = short_digits.ShortDigits(Path("bench/cli-shared-decimal-first.json"), BASE, FIRST,
                                "lfields", "bawk", thresholds.JOBS, thresholds.commands,
                                thresholds.inputs, thresholds.NAMES)
study = short_digits.ShortDigits(ARCHIVE, BASE, PINS, "lfields", "bawk", thresholds.JOBS,
                                 thresholds.commands, thresholds.inputs, thresholds.NAMES)


if __name__ == "__main__":
    study.run(__doc__)
