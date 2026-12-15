"""Reserve six source searches before timing the revised scanner."""
import subprocess
from tarfile import open as open_archive

from evaluation.cli import phrase_inputs

REVISION = "0f42e33266a16623a1c28454442bf1579e66bd60"
DIRECTORIES = ("src", "native", "utilities", "tests", "proofs", "evaluation", "docs")
SUFFIXES = (".kn", ".py", ".s", ".lean", ".md")
RESERVED = {
    "import": ("project", "FROM PATHLIB IMPORT PATH"),
    "raise": ("project", "raise ValueError("),
    "assert": ("project", "ſelf.assertEqual("),
    "process": ("project", "subprocess.run([str("),
    "target": ("project", "--TARGET AARCH64 --"),
    "result": ("project", "return subprocess.run"),
}
JOBS = {**phrase_inputs.JOBS, **RESERVED}


def project_lines():
    """Use committed bytes in Git archive order, independently of working copies."""
    args = ["git", "archive", "--format=tar", REVISION, *DIRECTORIES]
    with subprocess.Popen(args, stdout=subprocess.PIPE) as child:
        with open_archive(fileobj=child.stdout, mode="r|") as files:
            for entry in files:
                if entry.isfile() and entry.name.endswith(SUFFIXES):
                    with files.extractfile(entry) as source:
                        for line in source:
                            yield line if line.endswith(b"\n") else line + b"\n"
        # Git pads the archive beyond the final tar entry.
        while child.stdout.read(65536):
            pass
        if child.wait():
            raise ValueError("could not read the pinned source archive")


def commands():
    return phrase_inputs.commands(JOBS)


def inputs(root, source=True):
    extra = (("project", project_lines),) if source else ()
    return phrase_inputs.inputs(root, source, jobs=JOBS, extra=extra)
