"""Compare whitespace fields in lfields and bawk with two independent output checks."""
from pathlib import Path

from evaluation.cli import paired, word_inputs

ARCHIVE = Path("bench/cli-words.json")
JOBS = word_inputs.JOBS
NAMES = paired.NAMES
commands = word_inputs.commands
REVISION = "ea630a6c66ce97b1a4a03b060ef5145206a622a8"
PINS = {
    **word_inputs.PINS,
    "compiler_image": "eaf4009b4f88021258d37e87242d12feffcd245f743cca88e726cacf4c9d94ef",
    "sources": "9da1970a9f5653e4ec99638afe9889a00ddacc9618fb84b87997de921121f248",
    "binaries": "be87e835bc12b56aff65d180d8492de0bed90575d9c0e1063c26e77a7e8f2362",
}

study = paired.Study(ARCHIVE, REVISION, PINS, "lfields", "bawk", JOBS, commands, word_inputs.inputs)
checked = study.checked
export = study.export

if __name__ == "__main__":
    study.run(__doc__)
