"""Reserve four repeated-text searches and two source searches before timing."""
from evaluation.cli import phrase_inputs, stream_inputs

RESERVED = {
    "cycle": ("repeat", "abc" * 27 + "acba"),
    "bracket": ("repeat", "[XY]" * 19 + "[YX]"),
    "state": ("repeat", "idle ready " * 6 + "idle retry"),
    "wide": ("repeat", "Kſ" + "pq" * 45 + "ppqp"),
    "path": ("project", "Path(__file__).resolve()"),
    "failure": ("project", "except ValueError"),
}
JOBS = {**stream_inputs.JOBS, **RESERVED}


def repeat_lines():
    """Vary the period, punctuation, UTF-8 prefix width and line alignment."""
    for i in range(4096):
        label = f"{i} ".encode()
        yield label + b"aBc" * 64 + (b"ACBA" if i % 71 == 0 else b"ABCA") + b"\n"
        yield label + b"[xy]" * 48 + (b"[yx]" if i % 73 == 0 else b"{yx}") + b"\n"
        yield label + b"Idle READY " * 20 + (b"IDLE RETRY" if i % 79 == 0 else b"IDLE READY") + b"\n"
        prefix = ("ks", "Ks", "Kſ", "Kſ")[i % 4].encode()
        yield label + prefix + b"Pq" * 45 + (b"PPQP" if i % 83 == 0 else b"PQQP") + b"\n"


def commands():
    return phrase_inputs.commands(JOBS)


def inputs(root, source=True):
    extra = (("repeat", repeat_lines),)
    if source:
        extra = (("project", stream_inputs.project_lines), *extra)
    return phrase_inputs.inputs(root, source, jobs=JOBS, extra=extra)
