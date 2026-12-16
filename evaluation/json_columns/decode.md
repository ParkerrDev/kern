# Decoding JSON escapes in Metal and Blood

Metal ljson finished sooner than Blood bjq in **1,731 of 1,740 measured
pairs** across 29 commands. It used less CPU time and peak resident
memory in every pair. All 174 intervals against Blood favored Metal
in [session one](decode1.json) and [session two](decode2.json). Every one
of the 5,568 launches, including warmups and previous Metal, matched
jq byte for byte. These are local, unscored Linux x86-64 results.

Median elapsed milliseconds per file, listed in session order.
[All measurements and paired intervals](decode.csv).

| Command and input | Metal | Previous Metal | Blood |
| --- | ---: | ---: | ---: |
| Base64, mixed Unicode | 24.10 / 22.35 | 27.28 / 25.17 | 29.37 / 26.84 |
| Base64, simple escapes | 6.82 / 6.51 | 10.80 / 10.29 | 10.11 / 9.94 |
| Base64, Unicode escapes | 22.76 / 21.43 | 32.40 / 31.57 | 35.16 / 33.75 |
| URI, 8 KiB strings | 7.04 / 6.70 | 8.36 / 7.80 | 11.45 / 10.72 |
| URI, dense punctuation | 4.37 / 4.11 | 5.27 / 4.79 | 8.34 / 7.75 |
| HTML, dense punctuation | 5.19 / 5.13 | 5.99 / 5.65 | 17.03 / 16.38 |
| CSV, access log | 9.23 / 9.04 | 9.24 / 8.98 | 45.39 / 44.61 |
| Raw, escaped names | 6.72 / 6.17 | 6.87 / 6.18 | 16.85 / 15.60 |

Mixed Unicode Base64 remained closest to Blood. The paired elapsed
ratios were 0.820 and 0.825, with upper bounds of 0.854 and 0.861.
For 8 KiB URI strings, the final version took 16.7% and 17.0% less
time than previous Metal by paired median.

Against previous Metal, 49 of 58 elapsed medians and 46 CPU medians
improved. Of those comparisons, 30 elapsed and 42 CPU intervals favored
the change. All remaining intervals, including every peak RSS interval,
included parity. Base64 near the scan thresholds took 3.4% and 2.5%
longer by paired elapsed median. The executable grew from 66,822 to
68,382 bytes.

The site test suite ran concurrently on another CPU during the final
measurements. Both sessions recorded CPU and I/O pressure and rising
throttle counters. The first also recorded memory pressure and observer
overhead above 10% of one core. Compare programs within a session.

## Where the first change lost time

In an exploratory run, [Blood bjq](https://blood-lang.org/bjq) used
less CPU than the [previous Metal release](blocks.md) on Base64 when
every character in the input string was escaped. Mixed Unicode had
also been close in the earlier study. The decoder searched again after
every escape, even if the next byte was another backslash.

The [first change](initial.patch) decodes consecutive escapes in a
loop. Four table lookups replace the loop over hex digits. A single
space check covers a multibyte UTF-8 sequence. For a plain prefix of
one to eight bytes, the decoder can copy eight bytes when both buffers
have room. Only the prefix advances the output position.

In the [first](initial1.json) and [second](initial2.json) runs that decoder improved
mixed Unicode Base64 by 12.6% and 12.7% against the previous release.
But the 8 KiB URI workload took **10.7% and 16.9% longer** by median
paired elapsed ratio. It contains no JSON escapes. The CPU intervals
also favored previous Metal for dense URI, dense HTML and HTML near
the scan thresholds. See [all first results](initial.csv).

The [final implementation](../../utilities/ljson.kn) processes four
input bytes per loop test in the URI and HTML writer, then handles up
to three remaining bytes. It keeps the same batch limit, mapping and
store order. The two versions ran in separate sessions. Each session
includes the previous release as a control. The measurements do not
isolate instruction layout or individual changes to the decoder.

## What was checked

The [Lean model](../../proofs/JsonEncoding.lean) checks hex arithmetic,
surrogate reconstruction, UTF-8 byte recovery, the space for a short copy
and the fourth store in a group. It assumes validated input, correct
lookup tables, mask search and buffer operations. The [executable tests](../../tests/ljson.py)
cover both hex cases for every non-surrogate BMP code point, 3,072
surrogate pairs, invalid escapes, short copies, group keys and output
boundaries. AArch64 runs under QEMU. Only x86-64 was timed.

The [runner](decode.py) keeps the seven [earlier files](blocks.md#inputs-and-method)
and their 23 commands, including raw and CSV controls. Two new files
each contain 128 JSON objects. Each string repeats five characters
1,024 times. Simple uses LF, tab, backslash, CR and a double quote.
Escapes uses 🎼, α, ☀, 青 and é in ASCII-only JSON, including one
surrogate pair per repetition. All three formats run on both files.

Both studies use [the same compiler](https://github.com/ParkerrDev/metal-lang/commit/f336e50c8e34ec5fea4a85aa5b7b7e28945f7062),
the same [sandbox and timer](README.md#measurement-and-replay) and
the same previous executable. Each session shuffles 29 commands in
two warmup blocks and 30 measured blocks. Within each command the
three programs take each position ten times in the measured blocks.
Every launch must match jq exactly. The [archive tests](test_decode.py)
independently reconstruct the expected bytes in Python and check the
schedules, input hashes and all reported ratios.

Times include process startup and piped output. Peak RSS comes from
Linux wait4. Ratios divide Metal by its peer in each block. Low and
high are the fifth and 26th ordered ratios. For independent pairs with
a common continuous median, the binomial tail sum over 348 intervals
is 2.07% per study. This does not account for tuning on the workloads,
shared inputs, order balancing, ties or host load. No samples were
discarded. These local observations carry no independent score.

## Reproduce

Start at this revision on Linux x86-64 with Git history and the
[column study prerequisites](README.md#measurement-and-replay).
Use an available CPU in place of 26 if necessary.

```sh
out=$(mktemp -d /var/tmp/json-decode.XXXXXXXX)
export TMPDIR="$out"
mkdir "$out/base"
git archive f336e50c8e34ec5fea4a85aa5b7b7e28945f7062 src native | tar -x -C "$out/base"
(
  cd "$out/base"
  as --64 -g --debug-prefix-map="$PWD=." src/kern.s -o kern.o
  ld -z noexecstack kern.o -o kern
)
make -j1 ljson-test
python3 -B -m unittest discover -s evaluation/json_columns
for study in initial decode
do
  python3 -B -m evaluation.json_columns.$study | cmp - evaluation/json_columns/$study.csv
  taskset -c 26 nice -n 15 ionice -c3 python3 -B -m evaluation.json_columns.$study \
    --compiler "$out/base/kern" --check
done
```

The first runner applies the recorded patch to the packed writer.
The final runner takes the current utility by default. Use `--source`
to supply the measured source if the checkout has changed, or `--bjq`
to locate the pinned Blood release. For fresh runs replace `--check`
with `--seed N --output PATH` and use the [local observer](../observe/README.md).
The initial seeds were 16830 and 16831, the final seeds 16832 and 16833.
