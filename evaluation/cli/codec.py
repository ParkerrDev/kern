"""Compare checked native decoding with the original in-process decoder on identical frames."""
from functools import partial
from pathlib import Path

from evaluation.cli import regex, zstandard

ARCHIVE = Path("bench/cli-codec.json")
NAMES = zstandard.NAMES
FILES = zstandard.FILES
JOBS = zstandard.JOBS


def commands():
    pairs = zstandard.commands()
    for row in pairs.values():
        row["Previous"] = ["/previous", *row["SlopLang"][1:]]
    return pairs


REVISION = "0178c561f6b7637806679735526a4f34ede7140f"
PINS = {
    "compiler_image": "d2d433e6f374b5ac3dbcd46d971fbc0a06364fda0a5618b95ea5323300671a24",
    "sources": "b95de2ceb68111ed8ff967f52a6cabfb56d0bab6718e2df65ae8017bbe37aa6e",
    "binaries": "44e76de8fb7cfbd7632e678cd939841bbadc6824858382b9471355ac25fe99a7",
    "inputs": "b4f5af12e9ace3d6133fa1c8198840e63391e63f8148a715905fd28f002d3815",
    "fixture": "b508e8715c1143f11fa06ee903f17da1325b8d9ea47f646768afc85564d800f1",
    "commands": "64936286a0ac0018fdf43280b19b443b04eb5da3cf71a402436697350ee3bb32"
}
study = zstandard.Compressed(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands,
                             zstandard.inputs, names=NAMES)
checked = study.checked
export = partial(regex.pattern_report, study)

if __name__ == "__main__":
    study.run(__doc__)
