# JSON string exports on long and short records

[Blood bjq](https://blood-lang.org/bjq) led all three 8 KiB commands in the
[first study](strings.md). After the writer changed, **Metal ljson finished
sooner in 174 of 180 paired runs on those same inputs**. All six elapsed
time intervals on those inputs favored Metal. Both sessions were local,
unscored Linux x86-64 runs.

The table shows median milliseconds to encode the entire 256-record file.
Each cell lists the two sessions in order. Both Metal versions used the
[same compiler](https://github.com/ParkerrDev/metal-lang/commit/121f37e04eda045714ddefdc72e494745bfceca0).

| Export | Metal, packed | Metal, previous | Blood |
| --- | ---: | ---: | ---: |
| URI component | 8.03 / 7.75 | 20.48 / 18.79 | 11.05 / 9.89 |
| HTML text | 1.97 / 1.88 | 14.06 / 14.01 | 11.23 / 11.21 |
| Base64 | 5.19 / 4.77 | 8.91 / 8.62 | 6.18 / 5.95 |

The 8 KiB strings contain no HTML metacharacters. With a separate
input made entirely of characters that expand in HTML, Metal took
5.78 and 5.55 ms versus 15.74 and 16.58 ms for Blood.

## Other inputs and costs

Across seven files and three encodings, Metal had lower elapsed and CPU
medians than Blood on all 21 exports in each session. It used less wall
time in 1,232 of 1,260 pairs, less CPU time in 1,243 and less peak RSS
in all 1,260. Mixed Unicode Base64 was closest. The first session's
paired elapsed ratio was 0.939 with an interval of 0.825 to 1.142.
Its CPU interval also included parity. The second elapsed interval
ended just below parity at 0.997.

The executable grew from 64,510 to 66,822 bytes. Against prior Metal,
all 42 paired elapsed medians improved on the exports. Three intervals
still included parity, all for Base64. Peak RSS intervals against prior
Metal included parity for every export. Two extra controls checked the
cost to existing commands. Raw names had paired elapsed ratios of
0.982 and 0.999. CSV took **1.4% and 2.3% longer** by paired median.
All twelve control intervals against the previous build included parity.
Small regressions remain open.

## How the writer changed

The [old writer](https://github.com/ParkerrDev/metal-lang/blob/f5e7054ea7b097772ca3c8447f517d569c5aa7da/utilities/ljson.kn)
looked at every byte and tested the mode in the inner loop.
The [new writer](../../utilities/ljson.kn) still uses the same checked
scanner and UTF-8 decoder. For URI and HTML it builds an escape mask,
a packed word and a width for each byte. A mask search copies plain
runs. At a hit it processes up to 128 bytes by table lookup before
searching again. Each store writes eight bytes but advances by one to
six. The writer leaves room for the whole store and sends only the
logical prefix of each block. Base64 uses two 12-bit indices for each
three-byte group, producing two symbols apiece. Padding is separate.

An exploratory implementation searched after each HTML entity. It
improved long plain text but slowed dense HTML relative to the previous
release. This prompted the bounded lookup loop and the dense control.
The exploratory timings are outside the two published sessions.
The [Lean model](../../proofs/JsonEncoding.lean) checks the packing
arithmetic, progress and store bounds. It assumes correct decoding,
mask search and lookup tables. The [utility tests](../../tests/ljson.py)
also check the actual escape rules, scan thresholds and output boundaries.
A 16 MiB JSON string of apostrophes expands to 100,663,285 bytes in
HTML including LF. The test compares the output digest incrementally
and checks that adding one byte to the input fails without output.

## Inputs and method

The [runner](blocks.py) reproduces the four original inputs and their
14 command outputs, including raw and CSV controls. Access, escaped and
markup each contain 32,768 records. Blocks repeats a 16-byte pattern
in 256 strings of 8,192 to 8,194 bytes. Three more inputs cover other
distributions.

* Dense repeats four characters that all require HTML escaping in 128
  strings of 8,192 to 8,194 bytes.
* Ranges varies 8,192 strings around the 64, 128 and 256 byte boundaries.
  Two thirds have a special character at a random position.
* Mixed combines ASCII, Unicode, punctuation and JSON escapes in 256
  strings of 4,096 to 8,192 characters. Half use ASCII-only JSON.

Each of [session one](blocks1.json) and [session two](blocks2.json)
shuffled 23 commands per block. Every command ran all three tools
in balanced order over 30 measured blocks after two warmups. All
2,208 launches per session matched jq byte for byte. The [tests](test_blocks.py)
reconstruct expected bytes independently in Python, check the schedule
and confirm that the old binary matches the first study. All commands
use the same [sandbox and timer](README.md#measurement-and-replay).
The timer includes process startup and piped output. Peak RSS comes
from Linux wait4. The [CSV](blocks.csv) divides the new value by the comparison value.
A ratio below one favors the new writer.

Low and high are the fifth and 26th ordered ratios within 30 pairs.
For independent pairs with a common continuous median, the sum of the
two binomial tails across 276 intervals is 1.64%. Shared inputs, order
balancing, RSS ties and system load limit that interpretation. These
are repeated observations on one host. They do not establish a general
language ranking.

The host recorded CPU and I/O pressure and increasing throttle
counters in both sessions. No measured samples were dropped. The
observer files stay local. The study covers the [supported string
operations](../../docs/jsonlines.md#encode-a-string) on these inputs.
It does not test general filters, non-string coercion or other platforms.

## Reproduce

Use a Linux x86-64 checkout with history. The [column study](README.md#measurement-and-replay)
lists the Python, jq, compiler and sandbox prerequisites and the bjq
digest. Start in this study's revision with an available core. Change
26 for a different machine. The compiler build below maps its debug
directory to `.` to make the hash independent of the working directory.

```sh
out=$(mktemp -d /var/tmp/json-blocks.XXXXXXXX)
export TMPDIR="$out"
mkdir "$out/base"
git archive 121f37e04eda045714ddefdc72e494745bfceca0 | tar -x -C "$out/base"
(
  cd "$out/base"
  nice -n 15 ionice -c3 as --64 -g --debug-prefix-map="$PWD=." src/kern.s -o kern.o
  nice -n 15 ionice -c3 ld -z noexecstack kern.o -o kern
)
nice -n 15 ionice -c3 make -j1 ljson-test
python3 -B -m unittest evaluation.json_columns.test_blocks evaluation.json_columns.test_strings evaluation.json_columns.test_columns
python3 -B -m evaluation.json_columns.blocks | cmp - evaluation/json_columns/blocks.csv
taskset -c 26 nice -n 15 ionice -c3 python3 -B -m evaluation.json_columns.blocks \
  --compiler "$out/base/kern" --check
```

The [runner](blocks.py) defaults to the checkout's `utilities/ljson.kn`.
Supply `--source PATH` for the original file from this revision if the
utility has changed. Use `--bjq PATH` to override the local executable.
The check compares the hashes and exact output bytes for every command.
For new observations use fresh paths and keep [observer](../observe/README.md)
logs local.

```sh
for seed in 16828 16829
do
  taskset -c 26 nice -n 15 ionice -c3 python3 -B -m evaluation.observe run \
    -o "$out/observe-$seed.json" -- python3 -B -m evaluation.json_columns.blocks \
    --compiler "$out/base/kern" --seed "$seed" --output "$out/$seed.json"
done
```
