"""Exact loader identities for the measurements through abcddf3."""
from pathlib import Path

LOADERS = {
    "kern.mjs": "de8af12c571b8a23a959a25eae670e20641c8bb297b9617b3bcb2a31752c0d61",
    "library.mjs": "79438d8b71640592d91b047aa4c79d1f148460b6ed3a226a73db1c6ca19f3712",
    "worker.mjs": "a9dcc53ccc677ab165a145b33f13373934389b91cddadc808734470918e581b3",
}


def before_arrays(files):
    for name, digest in LOADERS.items():
        for key in (name, str(Path("docs/web") / name)):
            if key in files:
                files[key] = digest
    return files
