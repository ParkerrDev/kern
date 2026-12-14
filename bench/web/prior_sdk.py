"""Exact loader identities for previously recorded measurements."""
from pathlib import Path

LOADERS = {
    "kern.mjs": "de8af12c571b8a23a959a25eae670e20641c8bb297b9617b3bcb2a31752c0d61",
    "library.mjs": "79438d8b71640592d91b047aa4c79d1f148460b6ed3a226a73db1c6ca19f3712",
    "worker.mjs": "a9dcc53ccc677ab165a145b33f13373934389b91cddadc808734470918e581b3",
}


def before_vectors(files):
    # The delivery study used the SDK at 3005ef5. Its recorded worker
    # messages distinguished only i64 and i32.
    for name, digest in {
        "docs/web/kern.mjs": "69b63bb99069713db5c4fa1e8b449d53c72066440bffbf52c4ae9262756625ca",
        "docs/web/worker.mjs": "caaf8911ea1442da87cc6e5dc0599c0da39c14cc266de9bf056f547da95f4678",
        "docs/web/library.mjs": "3f7cfac9cbe45bac4bbfa30326f9b4e193c2bdcf320e49a7f348ae07ad334236",
        "docs/web/library-worker.mjs": "28d49359b34f6d4750fa768676cc5bcd88977332aefaee2016bc730ed230dcfa",
        "bench/web/footprint.py": "4dd82b52ab25952dcc37bec524c3d13e6d8fa01495dcb5cebe54c9cb8b1b5cec",
    }.items():
        if name in files:
            files[name] = digest
    return files


def before_library_workers(files):
    before_vectors(files)
    # The array and unrolling studies used these exact loaders at 80fc298.
    files["docs/web/kern.mjs"] = "1c2cc00fc04201fa54abde84078c2b86faa8a9207e220b19ccf2efe7d91e5d41"
    files["docs/web/library.mjs"] = "e804beb9ce92c4e2b63d823949bd3748be509780925896d794f0da1d467ee44f"
    return files


def before_arrays(files):
    before_vectors(files)
    for name, digest in LOADERS.items():
        for key in (name, str(Path("docs/web") / name)):
            if key in files:
                files[key] = digest
    return files
