"""Exact loader identities for previously recorded measurements."""
from pathlib import Path

LOADERS = {
    "kern.mjs": "de8af12c571b8a23a959a25eae670e20641c8bb297b9617b3bcb2a31752c0d61",
    "library.mjs": "79438d8b71640592d91b047aa4c79d1f148460b6ed3a226a73db1c6ca19f3712",
    "worker.mjs": "a9dcc53ccc677ab165a145b33f13373934389b91cddadc808734470918e581b3",
}


def before_library_workers(files):
    # The array and unrolling studies used these exact loaders at 80fc298.
    files["docs/web/kern.mjs"] = "1c2cc00fc04201fa54abde84078c2b86faa8a9207e220b19ccf2efe7d91e5d41"
    files["docs/web/library.mjs"] = "e804beb9ce92c4e2b63d823949bd3748be509780925896d794f0da1d467ee44f"
    return files


def before_arrays(files):
    for name, digest in LOADERS.items():
        for key in (name, str(Path("docs/web") / name)):
            if key in files:
                files[key] = digest
    return files
