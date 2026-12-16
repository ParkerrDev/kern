# Export JSON Lines as CSV and TSV

[Metal ljson](../../utilities/ljson.kn) now exports one to 16 scalar paths per
record. [Blood bjq](https://blood-lang.org/bjq) already supports both formats.
For example, these commands read the same input from stdin.

```sh
build/ljson csv user.id path status ms
bjq -r '[.user.id,.path,.status,.ms] | @csv'
```

On four generated inputs of 32,768 records each, Metal used less elapsed
time, CPU time and peak RSS than bjq in all 480 paired exports per metric.
All outputs matched jq byte for byte. These are local, unscored x86-64
observations. The formats share an implementation and each input repeats
across blocks. The results cover eight commands on four files.

## Final measurements

Each cell gives the two session medians in order. Times are milliseconds
for the entire file. The last column gives the median of paired elapsed
time ratios (Metal divided by Blood) within each session.

| Input and format | Metal ms | Blood ms | Paired ratio |
| --- | ---: | ---: | ---: |
| access CSV | 8.26 / 8.27 | 40.45 / 39.89 | 0.203 / 0.205 |
| access TSV | 7.99 / 8.12 | 39.90 / 41.68 | 0.200 / 0.199 |
| sensor CSV | 7.08 / 7.23 | 30.80 / 31.27 | 0.231 / 0.230 |
| sensor TSV | 7.04 / 7.20 | 30.33 / 30.73 | 0.232 / 0.230 |
| escaped CSV | 12.08 / 12.25 | 40.91 / 42.50 | 0.295 / 0.297 |
| escaped TSV | 12.47 / 12.44 | 42.61 / 42.84 | 0.293 / 0.292 |
| sparse CSV | 10.38 / 10.22 | 44.19 / 44.74 | 0.232 / 0.232 |
| sparse TSV | 9.70 / 9.69 | 42.78 / 43.39 | 0.224 / 0.225 |

The access log selects a nested ID and skips an array. Sensor rows mix
integers, a boolean and null. Escaped strings include Unicode, quotes,
backslashes, tabs and newlines. Sparse rows request eight fields, including
missing nested fields and empty strings. Across the 16 session and command
medians, CPU time ranged from 6.53 to 11.70 ms for Metal and 29.26 to
43.46 ms for Blood. Peak RSS ranged from 548 to 760 KiB for Metal and
4,190 to 4,246 KiB for Blood.

[All medians and intervals](medians.csv) come from [session one](run1.json)
and [session two](run2.json). The two controls use `raw name` on escaped
records and `count` on the access log. Blood ran `-r .name` and `-s length`.
Metal beat Blood on elapsed time in 60 of 60 raw pairs and 56 of 60 count
pairs. The count commands can use different strategies to produce a length.

## Cost to existing commands

The original executable at [c33ff59a](https://github.com/ParkerrDev/metal-lang/commit/c33ff59acdd49f50bd3da361b7ab66161da7f447)
was 58,285 bytes. The first export implementation took 60,041 bytes.
The final one takes 60,609 bytes, a cost of 2,324 bytes over the original.
All three used the same Metal compiler with `--io --opt --no-solver`.
Rebuilding the final source with [ba886790](https://github.com/ParkerrDev/metal-lang/commit/ba8867900563a93c27d994f824c24155a7a57d03)
reproduced the original compiler's bytes in both ordinary and optimized
modes on x86-64 and AArch64. All four builds passed 450 checks each.
AArch64 ran under emulation. The timing sessions used c33ff59a.

Each row compares against the original executable run within the same
blocks. Ratios above one mean the new executable took longer. Brackets
show the fifth and 26th ordered elapsed time ratios out of 30.

| Version and command | Session one | Session two |
| --- | ---: | ---: |
| First `raw` | 1.075 [1.021, 1.108] | 1.053 [1.029, 1.110] |
| First `count` | 1.003 [0.941, 1.049] | 0.973 [0.937, 1.028] |
| Final `raw` | 1.004 [0.957, 1.065] | 1.014 [0.972, 1.039] |
| Final `count` | 0.988 [0.943, 1.058] | 0.994 [0.944, 1.066] |

The first decoder sent every escape through a formatter. Raw elapsed time
rose 7.5% and 5.3% and CPU time rose 6.9% and 6.1%. The final decoder
looks up the eight short escapes after validation, skips empty spans and
copies plain bytes directly when they fit the output buffer. Only the new
commands need the extra escaping step. Short local pilots informed this
choice. The two versions were measured in separate sessions, so there is
no direct paired estimate between them.

Final raw elapsed time was still 0.4% and 1.4% higher by paired median.
All final intervals versus the original include parity for both controls
on all three metrics. RSS was variable. In the first session with the final
version the raw RSS medians were 764 KiB versus 548 KiB for the original. These
observations leave small regressions open. The [first implementation](first.patch),
[its summary](first.csv), [first session](first1.json) and
[second session](first2.json) are retained.

## Where the commands differ

The [command guide](../../docs/jsonlines.md#export-scalar-columns) defines
the output. A selected array or object fails before any part of that row
is emitted. Earlier rows may already have been written. Missing paths
and null produce empty cells. In TSV an empty string also gives an empty
cell. Metal preserves numeric spellings and decoded NUL bytes. For example,
selecting `x n missing` as CSV from this untimed record shows two differences.

```json
{"x":"a\t\n\r\\c\"d\u0000z","n":1.50e+1}
```

Metal writes `1.50e+1`. Both bjq 0.1.1 and jq 1.8.2 write `15.0`.
Metal and bjq emit an actual NUL between d and z. jq emits the two
characters `\0`. The measured inputs avoid those differences.
Metal accepts a fixed path list and offers no general jq filter interpreter.

The [Lean model](../../proofs/JsonColumns.lean) assumes decoded bytes.
For CSV it starts after the opening quote and consumes the closing quote.
For both formats it recovers the string and leaves the delimiter and
following bytes intact. Two bounds cover escaped body lengths. The fifth
theorem bounds the index of the second span word for up to 32,769 records
and 16 fields. Validation, UTF-8 decoding, code generation and writes
remain outside the model. The [executable tests](../../tests/ljson.py)
include buffer boundaries, invalid unselected content and late container
rejection after a large scalar.

ZeroLang's [find_byte contract](https://github.com/vercel-labs/zerolang/blob/524114901c1ae7628edc167533516a704f263918/catalog/core/find_byte@0.0.0/intent.md)
returns a relative index or the span length. Metal's `findbyte` returns
an absolute index or the end offset. After validation, the first backslash
bounds a run of bytes that needs no quoting changes. The writer copies
`next - i` bytes and stops on `next == end`. This is a comparison of
search contracts only. No matched ZeroLang JSON exporter was identified.

## Measurement and replay

The [runner](run.py) generates each file, gets reference bytes once
from jq and compares every launch against them. The [archive tests](test_columns.py)
also reconstruct the output digests in Python. Each session starts with
two warmup blocks, then 30 measured blocks. Each block shuffles commands.
For each command the runner rotates randomized tool orders to balance
each position. Eight two-tool exports and two three-tool controls make
704 launches per session including warmups.

The [timer](../distance/measure.c) runs inside the same bubblewrap policy
for each command. Wall time spans fork through wait, including startup
and piped output. CPU time is child user plus system time. Peak RSS is
the child's Linux wait4 value. Fixture generation, sandbox setup and
output verification are outside the timer. The shared Linux host recorded
CPU and I/O pressure and increasing throttle counters in all four
sessions, plus memory pressure in the first two. Other work could run
on other cores. No block was discarded after warmup.

For independent pairs with a common continuous median, the two tails
outside ranks 5 and 26 have probability
`2 * sum(comb(30, i) for i in range(5)) / 2**30`. A union bound over
the 72 intervals in each CSV is below 0.005, or below 0.01 for both
files together. Ties, shared host load, pilot selection and repeated
fixtures limit interpretation. The intervals describe the paired runs
and cannot establish performance across other programs or machines.

Use a checkout of this revision with history, Python 3.14.10, jq 1.8.2,
GNU patch, a C compiler, bubblewrap and the pinned Linux x86-64 bjq.
Its SHA-256 is `c279b1f2eb2fafff4c01835baa740ce9acfe88e539b4b8082105b6d6f5ad70a2`.
The local executable defaults to `.research/blood/bjq-files/bjq`. Supply
`--bjq PATH` for another location. Choose one available core for replay.
The measurements used CPU 26.
For the exact compiler digest use GNU binutils 2.47. The assembler
maps the checkout path to the recorded DWARF compilation directory.
The object basename also appears in the executable. No files need
to exist at the mapped path.

```sh
out=$(mktemp -d /var/tmp/json-columns.XXXXXXXX)
export TMPDIR="$out"
mkdir "$out/base"
git archive c33ff59acdd49f50bd3da361b7ab66161da7f447 | tar -x -C "$out/base"
(
  cd "$out/base"
  mkdir -p build
  nice -n 15 ionice -c3 as --64 -g --debug-prefix-map="$PWD=/var/tmp/metal-jsonrows.cG6P8akw/work" src/kern.s -o build/kern.o
  nice -n 15 ionice -c3 ld -z noexecstack build/kern.o -o kern
)
nice -n 15 ionice -c3 make -j1 ljson-test
python3 -B -m unittest evaluation.json_columns.test_columns
python3 -B -m evaluation.json_columns.run | cmp - evaluation/json_columns/medians.csv
python3 -B -m evaluation.json_columns.run --first | cmp - evaluation/json_columns/first.csv

replay_json_columns() {
  taskset -c 26 nice -n 15 ionice -c3 python3 -B -m evaluation.json_columns.run \
    --compiler "$out/base/kern" "$@"
}
replay_json_columns --check --first
replay_json_columns --check
```

The runner reads the [measured utility](https://github.com/ParkerrDev/metal-lang/blob/8aa73976e6456a1bf70e0b3c1465568243665771/utilities/ljson.kn)
from Git before applying the optional first-version patch.
The checks rebuild both versions and the original, verify their hashes
and compare all commands with jq. For fresh observations, use a new
output directory and run the sessions sequentially. Keep the
[observer](../observe/README.md) files local.

```sh
measure_json_columns() {
  seed=$1
  shift
  taskset -c 26 nice -n 15 ionice -c3 python3 -B -m evaluation.observe run \
    -o "$out/observe-$seed.json" -- python3 -B -m evaluation.json_columns.run \
    --compiler "$out/base/kern" --seed "$seed" --output "$out/$seed.json" "$@"
}
measure_json_columns 16822 --first
measure_json_columns 16823 --first
measure_json_columns 16824
measure_json_columns 16825
```
