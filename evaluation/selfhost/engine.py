"""Specialize the engine, verify full transcripts, then time paired native runs."""
import argparse
from pathlib import Path
import random
from statistics import median
import subprocess

from evaluation.selfhost.tune import BASE, HELD, SOURCE, packet, rows
from synthesis import data as kn, lab, policy
from synthesis.encoding import ARITY

ROOT = lab.HERE.parent
METER = ROOT/"evaluation/observe/meter.c"
TRAIN = ROOT/"examples/synthesis/distance.train.kn"
COLUMNS = ("variant", "block", "position", "wall_ns", "cpu_us", "rss_kib", "faults", "switches")


def measure(meter, exe, *args, request=b""):
    p = subprocess.run([meter, exe, *args], input=request, check=True, capture_output=True, timeout=60)
    err, mark, tail = p.stderr.rpartition(b"\nKERN_TIME ")
    kn.require(mark and not err, "unexpected timer result")
    start, end, resolution, user, system, rss, minor, major, switches, status = map(int, tail.split())
    kn.require(start < end and resolution > 0 and status == 0, "failed measurement")
    return p.stdout, (end-start, user+system, rss, minor+major, switches)


def probe(source, folder):
    # Execute the actual specialized arity and normalization routines on the entire token domain.
    part = source[source.index("  proc arity("):source.index("  proc loadCode(")]
    path = folder/"probe.kn"
    path.write_text("task {\n"+part+"""
    proc main() {
      var i=0;
      while i<16 { byte(1,arity(i)); i=i+1; }
      i=0;
      while i<65536 {
        let v=normalized(i);
        byte(1,bit(v,255)); byte(1,shr(v,8));
        i=i+1;
      }
      return 0;
    }
}
""")
    pair = lab.compile_pair(path, folder, "--io", "--opt")
    output = lab.exercise(pair)
    expected = bytes(ARITY)+b"".join(
        (i & (65535, 65472, 65528, 65535)[ARITY[i >> 12]]).to_bytes(2, "little")
        for i in range(65536))
    kn.require(output == expected, "bad normalization")


def build(out):
    sizes, pairs = [], []
    original = SOURCE.read_text()
    for bits in range(16):
        path = out/str(bits)
        path.mkdir()
        program = path/"engine.kn"
        program.write_text(policy.specialize(original, bits))
        probe(program.read_text(), path)
        pair = lab.compile_pair(program, path, "--io", "--opt")
        pairs.append(pair)
        sizes.append((bits, *(p.stat().st_size for p in pair)))
    return sizes, pairs


def benchmark(out, names, pairs, data, budget, blocks, first, compile_job=False):
    rng = random.Random(first)
    order = list(names)
    samples = []
    for i in range(len(names)+blocks):
        if i % len(names) == 0:
            rng.shuffle(order)
        order = order[1:]+order[:1]
        request = packet(data, budget, first+i)
        previous = None
        for j, k in enumerate(order):
            if compile_job:
                binary = out/"image"
                _, usage = measure(out/"meter", lab.CROSS, "build", out/str(k)/"engine.kn",
                                   "--target", "x86_64", "--io", "--opt", "-o", binary)
                kn.require(binary.read_bytes() == pairs[k][0].read_bytes(), "unstable compilation")
            else:
                output, usage = measure(out/"meter", pairs[k][0], request=request)
                kn.require(previous in (None, output), "unequal search archives")
                previous = output
            if i >= len(names):
                samples.append((k, i-len(names), j, *usage))
    return samples


def summary(samples, k):
    return int(median(r[3] for r in samples if r[0] == k))


def interval(samples, k):
    a = {r[1]: r[3] for r in samples if r[0] == 0}
    ratios = [r[3]/a[r[1]] for r in samples if r[0] == k]
    rng = random.Random(3931)
    draws = sorted(median(rng.choices(ratios, k=len(ratios))) for _ in range(5000))
    return [round(x*1000000) for x in (median(ratios), draws[125], draws[4874])]


def evaluate(out):
    out.mkdir()
    digest = lab.fingerprint("suite", Path(__file__).read_bytes())
    for name, path in (("compiler", lab.CROSS), ("engine", SOURCE), ("schedule", lab.HERE/"policy.py"),
                       ("meter", METER), ("training", TRAIN)):
        digest += lab.fingerprint(name, path.read_bytes())
    kn.run("cc", "-O2", METER, "-o", out/"meter")
    sizes, pairs = build(out)
    train = kn.samples(TRAIN.read_bytes())
    for width in range(1, 9):
        inputs = [tuple((j*i)-2 for j in range(width+1)) for i in range(4)]
        request = packet(inputs, 2500, width)
        expected = kn.run(pairs[0][0], data=request)
        for pair in pairs:
            kn.require(lab.exercise(pair, data=request) == expected, "cross-target mismatch")
    trials = benchmark(out, range(len(pairs)), pairs, train, 30000, 16, 1001)
    scores = [(*r, summary(trials, r[0])) for r in sizes]
    objective = out/"objective.kn"
    objective.write_text(kn.table("scores", ["id", "x", "a", "ns"], scores)+"""
fn count() = len(scores)
fn feasible(i) = if 0<=i<count() {
  int(scores_x[i]<=scores_x[0] && scores_a[i]<=scores_a[0])
} else { 0 }
fn cost(i) = if 0<=i<count() { scores_ns[i] } else { 0 }
fn secondary(i) = if 0<=i<count() { scores_x[i]+scores_a[i] } else { 0 }
""")
    text = kn.run(kn.KERN, "synth", "design", objective, "-o", out/"selection")
    best = kn.single(kn.load(text), "design")["winner"]
    print("training", scores, "selected", best, flush=True)
    (out/"policy.kn").write_text(kn.vector("policy", (best, *BASE)))
    result = digest+kn.chunks("training", COLUMNS, trials)
    result += kn.record("selection", {"flags": best, "compared": len(pairs), "training_budget": 30000,
                                     "validation_budget": 60000, "blocks": 40})
    smallest = min(sizes, key=lambda r: r[1]+r[2])[0]
    (out/"size.kn").write_text(kn.vector("policy", (smallest, *BASE)))
    result += kn.record("sizes", {"smallest": smallest, "fastest_eligible": best})
    for chosen in sorted({smallest, best}-{0}):
        held = rows(HELD["range"], (-7, -3, 0, 1, 4))
        for label, data, start, compile_job in (("runtime", held, 2001, False),
                                                 ("compile", train, 3001, True)):
            label += str(chosen)
            samples = benchmark(out, (0, chosen), pairs, data, 60000, 40, start, compile_job)
            result += kn.table(label, COLUMNS, samples)
            stats = [summary(samples, i) for i in (0, chosen)]+interval(samples, chosen)
            print(label, stats, flush=True)
            result += kn.table(label+"_summary", ["base_ns", "new_ns", "ppm", "lo", "hi"], [stats])
    (out/"results.kn").write_text(result)
    kn.run(kn.KERN, "check", out/"results.kn", "--no-solver")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    evaluate(p.parse_args().output.resolve())
