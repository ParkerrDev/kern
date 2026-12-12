"""Independent expected behavior for the literal public Kern documentation fences."""

import json
from pathlib import Path

from . import ARCHES, require, sha, snippets


def reply(argv=(), output=b"", stdin=b"", status=0, diagnostic=b""):
    return dict(argv=[str(v) for v in argv], input_hex=stdin.hex(), exit=status,
                stdout_hex=output.hex(), stderr_hex=diagnostic.hex())


def scalar(value, *args):
    return reply(args, f"{value}\n".encode())


COPY = b"\0Kern\n\x80\xffA\r\n" + bytes(range(256))
EXPECTED = {
    "README.md#0": [scalar(0, -19), scalar(17, 17), scalar(100, 103)],
    "docs/language.md#0": [scalar(0, -1), scalar(0, 0), scalar(73, 73)],
    "docs/language.md#1": [],
    "docs/language.md#2": [],
    "docs/language.md#3": [],
    "docs/language.md#4": [scalar(0, -1), scalar(9, 2), scalar(0, 4)],
    "docs/language.md#5": [scalar(-5, -3), scalar(43, 21)],
    "docs/resilience.md#0": [scalar(5, 8, 5, -1), scalar(0, -(1 << 63), (1 << 63) - 1, 0)],
    "docs/tasks.md#0": [reply(stdin=COPY, output=COPY), reply()],
    "docs/tasks.md#1": [reply(stdin=b"123", output=b"4\n"), reply(stdin=b"1234567", output=b"0\n"),
                        reply(stdin=b"12345678", diagnostic=b"request too large\n", status=2)],
}


def run(tree, run_command):
    content = snippets()
    results = []
    for number, (key, text) in enumerate(content.items()):
        path = Path("fences") / f"snippet-{number}.kn"
        (tree / path).parent.mkdir(exist_ok=True)
        (tree / path).write_bytes(text)
        outcomes = EXPECTED[key]
        raw = key == "docs/language.md#5"
        for arch in ARCHES:
            if arch == "aarch64" and raw:
                continue
            action = "build" if outcomes else "check"
            output = f"build/snippet-{number}-{arch}"
            args = ["./kern-cross", "--json", action, str(path), "--target", arch]
            if key.startswith("docs/tasks.md"):
                args.append("--io")
            if raw:
                args.append("--raw")
            if outcomes:
                args.extend(["-o", output])
            built = run_command(tree, args)
            require(not built.stdout, "unexpected documentation compiler output")
            if raw:
                require(json.loads(built.stderr)["code"] == "W01", "raw source warning missing")
            elif not outcomes:
                require(json.loads(built.stderr) == dict(action="check", level="info", success=True),
                        "unexpected library check")
            else:
                require(not built.stderr, "documentation compile error")
            observed = []
            for expected in outcomes:
                command = ["qemu-aarch64-static", output] if arch == "aarch64" else [output]
                data = bytes.fromhex(expected["input_hex"])
                got = run_command(tree, [*command, *expected["argv"]], data=data, status=expected["exit"])
                actual = reply(expected["argv"], got.stdout, data, got.returncode, got.stderr)
                require(actual == expected, f"incorrect documentation outcome {key} {arch}")
                observed.append(actual)
            results.append(dict(source=key, source_sha256=sha(text), target=arch, action=action,
                                image_sha256=sha((tree / output).read_bytes()) if outcomes else None,
                                observations=observed))
    return results
