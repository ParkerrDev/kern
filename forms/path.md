# Drawing paths

A path describes a sequence of points in a simulated drawing. This profile is
for offline comparison only. It has no machine interface, calibration, travel
checks or physical safety model.

```metallang
path square {600 0 0,12 0,12 12,0 12,0 0}
```

Each point uses absolute whole millimetres from a starting position of
(0, 0, 0). The first number gives the feed in millimetres per minute.
Commas separate points. Write `x y` to keep the current height, or
`x y z` to change it. The order and number of points matter, including
repeated positions.

* A plain point draws a line. Prefix a point with `!` to reposition instead.
* Put `@300 ` before a point to change the feed for that point and subsequent
  ones. For instance, `600 !2 3,8 3,@300 !8 4,2 4` draws two parallel lines.
  A reposition retains the feed setting for the next line.
* Pack consecutive points that share the same feed and motion mode with
  `:` for XY or `^` for XYZ. Each coordinate occupies exactly two digits,
  from 00 to 99. For instance, `600 :00001200121200120000` is the same
  square. A leading `!` applies to the whole packed group.

The compiler accepts 1 to 256 moves. The Python reader accepts up to
4,096 for conversion. With `path trace { follow outline 600 }`, the initial
move positions at the first vertex and the last returns to it. A native
trace has room for 255 outline points plus the return move. A query can
read the columns `x y z feed mode`.

Coordinates range from -1,000,000 to
1,000,000, and feeds from 1 to 1,000,000. Inputs use at most 256 KiB of ASCII.
Outside packed groups, write signed decimal integers without leading zeros.
The limits apply to this representation alone.

## Comparing the same motion

[The reference frontend](path.py) expands each point into an immutable
`Move(x, y, z, feed, mode)`. Use `encode(data, packed=False)` for readable
coordinates. The default encoder packs eligible runs. The packed form
is a deterministic abbreviation with no tokenization dependency.

`gcode(data)` emits the drawing subset of
[LinuxCNC motion and mode words](https://linuxcnc.org/docs/stable/html/gcode/g-code.html).
The first line sets millimetres, absolute positions and units per minute
with `G21 G90 G94`. Following lines use `G0` for positioning, `G1` for
drawing, `F` for feed and `X`, `Y`, `Z` for coordinates. Each block must
supply an axis. The first block also supplies the mode and feed. Unchanged
axes and modal words can be omitted. Repeated positions still get one axis
so they survive conversion.

`from_gcode(text)` accepts this restricted profile. It requires the header
in that order and rejects unsupported words, relative moves, arcs, fractions,
duplicate words, comments and nonpositive feeds. Equality means that **all**
recorded values agree at every step. It says nothing about timing, physical
motion or compatibility with any particular controller.

Run `python3 -B -m unittest discover -s tests -p forms_path.py` from the
repository root. [Tests](../tests/forms_path.py) cover the
[example traces](paths), 150 seeded mixed traces, a separate interpreter of
the emitted words, invalid inputs and both coordinate and length limits.
