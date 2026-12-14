"""Check the compiled suffix loops, controls, SDK payloads and all paired timings."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from check_halfwords import paired
from events_report import check_sdk
from six import COPIES, MODES, versions
from six_report import analyze, compare, table, tally
from stack_frames_report import code_rows
from suffix import NAMES, ORDERS, PASSES, ROUNDS, SHAPES, SRC, modules, sources
from swizzle_report import check_trials, measurements

ARCHIVE = SRC / "history/suffix"
INTERRUPTED = "aca637611649fb41c1993fba25bb558c0f67723047c711177f96248e510936ed"
DIGESTS = {
    "edge": "5e76146597c428369f1f739be8f4f8f87615ceeec6ae2348a6174c1381b3af91",
    "odd": "defc929edfd01aa67d3c4b87106f569c0da5bcf25ac56d1863ef11f6dbc559b1",
    "panorama": "bf31e3de3629ca42932864de366c9d173307d7d055293cfb4f04c0ccf6f1676b",
    "scene": "7a0677a3790765dd39a9dd9bf81790b459c3d9071dc6dcbf88818967de5d0a77",
    "tiers": "b8c7c39ad93f54a068d829dfc7fdf93efa2d63835178985920ccac5f4d5d0784",
    "wide": "5352435682a9ac455b3c9d09a31a52918769608831056ccb8ee5c428bc70b273"
}


def controls(hashes, entries):
    old = json.loads((SRC / "history/six/scene.json").read_text())
    if entries != old["entries"] or tuple(hashes) != NAMES:
        raise ValueError("Review module names or Rust entry points")
    for name in NAMES:
        if name.startswith("Slop "):
            continue
        expected = hashes[COPIES[name]] if name in COPIES else old["sha256"][name.replace("Prior ", "Slop ")]
        if hashes[name] != expected:
            raise ValueError(f"Changed control for {name}")
    pilot = json.loads((SRC / "history/fills/edge.json").read_text())
    if hashes["Slop relaxed"] != pilot["sha256"]["Two"]:
        raise ValueError("The compiled relaxed module differs from the probe")


def previous(mode, rows):
    current, prior, copy = [name+" "+mode for name in ("Slop", "Prior", "Copy")]
    times, signs, stable, within = [], [], 0, 0
    for shape, engine, pooled, orders in rows:
        a, b, c = (median(pooled[n]) for n in (current, prior, copy))
        passes = PASSES[shape]
        signs.append(compare(a,b))
        consistent = all(compare(median(run[current]),median(run[prior])) == signs[-1] for run in orders.values())
        close = abs(a-b) <= abs(a-c)
        stable += consistent
        within += close
        delta = (a/b-1)*100
        percent = f"{delta:+.1f}%" if abs(delta) >= 0.05 else ("equal" if a == b else f"{delta:+.3f}%")
        times.append([shape, engine, f"{b/passes:.6f}", f"{a/passes:.6f}", percent,
                      paired(pooled[current], pooled[prior]), "yes" if consistent else "no", "yes" if close else "no"])
    header = ["Frame", "Engine", "Prior", "Slop", "Time change", "Paired", "Stable", "Within copy spread"]
    return [mode, *tally(signs), str(stable), str(within)], table(header, times)


def tables(folder, hashes, inputs, tools, entries):
    controls(hashes, entries)

    def check(data, shape, digests):
        check_trials(data, shape, digests, inputs, NAMES, shapes=SHAPES, passes=PASSES[shape],
                     tools=tools, rounds=ROUNDS, orders=ORDERS)
        if tuple(data["sha256"]) != NAMES or data["entries"] != entries:
            raise ValueError(f"Review {shape} module order or entries")

    rows = list(measurements(folder, hashes, NAMES, check, shapes=SHAPES))
    changes, summary, uncertainty, details = [], [], [], []
    for mode in MODES:
        score, change = previous(mode, rows)
        changes.append(score)
        scores, variation, times, pairs = analyze(mode, rows, passes=PASSES)
        summary.extend(scores)
        uncertainty.append(variation)
        details.extend((change, times, pairs))
    yield table(["SIMD","Faster","Equal","Slower","Stable","Within copy spread"], changes)
    yield table(["SIMD","Peer","Slop faster","Equal","Slop slower"], summary)
    yield table(["SIMD","Same result in all four orders","Gap no larger than copy spread"], uncertainty)
    yield from details


def published():
    if sha256((ARCHIVE / "interrupted.txt").read_bytes()).hexdigest() != INTERRUPTED:
        raise ValueError("Changed partial observations")
    if set(DIGESTS) != {*SHAPES, "tiers"}:
        raise ValueError("Incomplete suffix archive")
    for key, digest in DIGESTS.items():
        if sha256((ARCHIVE / (key+".json")).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Changed suffix observations for {key}")
    scene = json.loads((ARCHIVE / "scene.json").read_text())
    hashes = scene["sha256"]
    doc = (SRC / "suffix.md").read_text()
    expected = tables(ARCHIVE, hashes, scene["sources"], scene["tools"], scene["entries"])
    if any(item not in doc for item in expected) or "\n".join(code_rows(ARCHIVE, NAMES, hashes)) not in doc:
        raise ValueError("The suffix comparison tables changed")
    if sha256(Path("docs/web/ripples-simd.wasm").read_bytes()).hexdigest() != hashes["Slop portable"]:
        raise ValueError("The web demo differs from the timed portable renderer")
    check_sdk(dict(bytes=2578, functions=3, optimized=9072, no_inlining=8112,
                   sha256=hashes["Slop portable"]), "ripples-simd.wasm")
    check_sdk(dict(bytes=2583, functions=3, optimized=8880, no_inlining=7920,
                   sha256=hashes["Slop relaxed"]), "ripples-relaxed.wasm")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=ARCHIVE)
    args = cli.parse_args()
    _, hashes, entries = modules()
    if args.input.resolve() == ARCHIVE.resolve():
        published()
    print(*tables(args.input, hashes, sources(), versions(), entries), sep="\n\n")
