# Encode JSON strings with Metal and Blood

[Metal ljson](../../utilities/ljson.kn) now supports percent-encoded URI
components, escaped HTML text and Base64. Across two unscored local
sessions it had lower median elapsed and CPU time than [Blood bjq](https://blood-lang.org/bjq)
on nine of twelve commands. **Blood led all three long-string commands**
on both time metrics. Metal used less peak RSS in all 720 paired exports.

The [follow-up study](blocks.md) retests these commands after changing
the encoders. It includes three more inputs.

The table gives the median paired elapsed time ratio, Metal divided by
Blood, in each session. Below one favors Metal. The [full results](strings.csv)
include time in milliseconds, peak RSS in KiB and counts of lower pairs.

| Input | URI | HTML | Base64 |
| --- | ---: | ---: | ---: |
| Access | 0.357 / 0.349 | 0.336 / 0.332 | 0.278 / 0.273 |
| Escaped | 0.312 / 0.313 | 0.306 / 0.301 | 0.278 / 0.276 |
| Markup | 0.770 / 0.773 | 0.596 / 0.584 | 0.579 / 0.586 |
| Blocks | 1.868 / 1.875 | 1.394 / 1.225 | 1.405 / 1.420 |

On blocks, Metal finished sooner in four of 180 pairs, all in HTML.
The largest gap was URI. Metal took 21.48 and 21.54 ms by median,
against 11.38 and 11.59 ms for bjq. The long inputs change both
string length and record count. This comparison cannot isolate the
cause. The second markup URI interval spans parity (0.684 to 1.263).

The executable grew from 60,609 to 64,510 bytes. We rebuilt the
[prior utility](https://github.com/ParkerrDev/metal-lang/blob/8aa73976e6456a1bf70e0b3c1465568243665771/utilities/ljson.kn)
with the same compiler and flags. Paired elapsed ratios against that
version were 0.976 and 0.968 for raw names, 1.011 and 0.996 for CSV.
All twelve intervals for the two controls versus the prior utility
include parity. Small regressions remain possible.

## What the comparison covers

All three commands select a single JSON string, decode its UTF-8 bytes
and end each result with LF. For example, `ljson uri path` matches
`bjq -r '.path | @uri'` here. The [command guide](../../docs/jsonlines.md#encode-a-string)
defines the supported input. Metal rejects missing and non-string values.
The comparison excludes jq filters, conversions of other types and
malformed input. NUL is tested separately. In the HTML control, Metal
and bjq write a literal NUL where jq 1.8.2 with raw output writes `\0`.

* Access selects paths from 32,768 log records. Escaped selects names
  containing quotes, tabs, backslashes, newlines and Unicode in 32,768
  rows. These reuse the [column fixtures](run.py).
* Markup contains 32,768 links with quotes, ampersands, apostrophes
  and non-ASCII text. Half the rows use JSON Unicode escapes.
* Blocks contains 256 strings of 8,192 to 8,194 ASCII bytes. Each
  repeats a 16-byte pattern. The lengths cover all Base64 padding cases.

[Session one](strings1.json) and [session two](strings2.json) use the [same runner](run.py)
and [timer](../distance/measure.c) as the column study. The [commands](strings.py)
ran in a bubblewrap sandbox on Linux x86-64, CPU 26 at nice 15. Each
session shuffled all 14 commands in each of two warmup and 30 measured
blocks. Tool order was balanced within a command. A small parent timed
fork through wait, including process startup and piped output. CPU
time and peak RSS come from wait4. Fixture generation, sandbox setup
and output checks are outside the timer.

Each session checked 960 launches against jq byte for byte. The
[archive tests](test_strings.py) independently reconstruct those bytes
with Python. They also verify launch order, balance, pins and the
[summary](strings.csv). The low and high values are the fifth and 26th
ordered ratios of Metal to peer within 30 pairs. For independent pairs
with a common continuous median, the binomial tail sum across all 96
intervals is below 1%. Repeated files, order balancing and machine load
can violate those assumptions. These runs share inputs and implementations.

The observer recorded CPU and I/O pressure and increased throttle
counters in both sessions. Its overhead exceeded 10% of one core in
session two. No measured samples were excluded. These observations
cover the stated commands and data only.

## Reproduce

Use a Linux x86-64 checkout with history. The [column study](README.md#measurement-and-replay)
lists the Python, jq, compiler and sandbox prerequisites and the bjq
digest. Start in this study's revision with an available core. Change
26 for a different machine. The compiler build below maps its debug
directory to `.` to make the hash independent of the working directory.

```sh
out=$(mktemp -d /var/tmp/json-strings.XXXXXXXX)
export TMPDIR="$out"
mkdir "$out/base"
git archive 964cba691d36a5f0bda64e1c7a6b04d9682d7f76 | tar -x -C "$out/base"
(
  cd "$out/base"
  nice -n 15 ionice -c3 as --64 -g --debug-prefix-map="$PWD=." src/kern.s -o kern.o
  nice -n 15 ionice -c3 ld -z noexecstack kern.o -o kern
)
nice -n 15 ionice -c3 make -j1 ljson-test
python3 -B -m unittest evaluation.json_columns.test_strings evaluation.json_columns.test_columns
python3 -B -m evaluation.json_columns.strings | cmp - evaluation/json_columns/strings.csv
taskset -c 26 nice -n 15 ionice -c3 python3 -B -m evaluation.json_columns.strings \
  --compiler "$out/base/kern" --check
```

The [runner](strings.py) restores the [measured utility](https://github.com/ParkerrDev/metal-lang/blob/f5e7054ea7b097772ca3c8447f517d569c5aa7da/utilities/ljson.kn)
from Git and checks its digest. Supply `--source PATH` for a local copy. Use `--bjq PATH` to override the local executable.
The check compares the hashes and exact output bytes for every command.
For new observations use fresh paths and keep [observer](../observe/README.md)
logs local.

```sh
for seed in 16826 16827
do
  taskset -c 26 nice -n 15 ionice -c3 python3 -B -m evaluation.observe run \
    -o "$out/observe-$seed.json" -- python3 -B -m evaluation.json_columns.strings \
    --compiler "$out/base/kern" --seed "$seed" --output "$out/$seed.json"
done
```
