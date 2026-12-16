"""Compare checked separator search against the previous runtime and Blood bawk."""
from pathlib import Path

from evaluation.cli import short_digits, thresholds

ARCHIVE = Path("bench/cli-short-skip.json")
BASE = "4daffc583e4547066e4800ecded8004d7edc742a"
FIRST = {
    **{key: thresholds.PINS[key] for key in ("inputs", "fixture", "commands")},
    "sources": "df1c77edf686331ea1e22cc0643af5acb10c8881cd0c993722366fcfe83eb8ca",
    "compiler_image": "c5c15cc997dcb20de07c67adf0ebb8d1a9c7ac4b930f23811b8db87c55cff27d",
    "binaries": "0cc2f9f8340879415d9958640143c81d3c4d591a3f452027d114ea910ffa1cda",
}

PINS = {
    **FIRST,
    "compiler_image": "ee2abd591d9341c0505a23a39f47a3415e0deda133ce706c94949221013e768b",
    "binaries": "1cba6e10164cba60d5a7ada6dc566095ef234c2fdc73a04cbc2989d240470ad7",
}
first = short_digits.ShortDigits(Path("bench/cli-short-skip-first.json"), BASE, FIRST, "lfields", "bawk",
                                thresholds.JOBS, thresholds.commands, thresholds.inputs, thresholds.NAMES)
study = short_digits.ShortDigits(ARCHIVE, BASE, PINS, "lfields", "bawk", thresholds.JOBS,
                                 thresholds.commands, thresholds.inputs, thresholds.NAMES)


if __name__ == "__main__":
    study.run(__doc__)
