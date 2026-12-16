"""Construct a Lean witness for the actual numeric OBJ vertices and triangles."""
from tools.lean_replay import replay
from .mesh import decode_obj, require

MODULES = ("Geometry", "Triangulation")
THEOREMS = ("checkedMesh",)


def certificate(text, shape):
    vertices, faces = decode_obj(text)
    require(vertices == shape.vertices and faces == shape.faces,
            "a certificate requires canonical Metal Lang vertex and face order")
    whole, half = divmod(shape.area2 * shape.height, 2)
    # Only bounded integers from the decoder reach the proof. Lean
    # reconstructs the ring and cut sequence from these arrays itself.
    points = [((x, y), z) for x, y, z in vertices]
    return "\n".join([
        "import Triangulation", "open Geometry",
        "set_option maxRecDepth 16384", "set_option maxHeartbeats 4000000",
        f"def shape : Extrusion := ⟨{shape.z},{shape.height},{shape.tilt}⟩".replace(", ", ","),
        f"def vertices : List Vertex := {points}".replace(", ", ","),
        f"def faces : List Face := {list(faces)}".replace(", ", ","),
        f"theorem checkedMesh : Verified shape vertices faces {shape.area2} {whole} {half} := by",
        "  apply verify",
        "  all_goals decide +kernel",
        "#print axioms checkedMesh", "",
    ])


def certify(text, shape, output):
    proof = certificate(text, shape)
    require(not output.exists(), "certificate file already exists")
    replay(proof, MODULES, THEOREMS)
    with output.open("x", encoding="utf-8") as stream:
        stream.write(proof)
