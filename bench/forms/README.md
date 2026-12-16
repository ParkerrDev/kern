# Tokens for data and geometry

The [interactive chart](https://parkerrdev.github.io/metal-lang/#forms) covers 66 public examples. The [CSV](../../docs/form-tokens.csv) records the UTF-8 byte length, SHA-256 and three token counts for each representation. These are source costs for the listed examples. A full agent trial would also charge for the task, context, repairs, conversions and failed attempts.

## Results

Totals use `o200k_base`. Count the body when the caller already knows its format. The named column charges the complete declaration, including the keyword, a one-letter name and braces.

| Material | Examples | Metal Lang body | Metal Lang named | Other representations |
| --- | ---: | ---: | ---: | --- |
| Tables | 12 | 2,224 | 2,266 | CSV 2,299 · JSON rows 2,462 · TOON 2,828 · JSON 4,803 · JSONL 5,059 |
| Vector icons | 32 | 603 | 729 | SVG 2,583 |
| Solid constructions | 10 | 258 | 298 | Triangle OBJ 2,550 |
| Drawing paths | 12 | 390 | 438 | Modal G-code 764 |

The aggregate hides losses. Metal Lang table bodies beat CSV on four inputs, tied on four and cost more on four. The largest loss was 16 tokens on the missing-value case. The same 12 tables cost 1,848 tokens as Metal Lang bodies and 2,347 in CSV under `p50k_base`. Changing tokenizers changes the counts without adding any independent examples.

The [64-solid study](solids.md) compares editable inputs separately from
finished triangle meshes and generated Lean proofs.
The [optimized SVG study](svgo) adds SVGO and pixel checks at six sizes.
The [binary comparison](binary.md) measures complete files and decode times
separately from source tokens.

## Equivalence

* [Tables](../form_tables.py) include dense values, repeated cells, Unicode, nulls, wide columns, embedded newlines and identical sales in two different orders. CSV receives the column types for free. Its blank numeric fields mean null. JSON rows includes one header. JSON and JSONL use keys per record. The [TOON reference implementation](https://github.com/toon-format/toon) reads back its own output. All formats must recover the same column order, row order, types and values within the shared integer range.
* [Icons](../../forms/icons) use a limited SVG vocabulary. The XML side uses a compact standalone SVG document. The body uses implicit defaults and can pack two digits per coordinate. The reader compares geometry and paint after reconstruction. The optional [raster test](../../tests/forms_icon.py) compares rendered pixels with librsvg. Arbitrary XML, CSS, fonts and transforms remain open.
* [Solids](../../forms/solids) compare an editable construction to an explicit triangle mesh. The reader checks the vertices, ordered faces and indices decoded from OBJ. This measures the advantage of high-level construction for these shapes. It cannot rank Metal Lang against other parametric modelers or general 3D assets.
* [Paths](../../forms/paths) preserve the ordered moves, coordinates, modes, units and feed rates in the offline drawing subset. The G-code writer removes redundant modal words. Decoding must recover the same state at every move.

## Reproduce

Run at the repository root with Python 3.11+, Node.js, npm and uv. Install librsvg for the raster comparison, Clang and LLVM for the desktop tests, and `qemu-aarch64-static` for ARM64 Linux. The first tokenizer run can fetch vocabularies.

```sh
make solver cross
mkdir -p build/forms
cp bench/forms/package.json bench/forms/package-lock.json build/forms/
npm ci --prefix build/forms --ignore-scripts --no-audit --no-fund
python3 -B -m unittest discover -s tests -p 'forms_*.py'
uv run --no-project --with tiktoken==0.14.0 python -B -m bench.form_tokens --check
```

[The counter](../form_tokens.py) charges each complete string independently, without a trailing newline or code fence. Remove `--check` to regenerate the report. The site pins the reviewed CSV hash. Publish a changed report only after reviewing the inputs and rerunning all round trips.
