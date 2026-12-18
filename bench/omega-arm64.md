# Independent ARM64 measurements, 17 December 2026

Drake Stapleton with OpenAI Codex. This report records one experiment comparing pinned builds with specialized seeded Omega kernels. The CLI implementations assume the measured schemas and flags. Results include startup and stdout handling. Wins use lower medians without a significance threshold. Small differences can be noise.

[Full report and data](https://github.com/drakestapleton/metal-lang/tree/8b3f69f1e62c97428045c1c6c4e56c0622f0be6f/bench/omega-arm64-data) · [Artifact checksums](https://github.com/drakestapleton/metal-lang/blob/8b3f69f1e62c97428045c1c6c4e56c0622f0be6f/bench/omega-arm64-data/SHA256SUMS) · [All earlier comparisons](https://github.com/drakestapleton/metal-lang/tree/8b3f69f1e62c97428045c1c6c4e56c0622f0be6f/bench/omega-arm64-data/earlier)

## Metal CLI on Linux AArch64

[Utility revision](https://github.com/ParkerrDev/metal-lang/tree/01bd4902ff8982d2f8c758c2f9fffe61312505b6) with the [joint oracle](https://github.com/ParkerrDev/metal-lang/blob/786c378204ba4b2de024fab3128dd528783c7207/evaluation/cli/joint.py). Both contestants used logical CPUs 7 and 19. Each won 12 operations. The original Metal options were retained. The checks used the archived answers, including ordered digests and path multisets. Each job used two warmups and six alternating measurements, fewer than the published 60.

These native timings are specific to this shared ARM64 host. They should not be combined with published Intel measurements. A separate single-CPU sensitivity run gave Metal six wins and Omega 18. The initial two-CPU build gave Metal 14 wins and Omega 10. Fire was not timed on these 24 jobs.

[Final pair](https://github.com/drakestapleton/metal-lang/tree/8b3f69f1e62c97428045c1c6c4e56c0622f0be6f/bench/omega-arm64-data/cli/finalpair) · [Single CPU](https://github.com/drakestapleton/metal-lang/tree/8b3f69f1e62c97428045c1c6c4e56c0622f0be6f/bench/omega-arm64-data/cli/solo) · [First build](https://github.com/drakestapleton/metal-lang/tree/8b3f69f1e62c97428045c1c6c4e56c0622f0be6f/bench/omega-arm64-data/cli/metal) · [Checks](https://github.com/drakestapleton/metal-lang/blob/8b3f69f1e62c97428045c1c6c4e56c0622f0be6f/bench/omega-arm64-data/cli/expected.json)

| Operation | Metal ms | Omega ms | Omega outcome |
|---|---:|---:|---|
| alternatives | 81.2498510 | 120.0747255 | loss |
| apparent | 5.1255780 | 7.9756220 | loss |
| compact | 21.0523335 | 38.0012755 | loss |
| compressed | 10.0063700 | 50.3212125 | loss |
| count | 56.3992645 | 17.1151595 | win |
| default | 176.9578740 | 298.2655405 | loss |
| empty | 296.3360830 | 289.6520395 | win |
| entries | 1.5989995 | 0.5192530 | win |
| files | 5.4578610 | 4.7100225 | win |
| first | 25.1135015 | 20.5586090 | win |
| jpg | 147.3164250 | 144.5854145 | win |
| lines | 24.7722665 | 25.5203700 | loss |
| links | 144.2484920 | 143.1954090 | win |
| literal | 41.2702840 | 48.4817780 | loss |
| matching | 13.6920540 | 18.6557665 | loss |
| name | 25.3450320 | 16.0841575 | win |
| paths | 192.4274670 | 310.3687630 | loss |
| project | 39.9077020 | 33.3233580 | win |
| regex | 32.4275975 | 21.1268155 | win |
| sorted | 24.5395760 | 16.3358715 | win |
| status404 | 15.7484665 | 20.6987865 | loss |
| suffix | 160.4364715 | 184.4166770 | loss |
| sum | 23.8075290 | 16.8746370 | win |
| unrestricted | 191.3322945 | 300.8313310 | loss |

## Shared Linux results

The five overlapping field workloads ran separately on one DGX Spark CPU with stdin for all contestants. Fire fawk used an errno symbol adaptation. The native executables ran in rotating order with two warmups and six timed rounds, followed by byte comparison against the reference. Omega was faster in all five. It verified repeated input byte for byte before reusing projected output. This helps on periodic fixtures and may not generalize.

[Fire medians](https://github.com/drakestapleton/metal-lang/blob/8b3f69f1e62c97428045c1c6c4e56c0622f0be6f/bench/omega-arm64-data/fields/fire.tsv) · [Metal medians](https://github.com/drakestapleton/metal-lang/blob/8b3f69f1e62c97428045c1c6c4e56c0622f0be6f/bench/omega-arm64-data/fields/metal.tsv) · [Raw field trials](https://github.com/drakestapleton/metal-lang/blob/8b3f69f1e62c97428045c1c6c4e56c0622f0be6f/bench/omega-arm64-data/fields/trials.tsv)

The [matched programs](https://github.com/drakestapleton/metal-lang/blob/8b3f69f1e62c97428045c1c6c4e56c0622f0be6f/bench/omega-arm64-data/index/index2/index.tsv) ran on CPU 19 with 160 inputs per process and fresh output checks. Each task used two sessions with a warmup and four timed blocks per session. Randomized order was followed by its reverse. Each score averages the two session medians. Fire was faster than Omega on **pairs and partition**. Omega was faster than Fire on the other 94 and faster than Metal on 96. The median peak RSS comparison favored Omega over Fire and tied Metal on every program.

In a [separate tuning experiment](https://github.com/drakestapleton/metal-lang/blob/8b3f69f1e62c97428045c1c6c4e56c0622f0be6f/bench/omega-arm64-data/index/index4/index.tsv) and its [repeat](https://github.com/drakestapleton/metal-lang/blob/8b3f69f1e62c97428045c1c6c4e56c0622f0be6f/bench/omega-arm64-data/index/confirm/index.tsv), Omega was faster than both peers on all 96 programs. Two unrolled loops change control flow, so **these results are outside the strict matched design**. All runs used a shared host. The archive includes every measured block, prior versions and the output digests. It supports rescoring, with no claim of a fully reproducible compiler release or an official leaderboard result.
