# Integer solids

Kern builds one closed solid by moving a
planar outline along a straight line. A solid can share its outline with
an [icon](icon.md). The [compiler](../src/mesh.s) and [reference reader](solid.py) use the
same vertex and triangle order.

```kern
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

This experiment covers single straight-edged profiles. Holes, curves,
boolean operations and manufacturing constraints remain outside its
scope. [Tests](../tests/forms_solid.py) check signed volume, cap normals,
opposite edge incidence, placement and invalid inputs across the
[examples](solids). The [native tests](../tests/native_geometry.py) compare all
ten meshes with the reference vertices and faces on two CPU targets.
[Lean](../proofs/Geometry.lean) checks index and arithmetic bounds.
It also proves that a completed sequence of ear removals produces
exactly `n-2` triangles per cap and preserves the polygon's signed area.
The panel proof gives doubled top areas of 48, 9, 6 and 15. Kern checks
these values against its face indices and vertex coordinates, and the
opposite signs on the base. This gives 39 square units per cap.
The model assumes that the removals succeed. Proving that the compiler
always selects interior triangles without overlap remains open.
