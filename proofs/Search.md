# Fixed-string search reference

[Search.lean](Search.lean) relates an executable Lean search algorithm to a declarative definition of record selection. It is a public reference for LAW-007 through LAW-010. The four Kern acceptance results remain `NOT_RUN`. A proof connecting this model to the shipped Kern source and output path is still required.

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
