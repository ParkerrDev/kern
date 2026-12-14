"""Check the machine instructions for a KSM1 stream bridge without executing its host."""
import argparse
import json
from pathlib import Path
import struct
import tempfile

from . import lean_replay
from .module_replay import CPUS, crc32c, require
from .program_decode import MAX_STACK
from .program_logic import Query, num
from .program_replay import digest, read, solve, solver_path
from .stream_decode import Bridge

WORD = str(1 << 64)
SIGN = str(1 << 63)


class Transfer:
    """All eight incoming words range over all bit patterns, including negative sizes."""

    def __init__(self, native, write):
        self.q = Query(8)
        self.t = t = self.q.term
        self.abi, self.write = native, write
        self.words = [t("ite", t("<", x, "0"), t("+", x, WORD), x) for x in self.q.names]

    def spec(self):
        # Mathematical sums, independent of the native subtract-and-borrow tests.
        t = self.t
        fd, base, cap, off, n, stream, size, cursor = self.words
        task_ok = t("and", t("<", cap, SIGN), t("<", t("+", base, cap), WORD),
                    t("<=", t("+", off, n), cap))
        file_ok = t("=", fd, "1" if self.write else "0")
        stream_ok = t("and", t("<", size, SIGN), t("<", t("+", stream, size), WORD),
                      t("<=", cursor, size))
        valid = t("and", task_ok, file_ok, stream_ok)
        fits = t("<=", t("+", cursor, n), size)
        accepted = t("and", valid, fits) if self.write else valid
        count = n if self.write else t("imin", n, t("-", size, cursor))
        error = t("ite", task_ok, t("ite", file_ok, t("ite", stream_ok, num(-28), num(-22)),
                  num(-9)), num(-22))
        return accepted, count, error

    def run(self):
        t, abi = self.t, self.abi
        fd, base, cap, off, n, stream, size, cursor = self.words
        descriptor = num(abi.write_fd if self.write else abi.read_fd)
        ops = [op for op, _ in abi.checks]
        require(ops[:3] == ["signTask", "wrapTask", "off"] and
                ops[5:] == ["signStream", "wrapStream", "cursor"], "wrong stream guard order")
        # After each carry or borrow guard falls through, the mathematical
        # result is representable as an unsigned machine word.
        left, remain = t("-", cap, off), t("-", size, cursor)
        predicates = (t(">=", cap, SIGN), t(">=", t("+", base, cap), WORD), t("<", cap, off),
                      t(ops[3], n, left), t(ops[4], fd, descriptor),
                      t(">=", size, SIGN), t(">=", t("+", stream, size), WORD), t("<", size, cursor))
        output = t(abi.output_if, fd, "0")
        full = t("and", output, t(abi.full_if, n, remain))
        shorten = t("and", t("not", output), t(abi.shorten_if, n, remain))
        length = t("ite", shorten, remain, n)
        task_ptr, channel = t("+", base, off), t("+", stream, cursor)
        src = t("ite", output, task_ptr, channel)
        dst = t("ite", output, channel, task_ptr)
        returns = t("ite", full, num(abi.on_full), length)
        for test, (_, error) in reversed(list(zip(predicates, abi.checks, strict=True))):
            returns = t("ite", test, num(error), returns)
        copies = t("not", t("or", *predicates, full))
        return copies, returns, src, dst, length

    def queries(self):
        q, t = self.q, self.t
        fd, base, cap, off, n, stream, size, cursor = self.words
        ok, count, error = self.spec()
        copies, returns, src, dst, length = self.run()
        q.lines.append(f"(define-fun answer () Int {returns})")
        witnesses = {
            "empty": t("and", ok, t("=", count, "0")),
            "exact": t("and", ok, t("=", t("+", cursor, n), size), t(">", n, "16")),
            "task-wrap": t("and", t("<", cap, SIGN), t("=", t("+", base, cap), WORD)),
            "stream-wrap": t("and", t("<", size, SIGN), t("=", t("+", stream, size), WORD),
                             t("=", error, num(-22)), t("=", off, "0"), t("=", n, "0"),
                             t("=", cap, "0"), t("=", fd, "1" if self.write else "0")),
            "bad-fd": t("and", t("not", ok), t("=", error, num(-9))),
        }
        if self.write:
            witnesses["full"] = t("and", t("not", ok), t("=", error, num(-28)))
        else:
            witnesses["short"] = t("and", ok, t(">", count, "0"), t("<", count, n))
        scripts = {"domain-"+name: q.script("false", cond) for name, cond in witnesses.items()}
        # The only memory writes are the copy and one cursor store in its
        # straight-line suffix. A rejected request must reach neither.
        rejected = t("and", t("not", copies), t("=", returns, error))
        scripts["failure"] = q.script(rejected, t("not", ok))
        task_ptr, channel = t("+", base, off), t("+", stream, cursor)
        expected_src, expected_dst = (task_ptr, channel) if self.write else (channel, task_ptr)
        transferred = t("and", copies, t("=", returns, count), t("=", length, count),
                        t("=", src, expected_src), t("=", dst, expected_dst))
        scripts["transfer"] = q.script(transferred, ok)
        # Check safety on the executed copy path, independently of acceptance.
        bounds = t("and", t("<=", "0", length), t("<", length, SIGN),
                   t("<=", t("+", off, length), cap), t("<=", t("+", cursor, length), size),
                   t("<", t("+", src, length), WORD), t("<", t("+", dst, length), WORD))
        scripts["safety"] = q.script(bounds, copies)
        return scripts


def verify(task, hosts, output=None):
    require(40 <= len(task) <= 1 << 20 and task[-8:-4] == b"KRN1", "bad stream envelope")
    magic, machine, storage, _, size, stack = struct.unpack_from("<4sIIIQQ", task)
    require(magic == b"KSM1" and machine in CPUS and 80 <= storage <= 512 << 20
            and size == len(task) and 0 < stack <= MAX_STACK, "bad stream header")
    require(crc32c(task[:-4]) == int.from_bytes(task[-4:], "little"), "bad stream checksum")
    cpu, records, body = CPUS[machine], [], None
    require(hosts, "no stream hosts supplied")
    for system, host in hosts.items():
        record, code, native = Bridge(host, cpu).parse(task, cpu, system)
        require(body is None or body == code, "different stream callbacks for the same CPU")
        body = code
        records.append(record)
    # Both callbacks use only relative branches within their shared byte
    # range. The registration and entry displacements were checked per host.
    queries, solver = {}, solver_path()
    for write, direction in enumerate(("read", "write")):
        proof = Transfer(native, bool(write))
        for case, script in proof.queries().items():
            solve(solver, script, case, proof.q.names)
            name = f"{cpu}-bridge-{direction}-{case}.smt2"
            queries[name] = digest(script.encode())
            if output is not None:
                (output / name).write_bytes(script.encode())
    return dict(cpu=cpu, task_sha256=digest(task), hosts=records, queries=queries)


def check_theorems(work, module, namespace, standard, choice):
    path = module+".lean"
    (work / path).write_bytes((lean_replay.PROOFS / path).read_bytes())
    lines = lean_replay.check(work, module)
    for name in (*standard, *choice):
        allowed = "propext, Classical.choice, Quot.sound" if name in choice else "propext, Quot.sound"
        require(f"'{namespace}.{name}' depends on axioms: [{allowed}]" in lines,
                f"missing stream theorem or unexpected axioms for {name}")


def check_lean(work):
    lean_replay.prepare(work, ["Stream", "BridgeCRC"])
    standard = ("rejectedDescriptor", "rejectedWrite", "transferred")
    choice = ("sliceGuard", "rejectedSlice", "copyLane", "copyAvoidsHeader", "boundedRun",
              "Native.splitCopy", "Native.stepSize", "Native.loopCopy", "Native.implements")
    check_theorems(work, "StreamNative", "KernStream", standard, choice)
    standard = ("cursor", "mask_step", "shifts_zero")
    choice = ("same_crc", "same_decision", "single_bit_detected", "checksum_changed", "inject_input",
              "portable_byte", "portable_crc", "portable_decision", "residue", "burst_detected")
    check_theorems(work, "StreamCRC", "Kern.BridgeCRC", standard, choice)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module", type=Path)
    parser.add_argument("host", type=Path, help="ELF or Mach-O bridge object, or PE executable")
    parser.add_argument("--system", required=True, choices=["linux", "macos", "windows"])
    parser.add_argument("--queries", type=Path, help="write solver queries to a new folder")
    args = parser.parse_args()
    if args.queries is not None:
        args.queries.mkdir(parents=True)
    report = verify(read(args.module, 1 << 20), {args.system: read(args.host, 32 << 20)}, args.queries)
    with tempfile.TemporaryDirectory() as work:
        check_lean(Path(work))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
