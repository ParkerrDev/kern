"""Build an offline viewer from the accepted designs and the logged search history."""
import argparse
from pathlib import Path

from synthesis import aero, data as kn, loft


def progress(folder):
    report = kn.load((folder/"run.kn").read_bytes())
    kn.require(kn.single(report, "verdict")["accepted"] == 1, "unaccepted geometry")
    rows = [row for key, block in report.items() if key.startswith("trials") for row in block]
    record = kn.single(report, "geometry")
    steps = []
    for i, row in enumerate(rows, 1):
        if row["ok"] and (not steps or row["cost"] < steps[-1][1]):
            steps.append([i, row["cost"], row["id"]])
        kn.require(steps and steps[-1][2] == row["best"], "invalid incumbent")
    kn.require(len(rows) == record["visits"] and record["proposed"] == steps[-1][2],
               "incomplete search history")
    return len(rows), steps


def scene(study, name):
    folder = study/name
    recipe = loft.Recipe.read((folder/"input.kn").read_bytes())
    source = folder/"generator.kn"
    generator = source.read_text() if source.exists() else None
    n, steps = progress(folder)
    control = []
    if recipe.kind != "params":
        count, control = progress(study/(name[:-1]+"2"))
        kn.require(count == n and control[0] == steps[0], "different random control")
    frames, faces = [], []
    start = recipe.grid()[1]
    # Step zero shows the supplied design even when enumeration starts elsewhere.
    for step, _, index in [[0, 0, start], *steps]:
        model = recipe.decode(index)
        mesh = loft.mesh(model, generator)
        facts = mesh.measure(True)
        if recipe.kind == "wing":
            metric = aero.drag(model, 64)
        elif recipe.kind == "body":
            metric = facts["skin"]
        else:
            metric = facts["volume"]
        kn.require(not faces or faces == mesh.faces, "study topology changed")
        faces = mesh.faces
        frames.append([step, metric, facts["volume"], [list(p) for p in mesh.vertices]])
    after = loft.Recipe.read((folder/"winner.kn").read_bytes())
    kn.require(mesh.obj() == (folder/"winner.obj").read_text() == loft.mesh(after, generator).obj(),
               "OBJ differs from final trial or recipe")
    return [frames, [list(f) for f in faces], n, steps, control]


def build(study, output):
    data = [scene(study, name) for name in ("wing-17-1", "body-17-1", "frame-1-0")]
    page = Path(__file__).with_name("view.html").read_text()
    with output.open("x") as f:
        f.write(page.replace("/*MODELS*/[]", str(data).replace(" ", "")))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("study", type=Path)
    p.add_argument("-o", "--output", type=Path, required=True)
    args = p.parse_args()
    build(args.study, args.output)
