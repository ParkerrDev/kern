"""Generate LF records and select by an independent byte substring oracle."""
from contextlib import nullcontext
from hashlib import sha256, shake_128
from functools import lru_cache
from common import Plan, Unavailable, summary
import os

MAX = 1 << 24


def records(data):
    if not data:
        return []
    rows = data.split(b"\n")
    if rows[-1] == b"":
        rows.pop()
    return rows


def select(data, patterns, invert=False, fold=False):
    needles = [p.lower() if fold else p for p in patterns]
    for i, record in enumerate(records(data), start=1):
        if len(record) > MAX:
            raise OverflowError
        text = record.lower() if fold else record
        if any(p in text for p in needles) != invert:
            yield i, record


@lru_cache(maxsize=8)
def corpus(seed, width, needle, fraction):
    """Generate a period with disjoint alphabets for payload and match marker."""
    chunks = []
    hits = int(fraction * 100)
    for i in range(12_800):
        body = shake_128(f"{seed}:{i}".encode()).hexdigest(width // 2).encode()[:width-1]
        if (i * 37 + seed) % 100 < hits:
            offset = (17 * i + seed) % (width - len(needle))
            body = body[:offset] + needle + body[offset + len(needle):]
        chunks.append(body + b"\n")
    return b"".join(chunks)


def generated(p, work):
    size, width = p["input_bytes"], p["line_bytes"]
    if p["patterns"] != 1 or size % width or width <= p["pattern_bytes"]:
        raise ValueError(p)
    needle = b"@" + shake_128(str(p["seed"]).encode()).hexdigest(32).encode()[:p["pattern_bytes"]-1]
    slab = corpus(p["seed"], width, needle, p.get("match_fraction", 0.01))
    data_hash, out_hash = sha256(), sha256()
    count = out_size = 0
    mode = p["mode"]
    flags = {"emit": [], "count": ["-c"], "quiet": ["-q"]}[mode]
    # The period and the final slice end on a record boundary. Scan the
    # actual rows once per distinct length, then reuse those selections.
    outputs = {}
    with ((work / "input").open("wb") if work else nullcontext()) as f:
        for base in range(0, size, len(slab)):
            chunk = slab[:size-base]
            if f:
                f.write(chunk)
            data_hash.update(chunk)
            if len(chunk) not in outputs:
                rows = [r + b"\n" for _, r in select(chunk, [needle])]
                outputs[len(chunk)] = (len(rows), b"".join(rows))
            n, selected = outputs[len(chunk)]
            count += n
            if mode == "emit":
                out_hash.update(selected)
                out_size += len(selected)
    if mode == "count":
        result = f"{count}\n".encode()
        out_hash.update(result)
        out_size = len(result)
    return Plan("lgrep", ["-F", *flags, "--", needle.decode(), "input"],
                {"input": {"bytes": size, "sha256": data_hash.hexdigest()}},
                {"bytes": out_size, "sha256": out_hash.hexdigest()}, int(count == 0),
                auxiliary={"lines": size // width, "selected": count})


def plan(case, work=None):
    p = case["parameters"]
    if "input_bytes" in p:
        return generated(p, work)
    scenario = p["scenario"]
    sample = b"sun\nred fox\nred foxes\nmoon\n"
    files = {"a": sample}
    operands = ["a"]
    flags = ["-F"]
    expressions = []
    patterns = [b"fox"]
    stdin = None
    error = pipe = False
    if scenario == "stdin_pipe":
        stdin, operands, files = sample, [], {}
    elif scenario == "multiple_files":
        files["b"] = b"fox\nwolf\n"
        operands.append("b")
        flags += ["-H", "-n"]
    elif scenario == "multiple_patterns":
        files["patterns"] = b"sun\nred\nfox"
        expressions = ["-e", "red", "-f", "patterns"]
        patterns = [b"red", *records(files["patterns"])]
    elif scenario == "empty_pattern":
        patterns = [b""]
    elif scenario == "no_patterns":
        files["patterns"] = b""
        expressions = ["-f", "patterns"]
        patterns = []
    elif scenario == "unterminated_final_line":
        files["a"] += b"fox"
    elif scenario == "embedded_nul":
        files["a"] = b"abc\x00fox\x00end\nfo\x00x\n"
    elif scenario == "invalid_utf8":
        files["a"] = b"\xc0\xfffox\x80\n\xed\xa0\x80\n"
    elif scenario == "ascii_casefold":
        flags.append("-i")
        files["a"] = b"FOX\nfoX\nfox\nf\xc3\xb6x\n"
    elif scenario == "inverted_matches":
        flags.append("-v")
    elif scenario == "match_across_chunk":
        files["a"] = b"x" * 65535 + b"fox\n"
    elif scenario == "pattern_longer_than_input":
        files["a"] = b"fo"
    elif scenario == "repeated_identical_lines":
        files["a"] = b"fox fox\n" * 5000
        flags.append("-c")
    elif scenario == "duplicate_file_operands":
        operands *= 2
        flags += ["-h", "-n"]
    elif scenario == "missing_file":
        files.clear()
        error = True
    elif scenario == "permission_denied":
        if work and not os.geteuid():
            raise Unavailable("permission fixture requires a non-root evaluator")
        error = True
    elif scenario == "broken_output_pipe":
        pipe = error = True
    elif scenario in ("max_line_boundary", "line_limit_exceeded"):
        length = MAX + int(scenario == "line_limit_exceeded")
        files["a"] = b"x" * (length - 3) + b"fox\n"
        flags += ["-c"]
    else:
        raise Unavailable(scenario)
    if work:
        for name, data in files.items():
            (work / name).write_bytes(data)
        if scenario == "permission_denied":
            (work / "a").chmod(0)
    out = bytearray()
    found = False
    if not error:
        for filename in operands or ["-"]:
            data = files[filename] if operands else stdin
            try:
                hits = list(select(data, patterns, "-v" in flags, "-i" in flags))
            except OverflowError:
                error = True
                break
            found |= bool(hits)
            if "-c" in flags:
                out += f"{len(hits)}\n".encode()
            else:
                for i, row in hits:
                    if "-H" in flags:
                        out += filename.encode() + b":"
                    if "-n" in flags:
                        out += f"{i}:".encode()
                    out += row + b"\n"
    args = flags + (expressions or ["--", patterns[0].decode()]) + operands
    return Plan("lgrep", args, {k: summary(v) for k, v in files.items()},
                summary(out), 2 if error else int(not found), stdin=stdin, pipe_error=pipe,
                auxiliary={"mode_000": scenario == "permission_denied"})
