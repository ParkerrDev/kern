# Optimized SVG and Metal Lang icons

SVGO reduced the 32 [icon files](../../../forms/icons) from 6,045 to 5,935 bytes after SVG normalization. The shorter XML took 26 more tokens under `o200k_base`. It tied the compact SVG on 15 icons and cost more on 17. Metal Lang's named declarations used fewer tokens than either standalone SVG on every icon under all three tokenizers.

| Count | Metal Lang body | Metal Lang named | Compact SVG | SVGO |
| --- | ---: | ---: | ---: | ---: |
| o200k_base | 603 | 729 | 2,583 | 2,609 |
| cl100k_base | 609 | 735 | 2,547 | 2,573 |
| p50k_base | 649 | 777 | 2,600 | 2,689 |
| UTF-8 bytes | 1,125 | 1,381 | 6,045 | 5,935 |

The [measurements](../../../docs/icon-optimized.csv) count each source independently. The body assumes the reader knows it is an icon. The declaration includes `icon a{...}`. Both SVG versions include the SVG namespace, viewBox and explicit paint where needed. Metal Lang supplies a default 24 by 24 canvas and a round black stroke. Neither XML version uses an external stylesheet or a shared sprite. See the [original comparison](../README.md) for the other forms.

## Equivalence checks

The [benchmark](../../icon_optimized.py) parses each original and checks the geometry and paint after both Metal Lang round trips and SVG normalization. SVGO 4.1.0 receives the same compact XML as the original comparison. The [configuration](svgo.config.mjs) uses multiple passes, precision 6 and the default preset with one exception. We disabled `convertPathData.removeUseless` for every file because removing the closing command changed pixels in the eye and pin.

Each original, Metal Lang export and optimized SVG must produce identical PNG bytes with librsvg at widths of 16, 24, 32, 48, 96 and 192 pixels. Height follows the aspect ratio. This checks six sizes in one renderer. The corpus contains small, original icons supported by Metal Lang's [integer vector grammar](../../../forms/icon.md). It cannot establish an advantage for arbitrary artwork, shared markup, editing tasks or other renderers.

## Reproduce

Run these commands from the repository root with Python 3.11+, uv, Node.js, npm and `rsvg-convert`. The recorded run used Node.js 26.14.0 and librsvg 2.63.4. The first tokenizer run may download vocabularies.

```sh
mkdir -p build/svgo
cp bench/forms/svgo/package*.json build/svgo/
npm ci --prefix build/svgo --ignore-scripts --no-audit --no-fund
python3 -B -m unittest discover -s tests -p icon_optimized.py
uv run --no-project --with tiktoken==0.14.0 python -B -m bench.icon_optimized --check
```

The last command requires both the optimizer and renderer. Omit `--check` to regenerate the CSV after all comparisons succeed.
