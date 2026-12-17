# Fixed-string search reference

[Search.lean](Search.lean) relates an executable Lean search algorithm to a declarative definition of record selection. It is a public reference for LAW-007 through LAW-010. The four Metal acceptance results remain `NOT_RUN`. A proof connecting this model to the shipped Metal source and output path is still required.

## Reproduce

Run `lean -t0 proofs/Search.lean` from the repository root. The development check used Lean 4.34.0 at `293d5d0c0c3f3dded4688b3ccd6a33939ac5102b`. Only `Init` is imported. The file checks 24 closed examples and prints axiom dependencies for the main results. To replay the module with Lean's bundled checker and inspect all 53 named theorems, use Bash with that distribution installed.

```bash
set -e
work=$(mktemp -d)
checker="$(dirname "$(realpath "$(command -v lean)")")/leanchecker"
cp proofs/Search.lean "$work/"
(
  cd "$work"
  export LEAN_PATH="$work"
  lean -j1 -t0 -o Search.olean Search.lean
  "$checker" -v Search
  {
    echo 'import Search'
    awk '/^theorem / {print "#print axioms Search." $2}' Search.lean
  } | lean -t0 --stdin
)
```

The checker should print `replaying Search`. Every named theorem should report no axiom dependencies. The temporary directory retains the replay input. This checks the Lean declarations against the Lean kernel. Trust remains in the chosen definitions, their interpretation, and the installed checking toolchain.

## Replay against the utility

Build the native and cross compilers and all four controls with `make metal metal-cross build/kern-frame build/kern-mirror build/kern-leaf build/kern-head`. On x86-64 Linux with Lean, leanchecker and qemu-aarch64-static, run `python3 -B tests/search_proofs.py --out build/search-replay` using a new output directory. Run `make utility-proofs` to include these checks alongside the other utility models.

[SearchBridge.lean](SearchBridge.lean) models lazy failure links and proves that its search result agrees with the reference matcher. It proves that skipping bytes at state zero preserves the cache and result, that consuming a run without LF preserves the unfinished record, and that batching frames preserves the byte stream. The model also covers decimal conversion, projection and exit status on valid inputs within the count bound.

[BlockSearch.lean](BlockSearch.lean) covers complete rows and nonempty, LF-free literal patterns with folding and inversion disabled. It proves the first reported offset is a match on a hit and no match can precede it. A cached offset beyond a skipped span still denotes the first match in the remaining suffix. A pattern cannot straddle an LF. The minimum cursor therefore identifies the first matching row. Advancing past that row preserves selection, multiplicity and original line numbers. The model also checks the delimiter count and forward and reverse distances to a row boundary. `selected_lines` relates the resulting lines to `Search.hits`.

[OrderedSearch.lean](OrderedSearch.lean) numbers operands before splitting them into contiguous slices. It reuses the cut and concatenation results from [Traversal.lean](Traversal.lean). Each worker starts with an independent matcher and reports its match flag and batched bytes. For any positive actual width, combining flags with OR and concatenating streams in index order gives the same exit status and bytes as serial execution. The refinement to `report` also assumes the counts fit. This result requires common query and output flags, complete streams and successful joins. It leaves Linux pipe behavior, file changes and failures outside the model.

The [runner](../tests/search_proofs.py) verifies the source, both optimized executables and their source maps against fixed hashes. It also verifies pinned binaries and maps for the loop-head, leaf-only, write-through and frame controls. The current and frame builds must retain the same source spans, proof labels and line sequence. It compares each optimized executable against a Python byte oracle on 17 synthetic inputs. One probe reports initialized links after each operand for 11 per-row cases without early stopping. A second reports line numbers, hit counts and saved positions for five whole blocks. The runner checks that inserting either probe in `search` preserves the mapped procedures it observes. Six further cases per target compare ordered search at widths two through four with serial output and the byte oracle. Eight whole-line cases per target compare fixed strings, alternatives, lookahead and checks beside a separator with finite sets of expected rows. Three gzip cases per target check stored blocks. A third probe invokes the same mapped DEFLATE entry builder for 59 match codes at every width from one to fifteen. Across the two targets the runner binds 72 output and status pairs, 32 cache observations and 118 lists of table entries to closed Lean equalities. Nineteen deliberately wrong results must fail.

The replay checks 53 reference theorems, 49 failure-link and rendering theorems, 15 block-search theorems, 90 traversal theorems, 47 Unicode search theorems, eight regular expression theorems, eight repeated-search theorems, seven lookaround theorems, six recursive-search theorems, five alternative-search theorems, nine Zstandard theorems, eleven gzip theorems, seven ordered-search theorems and 222 observed equalities with leanchecker. The reference and observed equalities have no axiom dependencies. The other proofs use only propositional extensionality and quotient soundness. The map associates source lines with native bytes. It provides no general proof that the compiler, scalar code, vector instructions or block dispatch implement these models. AArch64 execution here uses emulation. All four laws remain unscored.

## Whole-line checks

For [`lgrep -x`](../docs/tasks.md#lgrep), [RegexSearch.lean](RegexSearch.lean) proves that requiring a start at zero and an end at the record length leaves no prefix or suffix. The result distributes over alternatives and specializes to equal captures around a separator. Pairwise comparison through simultaneous exhaustion is equivalent to equality of two lists of bytes or folded scalars. This assumes correct decoding and folding. [Lookaround.lean](Lookaround.lean) shows that only an empty witness can satisfy a lookbehind at the start or a lookahead at the end. For example, `a(?=b)` cannot cover `ab`, even though it occurs in that row.

To repeat the local unscored comparison, supply the path of a trusted Blood 0.1.7 executable.

```sh
make -j1 lgrep
python3 tests/lgrep.py build/lgrep --full --bgrep "$BGREP"
```

The [corpus](../tests/lgrep.py) contains all 1,093 records of length zero through six over `a`, `b` and `:`, with the last LF omitted. Both programs agreed with byte equality or Python byte `fullmatch` on output and exit status for seven literals, twelve regular expressions and five extended expressions. Blood uses its default regex mode where Metal uses `-E`. The Blood executable had SHA256 `e1aa45f3da3e555dc3f527d966c91f3a3d182172fea065641beec6cd7240e8a7`.

This covers the shared patterns only. It establishes neither general PCRE compatibility nor a speed advantage. With the same compiler at `31620240`, the default Linux executable grew from 162,211 to 166,219 bytes on x86-64 and from 251,128 to 254,432 on AArch64. The separate [historical measurements](../docs/blood-architecture.md) retain their original sources.

## Domain and algorithm

An input is a finite list of operand occurrences. Each operand has a byte name and a finite list of byte chunks, including possible empty chunks. A byte is an eight-bit vector. Positions start at one for both operands and lines. Two copies of the same operand have different input positions.

* `Reads` describes whole streams by three constructors. Empty input has no rows. A nonempty LF-free suffix contributes one unterminated row. A possibly empty LF-free segment followed by LF contributes a terminated row and leaves the rest of the stream. `feed` instead visits each byte and carries an unfinished row across chunks. `split_spec` proves the two agree in both directions. `patternFile` uses the same decoder, then discards terminator flags.
* `Matches` asks whether there exist a pattern and two lists bracketing it in the normalized payload. The executable matcher tries a prefix comparison at each suffix, including the empty suffix. `scan_spec` proves these algorithms agree for arbitrary finite lists. Normalization maps only byte values 65 through 90 to their lowercase values when folding is enabled. `accepts_spec` combines all patterns by disjunction and applies inversion once. A zero-pattern collection and a collection containing one empty pattern therefore differ.
* `Occurs` locates an operand and row by the lengths of their preceding lists. `search` assigns ordinals before filtering and collects selections in input order. `hits_spec` connects the per-file list to the whole-stream relation and predicate. `report` projects the results into typed output frames. The mode tests run in order of quiet, filenames, counts, and records.

## Law coverage in this model

| Law | Checked statement |
| --- | --- |
| LAW-007 | `law007_sound` gives an input occurrence and a selection witness for every collected item. `law007_008_render` gives exact record payload bytes with one LF added, including after an unterminated final record. `law007_filename` and `law007_name_output` give both directions for file qualification and filename output. `law007_existence` and `law007_absence` specify complete decisions. |
| LAW-008 | `law008_complete` includes every selected occurrence. `law008_chunks` gives identical selected line lists for any two partitions of the same stream. The same list determines the reference cardinality used for counts. |
| LAW-009 | `law009_order` relates every collected occurrence to every later occurrence in strict lexicographic order. `different_id` rules out repeated identities. `law009_listed` gives strict file ordinal order. The three projection theorems and `law010_totals` give exact output sequences, including flag precedence and suppression of normal output in quiet mode. |
| LAW-010 | `law010_count` relates a separate recursive tally to selected cardinality. `law010_totals` gives every per-file count in operand order, including zero. `law010_overflow` forces status 2 and no output if any count exceeds the supplied cap in count mode. `law010_line` relates ordinals to preceding rows. `law010_status` gives the exact no-error meanings of 0 and 1. |

An early probe uses only LF-terminated rows seen so far. `law007_early` proves that a positive result has a selected witness whose position persists under **every** byte suffix. A negative probe conveys no absence guarantee. For example, observing only the first byte of a matching line is insufficient to classify the unfinished row under inversion. EOF triggers the complete decoder. These statements do not predict future read errors.

## Boundaries

The query already contains the supported patterns and selection flags. The caller resolves filename prefix policy and validates operands, flags, pattern syntax, limits and input availability. Complete results assume successful reads and output. The model carries numeric fields as natural numbers and checks a supplied count cap before producing totals. It leaves decimal encoding, separators, fixed-width arithmetic, line-number limits, error precedence, diagnostics and file descriptor behavior outside the proof.

The reference computes on finite lists and can retain the complete input. It establishes no streaming memory bound, performance result or resource guarantee for a native implementation. No compiler, executable, OS, machine bytes, independent acceptance oracle or withheld case is certified by these declarations.

## Line numbers

`visible_frames` shows that clearing every hidden line ordinal preserves the rendered frames, selected length and existence test. The projection uses the same precedence as the reference for quiet, filename and count modes. `track_add` lets the implementation skip counting delimiters when that projection is zero. Numbered row output still advances with checked addition. Block probes compare both visible and suppressed positions with `track` and check all saved pattern cursors independently.

## Unicode fixed strings

[UnicodeSearch.lean](UnicodeSearch.lean) works on decoded scalar values with one key per scalar. Given a complete inverse class, `anchor_iff` shows that any chosen pattern position works. There must be one spelling at that position with the required prefix and suffix immediately beside it. Sampling can affect the work without changing this condition. If the anchor has a following key, `next_lead` shows that a matching suffix must begin with an accepted lead byte, provided the set covers every spelling. `guard_offset` extends that check past a prefix whose characters always occupy one byte. Sharing a lead byte alone never establishes a match. `folded_iff` applies the existing failure-link proof to the folded lists. `skip_class` covers the earlier first-key shortcut at state zero. `unpack` proves that the key and a proper prefix length below 2²⁴ round-trip through the packed entry.

For patterns with at least three characters, `triple_hit` proves that any occurrence contains the three adjacent scalar spellings at the selected position. The implementation uses a triple only when every spelling is a single ASCII byte. `case_mask` and `pair_hit` show that flipping the ASCII case bit preserves both masked comparisons. The scanner checks the adjacent triple before charging a full verification. Given a gap of at least two and an in-bounds second byte, `triple_bound` covers even false hits. For a matching suffix at that offset, `triple_at` proves the three exact folded comparisons succeed. `guard_offset` applies to the distance between these positions and the backward step over a prefix of fixed width. `shared_lead` justifies a single common lead for a complete inverse class. [WideScan](WideScan.lean) proves both windows stay inside the slice and skipping a group of misses preserves the earliest hit. The sample and the hash table only choose the position. For a variable-width prefix, `checked_parts` shows that matching its folded keys in reverse and confirming the adjacent triple leaves only the suffix to check. `checked_pair` covers the two adjacent keys when a suitable triple is unavailable. Both arguments require exact scalar boundaries from the decoder.

`debit` proves conservation of the verification allowance on each paid attempt. Verifying a candidate costs at most one backward walk over its prefix and one forward walk over the pattern. Each scalar takes at most four bytes. On exhaustion the scanner can rescan part of the current record, starting at the first unreported row with the complete prefix table. The proof covers the accounting identity. The execution bound also depends on the cursor implementation, the bounded costs of byte operations and progress across rows.

For sets of up to 4,096 nonempty patterns, each cursor marks a byte in its first matching row or the end of the block. The byte may be the selected anchor or the final matched scalar. `RowCursor` specifies what the position implies at every row boundary. `cursor_reuse` proves that consuming rows up to a boundary at or before that position preserves the cursor. `cursor_min` and `cursor_fold` prove that taking the earliest position represents the union of the patterns, even if several positions fall in one row. The argument assumes that each individual search returns a valid cursor. `seed_bounds` checks the slots for at most 16 spellings per pattern and four bytes per spelling. Each pattern has its own verification allowance per block.

For 17 or more patterns, the queue stores a key of the form `position * 4096 + pattern`. `packed_slot` proves both projections, the bound on the signed word and the comparison that expires hits before the current row. `heap_root` derives a global minimum from the local comparison between parent and child slots. `queue_cursor` then proves the same row-union property for the root, including the case of an empty queue. These theorems assume the live slots contain valid hits, cover all matching cursors and obey the parent ordering. The in-place heap updates still need a refinement proof. The executable tests cover both insertion orders, 4,096 tied hits, changes of block and worker, and the final unterminated row.

The scanner can share an index across at least 40 filters. For four-byte filters, `pair_members` and `pair_slots` cover combinations of two adjacent UTF-8 classes with at most two spellings each. `skip_two` proves that an unmarked triple excludes two successive starts provided both the leading and trailing triples of every match are marked. `inverse_gap` shows that filtering out a hit preserves all preceding misses in order. `byte_split` and `triple_key` show that masking the low three bytes of a little-endian word gives every case variant the same bucket regardless of the fourth byte. `index_range` bounds the multiplication and bucket index. `last_load` checks that a fourth byte is available whenever the three characters fit before the final line feed. `bucket_members` proves that collisions preserve every pattern in the model's bucket list. The implementation also compares all three folded bytes, since masked punctuation can collide. `index_debit` accounts for the work spent on links and full comparisons. On exhaustion, indexed patterns join the heap at the current row boundary. The proof of `cursor_min` applies when the shared scan and the individual searches both return valid cursors. The correspondence of the array links to the list, complete marking of both triples, the validity of the shared cursor and the transition to individual searches remain assumptions.

For a folded ASCII suffix such as `list`, a mask indicates which columns use wider spellings. `retained_mask` shows that clearing choices beyond the consumed columns keeps the same low bits and leaves an allowed mask below 15. This assumes that two wide characters fill at least four bytes. `prefix_same` shows that the remaining characters cannot affect the filter once four bytes have been written. Proving that the encoder enumerates exactly these prefixes is still open.

For adjacent characters, `tail_product` and `product_budget` cover the product of the left class’s final bytes and the right class’s spellings, subject to the 15-slot limit. `shifted_prefix` places the filter one byte before the right scalar when that spelling has at least three bytes. `stable_span` and `guard_tail` preserve a later byte test given unchanged intervening widths and a common tail. These results assume the supplied inverse classes, widths and tail values are correct.

For an initial three-byte key, `solo_mark` shows that each possible predecessor preserves the suffix and fits a word. `solo_skip` rules out skipping a match under complete prefix and suffix marking. `probe_origin` bounds the three reads and the verification start even when the logical predecessor lies before the block. The code must still avoid reading that predecessor. The tests exercise the first position, every predecessor byte and a restart in the next block.

Each shared index contains at least 40 patterns with at most 15 stored prefixes apiece. A fixed ASCII filter needs one, a pair of two-byte classes needs at most four, and the all-wide mask in a four-column suffix always duplicates a shorter choice. Other patterns have at most 16 slots. Under these bounds, `head_capacity` limits the total to 65,496 slots, leaving room to encode slot numbers with an offset of two. `head_offset` relates the shifted address to the original bucket number and checks the padded final read. `low_mask`, `head_roundtrip` and `chain_fields` show that adjacent bytes cannot change the stored link and that unpacking recovers the pattern number and previous head.

The model assumes correct decoding, inverse classes and byte searches. It leaves the byte implementation, malformed input handling, block boundaries and native code open. The [table generator](../text/fold.py) checks the pinned Unicode 16 data, idempotence and spelling capacity. The [executable checks](../tests/lgrep.py) read all 1,484 simple mappings separately and exercise both directions, changing byte widths, malformed data, overlapping matches and ordered workers. Run `make -j1 grep-test` and the replay above.

## Byte regular expressions

[RegexSearch.lean](RegexSearch.lean) proves two conditional optimizations for `lgrep -E`. Every match of a concatenation containing a literal must contain that literal. Filtering candidate records before applying the full predicate preserves the ordered output when the filter retains all matches. For a deterministic step on complete states, filling a cache miss with the step itself preserves the answer through the end marker, even if the table changes at each position. Every hit must return the correct transition for the full state, including boundary context.

The executable and source map checks above exercise fixed strings and selected whole-line expressions. They do not establish the regex parser, literal extraction, state encoding, cache invariant or generated machine code. The [executable tests](../tests/lgrep.py) compare numbered records with Python byte expressions and exercise malformed patterns, read boundaries, worker output and cache exhaustion.

[ByteRun.lean](ByteRun.lean) covers the repeated-class filter. It relates the two table halves to a 256-bit bitmap. Intersecting two overlapping runs extends the guaranteed width. A window miss permits advancing by the number of complete candidate starts, retaining the suffix that could still match. Shortening a required run gives a necessary condition. Clearing the LF bit keeps each candidate within one record. [Slice replay](../tests/slices.py) checks these five lemmas separately. The proofs model predicates at byte offsets. They assume the machine masks encode those predicates and the compiler identified a mandatory run.

## A single backreference

[RepeatedSearch.lean](RepeatedSearch.lean) models the two normalized runs beside a separator in the [restricted grammar](../docs/tasks.md#repeated-text). Trimming both to the shorter length preserves the existence of a nonempty common suffix on the left and prefix on the right. The proof reuses the prefix table from [SearchBridge.lean](SearchBridge.lean). It shows that the final state after the whole left window is positive exactly when that overlap exists. A second argument rules out a word boundary strictly inside a run of word bytes.

The theorem `retry_ok` covers a check on both outside positions. Given a correct prefix table and the longest suffix that is a prefix, following successively shorter links finds a passing positive width exactly when one exists. The check is an arbitrary predicate on width for the current separator. The proof assumes that the matcher evaluates it correctly.

The two inner positions stay fixed for every candidate width at the same separator. The theorem `inner_bounds` checks that the bytes on each side of those positions are inside the record when both runs and the separator are nonempty. The theorem `separator_ok` combines the two fixed checks with `retry_ok`. The [replay](../tests/search_proofs.py) maps `pairAt` and `passesTests` to both target binaries. It checks observed output and status on three small sets of input rows per target, including a rejected word boundary between a digit and a letter.

These statements assume the right runs and the right byte classes were supplied. The parser, delimiter search, case mapping, outer neighbor checks, short comparisons and translation into machine instructions remain outside this proof. The executable tests compare these paths with an independent byte matcher and use explicit expected counts on long repetitive inputs.

## Lookaround

[Lookaround.lean](Lookaround.lean) treats a pattern as a relation on two positions in a fixed row. A successful match may start and end at the same position. For unanchored occurrence anywhere on a row, consuming an initial positive lookbehind or a final positive lookahead preserves selection. Reversing the row reverses concatenation, and a lookahead becomes a lookbehind at the mirrored position. A separate theorem excludes overlapping literal hits when the first byte never recurs inside the literal.

The [matcher](../docs/tasks.md#lookaround) also reverses anchors, compiles repetitions, evaluates nested checks and caches transitions. The model assumes the subpattern relations and byte predicates are correct. The parser, graph construction, direction of every transition, bit packing and optimized code are tested separately. These seven results do not certify the executable.

## Recursive search

[RecursiveSearch.lean](RecursiveSearch.lean) models matching rules as a newest-first list. Choosing the first candidate on equal ranks is associative. Scanning older rules with an accumulator gives the same decision as folding from the other end. The winner has at least the rank of every match, and a new match wins a tie. Dropping a directory's rules restores the parent stack. Filtering and rendering contiguous groups in order gives the same stream as filtering and rendering the concatenated queue.

The six theorems assume the candidates and ordered groups are correct. Directory records, glob parsing, sorting, file opening and worker implementation remain outside this model. [Executable checks](../tests/lgrep.py) cover nested rules, links, a FIFO, arbitrary filename bytes, deep and wide trees, and multiple worker counts. See the [directory contract](../docs/tasks.md#recursive-search) for the stable-tree assumption.

## Alternatives

[ChoiceSearch.lean](ChoiceSearch.lean) models a compiled expression as a graph whose steps emit byte lists, including empty transitions. A filter must show that each step either completes a selected string or retains a suffix of the bytes read so far, and that a pending suffix cannot be an accepting state. Induction on finite runs proves that every accepted row contains at least one key, even through cycles and joins. A row with no key can therefore be skipped. Two further theorems cover the unique endpoint of a class run before a disjoint delimiter and separation from the last byte of a later literal.

These are conditional results. The [planner](../utilities/lgrep.kn) does not emit a checked graph certificate. Parsing, extracting keys, the exact boundary and class checks, the limits and generated code are tested separately. The [executable tests](../tests/lgrep.py) compare numbered LF records with Python byte expressions, including empty branches, overlapping candidates, edge assertions and fallback when paths exceed the budget.

## Zstandard

[Zstandard.lean](Zstandard.lean) proves nine local properties for [lgrep](../utilities/lgrep.kn). A forward copy with a positive distance repeats the initialized history even when the match overlaps its source. A full word copy only needs initialized source bytes if the distance is at least eight. Two eight-byte stores cover matches of eight to sixteen bytes. Short literal stores end within the following match. Compaction retains legal match sources and the checksum tail.

The remaining results cover four-stream output partitioning, padded Huffman lookups, sequence table addresses and complete checksum stripes. [Direct tests](../tests/codec_ops.py) compare both native implementations with independent byte-by-byte copies, prefix streams and modular arithmetic. The source map associates these conditions with [calls](../native/task/codecs.md) in the utility.

The [decoder](../docs/tasks.md#zstandard) uses [RFC 8878](https://www.rfc-editor.org/rfc/rfc8878.html), the [frame format](https://github.com/facebook/zstd/blob/dev/doc/zstd_compression_format.md) and the [XXH64 specification](https://github.com/Cyan4973/xxHash/blob/dev/doc/xxhash_spec.md). The proofs assume the stated bounds and byte-copy semantics. They leave entropy decoding, checksum arithmetic, framing, the connection to machine instructions and complete decoder correctness open. [Executable tests](../tests/lgrep.py) check reference frames, malformed input, history compaction and record boundaries across frames.

## Gzip

[Gzip.lean](Gzip.lean) covers the seven-byte lookahead for a length and distance pair, the two prefix table ranges, initialized match sources, progress, repetition across doubling steps, retention of every legal distance after compaction and the member size modulo 2^32. The copy proof assumes a positive legal distance and a correct byte copy. The initialized prefix starts with one period. Each full step doubles its length, preserving divisibility by the distance. A final partial step needs only the already initialized bytes.

A checked eight-byte load keeps 57 bits after the starting shift. A short literal uses at most nine. The remaining 48 bits suffice for a length and distance pair, or for a code of up to 15 bits and three short literals. The `burst` lemma bounds the output cursor even when the first literal crosses the usual flush threshold. It covers the single-copy case when the distance is at least the width. Shorter distances retain the doubling loop.

The `fields` lemma checks separation of the four packed fields with arithmetic division and remainder. A valid positive base puts every match above the reserved tag. The [probe](../tests/search_proofs.py) exercises the actual `gEntry` instructions and derives the expected bases by accumulating the sizes of the code ranges. It checks all 885 legal code and width combinations per target. It does not prove that a given input stream selects the intended entry.

The runner binds six decoder procedures to both native source maps. It compares a stored empty block, three bytes of stored data and a wrong length complement to a small model on each target. Two negative controls deliberately predict wrong output and acceptance. Two more substitute a reserved tag and an incorrect bit count for legal entries. The model assumes a complete payload and correct wrapper. The separate [CRC model](CrcBytes.lean) covers the reflected recurrence and folding constants. Huffman construction, bit parsing, checksum integration, the stream driver and the machine instructions still need refinement proofs. The [executable tests](../tests/lgrep.py) separately exercise those paths, including a 32 KiB reference after compaction and an invalid reference across members.
