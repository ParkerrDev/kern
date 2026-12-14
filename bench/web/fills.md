# Reusing the last pixel of a constant row span

**A two-vector loop gave a lower median than the original relaxed SIMD build in nine of twelve cases, tied in one and lost in two.** On the 1,027 × 373 frame, each row has three pixels beyond the computed prefix. The original renderer called the scalar function for all three. Writing the known color instead reduced median frame time by 13.0% in Node, 15.1% in Chromium, 13.2% in Firefox and 6.3% in WebKit.

On the [panorama from the six-language study](six.md), the same change reduced Firefox's median by 10.0% and tied in WebKit. Node's median fell by 4.9%, but an identical copy of the original was nearly as fast as the new loop. At width 1,535 the two-vector version took 0.7% longer in Chromium and 3.1% longer in Firefox. It won only one of the fourteen paired Firefox blocks at that size.

## Alternatives

The [probe](fills.py) starts with the relaxed SDK module at `902f5e6` and rewrites only the constant suffixes of the direct and cached loops. The frame bounds check, guarded narrowing, prefix calculation, column cache and variable tails stay in place. Every version calls the same scalar function for any tail whose color is still unknown.

- **Prior** and **Copy** instantiate the original bytes twice.
- **Shuffle** uses Zig's byte shuffle to repeat the upper word. In optimized x86-64 V8 code this changed `vpextrd`, `vmovd` and `vpshufd` to one `vpshufd`, but cost 30 Wasm bytes across both paths. Its panorama result varied by engine.
- **Skip** avoids a redundant final store when the first loop filled the entire suffix. It keeps scalar calls for one to three remaining pixels beyond the prefix.
- **Edges** keeps the original four-vector loop. Up to three remaining pixels use single-word stores. Longer remainders use the existing overlapping final vector. Exact groups skip that final store.
- **One**, **Two** and **Four** store that many vectors per iteration, then write the remaining words individually with `v128.store32_lane`. One saved the most Wasm bytes but took 21.2% longer than Prior on the WebKit panorama.
- **Direct** combines Four with Shuffle. **Split** adds a separate one-vector loop after Four before the final individual words.

Two reduced the module from 2,643 to 2,583 bytes. Separate Node v26.14.0 captures showed V8 baseline code growing from 6,552 to 6,576 bytes and optimized code shrinking from 9,192 to 8,880. The earlier [loop-bound experiment](loop-bounds.md) varied the unrolling of a different renderer and retained its overlapping tail.

## Median milliseconds per frame

Each size ran in two orders with three warmups and seven retained blocks per order. The second schedule reverses both module construction and the seeded execution order, so this experiment cannot separate those effects. The [driver](pixels.js) changes the inputs each block, checks the final frame against a reference and checks unused output space. Timing excludes display, compilation and verification.

- [Edge](history/fills/edge.json) is 1,027 × 373 with 240 calls per block.
- [Odd](history/fills/odd.json) is 1,535 × 250 with 240 calls per block.
- [Panorama](history/fills/panorama.json) is 48,000 × 8 with 480 calls per block.

| Frame | Engine | Prior | Shuffle | Skip | Edges | One | Two | Four | Direct | Split | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| edge | node | 0.081381 | 0.081230 | 0.087584 | 0.074523 | 0.071192 | 0.070816 | 0.074331 | 0.078887 | 0.071817 | 0.078804 |
| edge | chromium | 0.084375 | 0.081250 | 0.083958 | 0.072292 | 0.071875 | 0.071667 | 0.071250 | 0.071250 | 0.072500 | 0.080417 |
| edge | firefox | 0.079167 | 0.083333 | 0.083333 | 0.070833 | 0.070833 | 0.068750 | 0.070833 | 0.070833 | 0.075000 | 0.081250 |
| edge | webkit | 0.133333 | 0.131250 | 0.125000 | 0.125000 | 0.131250 | 0.125000 | 0.125000 | 0.125000 | 0.129167 | 0.129167 |
| odd | node | 0.064775 | 0.062292 | 0.066566 | 0.061167 | 0.060870 | 0.063146 | 0.061897 | 0.062409 | 0.061996 | 0.060842 |
| odd | chromium | 0.058750 | 0.058750 | 0.060000 | 0.059167 | 0.058333 | 0.059167 | 0.059375 | 0.059167 | 0.058958 | 0.058125 |
| odd | firefox | 0.066667 | 0.066667 | 0.062500 | 0.066667 | 0.072917 | 0.068750 | 0.068750 | 0.066667 | 0.070833 | 0.064583 |
| odd | webkit | 0.106250 | 0.102083 | 0.106250 | 0.102083 | 0.108333 | 0.100000 | 0.100000 | 0.097917 | 0.100000 | 0.104167 |
| panorama | node | 0.051375 | 0.049437 | 0.052166 | 0.050710 | 0.050323 | 0.048836 | 0.049113 | 0.053191 | 0.050146 | 0.048992 |
| panorama | chromium | 0.053437 | 0.052917 | 0.054271 | 0.053854 | 0.053854 | 0.052604 | 0.056042 | 0.058646 | 0.054167 | 0.053333 |
| panorama | firefox | 0.052083 | 0.054167 | 0.050000 | 0.052083 | 0.056250 | 0.046875 | 0.054167 | 0.054167 | 0.055208 | 0.052083 |
| panorama | webkit | 0.054167 | 0.052083 | 0.051042 | 0.053125 | 0.065625 | 0.054167 | 0.054167 | 0.054167 | 0.054167 | 0.055208 |

## Paired blocks

Each column counts faster, equal and slower blocks against Prior.

| Frame | Engine | Shuffle | Skip | Edges | One | Two | Four | Direct | Split | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| edge | node | 5/0/9 | 7/0/7 | 13/0/1 | 14/0/0 | 13/0/1 | 13/0/1 | 12/0/2 | 13/0/1 | 6/0/8 |
| edge | chromium | 9/0/5 | 7/1/6 | 14/0/0 | 14/0/0 | 13/0/1 | 14/0/0 | 14/0/0 | 14/0/0 | 7/1/6 |
| edge | firefox | 3/3/8 | 5/1/8 | 11/3/0 | 11/1/2 | 13/0/1 | 10/2/2 | 11/0/3 | 8/5/1 | 5/2/7 |
| edge | webkit | 4/5/5 | 9/4/1 | 10/1/3 | 7/0/7 | 10/1/3 | 7/2/5 | 9/2/3 | 8/2/4 | 9/2/3 |
| odd | node | 7/0/7 | 5/0/9 | 8/0/6 | 7/0/7 | 5/0/9 | 5/0/9 | 4/0/10 | 6/0/8 | 7/0/7 |
| odd | chromium | 3/1/10 | 5/0/9 | 6/1/7 | 6/2/6 | 5/1/8 | 4/0/10 | 4/0/10 | 5/1/8 | 6/1/7 |
| odd | firefox | 4/8/2 | 6/7/1 | 5/6/3 | 1/2/11 | 1/6/7 | 2/5/7 | 4/4/6 | 4/4/6 | 6/4/4 |
| odd | webkit | 6/2/6 | 5/1/8 | 5/1/8 | 5/0/9 | 7/0/7 | 7/1/6 | 6/3/5 | 6/2/6 | 6/1/7 |
| panorama | node | 7/0/7 | 4/0/10 | 8/0/6 | 8/0/6 | 9/0/5 | 7/0/7 | 5/0/9 | 6/0/8 | 7/0/7 |
| panorama | chromium | 6/1/7 | 6/0/8 | 7/0/7 | 6/0/8 | 8/0/6 | 8/0/6 | 6/1/7 | 6/2/6 | 6/0/8 |
| panorama | firefox | 6/3/5 | 7/2/5 | 5/4/5 | 1/1/12 | 12/1/1 | 3/5/6 | 3/3/8 | 5/0/9 | 6/4/4 |
| panorama | webkit | 7/3/4 | 10/1/3 | 8/2/4 | 1/0/13 | 6/1/7 | 7/0/7 | 7/3/4 | 7/3/4 | 5/4/5 |

These measurements selected candidates for further testing. They cover one shader on CPU 27 of one Linux x86-64 machine, in Node v26.14.0, Chromium 159.0.8154.58, Firefox 162.0 and WebKit 27.2. All runs recorded CPU and I/O pressure and CPU throttling. Edge and Panorama also recorded GPU throttling. No trial has independent acceptance. This probe does not time portable SIMD or other languages.

## Reproduce

Use the [web toolchain](README.md#reproduce) and WABT 1.0.42. Choose an available CPU and a fresh directory for another trial. Host logs stay in that directory. The first report checks the published results. The last checks the new samples.

```sh
mkdir -p build
git show 902f5e6:docs/downloads/slop-web.zip > build/fill-reference.zip
python3 bench/web/fills_report.py
PYTHONPATH=bench/web python3 - <<'PY'
from fills import HERE, NAMES
from halfwords_codegen import baseline
from footprint import instructions
for name in NAMES[:-1]:
    path = HERE / (name+".wasm")
    print(name, path.stat().st_size, baseline(path,3), instructions(path,3,True))
PY
python3 bench/web/fills.py --cpu 27 --output build/fills-run
python3 bench/web/fills_report.py --input build/fills-run
```
