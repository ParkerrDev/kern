"""Validate a trusted cross-build receipt against locally generated public cases."""
import json

from evaluation.contract import canonical, digest, require
from . import axioms, cache, offline
from .runner import SENTINEL, diagnostic


def selection(cases):
    return digest(canonical([c["fixture_sha256"] for c in cases]))


def read_bundle(root, cases, harness):
    raw = (root / "build.jsonl").read_bytes()
    parts = raw.splitlines(keepends=True)
    require(len(parts) == len(cases)+2, "incomplete public build log")
    rows = [json.loads(line) for line in parts]
    require(all(isinstance(r, dict) and canonical(r)+b"\n" == line for r, line in zip(rows, parts)),
            "malformed public build log")
    header, end = rows[0], rows[-1]
    require(header["kind"] == "start" and header["mode"] == "export"
            and header["count"] == len(cases) and header["selection_sha256"] == selection(cases),
            "wrong public selection")
    require(end["kind"] == "end" and end["count"] == len(cases) and end["mismatches"] == 0
            and end["environment_unchanged"] is True and end["preceding_bytes_sha256"] == digest(b"".join(parts[:-1])),
            "unusable cross-build receipt")
    env = header["environment"]
    require(env["target"] == "aarch64" and env["harness"] == harness, "wrong target or stale harness")
    images = {}
    for case, row in zip(cases, rows[1:-1]):
        require(row["kind"] == "observation" and row["matched"] is True
                and canonical({k: row[k] for k in case}) == canonical(case), "wrong fixture or failed cross-build")
        recipe, trace = case["recipe"], row["trace"]
        sources = [recipe["source"]] + ([recipe["erased"]] if recipe["erased"] else [])
        linked = bool(recipe["runs"]) and "--net" in recipe["flags"]
        require(len(trace) == len(sources) + (2 if linked else 0), "wrong build step count")
        if recipe["runs"]:
            image = (root / (case["id"]+".elf")).read_bytes()
            require(image.startswith(b"\x7fELF\x02\x01") and image[18:20] == b"\xb7\x00"
                    and digest(image) == row["artifact_sha256"], "wrong or corrupted AArch64 image")
            images[case["id"]] = image
            if linked:
                offline.verify_link(image, env, trace)
        for step, name, source in zip(trace, ("program", "bare"), sources):
            command = [env["compiler"], "--json", "build", "case.kn", "--target", "aarch64",
                       *recipe["flags"], "-o", name]
            axioms.check_policy(recipe, name, "aarch64", step)
            if "prior" in recipe:
                observed, _ = cache.decode(recipe, env, step)
            else:
                require(step["command"] == command and step["source_sha256"] == digest(source.encode()),
                        "incorrect build command or source")
                observed = step["status"], bytes.fromhex(step["stdout_hex"]), bytes.fromhex(step["stderr_hex"])
            if recipe["diagnostic"]:
                require(step["artifact_sha256"] == digest(SENTINEL), "changed output on rejection")
                diagnostic(observed, recipe["diagnostic"], source)
            else:
                require(observed == (0, b"", b"") and (linked or step["artifact_sha256"] == row["artifact_sha256"]),
                        "build or erasure mismatch")
    return images, digest(raw)
