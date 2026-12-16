# Two tests missed a negative input

The first program passed both tests. The examples were [2 and 5](initial.kn), so the first candidate could return its input. The [rule](spec.kn) asks for the absolute value between −1,000,000 and 1,000,000 inclusive, and zero outside that range.

| Round | Candidate inside the range | Example count | Prover result |
| --- | --- | ---: | --- |
| [0](round0.kn) | x | 2 | For −1 it got −1 and needed 1 |
| [1](round1.kn) | max(x, −x) | 3 | Proved |

The search turned the counterexample into the third example. It tried 16 candidates per round. See the [run record](run.kn) for the actual inputs, outputs and verdict.

## Run the answer

The [short version of the repaired function](../../examples/abs.metl) and [its rule](../../examples/abs.spec.metl) use the new `.metl` extension. The recorded search files keep their original names.

```sh
./metal check examples/abs.metl --spec examples/abs.spec.metl
./metal build examples/abs.metl -o build/abs
./build/abs -1
```

## Reproduce the search

From the repository root after building Metal, run the following command with a fresh output directory.

```sh
./metal synth refine examples/synthesis/design/abs.kn \
  --spec examples/synthesis/design/abs.spec.kn \
  --policy examples/synthesis/design/tuned.kn \
  --budget 64 -o /tmp/metal-proof
```

## Try the counterexample

The [live example](https://parkerrdev.github.io/metal-lang/#bank) executes both saved candidates in WebAssembly. Run the first one with −1, then run the repair on the same input. The search and proof ran ahead of time.

## Reproduce the wing search

The [film](https://parkerrdev.github.io/metal-lang/bank/#t=112) uses a 12 m span and 18 m² area. The [input](wing-search.metl) fixes the root weight and varies six other chord weights. The search keeps the area constant while changing the taper. Run this from a built checkout with a fresh output directory.

```sh
make kern kern-cross
./metal synth shape docs/bank/wing-search.metl --seed 17 --budget 512 --brief \
  --confirm evaluation/geometry/verify_wing.py -o /tmp/metallang-wing
cmp /tmp/metallang-wing/winner.obj docs/bank/wing.obj
python3 evaluation/geometry/verify_wing.py docs/bank/rectangle.obj
python3 evaluation/geometry/verify_wing.py docs/bank/wing.obj
```

The [trace](wing-run.metl) records 512 proposals and 474 distinct shapes. The [winning weights](wing.metl) produced [this mesh](wing.obj). The animated line follows the search score. The last two numbers use a separate full-span calculation on the exported meshes. Its three outputs are acceptance, induced drag coefficient times a billion, and area in square millimeters.

At a lift coefficient of 0.6, the [rectangle](rectangle.obj) scored 15,292,405 and the winning wing scored 14,330,701. That gives a 6.29% reduction in modeled induced drag for this search. The [model](../../synthesis/geometry.md) omits other sources of drag. This was a simulation.

## Check the benchmark inputs

The film uses the Overdrive score. At 0:54, the [December 15 Language Index](https://metal-lang.org/leaderboard?run=dec15) shows the optimized Metal program with balanced weights. The host recorded CPU pressure and throttling. The other benchmarks use the [recorded results at the time of editing](https://github.com/ParkerrDev/metal-lang/tree/c52dbd725488abeed0644326c9c4d7228fe3299f/docs). Some tables use the earlier names Kern for Metal and Zero for ZeroLang. Compare the [distance program](pairdist.metl) with the [measurement method](../../evaluation/distance/README.md) and the [individual timings](../../bench/distance-field.json). Run the two examples from the repository root.

```sh
./metal check docs/bank/cart.metl
./metal check docs/bank/pairdist.metl --io
./metal build docs/bank/pairdist.metl --io -o build/pairdist
./build/pairdist kitten sitting
```

The distance program prints 3. Its rules check the direction choice and pair slots. The benchmark separately checks the entire output against a reference implementation.

In the film, the [20 programs](../levenshtein-film.csv) timed on 88 words, the 24 entries measured in source tokens and the 11 programs in the language index are separate groups.
