"""Check the model, native events, edits and replies in all six Todo kits."""
import argparse
import json
from pathlib import Path
import struct

from .desktop_kits import CPUS
from .module_replay import CPUS as MACHINES, crc32c, require
from .program_decode import Decoder, MAX_STACK, decode
from .program_replay import digest, read
from .stream_replay import verify as verify_bridge
from .todo_replay import ROOT, check_native
from .todo_edits import verify as verify_edit
from .todo_pointer import verify as verify_pointer
from .todo_reset import verify as verify_reset
from .todo_clock import verify as verify_clock
from .todo_update import verify as verify_update
from .todo_canvas import verify as verify_canvas
from .todo_dispatch import verify_dispatch, verify_reply
from .todo_stream import verify as verify_stream

REPORT = ROOT / "docs/proofs/TodoTask.json"
SYSTEMS = ("linux", "macos", "windows")
MAX_TASK = 65536
MAX_HOST = 1 << 20


def match_model(task, reference):
    """Require the same instructions, branches, calls, frames and resolved constants."""
    model = decode(reference, 7)
    require(40 < len(task) <= MAX_TASK, "unexpected task size")
    magic, machine, storage, entry, length, budget = struct.unpack_from("<4sIIIQQ", task)
    require(magic == b"KSM1" and length == len(task) and task[-8:-4] == b"KRN1",
            "invalid task envelope")
    require(MACHINES.get(machine) == model.cpu, "task and model CPUs differ")
    require(crc32c(task[:-4]) == int.from_bytes(task[-4:], "little"), "task checksum mismatch")
    require(80 <= storage <= 512 << 20 and model.budget <= budget <= MAX_STACK,
            "invalid task storage or stack budget")
    require(model.cpu == "x86_64" or (entry | length) % 4 == 0, "unaligned ARM task")

    # Decode from the task itself, following its PC-relative loads to
    # the relocated tables. Compare every operation and resolved value.
    parser = Decoder(task[:-8], model.cpu)
    for address, function in model.functions.items():
        require(parser.pos == address, "model function moved")
        parser.function()
        require(parser.functions[address] == function, f"different model function at {address}")
    require(len(parser.tables) == 5, "expected five animation tables")
    require(parser.pos <= entry < min(parser.tables), "task entry overlaps model code or tables")
    # The compiler places the five earlier lists last. No aliases or gaps.
    end = len(task) - 8
    for base, count in sorted(parser.tables.items(), reverse=True):
        require(base + count * 8 == end, "unexpected animation table layout")
        end = base
    record = dict(cpu=model.cpu, reference_sha256=digest(reference), task_sha256=digest(task),
                  model_entry=model.entry, code_start=32, code_end=parser.pos,
                  functions=len(parser.functions), tables_start=end, tables_end=len(task)-8,
                  tables=len(parser.tables))
    return record, model


def match(task, reference, output=None):
    record, model = match_model(task, reference)
    edit = record["edit"] = verify_edit(task, model, output)
    pointer = record["pointer"] = verify_pointer(task, model, edit, output)
    reset = record["reset"] = verify_reset(task, model, output)
    clock = record["clock"] = verify_clock(task, model, output)
    update = record["update"] = verify_update(task, model, edit, pointer, reset, clock, output)
    reply = record["reply"] = verify_reply(task, model, clock, output)
    canvas = record["canvas"] = verify_canvas(task, model, record, output)
    dispatch = record["dispatch"] = verify_dispatch(task, model, update, reply, canvas, output)
    record["stream"] = verify_stream(task, model, dispatch, output)
    require(record["stream"]["end"] <= record["tables_start"], "stream overlaps model tables")
    return record


def images(root, cpu):
    module, hosts = None, {}
    for system in SYSTEMS:
        folder = root / f"{cpu}-{system}"
        data = read(folder / "module.ksm", MAX_TASK)
        require(40 < len(data) <= MAX_TASK, "invalid task length")
        require(module is None or module == data, f"different task for {folder.name}")
        host = read(folder / ("Todo.exe" if system == "windows" else "bridge.o"), MAX_HOST)
        require(len(host) <= MAX_HOST and host.count(data) == 1, f"task mismatch for {folder.name}")
        module = data
        hosts[system] = host
    return module, hosts


def embedded(root, cpu):
    return images(root, cpu)[0]


def check(root, output=None):
    # Prove the reference before transferring its results. A local digest
    # or compiler-produced manifest alone cannot establish its behavior.
    proof, references = check_native(output)
    models = []
    for cpu, ref in zip(CPUS, references, strict=True):
        task, hosts = images(root, cpu)
        record = match(task, ref, output=output)
        require(record["cpu"] == cpu, "wrong reference CPU")
        record["bridge"] = verify_bridge(task, hosts, output)
        models.append(record)
    report = dict(scope="KSM1 bridge startup, checksum, native transfers, events, ten updates, display lists and replies",
                  excluded=["platform feature implementations", "platform rendering",
                            "platform host", "linker", "OS I/O"],
                  systems=list(SYSTEMS), spec_sha256=proof["spec_sha256"],
                  laws_sha256=proof["laws_sha256"], models=models)
    if output is not None:
        (output / "task.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kits", type=Path)
    parser.add_argument("--queries", type=Path, help="save queries and both reports in a new directory")
    parser.add_argument("--check", action="store_true", help="also require the recorded task digests")
    args = parser.parse_args()
    report = check(args.kits, args.queries)
    if args.check:
        require(report == json.loads(REPORT.read_bytes()), "recorded tasks differ")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
