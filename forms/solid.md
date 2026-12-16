# Integer solids

Metal Lang builds one closed solid by moving a
planar outline along a straight line. A solid can share its outline with
an [icon](icon.md). The [compiler](../src/mesh.s) and [reference reader](solid.py) use the
same vertex and triangle order.

```metallang
icon outline {M0 0H8V3H5V6H0Z}
solid step {extrude outline 4}
fn main() = step_faces()
law triangulation() = main() == 20
```

The compiler checks this law directly. With the Python
API, the same outline expands to a stand-alone prism.

```python
from forms import icon, solid

outline = icon.parse("M0 0H8V3H5V6H0Z")
step = solid.extrude(outline.polygon, 4)
assert solid.encode(step) == "prism 4 0 0 8 0 8 3 5 3 5 6 0 6"
mesh = solid.obj(step)
```

The base covers 39 square units. Moving it up four units encloses 156
cubic units. The shared contour keeps the original numeric x and y values,
including the direction of y. Fill and stroke have no effect on the mesh.

## Bodies

| Example | Geometry |
| --- | --- |
| `cube 12` | A cube with side 12 |
| `box 24 12 8` | Width along x, depth along y, height along z |
| `wedge 9 5 3` | Triangle (0,0), (9,0), (0,5) raised by 3 |
| `prism 4 0 0 5 0 1 3` | Height 4 followed by x and y pairs |

Dimensions are positive. Append `at x y z` to translate the whole shape.
Append `tilt dx dy` last to shift the upper face horizontally, keeping
the volume unchanged. Both offsets default to zero. For example,
[`box 4 6 3 at -2 -3 9 tilt 2 -1`](solids/slant.solid) has its base
centered on (0,0,9) and its upper face centered on (2,-1,12).

Use an ASCII body of at most 8,192 characters. Each signed decimal
integer must have magnitude at most 2,000,000. Every resulting vertex
coordinate must lie between -1,000,000 and 1,000,000 inclusive. Choose
one unit for the whole shape. Arithmetic uses exact integers.

When converting a mesh back to a prism, `solid.encode` tries putting the
minimum x and y in `at` so the points can use local coordinates. It keeps
that version only when it saves bytes. Use `solid.encode(s, relative=False)`
to retain absolute prism coordinates. The [64-solid study](../bench/forms/solids.md)
counts editable constructions, final triangles and generated proofs separately.

## Mesh rules

Supply 3 to 128 points, including an optional repeated closing point.
An outline must enclose area. Edges may meet only at adjacent endpoints.
The parser accepts either winding and removes redundant points on a
straight edge. It starts the counterclockwise outline at the smallest
lexicographic (x,y) pair. Reversing or rotating the input order leaves
the mesh unchanged.

`Solid.vertices` lists the bottom ring followed by the top ring.
`Solid.faces` contains outward triangles with zero-based indices.
`obj` converts them to one-based Wavefront OBJ indices. The cap
triangulation clips ears to preserve concave cutouts. Each boundary
edge produces two side triangles.

## Exact measurements

For a solid called `part`, the compiler exposes four integer constants to
functions, tasks and laws.

| Expression | Meaning | Panel | Unit wedge |
| --- | --- | ---: | ---: |
| `part_area2()` | Twice the base area | 78 | 1 |
| `part_height()` | Distance between caps along z | 4 | 1 |
| `part_volume_whole()` | Whole cubic units | 156 | 0 |
| `part_volume_half()` | One extra half unit when set | 0 | 1 |

A `wedge 1 1 1` encloses exactly half a cubic unit. The largest cube
encloses 8,000,000,000,000,000,000 cubic units. Its doubled volume
exceeds the signed 64-bit range, so check the two parts separately in
Metal Lang. The Python reader returns the exact fraction as `Solid.volume`.

Before publishing the arrays, the [compiler](../src/mesh.s) checks the
ring translation, every index, opposite cap orientations, wall triangles
and each directed edge. It requires one use in each direction. It sums
signed determinants in 128 bits and compares that sum with three times
the doubled base area times height. A disagreement stops the build.

## Check an exported mesh

The [panel program](../examples/mesh.kn) proves the base area and volume,
then prints the actual vertices and triangles as Wavefront OBJ. From the
repository root, run the following commands on x86-64 Linux.

```sh
make metallang
./metallang build examples/mesh.kn --io -o build/mesh
./build/mesh > build/panel.obj
python3 -B -m forms import-obj build/panel.obj
python3 -B -m forms import-obj build/panel.obj --format json --certificate build/Panel.lean
```

The first import returns `prism 4 0 0 8 0 8 3 5 3 5 6 0 6`. The second
also checks the [certificate](../docs/proofs/Panel.lean) in Lean and
writes it to a new file. Omit `--certificate` to run without Lean.
Use a fresh filename for each certificate.

The [independent reader](mesh.py) accepts up to 65,536 ASCII bytes.
Put all integer `v x y z` records before triangular `f a b c` records.
Use one-based positive indices, decimal integers without leading zeros
and optional `#` comments. Each of the two horizontal rings must use the
corners of a single straight-edged profile. The reader checks the two
caps for crossing edges, reconstructs the boundary, checks both possible
wall diagonals and integrates z over projected triangles. This recovers
volume directly from the faces, even when the vertices and faces arrive
in a different order. Import returns the canonical solid, so a fresh
export can use different diagonals or indices.

## What the certificate proves

The optional proof requires Metal Lang's exact vertex and face order. Lean
takes the first half of the decoded vertices as the lower ring and
recovers the cuts from the lower cap indices. It checks the upper ring,
the paired caps, both triangles on each wall, the coordinate and index
bounds and the determinant sum in [Geometry](../proofs/Geometry.lean).
A horizontal shift of the upper ring leaves the volume unchanged.

[Triangulation](../proofs/Triangulation.lean) checks the normalized ring
and runs its own model of the compiler's algorithm.

1. Vertices are distinct, the smallest (x,y) pair comes first and edges
   can meet only at their shared ends. The intersection theorem uses
   exact rational parameters, including both endpoints.
2. Starting at the first surviving corner, find the first counterclockwise
   triangle with no other live corner inside or on its boundary. Remove
   its middle corner and start again. The ordered triangle list must
   equal the exported cap. Even a valid square split along the other
   diagonal fails this check.
3. Each removal replaces two boundary edges with one diagonal. Lean
   proves that the diagonal occurs in opposite directions on the two
   triangles meeting there. For every pair of triangles, a separating
   edge puts their interiors on opposite sides.
4. For every rational point, at most one triangle contains it strictly.
   To count a point on a boundary, Lean applies a consistent half-open
   rule. It breaks ties to the right, then upward. The resulting count
   is zero or one and equals the outline's winding number. In the
   [square test](../tests/TriangulationCases.lean), the center lies on
   the diagonal and counts once. The lower left corner counts once and
   the upper right corner counts zero times.

The model proves that clipping succeeds on every strictly convex
counterclockwise outline of at least three points. Here every triple
in order makes a positive turn. On concave outlines the proof checks
the completed sequence. Proving that every valid concave outline has a
successful run remains open.

These theorems concern the decoded arrays. The file parser, raw profile
normalization and correspondence between assembly instructions and the
model remain outside the proof. Each Lean invocation has a 60-second
timeout and a 2,048 MiB memory setting. A failed replay produces no
certificate. Files from the earlier `Geometry.Certified` format establish
the original bounds, balance and volume claims. Regenerate them to get
the stronger `Geometry.Verified` theorem.

Run `make geometry-test` for [64 round trips](../tests/native_geometry.py)
on x86-64 Linux and emulated ARM64 Linux, [reader tests](../tests/forms_solid.py)
and [proof checks](../tests/mesh_proofs.py). The latter include a 128-corner
mesh with 508 triangles, [crossing and boundary cases](../tests/TriangulationCases.lean)
and altered claims that Lean must reject.
Run `make wasm-test` with Node to compare the [WebAssembly stream](../tests/wasm_stream.mjs)
with native output for the panel, ten fixtures and both size limits. Each
program must also reject a buffer one byte too short without returning
partial output.

Holes, curves, assemblies, boolean operations and manufacturing constraints
remain outside this model.
