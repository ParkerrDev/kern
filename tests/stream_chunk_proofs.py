"""Run python3 -B tests/stream_chunk_proofs.py after make cross.

Decode both chunk profiles' real stream bridges. This checks the transfer
callbacks, not the task body, entry wrapper or C host. The latter have
separate executable controls in stream.py and stream_abi.py.
"""
from pathlib import Path
import struct
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[0] = str(ROOT)
from native.stream import build, link
from tools import lean_replay
from tools.module_replay import crc32c, require
from tools.stream_decode import Bridge
from tools.stream_replay import Transfer, check_lean, solve, solver_path


def check_model(work):
    check_lean(work)
    names = ("fillBlock", "directRead", "publication", "discard",
             "decimalBound", "byteGuard", "formattedWrite")
    (work / "ChunkChecks.lean").write_text("import Stream\n" + "".join(
        f"#print axioms KernStream.{name}\n" for name in names))
    lines = lean_replay.check(work, "ChunkChecks")
    for name in names:
        axioms = "propext, Classical.choice, Quot.sound" if name != "directRead" else "propext, Quot.sound"
        require(f"'KernStream.{name}' depends on axioms: [{axioms}]" in lines, name)


def check_module(work, solver, source, direct, cpu):
    data, storage, entry = build.module(work, ROOT / source, cpu, chunks=True)
    capacity, = struct.unpack_from("<I", data, -12)
    require(data[:4] == b"KSC1" and 32 <= entry < len(data)-12, "wrong chunk entry")
    require(capacity == direct and capacity <= storage-80, "wrong input capacity")
    require(crc32c(data[:-4]) == int.from_bytes(data[-4:], "little"), "wrong chunk CRC")
    body = None
    for system in ("linux", "macos", "windows"):
        obj = build.assemble(work, cpu, system, storage, entry, len(data))
        exe = work / "host.exe"
        link.build(work, cpu, system, obj, exe, storage, 65536, 131072, chunks=True)
        image = exe.read_bytes()
        host = image if system == "windows" else obj.read_bytes()
        record, code, native = Bridge(host, cpu).parse(data, cpu, system)
        require(image.count(code+host[record["end"]:record["payload"]]+data) == 1,
                "link changed the callbacks or embedded task")
        require(body is None or body == code, "different callbacks on the same CPU")
        body = code
        count = 0
        for write in (False, True):
            proof = Transfer(native, write)
            for case, script in proof.queries().items():
                solve(solver, script, case, proof.q.names)
                count += 1
        require(count == 18, "transfer coverage changed")
        print(source, cpu, system, count, "queries", record["callbacks_sha256"][:12])


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        solver = solver_path()
        for cpu in build.CPUS:
            check_module(work, solver, "examples/linecount.kn", 65536, cpu)
            check_module(work, solver, "utilities/stream_fields.kn", 0, cpu)
            check_module(work, solver, "examples/normalize.kn", 65536, cpu)
            check_module(work, solver, "examples/utf8.kn", 0, cpu)
        check_model(work)
        print("Bridge, CRC and chunk model checks passed")
