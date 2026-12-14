"""Construct a Lean witness for the actual numeric OBJ vertices and triangles."""
from tools.lean_replay import replay
from .mesh import arcs, decode_obj, require


def masks_for(ring, cuts, diagonals):
    # Stable radix sort by the position of each edge in the target list.
    # Lean checks the resulting list and proves every pass preserves multiplicity.
    target = [*arcs(ring), *diagonals, *((b, a) for a, b in diagonals)]
    positions = {edge: i for i, edge in enumerate(target)}
    ranks = [positions[ring[i], ring[j]] for t in cuts for i, j in arcs(t)]
    masks = []
    for bit in range((len(ranks)-1).bit_length()):
        masks.append(sum(((rank >> bit) & 1) << i for i, rank in enumerate(ranks)))
        ranks.sort(key=lambda rank: (rank >> bit) & 1)
    return masks


def certificate(text, shape):
    vertices, faces = decode_obj(text)
    require(vertices == shape.vertices and faces == shape.faces,
            "a certificate requires canonical Kern vertex and face order")
    n = len(vertices)//2
    # Each top face follows the reversed bottom face. Recover a witness
    # for the cap and one occurrence of each internal diagonal.
    cuts = [tuple(i-n for i in f) for f in faces[1:2*(n-2):2]]
    ring = [v[:2] for v in vertices[:n]]
    directions = {e for t in cuts for e in arcs(t)}
    diagonals = sorted((ring[i], ring[j]) for i, j in directions if i < j and (j, i) in directions)
    whole, half = divmod(shape.area2 * shape.height, 2)
    # Only integers from the bounded decoder reach the generated source.
    points = [((x, y), z) for x, y, z in vertices]
    return "\n".join([
        "import Geometry", "open Geometry",
        "set_option maxRecDepth 16384", "set_option maxHeartbeats 4000000",
        f"def shape : Extrusion := ⟨{shape.z}, {shape.height}, {shape.tilt}⟩",
        f"def ring : List Point := {ring}",
        f"def cuts : List Face := {cuts}",
        f"def diagonals : List Arc := {diagonals}",
        f"def vertices : List Vertex := {points}",
        f"def faces : List Face := {list(faces)}",
        "theorem checkedMesh : Certified shape ring cuts vertices faces",
        f"    {shape.area2} {whole} {half} := by",
        f"  apply certify shape ring cuts diagonals {masks_for(ring, cuts, diagonals)}",
        "  all_goals decide +kernel",
        "#print axioms checkedMesh", "",
    ])


def certify(text, shape, output):
    proof = certificate(text, shape)
    require(not output.exists(), "certificate file already exists")
    replay(proof, ("Geometry",), ("checkedMesh",))
    with output.open("x", encoding="utf-8") as stream:
        stream.write(proof)
