# Command-line benchmarks

[Results](../../docs/cli.csv) · [New samples](../../bench/cli.json) · [Earlier samples](../../bench/blood-lanes.jsonl) · [Runner](measure.py)

The five groups follow the workload categories on the [reference homepage](https://blood-lang.org/). All results on the Kern site come from the same Intel Core i9-14900HX Linux laptop. These are local adaptations with different inputs, tool versions and concurrency. They measure programs, including startup and output. They do not rank the languages as a whole.

| Group | Implementations | Input and checks |
| --- | --- | --- |
| Search | lgrep, ripgrep, bgrep | 3,725 files from the pinned Rust source tree. An explicit list for text search, lfind for listing. The compressed case uses 40 generated Zstandard files and includes the external zstd pipeline for Kern. Binary size excludes that dependency. |
| Find files | lfind, fd, bfd | 395,600 entries including hidden paths, links and empty JPEG files. Default excludes hidden paths. The digit suffix uses an equivalent glob in lfind. Sort and normalize paths before comparing. |
| Disk usage | usage.kn, bdu, GNU du, gdu, dust, diskus, dua | Sum the apparent sizes of 3,725 regular files on an independent copy of the source tree. No hard links. Subtract directory metadata from dust and dua outside the timed region. This measures logical bytes. Allocated disk blocks are unavailable in Kern's task API. Memory is the median of Linux wait4 peak RSS readings. |
| JSON | records.kn, jq, bjq | 235,000 generated log objects (21,839,530 bytes). Extract names with and without sorted keys, filter status codes of at least 400 and project three fields, or compact the stream. The final test converts 5,000 distinct key/value entries to one object. |
| Text | records.kn, mawk, bawk | One million numeric CSV rows (11,615,312 bytes). Sum column three, print column one, count by key, select three-digit 5xx codes or select 404. Sort key counts for comparison. |

The [record program](records.kn) assumes the exact input schema and bounded sizes. It is specialized for unescaped strings, fixed key order, spacing and numeric fields. It uses direct byte checks for the fixed pattern. The other tools interpret general queries. [usage.kn](usage.kn) assumes a stable tree of ordinary files and directories. These fixtures do not establish full jq, awk or du compatibility.

## Reproduction

The search rows except compression, plus JPEG and link discovery, use the [30-round archive](../../docs/blood.md#cached-byte-search). The other rows use one warmup and seven measured rounds per program in seeded shuffled order. Each case uses the same inputs for all programs. The runner checks the complete normalized output after every invocation, rejects mismatches and records the median elapsed time in the CSV. A shared laptop can vary between studies.

1. Run `make kern` and prepare the tree and big fixtures with [the search runner](../blood/published.py). Put the checksum-verified Linux x86-64 tools in `.research/blood/NAME-files/NAME` for bgrep 0.1.7, bfd 0.1.2 and bdu, bjq, bawk 0.1.1.
2. Place gdu 6.0.0, dust 1.2.8, diskus 0.9.0, dua 3.1.1 and mawk 1.3.4.20250131 under `.research/cli/usr/bin`. Use GNU du, jq, rg, fd, zstd, Bash, a C compiler and bubblewrap on Linux. Check binary hashes in the samples.
3. Run `python3 -m evaluation.cli.measure --smoke` to test output agreement in build/cli. Run without the flag to refresh bench/cli.json. Run `make site` to generate the chart data and tables and `make site-check` to validate them.
