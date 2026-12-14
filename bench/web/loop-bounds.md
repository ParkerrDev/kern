# Renderer loop bounds at 8ada99d

The 2,400 × 160 case was the only higher median against a peer in the [four-vector study](README.md#four-vector-results). One WebKit compile loaded a scalar bound from the stack once per 16 pixels. This [probe](bound_probe.py) changes the loop condition separately from the arithmetic and the fill. It compares variants of Kern alone.

- Base and Copy instantiate the [original module](history/8ada99d/ripples-simd.wat) independently. Assembling it must reproduce SHA-256 `957a8d1d5e59dae4ada13e9bc45f8e29609e5776abac5c7c2f8a747bab948b3b`.
- Limit computes the last valid 64-byte start once per frame. The checked cache path requires at least eight rows of four pixels, so the end address is at least 128. The old stride local is free after the single cache has been allocated.
- Count starts each row at the number of complete 16-pixel steps and decrements it once per iteration. Both versions leave the remainder loop in place.
- Q15 starts from Limit and substitutes a rounded fixed-point multiply for the nine-bit right shift. Subtracting 256 in each field cancels the rounding increment. Wraparound changes only bits above the mask. The [checker](check_bound_probe.py) verifies all 65,536 halfword inputs.
- Fill, Eight and Sixteen start from Limit. They test the repeated-color loop at the bottom after an initial guard and store four, eight or sixteen vectors before each branch. The final partial block still uses the earlier tail.

## Median milliseconds per frame

Each cell pools seven retained blocks from each order, with three warmups per order. The [wide frame](bound-probe-wide.json) and [960 × 400 scene](bound-probe-scene.json) use 360 frames per block. The [48,000 × 8 panorama](bound-probe-panorama.json) uses 600. The [driver](pixels.js) checks the final frame and all unused space outside each timed block. Presentation is excluded.

| Frame | Runtime | Base | Limit | Count | Q15 | Fill | Eight | Sixteen | Copy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| wide | node | 0.06825 | 0.06943 | 0.06868 | 0.09107 | 0.06876 | 0.07191 | 0.06927 | 0.07063 |
| wide | chromium | 0.06875 | 0.06889 | 0.06778 | 0.09125 | 0.06889 | 0.06917 | 0.06833 | 0.06778 |
| wide | firefox | 0.07361 | 0.06944 | 0.07222 | 0.08333 | 0.06944 | 0.07222 | 0.06944 | 0.07222 |
| wide | webkit | 0.08056 | 0.07917 | 0.07917 | 0.10278 | 0.07917 | 0.07917 | 0.08056 | 0.07917 |
| scene | node | 0.11258 | 0.11118 | 0.11113 | 0.15842 | 0.11119 | 0.11218 | 0.11169 | 0.11224 |
| scene | chromium | 0.11097 | 0.11139 | 0.11181 | 0.16056 | 0.11167 | 0.10958 | 0.11111 | 0.11278 |
| scene | firefox | 0.11250 | 0.11389 | 0.11389 | 0.14583 | 0.11389 | 0.11111 | 0.11250 | 0.11111 |
| scene | webkit | 0.13750 | 0.13611 | 0.13611 | 0.18889 | 0.13194 | 0.13472 | 0.13611 | 0.13472 |
| panorama | node | 0.04583 | 0.04594 | 0.04535 | 0.04701 | 0.04527 | 0.04631 | 0.04589 | 0.04481 |
| panorama | chromium | 0.04575 | 0.04583 | 0.04592 | 0.04717 | 0.04575 | 0.04575 | 0.04625 | 0.04592 |
| panorama | firefox | 0.04667 | 0.04667 | 0.04667 | 0.04833 | 0.04667 | 0.04667 | 0.04750 | 0.04667 |
| panorama | webkit | 0.04583 | 0.04667 | 0.04667 | 0.04750 | 0.04667 | 0.04667 | 0.04667 | 0.04667 |

On the wide WebKit case the two changes to the bound matched the identical copy at 0.07917 ms. The original instance took 0.08056 ms. Neither variant improved on both controls in either order. The larger fills did not help the WebKit panorama. The scene skips the fill entirely, so the variation between Limit and the three fill variants there gives a check on the noise in these results. The host reported CPU and I/O pressure and throttling. These measurements have no independent acceptance.

The Q15 alternative took longer than both baseline instances in every case. In the V8 x86-64 dump the original shift is a single immediate `vpsrld`. Q15 used `vpcmpeqd`, `vpsllw`, `vpmulhrsw`, `vpcmpeqw` and `vpxor`. V8 emitted a correction for a saturation case unreachable with a multiplier of 64. Limit and Count saved two and four Wasm bytes, but increased V8 optimized code from 9,492 to 9,576 and 9,552 bytes. The shipping compiler retains the original loop.

## Reproduction

Run from the repository root with the [web benchmark dependencies](README.md) and an available CPU in place of 27.

```sh
for shape in wide scene panorama; do
  python3 bench/web/bound_probe.py --cpu 27 --shape "$shape"
done
python3 bench/web/check_bound_probe.py
PYTHONPATH=bench/web python3 - <<'PY'
from bound_probe import HERE
from footprint import instructions
for name in ('base', 'limit', 'count', 'q15', 'fill', 'eight', 'sixteen'):
    path = HERE / (name + '.wasm')
    print(name, path.stat().st_size, instructions(path, 3, True))
PY
```

Fresh runs and assembly appear in `build/web-bench/bound-probe/`. The checker reassembles the Wasm and verifies the published source hashes, schedules, sample sizes and pixel counts. Host observations stay local apart from the recorded condition summaries.
