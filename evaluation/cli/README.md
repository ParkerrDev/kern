# Command-line benchmarks

[Results](../../docs/cli.csv) · [New samples](../../bench/cli.json) · [Earlier samples](../../bench/blood-lanes.jsonl) · [Runner](measure.py)

The five groups follow the workload categories on the [reference homepage](https://blood-lang.org/). All results on the Metal site come from the same Intel Core i9-14900HX Linux laptop. These are local adaptations with different inputs, tool versions and concurrency. They measure programs, including startup and output. They do not rank the languages as a whole.

| Group | Implementations | Input and checks |
| --- | --- | --- |
| Search | lgrep, ripgrep, bgrep | 3,725 files from the pinned Rust source tree. An explicit list for text search, lfind for listing. The compressed case uses 40 generated Zstandard files and includes the external zstd pipeline for Metal. Binary size excludes that dependency. |
| Find files | lfind, fd, bfd | 395,600 entries including hidden paths, links and empty JPEG files. Default excludes hidden paths. The digit suffix uses an equivalent glob in lfind. Sort and normalize paths before comparing. |
| Disk usage | usage.kn, bdu, GNU du, gdu, dust, diskus, dua | Sum the apparent sizes of 3,725 regular files on an independent copy of the source tree. No hard links. Subtract directory metadata from dust and dua outside the timed region. This measures logical bytes. Allocated disk blocks are unavailable in Metal's task API. Memory is the median of Linux wait4 peak RSS readings. |
| JSON | records.kn, jq, bjq | 235,000 generated log objects (21,839,530 bytes). Extract names with and without sorted keys, filter status codes of at least 400 and project three fields, or compact the stream. The final test converts 5,000 distinct key/value entries to one object. |
| Text | records.kn, mawk, bawk | One million numeric CSV rows (11,615,312 bytes). Sum column three, print column one, count by key, select three-digit 5xx codes or select 404. Sort key counts for comparison. |

The [record program](records.kn) assumes the exact input schema and bounded sizes. It is specialized for unescaped strings, fixed key order, spacing and numeric fields. It uses direct byte checks for the fixed pattern. The other tools interpret general queries. [usage.kn](usage.kn) assumes a stable tree of ordinary files and directories. These fixtures do not establish full jq, awk or du compatibility.

## Reproduction

The search rows except compression, plus JPEG and link discovery, use the [30-round archive](../../docs/blood.md#cached-byte-search). The other rows use one warmup and seven measured rounds per program in seeded shuffled order. Each case uses the same inputs for all programs. The runner checks the complete normalized output after every invocation, rejects mismatches and records the median elapsed time in the CSV. A shared laptop can vary between studies.

1. Run `make metal` and prepare the tree and big fixtures with [the search runner](../blood/published.py). Put the checksum-verified Linux x86-64 tools in `.research/blood/NAME-files/NAME` for bgrep 0.1.7, bfd 0.1.2 and bdu, bjq, bawk 0.1.1.
2. Place gdu 6.0.0, dust 1.2.8, diskus 0.9.0, dua 3.1.1 and mawk 1.3.4.20250131 under `.research/cli/usr/bin`. Use GNU du, jq, rg, fd, zstd, Bash, a C compiler and bubblewrap on Linux. Check binary hashes in the samples.
3. Run `python3 -m evaluation.cli.measure --smoke` to test output agreement in build/cli. Run without the flag to refresh bench/cli.json. Run `make site` to generate the chart data and tables and `make site-check` to validate them.

## Compare the streaming record processor

[stream.kn](stream.kn) reads up to 64 KiB at a time. It processes complete rows and moves a partial last row to the front. A long row can span many reads. The entries workload still needs a whole JSON array. The original 32 MiB input limit and two large virtual buffers remain. The memory measurement covers resident pages. Valid rows may already have been written when a later row fails.

Build the compiler and run the [independent output checks](test_stream.py) with Python 3.10 or newer. For the paired measurement, install the pinned bjq, bawk and mawk binaries in the paths above and use the recorded jq version with bubblewrap and a C compiler. The comparison needs only the text and JSON tools. It regenerates the three inputs in a temporary directory. Choose an available CPU and a fresh path.

```sh
make metal
python3 -m unittest evaluation.cli.test_stream
nice -n 15 python3 -m evaluation.cli.compare --cpu 2 --rounds 31 build/records.json
python3 -m evaluation.observe report build/records.json.host.json
```

[The runner](compare.py) verifies the fixture, timer, original source and peer executable hashes against the [archive](../../bench/cli.json). It builds both Metal tasks with the same compiler and flags. Each block shuffles all 40 processes. The timer runs inside bubblewrap. Every output must match the archived digest after the original count normalization. Two warmup blocks precede the retained blocks. The report divides each streaming cost by the peer cost. The peer named Metal is the [original task](records.kn). Ratios cover 90 comparisons together, with 10,000 paired bootstrap draws and a Bonferroni correction. Repeated inputs, correlated load, output buffering and different parser coverage limit the interpretation. The private process trace stays local. The report leaves the published samples unchanged.

## Replay on 17 December 2026 UTC

[Raw measurements](../../bench/cli-recheck.json) · [All 72 comparisons](../../docs/blood-recheck.csv) · [Earlier build](../../docs/blood-typed.csv)

The [new run](recheck.py) rebuilds the five Metal utilities at `01bd4902`. It keeps the type-restricted study’s inputs, commands, flags, timer, answers and Blood binaries. The implementation may differ between tools. These 24 tasks stay separate from the matched index. The first two blocks warm up each program. The next 60 count toward medians and simultaneous intervals. The raw file lists the observed host conditions. This run recorded CPU and I/O pressure, CPU and GPU throttling and monitoring overhead above 10% of one core. The local study has no independent score.

Prepare the pinned fixtures and tools as above. Keep the detailed host report private. Substitute two available logical CPUs.

```sh
mkdir -p build/recheck/frozen
git archive 01bd4902 Makefile src native utilities | tar -xf - -C build/recheck/frozen
make -j1 -C build/recheck/frozen slop
nice -n 12 taskset -c 24,25 python3 -B -m evaluation.observe run -o build/recheck/host.json -- \
  python3 -B -m evaluation.cli.recheck --frozen build/recheck/frozen build/recheck/run.json
python3 -B -m evaluation.observe report build/recheck/host.json
```

## Type-restricted size queries

[2,976 launches](../../bench/cli-typed.json) · [72 comparisons](../../docs/blood-typed.csv) · [All 24 commands](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=utilities#compare)

The [runner](typed.py) repeats the full [directory lookup study](#deferred-directory-lookups). The new walker can skip measuring a directory when a required type excludes it. This replay also includes the [updated byte-copy routine](../micro/copy_tiles.md). The other four utility sources stayed the same, but all five Metal executables changed. The commands, timer, reference outputs, input hashes and Blood binaries remain pinned. Each study uses its own 72-comparison adjustment. It does not adjust across iterations of development.

```sh
mkdir -p build/typed/{frozen,tmp}
git archive 4c83209 Makefile src native utilities | tar -xf - -C build/typed/frozen
export TMPDIR="$PWD/build/typed/tmp"
make -j1 -C build/typed/frozen slop
nice -n 18 ionice -c 3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/typed/run.host.json -- \
  python3 -B -m evaluation.cli.typed --frozen build/typed/frozen build/typed/run.json
python3 -B -m evaluation.observe report build/typed/run.host.json
```

## Deferred directory lookups

[All observations](../../bench/cli-lookup.json) · [72 estimates](../../docs/blood-lookup.csv) · [Directory lookup build](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=lookup#compare)

Use the [same setup](#five-utilities-on-one-revision), including two available logical CPUs. The [replay](lookup.py) inherits the command lines, randomization, sample count and input checks. Only the lfind program and its source changed among the timed programs. Use a new output folder for every run.

```sh
mkdir -p build/lookup/{frozen,tmp}
git archive 92c0e3c Makefile src native utilities | tar -xf - -C build/lookup/frozen
export TMPDIR="$PWD/build/lookup/tmp"
make -j1 -C build/lookup/frozen slop
nice -n 18 ionice -c 3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/lookup/run.host.json -- \
  python3 -B -m evaluation.cli.lookup --frozen build/lookup/frozen build/lookup/run.json
python3 -B -m evaluation.observe report build/lookup/run.host.json
```

The website and CSV average the middle two values to report each median. The distribution summaries inside the raw intervals use nearest ranks. The intervals themselves estimate paired geometric means.

For each build the runner pairs Metal and Blood inside each measured block. The two builds ran at different times. Compare their raw medians descriptively. Do not treat them as paired observations of a code change. The two all-paths commands use identical Metal arguments and different bfd flags. Both remain in the adjustment across 72 comparisons. The directory view selects the seven bfd commands from that family. The separate source listing uses lfind against bgrep.

## Five utilities on one revision

[Each launch](../../bench/cli-utilities.json) and the [72 estimates](../../docs/blood-utilities.csv) cover the same 24 tasks as the [earlier study](#one-build-across-all-24-commands). Reuse its prerequisites, including the pinned tree, released Blood tools, Linux sandbox, two logical CPUs and system tools. Keep temporary files on disk under the checkout.

```sh
mkdir -p build/utilities/{frozen,tmp}
git archive f68054e Makefile src native utilities | tar -xf - -C build/utilities/frozen
export TMPDIR="$PWD/build/utilities/tmp"
make -j1 -C build/utilities/frozen slop
nice -n 18 ionice -c 3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/utilities/run.host.json -- \
  python3 -B -m evaluation.cli.utilities --frozen build/utilities/frozen build/utilities/run.json
python3 -B -m evaluation.observe report build/utilities/run.host.json
```

The [command definitions](utilities.py) pin the five source files, generated executables and command arguments. The [shared runner](joint.py) checks the originals for generated inputs, directory inventory, reference results, system tools, timer and peer binaries. The compiler digest varies with the build path. The timed executable digests must match. Replace the processor numbers with two available logical CPUs on the test host.

lfields takes a comma as input delimiter and a space as output delimiter. ljson takes paths, predicates and output modes on the command line. lgrep decodes each of the same 40 Zstandard files directly. lfind supplies the path-only listing as well as the directory queries. Both disk tools receive `-s -j 2 -b tree`. Their full output must be the exact byte total, a tab, the path and a newline. This replaces the older comparison with a ranked JSON report. All other Blood commands are unchanged.

Two warmups and 60 measured blocks give 2,976 launches. Each block shuffles all 24 tasks and the two peers within each task. The checks run after timing and before the next launch. Directory results and grouped counts use multisets. The search, text and JSON checks use the [same output rules](#one-build-across-all-24-commands). Peak RSS refers to the largest process. Per-command medians and adjusted intervals are recomputed from the archived observations by `make -j1 site-check`. The CSV excludes warmups and gives paired Metal / Blood ratios. A simultaneous interval containing one is inconclusive. This local comparison has no acceptance score.

## Native decoder replay

Start with the [Zstandard prerequisites](#zstandard-search). Choose two available logical CPUs. Both lgrep programs use the same compiler, ordered input files and direct decoding. The previous program is the first in-process version. Bash and the external zstd decoder are outside both timed lgrep commands.

```sh
mkdir -p build/codec/frozen
git archive 0178c561f6b7637806679735526a4f34ede7140f Makefile src native utilities/lgrep.kn | tar xf - -C build/codec/frozen
git show 97023f4ba4ec423d7383b7d1360d3fd739468bb8:utilities/lgrep.kn >build/codec/frozen/previous.kn
make -s -j1 -C build/codec/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/codec/run.host.json -- \
  python3 -B -m evaluation.cli.codec --frozen build/codec/frozen build/codec/run.json
python3 -B -m evaluation.observe report build/codec/run.host.json
```

The [runner](codec.py) reuses the original generated inputs, compressed hashes and ordered Python results. The [replay checks](../../tests/benchmarks.py) require the earlier executable to match the original in-process lgrep byte for byte. The [trials](../../bench/cli-codec.json) include all 768 launches. The [CSV](../../docs/blood-codec.csv) reports 54 simultaneous intervals for elapsed time, CPU time and peak RSS.

## Zstandard search

Use the [byte regex prerequisites](#byte-regular-expressions), the pinned source tree, Bash and zstd 1.6.0. Choose two available logical CPUs and a fresh output path. The first CPU runs the programs and the second supervises them.

```sh
mkdir -p build/zstandard/frozen
git archive 97023f4ba4ec423d7383b7d1360d3fd739468bb8 Makefile src native utilities/lgrep.kn | tar xf - -C build/zstandard/frozen
git show 2e2722e4a482abdafd43afe102f46e0ae761fc12:utilities/lgrep.kn >build/zstandard/frozen/previous.kn
make -s -j1 -C build/zstandard/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/zstandard/run.host.json -- \
  python3 -B -m evaluation.cli.zstandard --frozen build/zstandard/frozen build/zstandard/run.json
python3 -B -m evaluation.observe report build/zstandard/run.host.json
```

The [runner](zstandard.py) reconstructs the earlier 40-file input, encodes the same records as one stream and splits a source sample two ways. It also covers repeated lines and Base64 records. Every file ends with LF so the Bash pipeline preserves line boundaries. Zstandard compression happens before timing. Python selects complete lines containing `fn` followed by a space from the original bytes. Each invocation must reproduce their ordered SHA-256 and count. The [archive](../../bench/cli-zstandard.json) records input and binary hashes, two warmups and 30 measured blocks of 24 commands. The [CSV](../../docs/blood-zstandard.csv) contains all 54 adjusted comparisons. For the pipeline, peak RSS reflects the largest individual process measured by `wait4`.

## Regular expression alternatives

Follow the [byte regex prerequisites](#byte-regular-expressions) for the pinned source files, tool versions and permissions. Pick two available logical CPUs and a fresh output location. The runner pins the programs to the first CPU and runs the supervisor on the second.

```sh
mkdir -p build/choices/frozen
git archive 2e2722e4a482abdafd43afe102f46e0ae761fc12 Makefile src native utilities/lgrep.kn | tar xf - -C build/choices/frozen
git show 42e563951013ac94e58e6c6fb13900cd22bc262f:utilities/lgrep.kn >build/choices/frozen/previous.kn
make -s -j1 -C build/choices/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/choices/run.host.json -- \
  python3 -B -m evaluation.cli.choices --frozen build/choices/frozen build/choices/run.json
python3 -B -m evaluation.observe report build/choices/run.host.json
```

Both lgrep programs use the same compiler and flags. The [twelve local patterns](choices.py) include unions of literals, boundaries, anchors, character classes and controls that can already use a common literal. Blood and ripgrep use their default byte regex engines with Unicode disabled. Every command receives all 3,725 paths in the same order. The [reference](regex.py) uses Python byte expressions and checks the count and SHA-256 of the complete ordered output. Two warmups and 30 measured blocks of 48 commands yield [1,536 launches](../../bench/cli-choices.json). The [CSV](../../docs/blood-choices.csv) includes patterns, line counts, medians, ratios and 108 simultaneous intervals. The [previous build](../../bench/cli-recursive.json) is a separate control.

## Recursive search

Use the [byte regex prerequisites](#byte-regular-expressions) with the same pinned tree and Linux tools. The [runner](recursive.py) verifies the tree, then passes a single directory to each tool. It requires a filesystem supporting symlinks and FIFOs. Pick two available logical CPUs and a new output location.

```sh
mkdir -p build/recursive/frozen
git archive 42e563951013ac94e58e6c6fb13900cd22bc262f Makefile src native utilities/lgrep.kn | tar xf - -C build/recursive/frozen
make -s -j1 -C build/recursive/frozen slop
git show 7aa5c149433b5922dc8d9734a2905aef93a1b366:utilities/lgrep.kn >build/recursive/prior.kn
build/recursive/frozen/slop build build/recursive/prior.kn --io --workers --opt --no-solver -o build/recursive/prior
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/recursive/run.host.json -- \
  python3 -B -m evaluation.cli.recursive --frozen build/recursive/frozen build/recursive/run.json
python3 -B -m evaluation.observe report build/recursive/run.host.json
```

The `tree` fixture has 3,725 files. The `project` fixture mounts that same tree read-only under `src` and adds nine files, including nested ignore rules. It also contains a Git marker, a file link, a directory loop and a FIFO. Inputs report total regular file bytes and records before filtering. A reference selects paths with independent predicates, sorts by component and computes the exact expected stream, including filenames and final LF. Every launch checks count, exit status and SHA-256.

These are local commands inspired by [bgrep](https://blood-lang.org/bgrep). lgrep uses `-r -H -j1` and the other tools use `--no-config --no-unicode --sort path -a -H -j1` with their default regex mode in place of `-E`. The [archive](../../bench/cli-recursive.json) includes exact commands, binary hashes, two warmups and 30 timed blocks of 48 launches. The [CSV](../../docs/blood-recursive.csv) names the output unit and reports simultaneous intervals across all 96 comparisons. The size check reproduced the earlier [lookaround executable](../../bench/cli-lookaround.json) with the same compiler.

## Symbol names in 12 languages

Use the [peer setup](#masked-byte-pairs) and [run_unicode_set](#multiple-unicode-patterns) function. The [reserved fixture](annotation_inputs.py) reads names and keywords from CLDR 46. Each search scans the whole file in order. The [original runner](annotations.py) pins the input, pattern files, output hashes and commands. The [retest](glyphs.py) retains those pins and changes the builds. The first run used the packed scanner. The retest used that same executable as its previous version.

```sh
mkdir -p build
curl -fLsS https://www.unicode.org/Public/cldr/46/core.zip -o build/cldr-46.zip
python3 -B -m unittest evaluation.cli.test_annotations evaluation.cli.test_catalog
run_unicode_set annotations 5d19886434fa06d1d5a2ede5fae3583c00fe9c2c 8de9f6c31fbe49a3f384078b0888f4ee769144e6
run_unicode_set glyphs accecc87d3bc6a9ce755b9ace20d1b087991ec66 5d19886434fa06d1d5a2ede5fae3583c00fe9c2c
TMPDIR="$PWD/build/glyphs/tmp" nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.cli.catalog_probe \
  --annotations --frozen "$PWD/build/glyphs/frozen" > build/glyphs/probe.json
cmp build/glyphs/probe.json bench/cli-annotations-probe.json
```

The counters run separately from the timer. The [results](../../docs/blood-architecture.md#symbol-names-in-12-languages) give adjusted intervals for both runs, including unresolved comparisons.

## Combined Unicode retest

Use the [catalog downloads](#character-and-locale-catalogs), peer setup and [run_unicode_set](#multiple-unicode-patterns) function below. The [joint runner](packed.py) checks 12 catalog searches and 22 project searches in one randomized schedule. All inputs were known. The compiler image, previous executable, timer and peers match the prior retests. The two Metal sources use the same build flags.

```sh
run_unicode_set packed 5d19886434fa06d1d5a2ede5fae3583c00fe9c2c 8de9f6c31fbe49a3f384078b0888f4ee769144e6
TMPDIR="$PWD/build/packed/tmp" nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.cli.index_probe \
  --frozen "$PWD/build/packed/frozen" > build/packed/probe.json
cmp build/packed/probe.json bench/cli-packed-probe.json
```

The separate diagnostic run covers the project queries. It checks the transition at 40 indexed patterns, the last bucket, inverted output and two scalar restarts before recording the counters. The timing binaries contain no probes. The [archive](../../bench/cli-packed.json) preserves the standard bootstrap output and a supplemental set with 61,200 draws. That gives five ranks per tail at the 306-comparison correction. The [CSV](../../docs/blood-packed.csv) and [website](https://parkerrdev.github.io/metal-lang/?compare=Blood&rows=packed#compare) use the supplemental intervals. See the [results and limits](../../docs/blood-architecture.md#packed-unicode-search-index).

## Character and locale catalogs

This comparison uses the [Unicode 16 database](https://www.unicode.org/Public/16.0.0/ucd/) and the [CLDR 46 core archive](https://www.unicode.org/Public/cldr/46/). See [Unicode terms of use](https://www.unicode.org/terms_of_use.html). The [generator](catalog_inputs.py) checks both downloads by SHA-256. It uses the character database as distributed. For the second input it takes language, script and territory names without alternate forms from 18 locales, with one tab-separated record per name. Each line contains the locale, group, key and original display name.

Each process reads a pattern file with `-f` and searches a full input from standard input using `-Fi`. Hash order determines the distinct patterns. Longer code lists contain the shorter lists. A code search matches the hexadecimal text and a semicolon anywhere in a record. A locale selection limits the patterns only. The last search inverts selection with `-v`. The reference walks a trie of Unicode scalars after simple case folding. It checks the count and ordered hash of the original output lines before keeping any timing.

Use the [same peer setup](#masked-byte-pairs) and [shell function](#multiple-unicode-patterns). Run these commands from the checkout root with a fresh output directory.

```sh
mkdir -p build
curl -fLsS https://www.unicode.org/Public/16.0.0/ucd/UnicodeData.txt -o build/UnicodeData.txt
curl -fLsS https://www.unicode.org/Public/cldr/46/core.zip -o build/cldr-46.zip
python3 -B -m unittest evaluation.cli.test_catalog
run_unicode_set catalog 668494225437773bab8303cba496bef9dc2b179e c226b8b1df921b6153423724146712524db15f69
```

The [first run](../../bench/cli-catalog.json) kept all 12 searches reserved. The [retest](../../bench/cli-lexicon.json) repeats those inputs after tuning. A separate [regression check](../../bench/cli-survey.json) runs the same executables on 22 earlier project and inventory searches. Both retests rebuild the previous utility from the same source as the first catalog candidate. The compiler changed between studies. Compare both Metal versions within the retest to isolate the scanner change.

```sh
run_unicode_set lexicon 8de9f6c31fbe49a3f384078b0888f4ee769144e6 668494225437773bab8303cba496bef9dc2b179e
run_unicode_set survey 8de9f6c31fbe49a3f384078b0888f4ee769144e6 668494225437773bab8303cba496bef9dc2b179e
TMPDIR="$PWD/build/lexicon/tmp" nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.cli.catalog_probe \
  --frozen "$PWD/build/lexicon/frozen" > build/lexicon/probe.json
cmp build/lexicon/probe.json bench/cli-catalog-probe.json
```

The [counters](../../bench/cli-catalog-probe.json) use separate instrumented builds. An unindexed search can bypass these routines. Zero calls to an indexed routine then tell us nothing about the cost of the individual searches. See the [results and limitations](../../docs/blood-architecture.md#character-and-locale-catalogs) or download the [reserved results](../../docs/blood-catalog.csv), [retest](../../docs/blood-lexicon.csv) and [regression check](../../docs/blood-survey.csv).

## Shared Unicode index

Use the [same setup and shell function](#multiple-unicode-patterns) for both runs. Keep the Git history for [the earlier input sets](wide_inputs.py) and [the additional files](index_inputs.py) available. The latter generator reads the committed tools, synthesis and forms directories and writes 10,000 inventory rows. Each invocation starts in a new directory. The second run uses the first index as its previous version.

```sh
run_unicode_set indexed_before c226b8b1df921b6153423724146712524db15f69 57997978ab5938f69e4ca53bbcc24f6911a6e77a
run_unicode_set indexed 668494225437773bab8303cba496bef9dc2b179e c226b8b1df921b6153423724146712524db15f69
for module in indexed_before indexed; do
  out="$PWD/build/$module"
  TMPDIR="$out/tmp" nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.cli.index_probe \
    --frozen "$out/frozen" > "$out/probe.json"
done
```

The [probe](index_probe.py) builds separate executables with counters, checks the same ordered output and exercises bucket collisions, work limits and final loads. Compare the [first counts](../../bench/cli-indexed-before-probe.json) and [second counts](../../bench/cli-indexed-probe.json). The [CSV](../../docs/blood-indexed.csv) reports the second run. Its `reserved_first_run` column marks the six inputs held back from the initial tuning. All 22 were known before the second run.

[First samples](../../bench/cli-indexed-before.json) · [Second samples](../../bench/cli-indexed.json) · [Method and limitations](../../docs/blood-architecture.md#shared-unicode-index)

## Large Unicode pattern sets

Use the [setup and shell function below](#multiple-unicode-patterns) for the same four tools. Run from the repository root with both pinned Git archives available. The [generator](wide_inputs.py) reads committed project files and separately samples application sources in `rune`. It writes two nonoverlapping segments of the log generator. The previous utility source comes from the same revision as the Rune archive.

```sh
run_unicode_set wide c849f938f175eb92b5a302765e7ed7623c3f8cee f684568be705fae763ca971c18eb5d3ee9c3ca1b
```

[Raw samples](../../bench/cli-wide.json) · [All 144 comparisons](../../docs/blood-wide.csv) · [Method and limitations](../../docs/blood-architecture.md#large-unicode-pattern-sets)

## Multiple Unicode patterns

Use the [masked byte pair setup](#masked-byte-pairs) for the pinned bgrep and ripgrep binaries, bubblewrap, GNU objcopy and the project archive. This study reads two generated log segments and samples project files in Git archive order. It does not read the Rust source tree. Use a fresh output directory on disk for each run. Select two available CPUs. One runs the single-threaded tools and the other collects the data.

```sh
run_unicode_set() {
  module=$1
  out="$PWD/build/$module"
  mkdir -p "$out/frozen" "$out/tmp"
  git archive "$2" Makefile src native utilities/lgrep.kn | tar xf - -C "$out/frozen"
  git show "$3:utilities/lgrep.kn" > "$out/frozen/previous.kn"
  make -s -j1 -C "$out/frozen" slop
  TMPDIR="$out/tmp" nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o "$out/run.host.json" -- \
    python3 -B -m "evaluation.cli.$module" --frozen "$out/frozen" "$out/run.json"
  python3 -B -m evaluation.observe report "$out/run.host.json"
}
run_unicode_set multiple_before 491528ca6aab90ed33f3e455a654b396b34408cf 92b28d30bf346985629beb1f443f88d0632a57c5
run_unicode_set multiple_middle ccf5e3d1c920b35087f00e837ba6b50e76fb7297 491528ca6aab90ed33f3e455a654b396b34408cf
run_unicode_set multiple fd01f2a4d1a7f60cb204406bc544a659906534d1 ccf5e3d1c920b35087f00e837ba6b50e76fb7297
```

The [first run](../../bench/cli-multiple-before.json) had six development cases, six reserved sets and four single-pattern controls. The [second](../../bench/cli-multiple-middle.json) added six sets on different rows. The [third](../../bench/cli-multiple.json) reused all 22. The [CSV](../../docs/blood-multiple.csv) identifies which sets first appeared in the second run and records each pattern list as a JSON array. See the [input and output reference](multi_inputs.py) and [scope](../../docs/blood-architecture.md#multiple-unicode-patterns).

## Checking all three bytes

Use the [masked byte pair setup](#masked-byte-pairs) and the same pinned tools and source corpus. The [six new patterns](triple_inputs.py) include four generated cases and two project searches. All 22 earlier searches retain the same input and reference bytes. Choose two available CPUs and a fresh output directory.

```sh
mkdir -p build/triples/frozen build/triples/tmp
export TMPDIR="$PWD/build/triples/tmp"
git archive d112376ef5d438411a7a30446190ed16fb632802 Makefile src native utilities/lgrep.kn | tar xf - -C build/triples/frozen
git show f4b7c7ea2b1d47ca6d78d93c49bb1d14ae0cc111:utilities/lgrep.kn > build/triples/frozen/previous.kn
make -s -j1 -C build/triples/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/triples/run.host.json -- \
  python3 -B -m evaluation.cli.triples --frozen build/triples/frozen build/triples/run.json
python3 -B -m evaluation.observe report build/triples/run.host.json
python3 -B -m evaluation.cli.triple_probe --frozen build/triples/frozen
```

The [runner](triples.py) retains all 3,584 launches. The [counter](triple_probe.py) builds separate executables and verifies output before comparing the number of full checks. The [archive](../../bench/cli-triples.json) stores the ordinary 10,000-draw result in `intervals`. All 252 simultaneous bounds are null at this resolution. The [CSV](../../docs/blood-triples.csv) uses the additional 50,400-draw analysis in `supplemental`. See the [method and limits](../../docs/blood-architecture.md#checking-all-three-bytes).

## Masked byte pairs

Follow [Reproduction](#reproduction) for bgrep 0.1.7, ripgrep 16.0.0, a C compiler, bubblewrap and the pinned Rust tree. Use Linux x86-64, GNU objcopy, a checkout containing both revisions below and a new output directory on disk. The runner [streams selected files](stream_inputs.py) from `git archive` in archive order, appends LF to unterminated final lines and checks the 10,260,125-byte result by SHA-256. The six reserved patterns search that stream. The other 16 use the unchanged [long search fixtures](#long-unicode-searches).

```sh
mkdir -p build/streams/frozen build/streams/tmp
export TMPDIR="$PWD/build/streams/tmp"
git archive 26990e6c08d1801ea84aa76d4afc34e78e6b3bdb Makefile src native utilities/lgrep.kn | tar xf - -C build/streams/frozen
git show 0f42e33266a16623a1c28454442bf1579e66bd60:utilities/lgrep.kn > build/streams/frozen/previous.kn
make -s -j1 -C build/streams/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/streams/run.host.json -- \
  python3 -B -m evaluation.cli.streams --frozen build/streams/frozen build/streams/run.json
python3 -B -m evaluation.observe report build/streams/run.host.json
```

Choose two available CPUs. The first runs each single-threaded tool and the second runs the collector. Both lgrep sources use the same compiler and flags. The [runner](streams.py) checks the exact matching line count and ordered output hash on every launch. Two warmups and 30 measured rounds per pattern produce 2,816 launches. See the [samples](../../bench/cli-streams.json), [198 comparisons](../../docs/blood-streams.csv) and [limitations](../../docs/blood-architecture.md#masked-byte-pairs).

## Long Unicode searches

Follow [Reproduction](#reproduction) for bgrep 0.1.7, ripgrep 16.0.0, the pinned Rust tree, bubblewrap and the C compiler. Use a Linux x86-64 host with two available logical CPUs, GNU objcopy and a fresh output directory on disk. The [inputs](phrase_inputs.py) include 7,155,158 bytes of generated log lines, 3,186,688 bytes of repeated text and a 73,000,322-byte stream from the Rust fixture. The runner appends a line feed to unterminated final lines. It checks every tool against the original ordered bytes selected by Python using the C and S mappings in [Unicode 16](../../text/CaseFolding-16.0.0.txt).

```sh
mkdir -p build/phrases/frozen build/phrases/tmp
export TMPDIR="$PWD/build/phrases/tmp"
git archive f18a932e60916eba76e9451cdd0e38318934a410 Makefile src native utilities/lgrep.kn | tar xf - -C build/phrases/frozen
git show 29727027b23bd0123aa3cde4e84e1a89b73b9609:utilities/lgrep.kn > build/phrases/frozen/previous.kn
make -s -j1 -C build/phrases/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/phrases/run.host.json -- \
  python3 -B -m evaluation.cli.phrases --frozen build/phrases/frozen build/phrases/run.json
python3 -B -m evaluation.observe report build/phrases/run.host.json
```

For the [first run](../../bench/cli-phrases-before.json), use fresh paths, replace the `git archive` revision with `8bdb3d308b35d0db0bc2fbc4a6705d351d00b1d4` and replace `-m evaluation.cli.phrases` with `-c 'from evaluation.cli.phrases import before; before.run("First long search study")'`. Keep the `git show` revision unchanged. Each compiler builds both versions of lgrep. The [second run](../../bench/cli-phrases.json) includes changes to both the search program and the native runtime. Both runs use two warmups and 30 measured rounds per search with the same shuffle. The [CSV](../../docs/blood-phrases.csv) contains 144 comparisons for the second run. See [results and limits](../../docs/blood-architecture.md#long-unicode-searches).

## Unicode fixed strings

Use the Linux x86-64 tools from [Reproduction](#reproduction), including bgrep 0.1.7, ripgrep 16.0.0, bubblewrap and a C compiler. The [runner](folding.py) generates a 9,741,794-byte multilingual log on disk. It reads the [Unicode data](../../text/CaseFolding-16.0.0.txt) independently of the executable, applies the C and S mappings in Python and records the count and SHA-256 of all matching lines in order. Every launch must return the correct bytes and status. Select two available logical CPUs and a fresh output path.

```sh
mkdir -p build/folding/frozen build/folding/tmp
export TMPDIR="$PWD/build/folding/tmp"
git archive 66e00c1175d7bc0b5093a2234ea4a00c25ca4da9 Makefile src native utilities/lgrep.kn | tar xf - -C build/folding/frozen
make -s -j1 -C build/folding/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/folding/run.host.json -- \
  python3 -B -m evaluation.cli.folding --frozen build/folding/frozen build/folding/run.json
python3 -B -m evaluation.observe report build/folding/run.host.json
```

The [first run](../../bench/cli-folding-before.json) used `dfa562bec12000911b1ede7cd1d4b1f87d3f1b79`. To replay it, substitute that revision, use fresh paths and replace `-m evaluation.cli.folding` with `-c 'from evaluation.cli.folding import before; before.run("Unicode search before lead filtering")'`. The [second run](../../bench/cli-folding.json) keeps the same input, reference, peer binaries, compiler image and order. Both runs use two warmups and 30 shuffled measured rounds per pattern. The [CSV](../../docs/blood-folding.csv) gives medians and paired geometric mean ratios with simultaneous 95% intervals across 90 comparisons in the second run. These are local development cases used for tuning. See [results and limitations](../../docs/blood-architecture.md#unicode-fixed-strings).

## Assertions beside a separator

Follow the [byte regex prerequisites](#byte-regular-expressions) for the pinned Rust library tree, ordered file list and trusted bgrep 0.1.7 executable. Set `BGREP` to its path. The [six searches](separators.py) check exit status, empty stderr, line count and the digest of the ordered output against the [Python oracle](regex.py). No timing or acceptance score is recorded.

```sh
make -j1 grep-test
python3 -B tests/lgrep.py build/lgrep --bgrep "$BGREP"
python3 -B -m evaluation.cli.separators --lgrep build/lgrep --bgrep "$BGREP" > build/separators.json
diff -u bench/cli-separators.json build/separators.json
```

The [archive](../../bench/cli-separators.json) includes binary hashes. A different build can give the same answers with different executable bytes. Compare the `inputs` and `matched` sections separately in that case.

## Repeated text with context checks

Follow the [byte regex prerequisites](#byte-regular-expressions) for the Linux tools, source tree and ordered file list. Choose two available CPU IDs on your host. The first runs each command and the other runs the collector. Select a new output directory for each replay.

```
mkdir -p build/guards/frozen build/guards/tmp
export TMPDIR="$PWD/build/guards/tmp"
git archive fa581e0d7b2e885ec41f49425199e8ce1dfe92bb Makefile src native utilities/lgrep.kn | tar xf - -C build/guards/frozen
make -s -j1 -C build/guards/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/guards/run.host.json -- \
  python3 -B -m evaluation.cli.guards --frozen build/guards/frozen build/guards/run.json
python3 -B -m evaluation.observe report build/guards/run.host.json
```

The [15 local queries](guards.py) combine one backreference with lookahead or lookbehind. All three programs use byte matching, one worker and the same 3,725 paths. [Python](regex.py) independently selects each LF record, prefixes its filename and hashes the complete ordered output. The [runner](paired.py) checks the full hash, line count and exit code on every launch. It also checks the compiler image, executable, source, fixture and command hashes.

The [archive](../../bench/cli-guards.json) includes two warmups followed by 30 measured blocks. Each block shuffles the 15 patterns and the order of the three tools per pattern. The [CSV](../../docs/blood-guards.csv) reports medians and paired geometric mean ratios with simultaneous 95% intervals across all 90 comparisons. Values below one favor Metal. This study measures the three released or frozen programs on warm files. It does not establish general regex support or performance on unseen patterns.

## Lookahead and lookbehind

Use the [byte regex prerequisites](#byte-regular-expressions), including the pinned Linux builds and ordered paths. The local ripgrep reported PCRE2 10.45 with JIT support. Pick two available logical CPUs and a new output location.

```sh
mkdir -p build/lookaround/frozen
git archive 7aa5c149433b5922dc8d9734a2905aef93a1b366 Makefile src native utilities/lgrep.kn | tar xf - -C build/lookaround/frozen
make -s -j1 -C build/lookaround/frozen slop
git show e16135b305cf28970436ff27cd385834b39f40c7:utilities/lgrep.kn >build/lookaround/prior.kn
build/lookaround/frozen/slop build build/lookaround/prior.kn --io --workers --opt --no-solver -o build/lookaround/prior
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/lookaround/run.host.json -- \
  python3 -B -m evaluation.cli.lookaround --frozen build/lookaround/frozen build/lookaround/run.json
python3 -B -m evaluation.observe report build/lookaround/run.host.json
```

The [twelve local expressions](lookaround.py) cover positive and negative checks in both directions. [Blood’s report](https://blood-lang.org/bgrep) identifies the workload categories. The local expressions and corpus differ from the upstream experiment. Each launch uses `-P`, byte semantics, a single worker and the same 3,725 paths. Python independently checks the exact output. Two warmups and 30 measured blocks each contain 36 launches in shuffled order. The [CSV](../../docs/blood-lookaround.csv) includes the expressions, line counts and 72 simultaneous comparisons. The separate size check rebuilt the [previous lgrep](../../bench/cli-backrefs.json) with the same compiler, reproducing its binary hash.

## Searches for repeated text

Use the [byte regex prerequisites](#byte-regular-expressions). Verify that `rg --pcre2-version` reports PCRE2 with JIT support. The local run used PCRE2 10.45. Keep the 3,725 paths in the same order. Pick two available logical CPUs. The timer and each search use a single CPU while the harness uses the other.

```sh
mkdir -p build/backrefs/frozen
git archive e16135b305cf28970436ff27cd385834b39f40c7 Makefile src native utilities/lgrep.kn | tar xf - -C build/backrefs/frozen
make -s -j1 -C build/backrefs/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/backrefs/run.host.json -- \
  python3 -B -m evaluation.cli.backrefs --frozen build/backrefs/frozen build/backrefs/run.json
python3 -B -m evaluation.observe report build/backrefs/run.host.json
```

The [eight patterns](backrefs.py) include `(\w+) == \1` and `(\w+)\s+\1\b` from [Blood’s comparison](https://blood-lang.org/bgrep). The six others exercise word boundaries and punctuation. Every command uses `-P`. The [lgrep grammar](../../docs/tasks.md#repeated-text) permits one repeated capture. The other tools use byte mode with Unicode disabled. The Python reference checks the full stream including path prefixes and final LF on each invocation. Two warmup blocks and 30 measured blocks each contain 24 launches in shuffled order. The [CSV](../../docs/blood-backrefs.csv) reports all 48 simultaneous comparisons.

## Searches without fixed text

Use the [byte regex prerequisites](#byte-regular-expressions) with the same pinned files and three tools. A fourth executable builds the earlier lgrep source with the current study compiler. Use the two revisions below and two available logical CPUs.

```sh
mkdir -p build/runs/frozen
git archive 8a175eb11110690d4f8048879d9cfea322099456 Makefile src native utilities/lgrep.kn | tar xf - -C build/runs/frozen
git show 09f4fc04bdb99c61d0833a684a567869ccfdf127:utilities/lgrep.kn >build/runs/frozen/previous.kn
make -s -j1 -C build/runs/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/runs/run.host.json -- \
  python3 -B -m evaluation.cli.runs --frozen build/runs/frozen build/runs/run.json
python3 -B -m evaluation.observe report build/runs/run.host.json
```

The [eight local patterns](runs.py) each require a run of bytes from a set. The same Python reference and ordered source list check every invocation. The two warmup blocks and 30 measured blocks each contain 32 launches. The [CSV](../../docs/blood-runs.csv) reports all 72 simultaneous comparisons over three peers and three metrics.

- `\d{5,}` matches five or more digits.
- `\b[A-Z]{5,}\b` matches uppercase words.
- `^[ \t]{28,}[^ \t]` matches deep indentation.
- `[\x80-\xff]{3,}` matches three or more high bytes.
- `[!?@#$%&*]{3,}` matches symbol runs.
- `[a-z][A-Z]{3}[a-z]` matches uppercase inside lowercase.
- `\b[A-Z][A-Z0-9_]{4,}[0-9]\b` matches uppercase names ending in digits.
- ``[!-/:-@\[-`{-~]{4,}$`` matches trailing punctuation.

## Byte regular expressions

Prepare the 3,725 files and ordered `files.txt` with the [search runner](../blood/published.py). The [study](regex.py) needs `build/bench-blood/tree` and `build/bench-blood/files.txt` only. Use the pinned Linux x86-64 bgrep 0.1.7 and ripgrep 16.0.0 from the [reproduction steps](#reproduction), bubblewrap, a C compiler and two available logical CPUs. Choose a fresh output path on disk.

```sh
mkdir -p build/regex/frozen
git archive 09f4fc04bdb99c61d0833a684a567869ccfdf127 Makefile src native utilities/lgrep.kn | tar xf - -C build/regex/frozen
make -s -j1 -C build/regex/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/regex/run.host.json -- \
  python3 -B -m evaluation.cli.regex --frozen build/regex/frozen build/regex/run.json
python3 -B -m evaluation.observe report build/regex/run.host.json
```

The first CPU runs one command at a time. The second runs the driver. Two warmup blocks precede 30 paired blocks with shuffled workloads and tool order. Each invocation receives an identical ordered argument list after the pattern. The archive stores the common list by digest. The runner verifies the tree and list before and after timing. Python byte patterns independently select LF records, retaining carriage returns and adding a final LF to each selected row. Any change in output order, bytes or exit status fails the trial.

[Blood’s verification example](https://blood-lang.org/bgrep) supplies the first expression. The seven other expressions are local workloads. Each uses explicit input paths, byte semantics, one worker and filename prefixes. All timings include reading the files and writing complete results. The [CSV](../../docs/blood-regex.csv) gives paired ratios and simultaneous intervals for both peers over all 48 comparisons.

## Directory reports against bdu

Use the [disk summary prerequisites](#disk-summaries-against-bdu) and an existing [large linked tree](#whole-group-memory-on-a-large-tree). The [input builder](subtree_inputs.py) uses `build/cli/tree`, creates one small tree in the work directory and reads `build/bench-blood/big` with its original `build/bench-blood/tree`. It checks the directory counts, identities, names, allocations, input digests and per-query answers. A file system with different block accounting can fail those pins. Never substitute an easier corpus for a missing tree.

Choose two available logical CPUs. The first runs each command and the second runs the controller. Use a new output directory for each run.

```sh
mkdir -p build/subtrees/frozen build/subtrees/tmp
git archive 2c5e1a17c0dc38378ab7f38fd424d84c51e36ba3 Makefile src native utilities/ldu.pig | tar xf - -C build/subtrees/frozen
make -s -j1 -C build/subtrees/frozen slop
python3 -B -m unittest evaluation.cli.test_subtrees
TMPDIR="$PWD/build/subtrees/tmp" nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run \
  -o build/subtrees/run.host.json -- python3 -B -m evaluation.cli.subtrees \
  --frozen build/subtrees/frozen build/subtrees/run.json
python3 -B -m evaluation.observe report build/subtrees/run.host.json
```

Each process runs with `-j 1` and a read-only view of the same operand. Time includes writing the report. Outside timing, the checker compares the count and hash of all complete path and size rows, sorted as bytes. A duplicate, omitted or altered row fails. The oracle selects the bytewise least complete filename per device and inode unless `-l` is set. It credits the size to every containing directory before rounding. [The results](../../docs/blood-architecture.md#directory-reports) explain the distinction between this rule and lowest common ancestor accounting.

## Parallel directory reports against bdu

Use the [same trees](#directory-reports-against-bdu) and the same ten report definitions. Both commands now request two workers and can run on either of two logical CPUs. The checker verifies the original fixture and input fingerprints. It also checks every output in the separate memory phase. The estimates used to assign work changed during pilot runs on these inputs, so this is a retest on known workloads.

```sh
mkdir -p build/branches/frozen build/branches/tmp
git archive 2cd81eece40afd53a4621a8f8124a79d3b090943 Makefile src native utilities/ldu.pig | tar xf - -C build/branches/frozen
make -s -j1 -C build/branches/frozen slop
python3 -B -m unittest evaluation.cli.test_subtrees
TMPDIR="$PWD/build/branches/tmp" nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run \
  -o build/branches/run.host.json -- python3 -B -m evaluation.cli.branches \
  --frozen build/branches/frozen build/branches/run.json
python3 -B -m evaluation.observe report build/branches/run.host.json
```

To check the current ldu on both targets, build `build/ldu` and `build/ldu.arm` and run `python3 -B tests/ldu.py --scale build/bench-blood/big`. This also checks every worker count from one to sixteen on a separate uneven tree. The Arm checks require QEMU.

The [sampler](group_memory.py) passes stdout directly to the outer runner so reports larger than a pipe can drain during measurement. It observes the four large reports first, requiring at least ten samples with the whole group present per launch. Metal has a parent and two child processes. Blood uses threads in one process. The six shorter reports have no whole-group measurements. The timer then runs all ten reports without sampling. Both phases use two warmups and 30 measured pairs with shuffled order. The [results](../../docs/blood-architecture.md#parallel-directory-reports) separate the eight memory comparisons from the 30 timing and largest-process comparisons.

## Ranked reports with local totals

Use the [directory report prerequisites](#directory-reports-against-bdu), an unused output path and two available logical CPUs. Both Metal sources build with the same compiler. The [runner](settled.py) checks the original [ranked commands and input fingerprints](ranked_inputs.py), including both byte counts and all three ranked lists for every launch.

```sh
mkdir -p build/settled/frozen build/settled/tmp
git archive ab98ddce40835e2a3b4e1fb60c1211b71a203ef7 Makefile src native utilities/ldu.pig | tar xf - -C build/settled/frozen
git show fcec14bc12f731e0ac4a1f7eb3ba88c00e2a2426:utilities/ldu.pig > build/settled/frozen/utilities/prior.pig
make -s -j1 -C build/settled/frozen slop
python3 -B -m unittest evaluation.cli.test_ranked
TMPDIR="$PWD/build/settled/tmp" nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run \
  -o build/settled/run.host.json -- python3 -B -m evaluation.cli.settled \
  --frozen build/settled/frozen build/settled/run.json
python3 -B -m evaluation.observe report build/settled/run.host.json
```

Two additional builds report the number of bytes received from the workers in place of the internal scan time. They run once per parallel command outside the timer. Their full reports must agree after removing this one field. The count includes the framing sent through the pipes and excludes the final JSON. Worker boundaries and transfer sizes can vary with filesystem enumeration order.

The memory phase samples only the current build and Blood on the four long reports, with two warmups and 30 measured rounds. The timing phase includes the previous build for every report, with two warmups and 60 measured rounds. Within a round, both workload and program order are shuffled. Metal uses the same tie rule and output limits in both builds. The [results](../../docs/blood-architecture.md#ranking-with-local-totals) include all commands, including the serial controls. The CSV carries a baseline and a round count on every row.

## Ranked JSON reports against bdu

Use the [directory report prerequisites](#directory-reports-against-bdu) and two logical CPUs. The [twelve commands](ranked_inputs.py) were fixed in [c5dd8df](https://github.com/ParkerrDev/metal-lang/commit/c5dd8df) before implementing JSON output. The two programs receive the same arguments and read-only tree. One pair leaves worker selection automatic on two CPUs. The others request one or two workers on the same number of CPUs.

```sh
mkdir -p build/ranked/frozen build/ranked/tmp
git archive fcec14bc12f731e0ac4a1f7eb3ba88c00e2a2426 Makefile src native utilities/ldu.pig | tar xf - -C build/ranked/frozen
make -s -j1 -C build/ranked/frozen slop
python3 -B -m unittest evaluation.cli.test_ranked
TMPDIR="$PWD/build/ranked/tmp" nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run \
  -o build/ranked/run.host.json -- python3 -B -m evaluation.cli.ranked \
  --frozen build/ranked/frozen build/ranked/run.json
python3 -B -m evaluation.observe report build/ranked/run.host.json
```

The [runner](ranked.py) checks three ordered lists of sizes, the eligible path and metadata for each row, exact summary counts and both byte totals. It rejects duplicate keys and repeated paths within a list. Equal sizes may select different paths. The original checker allowed a missing clock reading expressed as JSON null. The measured builds both supply an integer, so the runner now requires a nonnegative integer. External timing includes JSON output. Parsing and comparing it happen afterwards.

Each phase shuffles pairs in two warmup rounds and 30 retained rounds. The memory phase covers the four large reports, requiring observations of one process in serial mode and the parent plus both children in parallel mode for Metal. Blood uses one process. The timing phase runs every pair without the sampler. Read the [results and limitations](../../docs/blood-architecture.md#ranked-json-reports) before comparing ratios across trees.

## Whole-group memory on a large tree

Use the [disk study prerequisites](#disk-summaries-against-bdu), including bdu 0.1.1. Use an existing `build/bench-blood/big` with the matching `build/bench-blood/tree` from the [search runner](../blood/published.py). Creating the fixture requires room for 395,600 directory entries and rebuilding it replaces those two trees. The disk runner only reads them. The structure uses 80 hard-linked copies of 3,725 Rust files plus 200 empty files and 50 symlinks per copy. The [runner](scale.py) checks each link against the original inode, verifies the original corpus by content, checks the name and block-count manifest and rechecks identities and timestamps after both phases. These allocation pins reflect Btrfs on the original host.

Choose a new output directory and two available logical CPUs. On Linux x86-64, use a Python 3 interpreter in `/usr/bin` and a private bubblewrap PID namespace with readable `smaps_rollup`.

```sh
mkdir -p build/scale/frozen
git archive f036a3533467345df8c3eb853262827a3fd8f84c Makefile src native utilities/ldu.pig | tar xf - -C build/scale/frozen
make -s -j1 -C build/scale/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/scale/run.host.json -- \
  python3 -B -m evaluation.cli.scale --frozen build/scale/frozen build/scale/run.json
python3 -B -m evaluation.observe report build/scale/run.host.json
```

In each phase, two warmups precede 30 shuffled blocks with identical arguments and CPU affinity within each pair. Each output must match the Python walk and GNU du byte for byte. The [memory sampler](group_memory.py) first launches fresh commands and sums each process's RSS and PSS. Threads share an address space and count once. The parent and each Metal worker count separately. The sampler waits for the child to switch from the interpreter to the expected executable. It checks device and inode for every executable and keeps scans only if the process list agrees before and after the reads. Per launch, the [archive](../../bench/cli-scale.json) records the two maximum sums, counts by group size and the number of missed scans. Every launch needs at least ten scans with the full group present. The sampler pauses 3 ms between scans. Reading several processes takes time, so samples can miss peaks and do not represent an atomic view.

The second phase uses the normal command timer with no memory sampler. Its `peak_kib` comes from wait4 and covers the largest process. The [CSV](../../docs/blood-scale.csv) distinguishes that value from `sampled_group_rss_kib` and `sampled_group_pss_kib`. Input bytes are apparent bytes and record counts include the root. Each phase has its own 95% simultaneous intervals with 10,000 paired bootstrap draws and Bonferroni tails, across 12 timer comparisons and eight group memory comparisons respectively. Rebuild all estimates and test the selectors with `make site-check`.

## Disk summaries against bdu

Use a separate copy of the pinned Rust tree in `build/cli/tree` as in the [disk follow-up](#disk-usage-follow-up). Install the pinned Linux x86-64 bdu binary from the [reproduction steps](#reproduction), GNU du (9.12 here), bubblewrap, binutils and a C compiler. Use two available logical CPUs and a new output directory.

```sh
mkdir -p build/space/frozen
git archive 2fae236d14819897abf9efc9dfc8d951dc3e58df Makefile src native utilities/ldu.pig | tar xf - -C build/space/frozen
make -s -j1 -C build/space/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/space/run.host.json -- \
  python3 -B -m evaluation.cli.space --frozen build/space/frozen build/space/run.json
python3 -B -m evaluation.observe report build/space/run.host.json
```

The [runner](space.py) creates 4,418 entries including the root in its second tree. Sparse files use truncation. The 64 files with data each have 33 extra names. The output must agree with both Python lstat totals by device and inode and GNU du. The [archive](../../bench/cli-space.json) pins the commands, tool images, output hashes and each tree's per-entry block counts. Replays reject different allocations, including different filesystem layouts. This run used Btrfs. On another filesystem, use the 32 archived blocks to reproduce the statistics with `make site-check`. The [CSV](../../docs/blood-space.csv) reports apparent input bytes and the number of directory entries including the root, even when the command returns allocated KiB.

Each block shuffles commands and the two implementations. Both use the same flags, read-only view and CPU affinity. The single-worker cases run on one logical CPU, the others on two. Timing starts inside the sandbox before fork and ends after wait4. It includes writing the one-line result. Peak RSS is the largest process high-water mark. The run retains two warmups and 30 measured blocks. Simultaneous intervals use 10,000 paired bootstrap draws and a Bonferroni correction for all 36 comparisons. Host observation metadata is kept with the results. The local process trace stays private.

## Eighteen bawk categories

The [runner](awk.py) covers the 18 labels on [Blood’s bawk page](https://blood-lang.org/bawk) with public programs and independently generated inputs. The [archive](../../bench/cli-awk.json) stores every argument, expected line count, input and output hash, tool hash, shuffled order and sample. Use the [field study prerequisites](#field-operations-against-bawk) and GNU awk (5.4.1 here). Choose a fresh directory and two available logical CPUs.

```sh
mkdir -p build/awk/frozen
git archive 4a85525e5a9061c2be4cd4d5cc3afcd9ac04b0fc Makefile src native utilities/lfields.kn examples/progression.pig examples/mandelbrot.pig | tar xf - -C build/awk/frozen
make -s -j1 -C build/awk/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/awk/run.host.json -- \
  python3 -B -m evaluation.cli.awk --frozen build/awk/frozen build/awk/run.json
python3 -B -m evaluation.observe report build/awk/run.host.json
```

The first six operations and literal replacement reuse the original [field programs](fields.py). The alignment test prints two right-aligned strings. The word histogram counts every field in a single-space corpus. The CSV program sums field 3 where field 2 exceeds 400. Input is unquoted. Each command can be inspected in `commands()`. The mask is a field-level digit match. These operations cover a subset of AWK.

The numerical tables adapt [frawk’s workflows](https://github.com/ezrosent/frawk/blob/master/info/performance.md). Two-column sums use fields 2 and 5. The filter uses columns 4 and 16 and the projection uses 1, 2 and 8. Grouping averages field 2 by field 6 across data rows. A conditional weighted sum uses fields 1, 3 and 5 when field 8 equals GS. Statistics use a header, a numeric column and a string column. We chose generated integers for aggregates and fixed decimal fractions for the filter. The [loop](https://github.com/benhoyt/goawk/blob/master/testdata/tt.x2_sum_loop) and [Mandelbrot](https://github.com/benhoyt/goawk/blob/master/testdata/tt.x1_mandelbrot) follow GoAWK’s ten-million-term sum and 600 by 300 grid. The plot uses a single palette string and prints all cells. No input file is needed for either computation.

The same [lfields](../../docs/fields.md) serves 16 commands. Two separately compiled Metal examples handle the computations. Blood receives AWK source on the command line. Timings include program startup, AWK parsing, input and output. They exclude ahead-of-time compilation, input generation and checking. GNU awk computes each reference in the C locale. Only the three unordered histograms and grouped results are sorted before hashing. The [paired runner](paired.py) checks output counts and SHA-256 digests on every launch. It runs two warmups and 30 measured rounds, shuffling command and executable order in each round. The child uses one CPU and the harness another. [Adjusted intervals](../../docs/blood-awk.csv) cover all 54 comparisons. Seven workloads overlap the prior study and must not be counted twice. Repeated measurements on the same generated data do not establish performance on unseen inputs.

## JSON field updates

Use the [JSON query prerequisites](#json-queries-against-bjq) for bjq 0.1.1, Linux x86-64, the sandbox and the C timer. Install jq 1.8.2 on the executable search path. The replay checks both peer executables, the Metal image, data and expected output hashes. Pick two available logical CPUs. One runs the timed programs sequentially and the other runs the collector. Use a new output location.

```sh
mkdir -p build/updates/frozen build/updates/tmp
export TMPDIR="$PWD/build/updates/tmp"
git archive 624a6fc60ee77a3e131d556029e2c58fd78e11bc Makefile src native utilities/ljson.kn | tar xf - -C build/updates/frozen
make -s -j1 -C build/updates/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/updates/run.host.json -- \
  python3 -B -m evaluation.cli.updates --frozen build/updates/frozen build/updates/run.json
python3 -B -m evaluation.observe report build/updates/run.host.json
```

The [runner](updates.py) recreates the [access and sensor fixtures](queries.py) and adds 8,193 records with optional nested metadata, empty arrays, escaped strings and nulls. Python decodes each record, changes the selected field and hashes the compact UTF-8 output including the final LF. The three programs get identical files on standard input. Both jq implementations get the same expressions. Each [ljson command](../../docs/jsonlines.md#update-one-field-per-record) selects a single path. Every launch must produce exactly the expected number of lines and the same output digest.

The [archive](../../bench/cli-updates.json) contains two warmup blocks and 30 timed blocks with shuffled query and tool order. The [CSV](../../docs/blood-updates.csv) gives the expressions, medians and adjusted intervals for elapsed time, CPU time and peak RSS. The family contains 54 paired comparisons. A ratio below one favors Metal. These generated workloads cover a subset of jq semantics.

## Multiple JSON keys

[Results](../../docs/blood-architecture.md#multiple-json-keys) · [All 54 comparisons](../../docs/blood-compound.csv) · [Raw samples](../../bench/cli-compound.json) · [Runner](compound.py)

Use the [JSON query prerequisites](#json-queries-against-bjq) with bjq 0.1.1 and jq 1.8.2 on Linux x86-64. The collector checks both peer binaries and the loaded compiler image. Choose two available logical CPUs and a new output directory. The first CPU runs the programs consecutively. The second runs the collector.

```sh
mkdir -p build/compound/frozen build/compound/tmp
export TMPDIR="$PWD/build/compound/tmp"
git archive d9ff6b2d5648838522c9fc3beac0727a62dbdea9 Makefile src native utilities/ljson.kn | tar xf - -C build/compound/frozen
make -s -j1 -C build/compound/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/compound/run.host.json -- \
  python3 -B -m evaluation.cli.compound --frozen build/compound/frozen build/compound/run.json
python3 -B -m evaluation.observe report build/compound/run.host.json
```

The access log and sensor file use the [single-key generators](groups.py). A separate generator writes 8,193 records with missing members, nulls, booleans, signed integers, quoted controls and Unicode strings. Some ties differ in their original encoding. The Python reference compares tuples of typed scalar ranks, keeps equal rows in input order and serializes every result. All three commands must return exactly that array and one final line feed. The timer stops before hashing.

We tried both an array and a comma-separated stream of fields as the key for each peer. Both produced the expected output. We chose one spelling per tool before the timed run using total elapsed time across the nine pilot queries. For example, bjq uses `group_by([.status,.method])` and jq uses `group_by(.status,.method)`. The archive includes the separate pilot samples under `pilot`. Each tool ran once per query with arrays, then once with streams. The CSV records both expressions and the Metal arguments. A pilot can favor the tested workloads. These choices do not establish the fastest spelling on other data.

The runner interleaves the three tools and nine queries in a seeded order. Each block has 27 launches. Exclude two warmup blocks from the medians and intervals. For each metric compare Metal to each peer over the remaining 30 paired rounds. The intervals use paired resampling and adjust over 54 comparisons. Peak RSS is the maximum resident size reported for the timed process. The files are warm and the laptop is shared. This run measures command execution, excluding build time and the cost of writing the programs.

## JSON grouping and ordering

Use the [JSON query prerequisites](#json-queries-against-bjq) for bjq 0.1.1, Linux x86-64, the sandbox and the C timer. Install jq 1.8.2 on the executable search path. The replay checks both peer executables, the Metal image, data and expected output hashes. Pick two available logical CPUs. One runs the timed programs sequentially and the other runs the collector. Use a new output location.

```sh
mkdir -p build/groups/frozen build/groups/tmp
export TMPDIR="$PWD/build/groups/tmp"
git archive 0f25a1916adc48fe6f57d98041ded76dafc3bcb0 Makefile src native utilities/ljson.kn | tar xf - -C build/groups/frozen
make -s -j1 -C build/groups/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/groups/run.host.json -- \
  python3 -B -m evaluation.cli.groups --frozen build/groups/frozen build/groups/run.json
python3 -B -m evaluation.observe report build/groups/run.host.json
```

The [runner](groups.py) reproduces the [access and sensor fixtures](queries.py) and adds 8,193 mixed records. Equal decoded strings repeat with different escape spellings. The Python oracle gives booleans and integers separate ranks. It uses a stable sort, builds complete results and hashes compact UTF-8 output including the final LF. Each program reads the same bytes from standard input. The two jq implementations receive identical expressions and flags. Metal exposes four commands with a restricted scalar key grammar.

Each of two warmup and 30 measured blocks shuffles query order and tool order within each query. The [archive](../../bench/cli-groups.json) has 864 launches. The [CSV](../../docs/blood-groups.csv) gives the exact expressions and output sizes in elements. Paired geometric mean ratios use one simultaneous 95% adjustment across nine queries, two peers and three metrics. Ratios below one favor Metal. Timing on warm generated inputs cannot establish performance on arbitrary jq expressions.

## Published bjq commands

Use the pinned bjq 0.1.1 binary and tools described below. The optional independent preflight uses jq 1.8.2. The [runner](objects.py) compares two compiler revisions with identical ljson source. Use two allowed CPUs, a fresh output path and Linux x86-64.

```sh
mkdir -p build/objects/frozen/previous
git archive 1af03714f76751c17779774f0787a7b02b72defc Makefile src native utilities/ljson.kn | tar xf - -C build/objects/frozen
git archive 8af2d5788bb0721995e6825865321c4efdbb5903 Makefile src native utilities/ljson.kn | tar xf - -C build/objects/frozen/previous
make -C build/objects/frozen -j1 slop
make -C build/objects/frozen/previous -j1 slop
python3 -B - <<'PYTHON'
from pathlib import Path
from tempfile import TemporaryDirectory
from evaluation.cli import objects
with TemporaryDirectory(dir="build") as folder:
    work = Path(folder)
    objects.check_jq(work, objects.inputs(work)[1])
PYTHON
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/objects/run.host.json -- \
  python3 -B -m evaluation.cli.objects --frozen build/objects/frozen build/objects/run.json
python3 -B -m evaluation.observe report build/objects/run.host.json
```

The first four commands use the variable access log below. The fifth uses 5,000 compact key and value records in one 142,781-byte array without a terminal LF. These new inputs match the counts on [Blood’s public page](https://blood-lang.org/bjq). The two name commands share one expected hash because a sort option does not reorder scalar values. The extra cases sort every object in the log and convert 5,000 records with 2,500 distinct keys in 433,619 bytes. For the latter the first half spells keys with escapes and the second half uses UTF-8. Values contain arrays and nested data.

The [runner](paired.py) shuffles commands and three executables within each block. Each launch checks the entire ordered output against the independent Python decoder. [The archive](../../bench/cli-objects.json) retains two warmup blocks and 30 measured blocks. Paired resampling uses 10,000 draws and Bonferroni correction across 42 comparisons covering seven commands, three metrics and two baselines. The [report](../../docs/blood-architecture.md#published-bjq-commands) includes workload limits and shared-host warnings.

## JSON queries against bjq

Use the [Linux x86-64 Blood bjq 0.1.1 release](https://blood-lang.org/bjq) at `.research/blood/bjq-files/bjq`. The [reference](../../bench/cli.json) pins the binary. Use the same prerequisites as the field study. Select two allowed logical CPUs and fresh output paths.

```sh
mkdir -p build/queries/frozen
git archive b3096c6ca02527209bbcc4b5fa253b7c5f1b8c9b Makefile src native utilities/ljson.kn | tar -xf - -C build/queries/frozen
make -j1 -C build/queries/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/queries/run.host.json -- \
  python3 -B -m evaluation.cli.queries --frozen build/queries/frozen build/queries/run.json
python3 -B -m evaluation.observe report build/queries/run.host.json
```

The [fixture generator and oracle](queries.py) pin the commands, input bytes, expected output digests, compiled image, utility sources and executables. The first seven queries use a synthetic access log matching the published byte and row counts. Five more use short readings with negative and positive temperatures. We checked the twelve expected byte streams separately with jq 1.8.2 using the bjq arguments before measurement. The comparison uses a direct negative index to select the last record.

The [paired runner](paired.py) uses the timer and sandbox described below. It checks full ordered stdout and exit status on every launch. Two warmup blocks precede 30 shuffled blocks. [Paired intervals](listing.py) use 10,000 bootstrap draws with Bonferroni correction across the 36 query and metric combinations. [Raw trials](../../bench/cli-queries.json) retain warmups and host warnings. See [the scope and results](../../docs/blood-architecture.md#twelve-json-queries-against-bjq).

## Threshold filters

Use the [field prerequisites](#field-operations-against-bawk), GNU awk
as `gawk` and a fresh disk-backed directory. Pick two allowed logical
CPUs. Run from the revision containing the [study](thresholds.py).
The first CPU runs the measured tool. Both Metal executables use
the same compiler. The prior executable must match the recorded
candidate from the [earlier comparison](#two-column-operations).

```sh
f=build/thresholds/frozen
mkdir -p "$f"
git archive f45b38f3277a8b454cdc9f0994360131d775642b Makefile src native utilities/lfields.kn | tar -xf - -C "$f"
mv "$f/utilities/lfields.kn" "$f/utilities/prior.kn"
cp utilities/lfields.kn "$f/utilities/lfields.kn"
make -j1 -C "$f" slop
nice -n 18 ionice -c3 taskset -c 24,26 python3 -B -m evaluation.observe run -o build/thresholds/run.host.json -- \
  python3 -B -m evaluation.cli.thresholds --frozen "$f" build/thresholds/run.json
python3 -B -m evaluation.observe report build/thresholds/run.host.json
```

The [generator](field_pairs.py) reuses all five inputs. Python checks
the conditions in argument order without combining them. GNU awk
independently checks the output. Every launch must match the full
result, sorting complete lines only for grouped means. Two warmups and
30 measured blocks shuffle the commands and the three tools.
[Paired resampling](listing.py) uses 10,000 draws with Bonferroni
correction over 28 commands, three metrics and two baselines.
See the [archive](../../bench/cli-thresholds.json) and
[results](../../docs/blood-architecture.md#threshold-filters).

## Shared decimal loop

Use the [field prerequisites](#field-operations-against-bawk), GNU awk,
two available logical CPUs and a fresh disk-backed directory. From the
study revision, rebuild the [baseline](https://github.com/ParkerrDev/metal-lang/commit/fe48345cbc7312fb71718f0c0d660533d2397d64)
twice, replacing just the x86-64 decimal helper for the candidate.

```sh
f=build/shared-decimal
base=fe48345cbc7312fb71718f0c0d660533d2397d64
mkdir -p "$f"
git archive "$base" Makefile src native utilities/lfields.kn | tar -xf - -C "$f"
make -j1 -C "$f" metallang
cp "$f/metallang" "$f/previous"
python3 - "$f/native/task/runtime.s" <<'PY'
from pathlib import Path
import sys
p = Path(sys.argv[1])
def split(s):
    start = s.index("tx_parse64:")
    end = s.index("tx_parse64_end:", start)
    return s[:start], s[start:end], s[end:]
prefix, _, suffix = split(p.read_text())
_, helper, _ = split(Path("native/task/runtime.s").read_text())
p.write_text(prefix + helper + suffix)
PY
make -j1 -C "$f" metallang
nice -n 18 ionice -c3 taskset -c 26,27 python3 -B -m evaluation.cli.shared_decimal --frozen "$f" "$f/run.json"
python3 -B -m unittest evaluation.cli.test_shared_decimal
```

To reproduce the earlier candidate in a second fresh directory,
apply the [difference](history/shared-decimal-first.patch) with
`patch -d "$f" -p1 < evaluation/cli/history/shared-decimal-first.patch`
before the second build. Replace `-m evaluation.cli.shared_decimal` with
`-c 'from evaluation.cli.shared_decimal import first; first.run("First decimal loop")'`.

Both runs use the [threshold inputs and commands](thresholds.py).
The [driver](shared_decimal.py) pins each loaded compiler image and the
three executables. The [tests](test_shared_decimal.py) check both archives,
recompute all intervals and reject missing trials and changed inputs.
See [results and limits](../../docs/fields.md#shared-decimal-loop).

## Sparse columns

Use the [field prerequisites](#field-operations-against-bawk) and GNU awk.
Start at this study's revision with a fresh disk-backed directory. Build
the [previous compiler](https://github.com/ParkerrDev/metal-lang/commit/d25e4c4050d46d5c9a37ea783499736c302e904f)
and keep it for both controls. Each invocation uses two available logical
CPUs, one for the measured commands and one for the harness. Run them
sequentially. The recorded runs also used the local host observer.

```sh
f=build/sparse-replay
base=d25e4c4050d46d5c9a37ea783499736c302e904f
mkdir -p "$f"
git archive "$base" Makefile src native utilities/lfields.kn | tar -xf - -C "$f"
make -j1 -C "$f" metal
cp "$f/metal" "$f/original"
cp "$f/utilities/lfields.kn" "$f/utilities/prior.kn"
cp utilities/lfields.kn "$f/utilities/lfields.kn"
nice -n 17 ionice -c3 taskset -c 22,23 python3 -B -c 'from evaluation.cli.sparse_fields import study; study.run("Sparse columns")' --frozen "$f" "$f/first.json"
cp native/task/runtime.s "$f/native/task/runtime.s"
make -j1 -C "$f" metal
nice -n 17 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.cli.sparse_fields --frozen "$f" "$f/grouped.json"
nice -n 17 ionice -c3 taskset -c 26,27 python3 -B -m evaluation.cli.sparse_fields --frozen "$f" "$f/repeat.json"
python3 -B -m unittest evaluation.cli.test_sparse_fields
```

The [driver](sparse_fields.py) fixes the commands, inputs, expected
output, source files, loaded compiler images and executable hashes.
It checks output against Python and GNU awk. The historical column
`SlopLang` names the Metal candidate. `Previous` uses the earlier utility
and runtime. In the two later sessions `Scan` runs the new utility on
the previous runtime, the exact candidate from the first session.
The revision identifies the common base. See the [results and limits](../../docs/fields.md#sparse-columns)
and [archive checks](test_sparse_fields.py).

## Short separator searches

Use the [field prerequisites](#field-operations-against-bawk), GNU awk,
two available logical CPUs and a fresh disk-backed directory. From the
study revision, rebuild the [baseline](https://github.com/ParkerrDev/metal-lang/commit/4daffc583e4547066e4800ecded8004d7edc742a)
twice, replacing just the x86-64 skip helper for the candidate.

```sh
f=build/short-skip
base=4daffc583e4547066e4800ecded8004d7edc742a
mkdir -p "$f"
git archive "$base" Makefile src native utilities/lfields.kn | tar -xf - -C "$f"
make -j1 -C "$f" metallang
cp "$f/metallang" "$f/previous"
python3 - "$f/native/task/runtime.s" <<'PY'
from pathlib import Path
import sys
p = Path(sys.argv[1])
def split(s):
    start = s.index("tx_find_skip:")
    end = s.index("tx_find_skip_end:", start)
    return s[:start], s[start:end], s[end:]
prefix, _, suffix = split(p.read_text())
_, helper, _ = split(Path("native/task/runtime.s").read_text())
p.write_text(prefix + helper + suffix)
PY
make -j1 -C "$f" metallang
nice -n 18 ionice -c3 taskset -c 26,27 python3 -B -m evaluation.cli.short_skip --frozen "$f" "$f/run.json"
python3 -B -m unittest evaluation.cli.test_short_skip
```

For the first run, repeat the setup in a fresh directory. Before the
second build, apply the [archived difference](history/short-skip-first.patch)
with `patch -d "$f" -p1 < evaluation/cli/history/short-skip-first.patch`.
Replace `-m evaluation.cli.short_skip` with
`-c 'from evaluation.cli.short_skip import first; first.run("First separator study")'`.
The [earlier archive](../../bench/cli-short-skip-first.json) and
[CSV](../../bench/cli-short-skip-first.csv) keep that study separate.

The [driver](short_skip.py) pins the compiler images and binaries before
timing. The first CPU runs one program at a time. The second checks the
output. The study reuses the [threshold design](#threshold-filters) and
its historical column names. The [test](test_short_skip.py) compares
the setup with the [decimal study](#short-decimal-fields) and reconstructs
the [CSV](../../bench/cli-short-skip.csv) and intervals from the
[archive](../../bench/cli-short-skip.json). See the
[results and limits](../../docs/fields.md#short-separator-searches).

## Short decimal fields

Use the [field prerequisites](#field-operations-against-bawk) and GNU awk.
From this study's revision, choose two available logical CPUs and fresh
disk-backed scratch space. Both compilers build the same utility source.
The [runner](short_digits.py) identifies the previous compiler by its
base revision and checks both loaded compiler images, all timed binaries,
the timer, commands, inputs and expected answers before timing.

```sh
f=build/short-digits
mkdir -p "$f/base"
git archive 0bc74042a62dfa6d08173fdf29bb64a5128779f2 Makefile src native | tar -xf - -C "$f/base"
git archive 0bc74042a62dfa6d08173fdf29bb64a5128779f2 Makefile src native utilities/lfields.kn | tar -xf - -C "$f"
cp native/task/runtime.s "$f/native/task/runtime.s"
make -j1 -C "$f/base" slop
cp "$f/base/slop" "$f/previous"
make -j1 -C "$f" slop
nice -n 18 ionice -c3 taskset -c 26,27 python3 -B -m evaluation.cli.short_digits --frozen "$f" "$f/run.json"
python3 -B -m unittest evaluation.cli.test_short_digits
```

Use the runtime from this study's revision on the pre-rename compiler
sources to reproduce the measured compiler image. The first CPU runs
the tool and the second checks its output. This repeats
the [threshold design](#threshold-filters) including two warmup blocks,
30 measured blocks and 168 comparisons. The test rebuilds the medians,
intervals and [CSV](../../bench/cli-short-digits.csv) from the
[archived launches](../../bench/cli-short-digits.json). See the
[results and limitations](../../docs/fields.md#short-decimal-fields).

## Two-column operations

Use the [field prerequisites](#field-operations-against-bawk) and GNU awk as `gawk`.
Run from this study's checkout. Choose two allowed CPUs, a fresh directory
and disk-backed scratch space. All three Metal programs use the same
compiler. The [runner](field_pairs.py) reconstructs `Scan` by putting the
previous decimal parser in the new utility. It checks the source and
executable hashes for that intermediate build too.

```sh
f=build/column-pairs/frozen
mkdir -p "$f"
git archive 51be72bb2765883ad0255b5d1a308ea43ae83867 Makefile src native utilities/lfields.kn | tar -xf - -C "$f"
mv "$f/utilities/lfields.kn" "$f/utilities/prior.kn"
git show 898f6030a1436d89489815cfb8d2e9cc0d65c34c:utilities/lfields.kn > "$f/utilities/lfields.kn"
make -j1 -C "$f" slop
nice -n 18 ionice -c3 taskset -c 24,26 python3 -B -m evaluation.observe run -o build/column-pairs/run.host.json -- \
  python3 -B -m evaluation.cli.field_pairs --frozen "$f" build/column-pairs/run.json
python3 -B -m evaluation.observe report build/column-pairs/run.host.json
```

The five tab-separated inputs include short signed integers, 23-column
rows without a final newline and signed fractions with one to nine decimal
places. Python and GNU awk must agree on the complete output before timing.
Only grouped means allow reordering of complete lines. Each of 32 shuffled
blocks checks all 80 outputs. The last 30 blocks supply the paired ratios.
[Resampling](listing.py) uses 10,000 draws and Bonferroni tails across
20 commands, three metrics and three baselines. See the
[archive](../../bench/cli-field-pairs.json) and
[results and losses](../../docs/blood-architecture.md#two-column-operations).

## Scanning long records in pairs

Run `python3 -m evaluation.cli.word_blocks` from the repository root to
replay both schedules and compare every row with the published CSV.
The [archive](../../bench/cli-word-blocks.json) identifies each binary
by SHA-256 and size. It includes the input and output digests and every
measured and warmup sample. Pair denotes the revised lfields. Metal
denotes its predecessor.

To collect a fresh local run, use the release of bawk 0.1.1 for
Linux x86-64-v3, GNU awk, Bubblewrap and the build dependencies of
this repository. Set `BAWK` to the path of that executable and `CPU`
to an allowed logical CPU. Use a new directory on disk for each run.
Use the revision containing this study for the revised utility.

```sh
w=$PWD/build/word-blocks
mkdir -p "$w/old"
git archive 3391f16f4a6f1e7b5a5437e5049b961c41e31ed2 Makefile src native utilities/lfields.kn | tar -xf - -C "$w/old"
make -j1 -C "$w/old" build/lfields
make -j1 build/lfields
cp "$w/old/build/lfields" "$w/lfields"
cp build/lfields "$w/pair"
cp "$BAWK" "$w/bawk"
cc -O2 evaluation/distance/measure.c -o "$w/measure"
nice -n 18 ionice -c3 python3 -m evaluation.cli.word_blocks --repeat "$w" --cpu "$CPU" --seed 617923
```

For the second schedule use seed 982370. The runner checks the binary
digests before measuring, verifies the generated data with Python and
GNU awk, checks every command's output and saves local.json and local.csv.
The [results](../../docs/blood-architecture.md#scanning-long-records-in-pairs)
describe the limits of these local measurements.

## Spaces and tabs

Use the [field study prerequisites](#field-operations-against-bawk) and GNU awk as `gawk`. Choose an available CPU pair and a fresh directory. The [input definitions](word_inputs.py) were committed at `ef90d35`, before the compiler change. The [runner](words.py) pins the commands, input hashes, expected fingerprints, compiler image, source and executables.

```sh
mkdir -p build/words/frozen
git archive ea630a6c66ce97b1a4a03b060ef5145206a622a8 Makefile src native utilities/lfields.kn | tar -xf - -C build/words/frozen
make -j1 -C build/words/frozen slop
python3 -B -m unittest evaluation.cli.test_words
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/words/run.host.json -- \
  python3 -B -m evaluation.cli.words --frozen build/words/frozen build/words/run.json
python3 -B -m evaluation.observe report build/words/run.host.json
```

Python splits on runs of space and tab. GNU awk checks the same 15 commands with the C locale. The run stops if the two references disagree. Each measured tool receives the same file and its own arguments. Every output must match in order apart from host counts, which compare sorted complete rows. Two warmup blocks and 30 measured blocks each shuffle all 15 pairs with seed 14521. The 10,000 bootstrap draws use 45 comparisons. The timed work excludes input generation and output verification.

See the [results](../../docs/blood-architecture.md#spaces-and-tabs), [raw blocks](../../bench/cli-words.json) and [adjusted intervals](../../docs/blood-words.csv).

## Field operations against bawk

[Ten operations](../../docs/blood-architecture.md#ten-field-operations-against-bawk) compare [lfields](../../docs/fields.md) with the Linux x86-64 v3 Blood bawk 0.1.1 executable. Put the release binary in `.research/blood/bawk-files/bawk`. Its SHA-256 must match the pinned tool in [the reference](../../bench/cli.json). Use Linux x86-64 with GNU binutils, Make, a C compiler, Python 3.10 or newer, taskset and bubblewrap. Choose two allowed logical CPUs and a fresh output name. Reserve 2 GiB of local storage under `build`.

```sh
mkdir -p build/fields/frozen
git archive ac460f11bff937bf21c063c7837da2daee7dc247 Makefile src native utilities/lfields.kn | tar -xf - -C build/fields/frozen
make -j1 -C build/fields/frozen slop
nice -n 18 ionice -c3 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/fields/run.host.json -- \
  python3 -B -m evaluation.cli.fields --frozen build/fields/frozen build/fields/run.json
python3 -B -m evaluation.observe report build/fields/run.host.json
```

The [runner](fields.py) generates one table and two logs. The table has 1,049,852 distinct rows with repeated keys. The logs repeat 65,536 variable-width rows with a padded final field. All files have seven tab-separated fields per row. Integer results fit both tools exactly. The digit mask matches the AWK expression on the generated ASCII status codes. Equal-width replacement uses a literal with no regular expression metacharacters.

Python computes a reference independently. Every launch must match its line count and SHA-256 digest. Counts by key compare sorted rows, retaining duplicates. Other outputs must match in order. Validation and fixture setup run outside the timer. Both programs inherit the same input file and write to a pipe. The [timer](../distance/measure.c) measures fork through exit, user plus system CPU time and process peak RSS. The lower CPU number runs each measured command. The other drains the pipe and checks its output. The cache is warm.

Two warmup blocks precede 30 measured blocks. Both query order and tool order shuffle with seed 14521. The [paired analysis](listing.py) resamples complete pairs 10,000 times and applies Bonferroni tails across 30 comparisons. A ratio below one favors Metal. Intervals apply to the paired geometric ratio. The displayed medians are descriptive. The [archive](../../bench/cli-fields.json) retains flags, commands, executable hashes, input and expected output digests, raw samples, intervals and the host audit summary. Debug paths vary, so the runner checks the compiler's loaded image as well as recording the full executable digest.

## One build across all 24 commands

[Comparison](../../docs/blood-architecture.md#one-build-across-all-24-commands) · [Runner](joint.py) · [Inputs, commands and samples](../../bench/cli-joint.json) · [Medians and intervals](../../docs/blood-joint.csv)

Prepare the pinned Rust source tree and large directory fixture and install the five Blood programs as described under Reproduction. The joint runner uses Bash, zstd, bubblewrap, Python and a C compiler on Linux x86-64. Use two available logical CPUs and fresh output paths. From a checkout containing the runner, build the pinned compiler and programs as follows.

```sh
mkdir -p build/joint/frozen
git archive d9b7d5e Makefile src native utilities/lgrep.kn utilities/lfind.kn evaluation/cli/stream.kn evaluation/cli/usage.kn | tar -xf - -C build/joint/frozen
make -j1 -C build/joint/frozen slop
nice -n 18 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/joint/run.host.json -- \
  python3 -B -m evaluation.cli.joint --frozen build/joint/frozen build/joint/run.json
python3 -B -m evaluation.observe report build/joint/run.host.json
```

The runner compiles four programs and pins the timed executable bytes. Compiler debug information depends on the directory. The compiler hash records the local build. The runner pins the generated files, command lines, timer, peer releases, Bash and zstd, and rechecks input and tool hashes after timing. A copy of the source tree prevents the directory fixture's hard links from inflating apparent byte totals. The `@files` argument expands to the sorted list of all 3,725 file operands.

Every program must return the expected records before its sample counts. Independent Python checks derive names and matches from file contents, path sets from directory entries, totals from file metadata and text and JSON results from the input rows. Directory order and the order of key counts are unspecified. Text search also checks Metal operand order. The earlier output digests are an additional check.

The JSONL progress file includes every completed block, even warmups. Only a complete JSON report has passed all checks. Keep its observer report alongside it. The public archive includes the observer report digest, sample count, risks and gaps. Run `make -j1 site-check` to recompute all 72 paired intervals from the archived samples and compare the published results.

### Three close file searches

[Results](../../docs/blood-architecture.md#three-close-file-searches) · [Samples](../../bench/cli-tail.json) · [Intervals](../../docs/blood-tail.csv)

The 24-command replay left three elapsed comparisons unresolved. This separate experiment keeps their inputs, flags, timer, worker limits and executable checks. Use the same large directory fixture and bfd as above. Rebuild both versions of lfind with the same newer compiler. Choose two available CPUs and a new output path.

```sh
mkdir -p build/tail-replay/new
git archive 5d68251 Makefile src native utilities/lfind.kn | tar -xf - -C build/tail-replay/new
git show 4592a4b:utilities/lfind.kn > build/tail-replay/previous.kn
make -j1 -C build/tail-replay/new slop
nice -n 18 taskset -c 22,23 python3 -B -m evaluation.observe run -o build/tail-replay/run.host.json -- \
  python3 -B -m evaluation.cli.listing --tail --compiler build/tail-replay/new/slop \
    --source build/tail-replay/new/utilities/lfind.kn --previous build/tail-replay/previous.kn build/tail-replay/run.json
```

The previous source is byte-identical to the walker in the full 24-command study. The worker can check a fixed basename suffix in the directory record before copying a path. The symbolic link case uses only a type predicate and measures the effect on a query that needs no suffix. The runner shuffles the three queries and the three executables per query. Two warmups precede 60 measured rounds. The 18 simultaneous intervals cover all three metrics against both baselines.

## Replay the Blood comparison

The 24-row table uses the walker at [d58a380](https://github.com/ParkerrDev/metal-lang/tree/d58a380f01cdaf95fd1e0ba6371df8e68c798146). A separate [30-round study](../../docs/blood-architecture.md#follow-up-on-numbered-rust-files) measures the fixed-width pattern change. Both studies use the original normalized output hashes. A fresh run with a newer compiler may produce different executables.

[Architecture and remaining losses](../../docs/blood-architecture.md) · [24 command variants](../../docs/blood.csv) · [Record samples](../../bench/cli-records.json) · [File samples](../../bench/cli-paths.json)

The December 14 comparison uses the same inputs and expected output digests as the earlier studies. The main comparison on the site uses this newer table. The multi-language tables retain the original matched runs.

On Linux, prepare the pinned tree with the [search runner](../blood/published.py) and install the tools described above. Use two available logical CPUs for the file comparison. The streaming run reserves one of them for measured programs. The example uses CPUs 22 and 23, the two efficiency cores used here. Run the commands sequentially in a new output directory.

```sh
make -j1 metallang
mkdir -p build/blood-replay
python3 -B -m unittest evaluation.cli.test_stream
nice -n 18 ionice -c 3 taskset -c 22,23 python3 -B -m evaluation.cli.compare \
    --cpu 22 --rounds 30 build/blood-replay/records.json
python3 -B -m evaluation.cli.scorecard build/blood-replay/records.json build/blood-replay/public.json
nice -n 18 ionice -c 3 taskset -c 22,23 python3 -B -m evaluation.observe run \
    -o build/blood-replay/paths.host.json -- python3 -B -m evaluation.cli.paths build/blood-replay/paths.json
```

The [file runner](paths.py) uses two warmup blocks and nine measured blocks. In each block it shuffles the workloads and the implementations within each workload with a fixed seed. Search and traversal permit two workers per tool. The disk programs use their own defaults under the same affinity. The compressed case includes the external zstd pipeline for Metal. The timed child starts inside bubblewrap. No process tracing, fixture setup, sorting or digest calculation enters its measured duration. The observer samples host conditions separately.

The same timer reports elapsed milliseconds, user plus system CPU milliseconds and Linux wait4 peak RSS in KiB, in that order. Peak RSS can reflect the largest individual worker. It does not establish total resident memory across the process tree. We observed CPU pressure, throttling and I/O pressure. These warm samples do not qualify for acceptance. CPU time and wall time can give different rankings.

The [scorecard](scorecard.py) omits both warmup blocks, checks the expected output digests and recomputes each median. The streaming export checks all 90 paired comparisons before removing local paths and private trace details. Its intervals use the unrounded retained samples. Metal in the table is Stream in that export. The file runner also builds the previous walker with the same compiler for the empty-file control. Its source digest matches the [prior version](https://github.com/ParkerrDev/metal-lang/blob/78561c0/utilities/lfind.kn). The [initial file run](../../bench/cli-paths-initial.json) preceded the substring optimization and is kept separately. The two all-path commands have different Blood flags and identical sorted output. They are separate variants of one task.

### Fixed-width pattern follow-up

[Raw samples](../../bench/cli-suffix.json) · [Runner](suffix.py) · [Results and limits](../../docs/blood-architecture.md#follow-up-on-numbered-rust-files)

Use the same fixtures, timer and bfd as above. Build the compiler from the original comparison so that the previous executable matches the recorded digest. Both walkers compile with that compiler and the same flags. The replay reads the prior walker from Git. The measured candidate comes from `6578959`. With a shallow history, pass both sources with `--previous` and `--candidate`. The runner checks both digests.

```sh
mkdir -p build/blood-replay/compiler
git archive d58a380f01cdaf95fd1e0ba6371df8e68c798146 Makefile src native | tar -xf - -C build/blood-replay/compiler
make -C build/blood-replay/compiler -j1 slop
taskset -c 22,23 python3 -B -m evaluation.observe run -o build/blood-replay/suffix.host.json -- \
    python3 -B -m evaluation.cli.suffix --compiler build/blood-replay/compiler/slop build/blood-replay/suffix.json
```

The comparison shuffles the three commands within each of two warmup rounds and 30 measured rounds. The displayed values are medians of the measured rounds. The paired counts compare results within a round. This separate study does not replace a row in the original 24-command comparison.

### Disk usage follow-up

[Study](../../docs/blood-architecture.md#follow-up-on-disk-usage) · [Samples](../../bench/cli-disk.json) · [Runner](disk.py)

The [two-worker walker](usage.kn) uses the same apparent-file-byte rule as the serial program. Prepare the pinned tree and bdu above. Use a separate copy for this test because the large search fixture contains hard links. If `build/cli/tree` already exists the runner validates it in place. Run the following commands from the repository root, using two available logical CPUs.

```sh
make -j1 metallang
mkdir -p build/blood-replay
python3 -B - <<'PY'
import shutil
from evaluation.cli import measure
target = measure.BASE / "tree"
if not target.exists():
    shutil.copytree(measure.search.WORK / "tree", target)
PY
taskset -c 22,23 python3 -B -m evaluation.observe run -o build/blood-replay/disk.host.json -- \
    python3 -B -m evaluation.cli.disk build/blood-replay/disk.json
```

Both Metal programs use the same compiler with `--io --opt`. Only the new one requires `--workers`. Supply the original `usage.kn` from revision `6578959` with `--previous` when Git history is unavailable. The runner checks the serial source digest, bdu and timer, independently sums file lengths, verifies every output and rechecks inputs after timing. It retains two warmup rounds and 60 measured rounds. It reports ordinary medians and geometric means of paired ratios with 10,000 bootstrap draws and simultaneous intervals across five peers and three measures. Include the host observation when interpreting results. Process traces stay local.

### Six search commands

[Results](../../docs/blood-architecture.md#six-search-commands) · [Raw rounds and intervals](../../bench/cli-scans.json) · [Runner](scans.py)

Prepare the same source tree and bgrep executable used for the original comparison. The script creates its own 40 compressed files. On Linux x86-64, choose two available logical CPUs and fresh output paths. Rebuild both compilers and give them the same utility sources.

```sh
mkdir -p build/search-replay/new build/search-replay/old
git archive 924a8fa Makefile src native utilities/lgrep.kn utilities/lfind.kn | tar -xf - -C build/search-replay/new
git archive cedfee3 Makefile src native | tar -xf - -C build/search-replay/old
make -j1 -C build/search-replay/new slop
make -j1 -C build/search-replay/old slop
taskset -c 22,23 python3 -B -m evaluation.observe run -o build/search-replay/run.host.json -- \
  python3 -B -m evaluation.cli.scans --compiler build/search-replay/new/slop \
    --previous build/search-replay/old/slop --sources build/search-replay/new/utilities build/search-replay/run.json
```

The runner pins the timed executable bytes and lengths, compiler input programs, timer, bgrep, zstd and corpus. The compiler hashes record the local builds, which carry their build directory in debug metadata. The `@files` placeholder expands to all 3,725 paths sorted by byte value. Four commands search that explicit list. Enumeration gets the tree root. The compressed case pipes zstd into lgrep and charges both processes and the shell to Metal.

A separate Python scan reconstructs the text matches, counts, names and compressed results. It compares all records with multiplicity and checks the exact Metal text output order as well. Each shuffled round runs each of the three programs once per command. The first two rounds warm the filesystem. The remaining 30 contribute to the reported medians and simultaneous intervals. Keep the observer report with each run. Public results include its digest, sample count, risks and gaps.

### Seven directory queries

[Results](../../docs/blood-architecture.md#seven-directory-queries) · [64 KiB batches](../../bench/cli-batches.json) · [Earlier 4 KiB batches](../../bench/cli-listing.json) · [Runner](listing.py)

Use the same large tree and bfd binary as in the original comparison. Run these commands from the checkout containing the published studies. Build the compiler independently from the revision that produced the results.

```sh
mkdir -p build/listing-replay/compiler
git archive f044f86 Makefile src native | tar -xf - -C build/listing-replay/compiler
make -j1 -C build/listing-replay/compiler slop
taskset -c 22,23 python3 -B -m evaluation.observe run -o build/listing-replay/results.host.json -- \
  python3 -B -m evaluation.cli.listing --compiler build/listing-replay/compiler/slop build/listing-replay/results.json
```

Substitute two available logical CPUs. The runner checks out the two source files in a temporary directory and builds both with the same compiler and `--io --workers --opt`. The [coordinated walker](https://github.com/ParkerrDev/metal-lang/tree/f044f8636b2a8f31c23ab22080b9005939283065) runs beside the [earlier walker](https://github.com/ParkerrDev/metal-lang/tree/54e79ac1f1fe88df0f4ea6020956e98c7aa47482). To replay the earlier study, build the compiler from `54e79ac`, pass `--first` and choose fresh output paths. That pair uses `54e79ac` and `00ab5ee`. For shallow checkouts, supply the corresponding files with `--source` and `--previous`. The runner records the compiler digest and requires identical sources, timed executable hashes and lengths, timer, expected counts and sorted path hashes. The compiler itself carries the build directory in its debug information. The measured compiler was built before a concurrent WebAssembly change was incorporated. A clean build of `f044f86` reproduced both measured Linux binaries byte for byte. It checks every result against an independent scan of the tree. Checking removes an optional leading `./` and terminal directory slash and sorts the records. Repeated records count separately.

Each round shuffles the seven queries, then the three commands per query. Two warmups precede 30 measured rounds. The timer covers launch through exit with stdout piped. Checking follows each launch outside the timed interval. The two all-path rows have different Blood flags, identical Metal commands and independent samples. Keep the host report with the results. The published copy adds the revision, the host report digest, sample count, risks and gaps. Private process traces stay local.
