"""Share one three-byte index across folded patterns in 22 searches."""
from pathlib import Path

from evaluation.cli import phrases
from evaluation.cli.index_inputs import JOBS, commands, inputs

ARCHIVE = Path("bench/cli-indexed-before.json")
NAMES = phrases.NAMES
REVISION = "c226b8b1df921b6153423724146712524db15f69"
PINS = {
    "compiler_image": "46269ecb7444329dc8fe36967bcc3bc50ea65aabe456394d04562f26f12439cb",
    "sources": "cc021834e4bf98612f95ac18fcfa362416e87e622971de9caac09ecc7ee81449",
    "binaries": "3cd997dafa3e89703bb201f58bc3e091807aee1b2d3bed369f99ba1027129e08",
    "inputs": "0afc5ab67f6cbd52fecd9559710dc4505e86e393359fa7573b898384e5c52782",
    "fixture": "f14f64d20f150dc6b4c989a390d95985b372b0be185c6916fd6958faaee0658a",
    "commands": "a78c00b5caa330c28f659b4786fe8e7d05471c39a1dad09c0ef52984674db06f"
}
study = phrases.Phrases(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands, inputs, names=NAMES)
checked = study.checked


if __name__ == "__main__":
    study.run(__doc__)
