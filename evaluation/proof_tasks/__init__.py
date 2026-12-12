"""Exact public statement fixtures for the additional v0.1.0 proof tasks."""

from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
PINS = {
    "catalog": "e8f324491908e5604f7be278d5cb8bdc5b35e78f604a03ace7aa54b08ec25e0d",
    "model": "d1b78c7b26908fd7db0713f6c53199604766c2d513d1bb7ae33f1eb8179dcb36",
    "reference": "75c1e7700be425bb951e73a138a951a0d36a472cd4bb19091de9dd0688e6fa21",
}
LEAN_COMMIT = "293d5d0c0c3f3dded4688b3ccd6a33939ac5102b"
SUPPORT = {
    "PT003": "nat_add_zero plusRight",
    "PT004": "revLast",
    "PT009": "insPerm weaken lowerIns insOrdered",
    "PT010": "insPerm weaken lowerIns insOrdered sort_permutation fixed",
    "PT011": "sizes balanced searchAux",
    "PT012": "subZero",
    "PT016": "changeNat",
    "PT018": "enqueueSize queueCapacity",
    "PT021": "clock",
    "PT023": "parityJoin",
    "PT024": "validState stepValid runValid",
}


def digest(data):
    return sha256(data).hexdigest()


def checked(path, pin):
    data = path.read_bytes()
    if digest(data) != PINS[pin]:
        raise ValueError(f"changed {pin} digest")
    return data.decode("utf-8")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def fixtures():
    catalog = json.loads(checked(ROOT.parent / "catalog" / "benchmark_suites.json", "catalog"))
    cases = [item for item in catalog["cases"]
             if item["suite_id"] == "BS-PROOF" and "proof_task" in item["parameters"]]
    model = checked(ROOT / "Tasks.lean", "model")
    reference = checked(ROOT / "Reference.lean", "reference")
    statements = dict(re.findall(r"^def (PT\d{3}) : Prop :=(.+?)(?=\n\S|\Z)", model, re.M | re.S))
    sections = dict(re.findall(r"^((?:theorem|def) \w+)(.*?)(?=\n\S|\Z)", reference, re.M | re.S))
    declarations = {key.split()[1]: key + body.rstrip() for key, body in sections.items()}
    if len(cases) != 24 or len(statements) != 24:
        raise ValueError("incomplete task coverage")
    rows = {}
    for case in cases:
        params = case["parameters"]
        task = params["proof_task"]
        topic = params["topic"]
        ident = task.replace("-", "")
        closure = SUPPORT.get(ident, "").split() + [topic]
        if not declarations[topic].startswith(f"theorem {topic} : {ident} := by\n"):
            raise ValueError(f"wrong type binding for {topic}")
        proof = "\n\n".join(declarations[item] for item in closure)
        source = f"import Tasks\n\nnamespace ProofTasks\n\n{proof}\n\nend ProofTasks\n"
        recipe = dict(case=case, statement=statements[ident].strip(), statement_id=ident,
                      module_sha256=digest(source.encode()), dependencies=closure[:-1],
                      inputs=PINS, lean_commit=LEAN_COMMIT, allowed_axioms=[])
        row = dict(id=case["id"], task=task, status="NOT_RUN", purpose="public-development",
                   recipe=recipe, recipe_sha256=digest(canonical(recipe)))
        rows[task] = (row, source)
    return model, reference, rows


def run(args, directory):
    proc = subprocess.run(args, cwd=directory, env={"LEAN_PATH": str(directory), "PATH": str(args[0].parent)},
                          timeout=90, text=True, capture_output=True)
    if proc.returncode or proc.stderr:
        raise ValueError(f"{Path(args[0]).name} failed\n{proc.stdout}{proc.stderr}")
    return proc.stdout.strip()


def tools(directory):
    binary = shutil.which("lean")
    if not binary:
        raise ValueError("Lean 4.34.0 required")
    lean = Path(binary).resolve(strict=True)
    checker = lean.with_name("leanchecker").resolve(strict=True)
    if run([lean, "--githash"], directory) != LEAN_COMMIT:
        raise ValueError("expected Lean 4.34.0 at the pinned compiler revision")
    return lean, checker


def require_empty(names, transcript):
    expected = [f"'ProofTasks.{name}' does not depend on any axioms" for name in names]
    if transcript.splitlines() != expected:
        raise ValueError(f"unexpected axiom report\n{transcript}")


def replay(model, reference, targets):
    with tempfile.TemporaryDirectory(prefix="kern-pt-") as folder:
        directory = Path(folder)
        lean, checker = tools(directory)
        names = re.findall(r"^(?:theorem|def) (\w+)", reference, re.M)
        assertions = ["import Reference", "open ProofTasks"]
        for row in targets:
            recipe = row["recipe"]
            topic = recipe["case"]["parameters"]["topic"]
            assertions.append(f"example : {recipe['statement_id']} := {topic}")
        assertions.extend(f"#print axioms ProofTasks.{name}" for name in names)
        for module, body in [("Tasks", model), ("Reference", reference)]:
            (directory / (module + ".lean")).write_text(body)
            output = run([lean, "-j1", "-t0", "-o", module + ".olean", module + ".lean"], directory)
            if output:
                raise ValueError(f"unexpected diagnostic\n{output}")
        (directory / "Audit.lean").write_text("\n".join(assertions) + "\n")
        transcript = run([lean, "-j1", "-t0", "Audit.lean"], directory)
        require_empty(names, transcript)
        checked_modules = run([checker, "-v", "Tasks", "Reference"], directory)
        if sorted(checked_modules.splitlines()) != ["replaying Reference", "replaying Tasks"]:
            raise ValueError("missing kernel replay")
        return dict(lean_sha256=digest(lean.read_bytes()), checker_sha256=digest(checker.read_bytes()),
                    proof_sha256=digest(reference.encode()), axiom_transcript_sha256=digest(transcript.encode()),
                    declarations=names, axioms=[], replayed=["Tasks", "Reference"])
