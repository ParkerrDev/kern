# Icons

Use the same coordinates in the drawing, its Metal Lang laws and a [3D extrusion](solid.md).
This triangle has vertices (6, 3), (21, 12) and (6, 21).

```metallang
icon play {fP6 3 21 12 6 21}
fn main() = play_y(2)-play_y(0)
law height() = main()==18
```

Save the example as `play.kn`. From the project root, run
`./metallang check play.kn` to check the law and
`python3 -B -m forms export play.kn play svg` to get an SVG.
Choosing `metallang` as the export format gives the packed body
`f!P060321120621`. The Python API also accepts both forms.

```python
from forms import icon

play = icon.parse("f!P060321120621")
assert icon.encode(play, packed=False) == "fP6 3 21 12 6 21"
assert play.polygon == ((6, 3), (21, 12), (6, 21))
assert icon.from_svg(icon.svg(play)) == play
```

Metal Lang accepts packed and spaced drawings up to 64 KiB. A single closed
straight outline exposes up to 256 points for [queries](query.md), paths
and laws. A repeated closing point is omitted. Other drawings expose
canvas dimensions and a shape count. SVG conversion uses the Python API.

## Coordinates and paint

The canvas defaults to 24 by 24. Start with `@32 20` for a different
size. Coordinates are absolute integers from the top left, with y
increasing downward. Draw shapes in order, separated by `|`.

| Body | Drawing |
| --- | --- |
| `M4 12H20M12 4V20` | Two crossing strokes |
| `O10 10 7\|M15 15 21 21` | Search lens and handle |
| `R4 4 16 16 3` | Rectangle at (4, 4), width 16, height 16, corner radius 3 |
| `fP6 3 21 12 6 21` | Closed black polygon |
| `s1,369M2 12Q12 0 22 12` | Thin blue quadratic curve |
| `@32 20 f1858d0R1 1 30 18 9\|ffffO22 10 6` | Blue switch with a white knob |

An unprefixed shape has a black two-unit stroke with round caps and
joins and an empty interior. Use `f` to fill black or `f369` for
`#336699`. A fill alone has no stroke. Follow it with `s2` for a
two-unit round stroke or `b1` for a one-unit stroke with butt caps and
miter joins. Append a comma and a color to the stroke to replace black.
Colors use three or six lowercase hexadecimal digits.

`O` takes center x, center y and radius. The final radius on `R` is optional.
`P` takes at least three pairs and closes automatically. Paths start with
`M` and accept `L H V Q C Z` with SVG argument counts. Repeat a command by
supplying more arguments. Extra pairs after `M` draw straight lines. After
`Z`, start any new contour with `M`. To pack coordinates, put `!` just before
the first command of a shape and use exactly two decimal digits per value
throughout that shape, with no separators. Values above 99 require the
spaced form.

The frontend exposes the width, height and shape count. A single closed
straight contour or square-cornered rectangle also exposes the point count
and x and y arrays for up to 256 vertices. The solid builder separately
checks whether a contour can be extruded. A proof about the lowered
coordinates relies on the Python parser and lowering code.

## Interchange limits

Each side measures 1 to 4096 units. Geometry and control points must lie
on the canvas. A stroke may extend outside it. A drawing holds up to 64
shapes with up to 512 commands each. Input and output each allow up to
64 KiB of ASCII.

SVG import requires the SVG namespace, a viewBox starting at (0, 0)
and direct children drawn with the supported paths, lines, polylines,
polygons, circles or rectangles. Use explicit coordinates and `rx` for
equal corner radii. Root paint is inherited. Text, transforms, external
resources, CSS, declarations and unsupported attributes are rejected.
The exporter omits repeated commands and shared paint declarations.
It preserves the drawing while normalizing element and attribute spelling.

Run `python3 -B -m unittest discover -s tests -p forms_icon.py` to replay
the [original fixtures](icons). When `rsvg-convert` is installed, the test
also compares the original SVG with the packed round trip at 96 by 96
pixels. This checks one renderer and scale on a small icon corpus.
