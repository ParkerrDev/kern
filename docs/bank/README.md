# The pig passed every test

Both of them. The examples were [2 and 5](initial.kn), so the first candidate could return its input. The [rule](spec.kn) asks for the absolute value between −1,000,000 and 1,000,000 inclusive, and zero outside that range.

| Round | Candidate inside the range | Example count | Prover result |
| --- | --- | ---: | --- |
| [0](round0.kn) | x | 2 | For −1 it got −1 and needed 1 |
| [1](round1.kn) | max(x, −x) | 3 | Proved |

The search turned the counterexample into the third example. It tried 16 candidates per round. See the [run record](run.kn) for the actual inputs, outputs and verdict.

## Run the answer

The [short version of the repaired function](../../examples/abs.mlang) and [its rule](../../examples/abs.spec.mlang) use the new `.mlang` extension. The recorded search files keep their original names.

```sh
./metallang check examples/abs.mlang --spec examples/abs.spec.mlang
./metallang build examples/abs.mlang -o build/abs
./build/abs -1
```

## Reproduce the search

From the repository root after building Metal Lang, run the following command with a fresh output directory.

```sh
./metallang synth refine examples/synthesis/design/abs.kn \
  --spec examples/synthesis/design/abs.spec.kn \
  --policy examples/synthesis/design/tuned.kn \
  --budget 64 -o /tmp/pig-proof
```

## From code to ceramic

The homepage runs the two saved functions in WebAssembly. Feed the bank −1 and the first function returns −1. [The motion function](scatter.kn) turns that negative answer into the displacement that breaks the bank. Choose **Fix the pig** to run the repaired function with the same input. The bank comes back together and the coin shows the result, +1. The browser replays a search and proof that ran ahead of time.

[The shape](pig.mlang) is a signed field. A sample inside the pig returns a negative number. Sampling the WebAssembly function on a 211 × 211 × 211 grid gave the surface for the body, legs, ears, snout and slot. Marching cubes extracted the mesh. A separate Blender Cycles scene adds the jewelry, eyes, tail, metal pieces, coins and splash. The homepage and film use the same mesh and black titanium finish. The proof applies to the specified function.

## Reproduce the wing search

The [film](https://parkerrdev.github.io/metal-lang/bank/#t=112) uses a 12 m span and 18 m² area. The [input](wing-search.mlang) fixes the root weight and varies six other chord weights. The search keeps the area constant while changing the taper. Run this from a built checkout with a fresh output directory.

```sh
make kern kern-cross
./metallang synth shape docs/bank/wing-search.mlang --seed 17 --budget 512 --brief \
  --confirm evaluation/geometry/verify_wing.py -o /tmp/metallang-wing
cmp /tmp/metallang-wing/winner.obj docs/bank/wing.obj
python3 evaluation/geometry/verify_wing.py docs/bank/rectangle.obj
python3 evaluation/geometry/verify_wing.py docs/bank/wing.obj
```

The [trace](wing-run.mlang) records 512 proposals and 474 distinct shapes. The [winning weights](wing.mlang) produced [this mesh](wing.obj). The animated line follows the search score. The last two numbers use a separate full-span calculation on the exported meshes. Its three outputs are acceptance, induced drag coefficient times a billion, and area in square millimeters.

At a lift coefficient of 0.6, the [rectangle](rectangle.obj) scored 15,292,405 and the winning wing scored 14,330,701. That gives a 6.29% reduction in modeled induced drag for this search. The [model](../../synthesis/geometry.md) omits other sources of drag. This was a simulation.

## Check the benchmark inputs

The film uses the [recorded results at the time of editing](https://github.com/ParkerrDev/metal-lang/tree/c52dbd725488abeed0644326c9c4d7228fe3299f/docs). Some tables use the earlier names Kern for Metal Lang and Zero for ZeroLang. Compare the [distance program](pairdist.mlang) with the [measurement method](../../evaluation/distance/README.md) and the [individual timings](../../bench/distance-field.json). Run the two examples from the repository root.

```sh
./metallang check docs/bank/cart.mlang
./metallang check docs/bank/pairdist.mlang --io
./metallang build docs/bank/pairdist.mlang --io -o build/pairdist
./build/pairdist kitten sitting
```

The distance program prints 3. Its rules check the direction choice and pair slots. The benchmark separately checks the entire output against a reference implementation.

The 20 programs timed on 88 words, the 24 entries measured in source tokens and the 11 programs in the language index are separate groups.
