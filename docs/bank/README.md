# The pig passed every test

Both of them. The examples were [2 and 5](initial.kn), so the first candidate could return its input. The [rule](spec.kn) asks for the absolute value between −1,000,000 and 1,000,000 inclusive, and zero outside that range.

| Round | Candidate inside the range | Example count | Prover result |
| --- | --- | ---: | --- |
| [0](round0.kn) | x | 2 | For −1 it got −1 and needed 1 |
| [1](round1.kn) | max(x, −x) | 3 | Proved |

The search turned the counterexample into the third example. It tried 16 candidates per round. See the [run record](run.kn) for the actual inputs, outputs and verdict.

## Run the answer

The [short version of the repaired function](../../examples/abs.pig) and [its rule](../../examples/abs.spec.pig) use the new `.pig` extension. The recorded search files keep their original names.

```sh
./slop check examples/abs.pig --spec examples/abs.spec.pig
./slop build examples/abs.pig -o build/abs
./build/abs -1
```

## Reproduce the search

From the repository root after building SlopLang, run the following command with a fresh output directory.

```sh
./slop synth refine examples/synthesis/design/abs.kn \
  --spec examples/synthesis/design/abs.spec.kn \
  --policy examples/synthesis/design/tuned.kn \
  --budget 64 -o /tmp/pig-proof
```

## From code to ceramic

The homepage executes the two saved candidates in WebAssembly. [The motion function](scatter.kn) takes their result and returns displacement. A negative answer starts the explosion. The second answer leaves the ceramic intact. The browser plays the corresponding frames. The search and proof ran ahead of time.

[The shape](pig.kn) is a signed field. A sample inside the pig returns a negative number. Sampling the WebAssembly function on a 211 × 211 × 211 grid gave the surface for the body, legs, ears, snout and slot. Marching cubes extracted the mesh. The film adds the jewelry, eyes, tail, ceramic pieces, coins and splash in a separate 3D scene rendered with Blender Cycles. The proof applies to the specified function.
