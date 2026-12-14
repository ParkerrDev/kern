"""Freeze one proof-only revision of a helper used by the HTTP client."""
from . import SOLVER_SHA, read, sha, source

STATE = "proof_only"
PROGRAM = "lfetch"
START = "retain validated executable, add one checked proof, rebuild and replay all helper obligations"
PREFIX = "build/helpers.kn"
SCRIPT = "build/helpers.smt2"
MANIFEST = "build/helpers.json"
OUTPUTS = (PREFIX, SCRIPT, MANIFEST)
PHASES = [
    ["helper_manifest", ["./kern", "assumptions", PREFIX]],
    ["helper_export", ["./kern", "smt", PREFIX]],
    ["helper_replay", [".venv/bin/z3", "-smt2", SCRIPT]],
]
STREAMS = tuple(phase for phase, _ in PHASES)

# Lock both the program and the additional solver query independently of
# the compiler being timed. Nothing from the task is a proof premise.
ORIGINAL = "0a9f045a4182ada3b17c47c6c45c8ad1b5d3dd341d7fdd6dda09eab93ca02912"
CHANGED = "2a0584536c035473700bacd3698863461e0da2abfd2cbcfe60776856fcaef13f"
REFERENCE = "5cb44e542ff9465ea45f6ca2fd9d32e2c65b557736c459f028f1a9c762bb77a5"
BODY = b"  if n<0 || n>left { -1 } else { left-n }"
CLAIM = b"n<0 || n>left || (left-n>=0 && left-n<=left)"
ADDED = b"""(push)
(assert (not (=> true (or (or (< v_n 0) (> v_n v_left)) (and (>= (- v_left v_n) 0) (<= (- v_left v_n) v_left))))))
(check-sat)
(pop)
"""
MANIFESTS = ("7a5398d930e208412cc66dcf71b5c84245fd511d1380eaafbcf2f30ae003a03c",
             "c78871c65fad01769557611b87815f03f4c941e26a3ea7992393a382992cb7f8")


def edit(data):
    if sha(data) != ORIGINAL or data.count(BODY) != 1:
        raise ValueError("unrecognized transfer helper")
    result = data.replace(BODY, b"  { prove " + CLAIM + b";\n  " + BODY + b" }")
    if sha(result) != CHANGED:
        raise ValueError("unexpected proof revision")
    return result


def inputs(edited):
    data = read(source(PROGRAM))
    if edited:
        data = edit(data)
    if sha(data) != (CHANGED if edited else ORIGINAL):
        raise ValueError("unapproved proof source")
    pure, marker, task = data.partition(b"task net {")
    if not marker or not task:
        raise ValueError("missing task boundary")
    script = read("evaluation/builds/lfetch.smt2")
    if sha(script) != REFERENCE:
        raise ValueError("changed helper reference")
    if edited:
        start = script.index(b"(push)\n", script.index(b"(declare-const v_out Int)"))
        script = script[:start] + ADDED + script[start:]
    return pure, script


def plan():
    result = {}
    for stage, edited in (("prime",False), ("attempt",True)):
        pure, script = inputs(edited)
        result[stage] = dict(source=CHANGED if edited else ORIGINAL, projection=sha(pure),
                             manifest=MANIFESTS[edited], obligations=sha(script), queries=8+int(edited))
    return result


def project(tree, edited):
    data = (tree / source(PROGRAM)).read_bytes()
    if sha(data) != (CHANGED if edited else ORIGINAL):
        raise ValueError("wrong helper projection source")
    (tree / PREFIX).write_bytes(data.partition(b"task net {")[0])


def receive(tree, phase, out, edited):
    if phase == "helper_manifest":
        if sha(out) != MANIFESTS[edited]:
            raise ValueError("changed declarations or assumption closure")
        (tree / MANIFEST).write_bytes(out)
    if phase == "helper_export":
        if out != inputs(edited)[1]:
            raise ValueError("unrecognized obligations, refusing replay")
        (tree / SCRIPT).write_bytes(out)
    if phase == "helper_replay" and out != b"unsat\n" * (8+int(edited)):
        raise ValueError("incomplete helper proof replay")


def receipt(files, streams, artifact, edited):
    pure, script = inputs(edited)
    manifest, exported, replay = (streams[phase] for phase in STREAMS)
    count = 8 + int(edited)
    if sha(manifest) != MANIFESTS[edited] or exported != script or replay != b"unsat\n" * count:
        raise ValueError("unverified proof streams")
    for name, data in ((PREFIX,pure), (SCRIPT,script), (MANIFEST,manifest)):
        if files.get(name) != dict(bytes=len(data), sha256=sha(data)):
            raise ValueError("missing or stale proof artifact")
    if (files[source(PROGRAM)]["sha256"] != (CHANGED if edited else ORIGINAL)
            or files[".venv/bin/z3"]["sha256"] != SOLVER_SHA):
        raise ValueError("unbound helper proof")
    return dict(scope="pure prefix of lfetch", source_sha256=files[source(PROGRAM)]["sha256"],
                prefix_sha256=sha(pure), script_sha256=sha(script), manifest_sha256=sha(manifest),
                provider_sha256=SOLVER_SHA, module_sha256=artifact["module"]["sha256"],
                executable_sha256=artifact["executable"]["sha256"], replayed=count, scored=False)
