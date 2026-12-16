# Palindrome center schedules

All six programs count palindromic substrings in each byte string and
print the sum. They count each single byte immediately. The division
version (centers) computes left and right offsets from a doubled center
index. The stepping version (steps) alternates even and odd centers by
updating two indices. It skips the three impossible starting pairs on
strings of length at least two. The test compares the full sequence of
in-range pairs at every length from 0 through 256.

These are new source variants of one task. The original field sources,
binary identities and results remain separate. Each program has a single
entry function. The measured input domain is command-line arguments of
at most 256 bytes on Linux. Rejecting larger arguments is outside the
comparison. Token counts cover complete formatted source, including I/O,
using o200k_base. They exclude the effort of developing the programs.

| Schedule | Language | Tokens | 256 inputs | 4,096 inputs |
| --- | --- | ---: | ---: | ---: |
| Division | Metal | 163 | 0.950 / 0.977 | 0.366 / 0.368 |
| Division | C | 160 | 1.272 / 1.332 | 0.258 / 0.262 |
| Division | Go | 125 | 2.091 / 2.338 | 0.345 / 0.367 |
| Stepping | Metal | 169 | 0.969 / 1.020 | 0.336 / 0.348 |
| Stepping | C | 167 | 1.287 / 1.302 | 0.245 / 0.249 |
| Stepping | Go | 132 | 2.074 / 2.270 | 0.332 / 0.345 |

Times are median wall microseconds per argument for sessions one and two.
They include launch and I/O. Metal had the lowest medians for both
schedules at 256 inputs. GCC led at 4,096. Stepping reduced the larger
Metal median in both sessions. It added six source tokens. Metal exceeded
the matched C ceiling by three tokens for division and two for stepping.
The Go comparisons at 4,096 were close. Both sessions recorded CPU
pressure and throttling. No acceptance test or population estimate is
implied.

## Replay

Use revision 9ace06bb for the Metal compiler, GCC 16.2, Go 1.26.11,
tiktoken 0.14.0 and an available P-core. From the repository root run

```sh
make metal
python3 -m unittest evaluation.centers.test_centers
python3 -m evaluation.centers.summary
nice -n 15 python3 -m evaluation.centers.run --cpu 10 --session 1 build/centers1.json
nice -n 15 python3 -m evaluation.centers.run --cpu 10 --session 2 build/centers2.json
```

Before timing, each executable must match an empty launch, all 40
individual fixtures, totals by length over every binary string through
length nine, and three 256-byte boundary strings. Each session uses
field blocks 0 through 11 for each size and one excluded warmup at
block -1. Every six blocks balance position and ordered neighbours.
All replies are checked. Reports include hashes and per-launch counters.
Keep host observations and process traces private.

[Equal-run follow-up](runs) compares two ways of counting all substrings within each maximal run before expanding.
