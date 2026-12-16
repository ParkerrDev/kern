# Synthesize a 3D shape

Give Metal Lang a family of shapes, the dimensions it can change and a way to judge each design. You can start with a few numbers. No starting mesh is required.

| I want to | Start with | Measure |
| --- | --- | --- |
| Reduce induced drag at fixed lift | [Wing](../examples/synthesis/geometry/wing.kn) | A lifting-line calculation checked against the exported mesh |
| Enclose a load with less surface | [Body](../examples/synthesis/geometry/body.kn) | [A two-input Metal Lang function](../examples/synthesis/geometry/shell.kn) and a cargo clearance check |
| Hit an exact volume around an opening | [Frame](../examples/synthesis/geometry/frame.kn) and [mesh generator](../examples/synthesis/geometry/ring.kn) | [Absolute error](../examples/synthesis/geometry/target.kn) over all 121 designs |
| Use a simulator | Any of these, or your own generator | [An executable that reads the design](#connect-a-simulator) |

## Make a wing

Use the Linux x86-64 checkout with GNU Make, binutils, Clang, Python 3.10 or newer at `/usr/bin/python3` and uv for Z3. The tools record both compiler fingerprints. The geometry worker executes on the host. Each output path must be new.

```sh
make metallang metallang-cross solver
g=examples/synthesis/geometry
./metallang synth shape "$g/wing.kn" --seed 17 --budget 512 --brief \
  --confirm evaluation/geometry/verify_wing.py -o build/wing-study
```

The entire winning shape is this line.

```metallang
list wing { 12000 18000000 100 101 95 89 76 58 18 }
```

The first two numbers fix the span in millimetres and the area in square millimetres. The rest describe relative chord lengths from the center to one tip. Metal Lang mirrors the other half, scales the chords to preserve area and connects the sections into a closed triangle mesh. A change to a single number can reshape the whole wing.

Open `build/wing-study/winner.obj` in a 3D viewer. Import in **millimetres**. Regenerate the same mesh from the recipe or its index in the original search.

```sh
./metallang synth mesh build/wing-study/winner.kn -o build/replay.obj
./metallang synth mesh "$g/wing.kn" --id 812012917 -o build/indexed.obj
cmp build/wing-study/winner.obj build/replay.obj
cmp build/replay.obj build/indexed.obj
```

`--brief` prints only an accepted recipe, which keeps hundreds of trial rows out of the agent's context. The full report stays in `run.kn`. Without that flag, the command also prints the report. If no candidate passes, the command exits unsuccessfully without a winner. A failed tool call or a broken generator aborts the run.

## Define what can change

A `table vary` identifies the dimensions to search. This small brief considers nine combinations.

```metallang
list wing { 12000 18000000 100 90 50 }
table vary {
  at lo hi step
  3 80 100 10
  4 30 70 20
}
```

`at` is a zero-based position in the list or in the table flattened one row at a time. In this example the final two weights vary. The first weight stays at 100. The grid includes both endpoints and must contain the starting value. Up to 16 distinct dimensions can vary. Together they must have fewer than 2^62 combinations. The first row changes fastest, so an integer index identifies a design given its original brief.

- **Wing.** Use 2 to 17 positive chord weights at equal spacing along the half-span. Span and area are fixed. The wing is untwisted, with a straight quarter-chord line and symmetric 12% thick sections. Each section uses 48 samples with a [closed trailing edge](https://ntrs.nasa.gov/api/citations/19810023577/downloads/19810023577.pdf#page=34).
- **Body.** Use 2 to 33 rows of `x width floor roof`. Increasing `x` positions are fixed. Each section is a rounded rectangle defined by a fourth-power superellipse. For `list cargo { x0 x1 width bottom top }`, a box centered on the width axis must fit. The test checks the box against the triangle planes of each overlapping section interval. This conservative test can reject close fits.
- **Your geometry.** A `list params` can hold 1 to 128 integers for a pure Metal Lang generator. The generator defines the family of meshes the search can explore. Its vertex and face counts can depend on the parameters.

`winner.kn` contains just the design. Keep `input.kn` for search bounds and constraints. Keep `generator.kn` alongside a custom recipe. An index alone has no meaning outside its brief.

## Write the objective in Metal Lang

The [body example](../examples/synthesis/geometry/body.kn) is 4.4 m long and has to fit a 1.5 m × 1.4 m × 0.93 m cargo box. To avoid shrinking the body around the box, require at least 6 m³ of enclosed volume. Among feasible designs, minimize surface area.

```metallang
fn main(volume,skin) = if volume>=6000000000 { skin } else { -1 }
```

```sh
./metallang synth shape "$g/body.kn" --goal "$g/shell.kn" \
  --seed 17 --budget 512 --brief -o build/body-study
```

Use any nonempty subset of `volume` (mm³), `skin` (mm²), `length` (x), `width` (y) and `height` (z) as the inputs to `fn main`. Values are rounded to integer units. A negative result rejects the design. Smaller nonnegative scores win. This example measures a geometric property. It says nothing about vehicle drag, material stress or crash performance.

## Build a different kind of object

The frame has a square through-hole, which the solid body sections cannot express. Its [Metal Lang generator](../examples/synthesis/geometry/ring.kn) defines four pure functions over `params`.

| Function | Return |
| --- | --- |
| `vertices()` | Number of distinct vertices, 4 to 4,096 |
| `faces()` | Number of triangles, 4 to 8,192 |
| `vertex(i,k)` | Coordinate 0, 1 or 2 of vertex i in integer mm, within ±100,000 |
| `corner(i,k)` | Zero-based vertex index at corner 0, 1 or 2 of triangle i |

```sh
./metallang synth shape "$g/frame.kn" --generator "$g/ring.kn" --goal "$g/target.kn" \
  --method enumerate --budget 121 --brief -o build/frame-study
./metallang synth mesh build/frame-study/winner.kn --generator build/frame-study/generator.kn \
  -o build/frame.obj
cmp build/frame-study/winner.obj build/frame.obj
```

The result `list params { 50 20 }` gives a 100 mm × 100 mm frame, 20 mm thick with a 60 mm square hole. Its volume is `(100² - 60²) × 20 = 128000 mm³`. Every choice in the grid was checked.

The generator is checked as pure Metal Lang before a fixed adapter extracts the triangles. Generate valid geometry throughout the parameter range. Use the objective to reject valid shapes that are unfit for the job. The mesh audit checks nondegenerate triangles, closed edges, consistent orientation, connected vertex fans, a single component and positive signed volume. It does **not** rule out self-intersections or certify that a design can be manufactured.

## Connect a simulator

Use `--judge` instead of `--goal` to run a trusted executable for each distinct eligible candidate. Use `--confirm` to let a separate test veto the proposed winner without supplying feedback to the search. The [example adapter](../evaluation/geometry/verify_wing.py) can serve in either role for the 12 m wing.

```sh
./metallang synth shape "$g/wing.kn" --budget 8 --seed 17 --brief \
  --judge evaluation/geometry/verify_wing.py -o build/wing-adapter
```

1. The executable receives two absolute paths, `model.obj` and `model.kn`, in that order. It runs in a temporary directory as your user. It is **not sandboxed**. Specify the tool yourself and use trusted inputs.
2. Read the mesh in mm. Convert to the simulator's units. Hold the operating conditions and scoring rule fixed. Send diagnostics to stderr and write three space-separated unsigned integers to stdout, up to 128 bytes total.
3. For example, `1 14330701 18000000` means feasible, primary cost 14330701, secondary cost 18000000. Use `0 0 0` for an infeasible design. Both costs must fit a signed 64-bit integer. The confirmation veto uses only the first field. Set it to zero if the result fails your acceptance criteria.
4. Return exit code zero for a valid evaluation. A crash, malformed reply or timeout aborts the run. `--timeout` sets a per-call limit in seconds from 1 to 300, default 15. Freeze random seeds and choose stable integer precision. The winning score must repeat exactly. Keep solver versions and configuration with your experiment. The receipt hashes the executable file, not its transitive dependencies.

For an aircraft experiment, start with a required lift and a mass budget. Test the same flight conditions for every design, reject violations, then rank feasible designs by a mission metric. Reserve other speeds and load cases for confirmation. For a vehicle, keep the cargo box and ground clearance fixed, and use a flow solver at several yaw angles. These are possible integrations. This checkout ships a wing model and a geometry example for the body, with no full-aircraft simulator or vehicle flow solver.

## Read the evidence

[The optimizer](shape.kn) runs as a native Metal Lang task. It keeps up to 16 distinct feasible designs, combines parameters, makes local edits and samples fresh points. [The host](shape.py) coordinates evaluation, caches repeated indices and independently checks the final ranking. [The mesh builder](loft.py) and [wing model](aero.py) are Python. Candidate selection needs no model calls.

- `--method genetic` and `--method random` start at the supplied reference. `--method enumerate` starts at index zero and stops at the end of the grid or the proposal budget. Defaults are genetic search, seed 1 and 256 proposals. The budget ranges from 1 to 4,096. Duplicate proposals count against it.
- In `run.kn`, `geometry` reports the domain size, visits, unique evaluations, feasible count and proposed design. Read `trials` and its numbered continuation tables in order. `best` is the best index so far. `cached` identifies duplicates. Costs of rejected designs are excluded from ranking.
- The winner minimizes primary cost and breaks ties by secondary cost, keeping the earliest exact tie. `frontier` retains all visited nondominated feasible designs, including ties. A minimum over the whole grid requires complete coverage. A sampled win gives no guarantee about unvisited alternatives.
- The winning mesh must pass the audit, regenerate byte for byte and repeat its score. `verdict.accepted` is the publication gate. A proposed index can still fail the final check.

### What the wing score means

The default wing evaluator solves the symmetric lifting-line equations at lift coefficient 0.6 with 16 odd Fourier modes. It uses linearly interpolated chords and a section lift slope of 2π per radian. The aspect ratio must be 4 through 30. The cost is the induced drag coefficient multiplied by 10⁹ and rounded. See [NASA Glenn on induced drag](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/induced-drag-coefficient/) and the [Fourier formulation of lifting-line theory](https://charles-oneill.com/aem313/Lesson16-PrandtlLiftingLine.pdf).

The search uses the planform directly. It rechecks the reference and selected designs with 64 modes and rejects a regression. The study also uses a separate 95-mode full-span implementation that reconstructs the chords from the exported OBJ. Both calculations use the same physical assumptions. Agreement checks the implementation and discretization. It does not validate real flight performance, profile drag, stall, structural strength or stability.

### Measured study

The [results](../evaluation/geometry/results.kn) cover **10,361 proposals**. We compared five paired seeds (17, 29, 41, 53, 65), each with 512 proposals per method per task, and enumerated all 121 frames. Repeated proposals used cached scores. The table shows medians of the five final scores for each search. Lower is better.

| Metric | Starting shape | Random | Genetic | Genetic gain over random medians |
| --- | ---: | ---: | ---: | ---: |
| Wing induced drag coefficient, OBJ check | 0.015292405 | 0.014348164 | 0.014330488 | 0.12% |
| Body skin area, m² | 22.880386 | 20.973665 | 20.511165 | 2.21% |

Genetic search won all five pairs on each problem. Random search captured much of the gain, especially for the wing. These are two chosen tasks with small seed counts. The wing grid has 8,794,978,101 combinations and the body grid has 813,774,089,700. Neither was exhausted. Host monitoring flagged CPU throttling, so this study makes no runtime or energy claims.

For seed 17 the independent wing result was 0.014330701, a 6.29% reduction from the rectangular wing. The body used 20.458397 m² of surface, a 10.59% reduction, and enclosed 6.012979001 m³. Every selected mesh in the study regenerated identically from its recipe and from its original search index.

| Complete files in the first run | Input brief | Winning recipe | Recipe with any custom generator | Expanded OBJ |
| --- | ---: | ---: | ---: | ---: |
| Wing | 111 | 25 | 25 | 21,315 |
| Body | 352 | 104 | 104 | 13,010 |
| Frame | 512 | 8 | 427 | 528 |

Counts use `o200k_base` with `tiktoken 0.14.0`. The brief includes comments, ranges and any user-supplied Metal Lang goal and generator. The frame's 8-token recipe needs its 419-token generator. The OBJ writes explicit triangles with six decimal places per coordinate. These numbers compare editable descriptions and expanded text. They exclude the shared tools, verifier, run logs, binary mesh compression and any agent work.

In the results table, `task` 0, 1 and 2 mean wing, body and frame. `method` 0, 1 and 2 mean enumeration, genetic and random. `fine` and `external` report the additional checks for wings and repeat the primary cost otherwise. The run hashes follow sorted relative paths.

```sh
uv pip install --python .venv/bin/python tiktoken==0.14.0
python3 -B -m unittest tests.shape
python3 -B -m evaluation.observe run -o build/study.host.json -- \
  python3 -B -m evaluation.geometry.run -o build/study
python3 -B -m evaluation.geometry.view build/study -o build/geometry.html
```

Open the generated HTML offline. Drag the model to rotate it. Drag across the graph to inspect the best design found by that proposal. The frame starts with its supplied reference at step zero and enumerates from index zero at step one. Private host observations and process traces should stay local.

## Where to take it next

| Extension | A useful experiment |
| --- | --- |
| Shape and topology | Let a generator choose ribs, holes or cell counts. Reject disconnected or self-intersecting geometry before scoring it. |
| Different simulation costs | Screen with a cheap model. Rebuild several frontier designs by ID, run an expensive solver, then check whether their order holds. Track solver calls and total cost. |
| Robust designs | Score the worst performance over a fixed set of speeds, manufacturing tolerances or loading conditions. Reserve unseen cases for the final decision. |
| Inverse design | Render candidate silhouettes from several cameras. Minimize error against reference outlines while enforcing a fixed volume or mounting points. |
| Smarter search | Tune mutation rates or fit a surrogate on earlier runs. Freeze the policy, test it on unseen briefs against equal-budget controls and count the cost of training. |
| Smaller descriptions | Reuse a generator across parts. Charge its full definition once and measure the extra tokens per new part, including failed attempts. |

A practical next milestone is a blind comparison of several finalists under new operating conditions. That tests whether a better optimizer found a better shape or learned a weakness in its evaluator.
