# Sampling plan for the six-language study

Freeze the following design before recording measurements. One unit is an independently compiled task with its own source and answers. The field is Metal, C, Go, Kova, Pomarlang and Zed. We chose the tasks and wrote all six implementations. This is a controlled comparison of small integer and ASCII command-line programs. It cannot represent all software.

Use six distinct problems per family. Keep every task in the results, including losses. Do not add extra votes for compiler versions, input sizes, process launches or tokenizers.

| Family | Tasks |
| --- | --- |
| Number theory | factorial zeros, integer square root, totient, divisor sum, primality, distinct prime factors |
| Recurrences | Fibonacci, Collatz length, modular power, Josephus survivor, digital reversal, continued fraction of a ratio |
| Text | word count, longest run, spaces after tab expansion, quoted CSV fields, capital transitions, percent decoding length |
| Validation | parentheses depth, Luhn, binary divisibility, time of day, identifier, IPv4 |
| Signals | peaks, total variation, maximum rise, longest ascent, trapped water, three-point smoothing |
| Subarrays | maximum subarray, equilibrium index, increasing pairs, zero-sum spans, longest alternating parity, best window |
| Strings | palindrome substrings, shortest period, lexicographic rotation, distinct pairs, prefix and suffix overlap, longest common substring of halves |
| Dynamic programming | increasing subsequence, nonadjacent sum, coin change, digit decoding, minimum jumps, edit distance of halves |

Run a minimum of 32 individual correctness checks per task and implementation, including boundaries. Require exact stdout and successful exit. For timings, check every output against the same specification. Use a no-input invocation, one input and a batch of many inputs with one numeric reply. Report startup through exit, end-to-end latency and amortized batch cost including argument handling and launch. Do not infer pure algorithm time by subtracting separate medians.

Run two fresh sessions. Within each task balance language positions in blocks of six. Warm each toolchain and each program first. Use six measured fresh-output builds and at least twelve measured launches per mode in each session. Keep dependency and compiler caches warm. Count each complete formatted program once with o200k_base, cl100k_base and p50k_base. Use o200k_base as the primary count.

Summarize each timed task by its median within a session, then average the two medians. Report arithmetic means, medians, win counts and geometric means of paired cost ratios across the 48 programs. Lower cost is better. Resample whole tasks within each family for intervals. Also report both sessions separately and check the effect of leaving out each family. Use the eight families as the conservative unit for a paired sign-flip sensitivity test. Adjust across all declared peer and outcome comparisons. Treat uncertainty as conditional on this sample. Report adverse host conditions. There is no independent scoring.
