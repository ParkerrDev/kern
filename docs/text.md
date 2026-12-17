# Text

Metal text is UTF-8 bytes in task storage. A task keeps text in a byte `buf` and names one piece of it with a start offset and a byte length. Command-line arguments, file and stream input, decoded string fields and table text cells all use this form, so one set of byte operations works on every source.

```metal
task {
  buf line[4096];
  proc main() {
    try let n=arg(1,line) else { return errno(); }
    if utf8(line,0,n)!=n { fail("argument is not UTF-8"); }
    number(1,n-countbyte(line,0,n,32));
    byte(1,10);
    return 0;
  }
}
```

This prints the number of bytes in the first argument that are not spaces, after rejecting an argument that is not UTF-8.

## Validate at the boundary

`utf8(b,start,n)` returns the absolute offset just past the longest well-formed UTF-8 prefix of the slice. A valid slice returns `start+n`, so `utf8(b,i,n)==i+n` is the validity test. Like `findbyte`, the result is an absolute offset and can equal the capacity.

| Bytes | Result with start 0 | Reason |
| --- | --- | --- |
| `68 c3 a9` | 3 | `hé` is valid |
| `61 80` | 1 | A continuation byte cannot start a character |
| `c0 80` | 0 | Overlong encoding of U+0000 |
| `ed a0 80` | 0 | U+D800 is a surrogate |
| `f4 90 80 80` | 0 | Above U+10FFFF |
| `61 e6 97` | 1 | The last character is incomplete |

The rules are those of Unicode table 3-7: every sequence is complete, uses its shortest form, stays below U+110000 and avoids the surrogates. The result is the same position that Rust reports as `valid_up_to` and Python as the start of a strict decoding error. The slice rules match the other byte operations. The buffer may be a shared borrow. A negative start, a start beyond the capacity or a length that does not fit stops the task. An empty slice may start at the capacity.

Validate once where bytes enter the program. Afterwards a slice that starts and ends on character boundaries is valid text. A byte below 0x80 or at or above 0xC0 starts a character. Bytes from 0x80 through 0xBF continue one.

### Streams

A read can end inside a character. When `utf8` stops within three bytes of the end of the data read so far, those bytes may be the start of a character that the next read completes. Move them to the front of the buffer and read again. At the end of input any bytes still held are an error. The [stream checker](../examples/utf8.kn) prints the offset of the first bad byte this way and accepts arbitrary read sizes.

```sh
./metal build examples/utf8.kn --io -o build/utf8
printf 'ab\355\240\200' | build/utf8
```

This prints 2 and exits 1.

## Many text values

Keep many values, such as the text cells of a table column or the strings decoded from a record stream, in one arena: append their bytes to a single `buf` and keep each value as two word slots, its start and its byte length. Use length -1 for null. Empty text has length 0 and is distinct from null. A value never needs a terminator, so text can contain any character, including U+0000 when the source allows it.

## Working with text

| Need | Operation |
| --- | --- |
| Find a byte or an ASCII character | `findbyte`, `rfindbyte`, `countbyte` |
| Find a substring | `findbytes` |
| Compare or sort | `cmpbytes` orders by bytes, which is also code point order for valid UTF-8 |
| Build output | `put` for literals, `putnum` for numbers, `copybytes` for slices |
| Count characters | Count the bytes that start a character |

Each operation takes the buffer, an offset and a byte count, and checks the range before it touches memory.

## Case mapping

[`text/case.kn`](../text/case.kn) holds Unicode 17.0.0 case mapping as four [native tables](language.md#native-integer-tables). [Include](include.md) the file before a program that needs them. A task reads them without copying, and a program that uses only uppercase emits no lowercase data.

| Table | Columns | Meaning |
| --- | --- | --- |
| `upper_runs`, `lower_runs` | `first last step delta` | Code points `first`, `first+step` and so on through `last` map to the code point plus `delta` |
| `upper_more`, `lower_more` | `code a b c` | `code` maps to two or three code points, ending at the first 0 |

Both kinds of table are sorted, so a binary search finds a code point in at most nine steps. Check the `_more` table first. A code point in neither table maps to itself. The mapping is the full, unconditional one, so `ß` uppercases to `SS` and `İ` lowercases to `i` followed by U+0307. Language-specific and context-dependent rules, such as Lithuanian dots or a final sigma, are left to the program. [`text/case_check.kn`](../text/case_check.kn) contains `upper` and `lower` procedures to copy. It prints every code point that changes. The [test](../tests/text.py) compares that list with Python's mapping on both targets. Regenerate the tables with [`text/case.py`](../text/case.py) from the Unicode data files.

```sh
printf 'include "text/case.kn"\ninclude "text/case_check.kn"\n' > build/case.kn
./metal build build/case.kn --include . --io -o build/case
build/case | head -3
```

The first line is `65:65/97`: `A` uppercases to itself and lowercases to `a`.

## Character properties

Each file in [`text/props`](../text/props) holds one Unicode 17.0.0 property as one pure function of a code point. [Include](include.md) the files a program uses before it, and call the functions from pure code or a task.

| File | Function | True for |
| --- | --- | --- |
| `alphabetic.kn` | `is_alphabetic(c)` | the Alphabetic property: letters, letter numbers such as `Ⅳ` and marks such as U+0345 |
| `lowercase.kn` | `is_lowercase(c)` | the Lowercase property, which includes `ª` and `ⅰ` |
| `uppercase.kn` | `is_uppercase(c)` | the Uppercase property, which includes `Ⅰ` and `Ⓐ` |
| `cased.kn` | `is_cased(c)` | the Cased property: lowercase, uppercase and titlecase letters |
| `case_ignorable.kn` | `is_case_ignorable(c)` | the Case_Ignorable property: marks, format characters, modifiers and `.`, `:` and `'` |
| `numeric.kn` | `is_numeric(c)` | general categories Nd, Nl and No, so `٣`, `Ⅳ` and `½` |
| `white_space.kn` | `is_white_space(c)` | the White_Space property: 25 code points |

These are the definitions Rust's `char` methods of the same names use. Cased and Case_Ignorable decide the one context rule of full lowercasing: a capital sigma becomes a final `ς` when a cased letter comes before it and none after it, with case-ignorable characters skipped on both sides. A character is alphanumeric when `is_alphabetic(c) || is_numeric(c)`. Titlecase letters such as `ǅ` are neither lowercase nor uppercase. Each function is a search over the code points where the property changes, so it compiles to at most 11 comparisons with constants and needs no index proofs. A program must call every helper it includes, so the properties live in separate files.

```sh
printf 'include "text/props/numeric.kn"\nfn main(c) = if is_numeric(c) { 1 } else { 0 }\n' > build/numeric.kn
./metal build build/numeric.kn --include . -o build/numeric
build/numeric 1633
```

This prints `1`: U+0661 is the Arabic-Indic digit one. The [test](../tests/text.py) runs every code point through each function on both targets. It checks the count of members, compares `is_numeric` with Python's categories and checks that every letter Python knows has the matching property. Regenerate the files with [`text/props.py`](../text/props.py) from the Unicode data files.

## Binary64 as text

[`text/float.kn`](../text/float.kn) writes a binary64 as the shortest decimal that reads back to the same bits and, when several decimals of that length do, the one closest to it, with ties to an even last digit. Its globals are in [`text/float_storage.kn`](../text/float_storage.kn), so it can be combined with other fragments: [include](include.md) that file among a task's globals and `text/float.kn` after every global, before the procedures that call it. Its names start with `sf_`, and its locals with `fl_`, since a local cannot reuse a global's name, so a host keeps both prefixes free. `sf_text(bits)` takes the `to_bits` of the value, writes the text into the fragment's buffer `sf_out` and returns its length. The notation is the one `serde_json` 1.0.157 writes: fixed when the power of ten of the leading digit is from -5 to 15, with `.0` after a whole number, as in `100.0`, `0.1` and `0.00001`, and otherwise the digits with a point after the first, `e`, a sign and the exponent, as in `1e+16`, `1e-6` and `1.7976931348623157e+308`. Zero is `0.0` or `-0.0`. `sf_digits(bits)` gives the digits alone for another notation: `sf_dig[0, sf_n)` holds them and the value is 0.d1d2... times 10 to the `sf_k`.

```metal
task {
  include "text/float_storage.kn"
  include "text/float.kn"
  proc main() {
    let n = sf_text(to_bits(0.1f64 + 0.2f64));
    write(1, sf_out, 0, n);
    byte(1, 10);
    return 0;
  }
}
```

This prints `0.30000000000000004`. The digits come from Burger and Dybvig's free-format algorithm on exact integers of up to 1,280 bits, so no step rounds; a value takes at most about 60,000 limb operations, most for the smallest and largest exponents. Infinities and NaN have no text and must be handled before the call. The [test](../tests/float_text.py) writes every binary exponent at its ends, the neighbours of powers of ten and 50,000 random values on both targets, compares each with Python's `repr` in the same notation and reads each back to its bits.

## Speed

The helper on each target skips blocks of 16 ASCII bytes: SSE2 on x86-64 and NEON on AArch64. A byte at or above 0x80 sends that block through the sequence checks one character at a time. See the [ABI notes](../native/task/abi.md#utf-8-prefixes) and the [tests](../tests/text.py), which compare every one and two byte string, a grid of three and four byte strings and 20,000 random strings with Python's strict decoder on both targets.
