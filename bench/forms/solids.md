# What 64 editable solids cost

Moving a shared offset out of the profile cut Metal Lang's total from 6,012
to 4,734 tokens on `o200k_base` (21.3%). Compact JSON benefited from
the same placement rule. It took 4,781 tokens for the same constructions.
The 47-token gap is small. Metal Lang used fewer tokens in 34 cases and tied
in 30. The JSON inputs used 55 fewer bytes.

| Across 64 solids | Bytes | o200k_base | cl100k_base | p50k_base |
| --- | ---: | ---: | ---: | ---: |
| Metal Lang before factoring | 12,042 | 6,012 | 6,012 | 4,769 |
| JSON before factoring | 11,987 | 6,039 | 6,039 | 6,095 |
| Metal Lang construction | 7,342 | 4,734 | 4,734 | 2,811 |
| JSON construction | 7,287 | 4,781 | 4,781 | 4,770 |
| OBJ triangles | 68,050 | 45,217 | 45,217 | 32,327 |
| JSON triangles | 57,906 | 35,153 | 35,153 | 35,419 |
| Generated Lean certificates | 93,482 | 44,143 | 43,823 | 48,789 |

[Download the 448 records](../../docs/solid-mesh.csv) or inspect the
[inputs and checks](../solid_mesh.py). Each row includes a SHA-256 digest
of exactly the text counted. The three stages have different purposes.

## Editable construction

A profile can use small local coordinates and store its position once.
Here are the same editable dimensions, position and tilt in each format.

```text
prism 7 0 2 3 0 6 4 2 5 at -902314 815027 -5 tilt 3 -6
["prism",7,0,2,3,0,6,4,2,5,[-902314,815027,-5,3,-6]]
```

The Metal Lang encoder compares the byte length of the absolute profile with
one based at its minimum x and minimum y. It keeps the original on ties.
The JSON control uses the same primitive name and numeric arguments with
no spaces. Its optional final array holds tilt (two numbers), position
(three) or both (five). Both readers know the grammar and receive just
the body. A separate decoder rebuilds the profile from JSON. Both
representations use Metal Lang's reference solid builder to normalize it.

The sample contains ten [public examples](../../forms/solids), six
boundary cases and 48 generated profiles with large translations
(seed 74391). Factoring helped 49 and left 15 unchanged in both formats.
This sample favors repeated offsets. It gives no estimate of savings
on arbitrary models or the cost of an agent's edits and retries.

## Final mesh

The [Metal Lang task](../../examples/mesh.kn) prints one-based OBJ triangles.
For every changed construction the driver builds both spellings. It
requires identical output on x86-64 Linux and ARM64 Linux under QEMU.
The JSON control stores two flat arrays, vertex coordinates and zero-based
triangle indices. Both preserve every vertex, triangle and winding.
The [reader](../../forms/mesh.py) measures both decoded meshes independently
of the compiler. JSON used fewer tokens than OBJ on all 64 meshes for
`o200k_base` and `cl100k_base`. OBJ won 60 of 64 on `p50k_base`.

## Generated proof

The driver verifies [one Lean certificate](../../docs/proofs/Panel.lean)
per mesh against fresh builds of [Geometry](../../proofs/Geometry.lean)
and [Triangulation](../../proofs/Triangulation.lean). Lean derives the
ring and cut sequence from the exported arrays and replays the first
available ear at each step. This removes the duplicate ring and cuts,
the list of diagonals and the permutation masks. The writer also omits
spaces between numbers.

At revision `b6f9ab5` the 64 generated proofs used 86,203 tokens on
`o200k_base`. The current files use 44,143, a 48.8% reduction. Every
certificate shrank on all three tokenizers. All 384 construction and
mesh rows, including their hashes, stayed identical. The 508-triangle
case fell from 11,260 to 5,132 tokens. Replaying the extra geometry
checks adds computation.

The count includes the complete generated Lean files, including the
decoded arrays. It excludes the shared proof library, compiler and
exporter. Local proof checking does not require sending those files to
a model. The table measures serialized text, with no timing, task score
or claim about other CAD systems.

## Reproduce

Use x86-64 Linux with the project's Lean toolchain, Python, uv and
`qemu-aarch64-static`. Run from the repository root.

```sh
make cross
uv run --no-project --with tiktoken==0.14.0 python -B -m bench.solid_mesh --check
```

The driver counts each UTF-8 string separately without a final newline,
Markdown fence or filename. Omit `--check` to regenerate the CSV after
all checks succeed.
