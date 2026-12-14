# Greedy lines

Use [linebreak](../linebreak) to compute Unicode opportunities from text
and wrap shaped atoms, or supply advances and allowed breaks directly.
The direct greedy API returns exclusive atom ends. Map those ends back to
the original byte ranges before painting or placing a caret. A word that
fits on the next line moves there whole even with wrap-anywhere enabled.
Hanging spaces stay with the preceding line. A final newline creates a
final empty line.

## Interface

Join [greedy.kn](greedy.kn) and [wrap.kn](wrap.kn) to build the task.
A stream holds up to 65536 paragraphs. Each begins with three little-endian
signed 32-bit words giving the atom count (0 to 65536), available width
and wrap-anywhere bit. Each atom has three words.

| Field | Meaning |
| --- | --- |
| advance | Nonnegative width in the same units as available width |
| kind | 0 ordinary, 1 entirely hanging, 2 mandatory line end |
| soft | 1 permits a regular break before this atom, 0 forbids it |

The response for each paragraph is a 32-bit count followed by that many
32-bit ends. Empty input text has one end at zero. The driver rejects
short records, invalid tags, negative measurements and excessive counts.
Earlier paragraphs may already have emitted results.

A host with its own storage can use the two pure functions instead.
Call `greedy_mark(index,regular,used,soft)` before
`greedy_break(index,regular,used,width,advance,kind,anywhere)` with
the updated regular boundary. Start regular and used at zero. A zero
result consumes this atom and adds its advance. A positive result ends a
line and resumes there with both accumulators cleared. A negative result
rejects the request. At exhaustion append the atom count.

## Coverage

Run `PYTHONPATH=. python3 -B rune/greedy/test_greedy.py`. The
[strict laws](greedy.laws.kn) check both decisions. The task replays
308 paragraphs on x86-64 and emulated ARM64, plus exact fit, zero advance,
word priority, 65536 newlines and nine rejections. The [reference](reference.kn)
records ends in UTF-8 bytes and advances in 1024ths of a pixel. Rune shapes
one placeholder byte for empty text, which the host maps to zero real atoms.

To refresh, run [oracle.rs](oracle.rs) as an example of rune-text at the
[pinned revision](../upstream.json) with default features off and
`embedded-fonts` on. Pipe stdout through [freeze.py](freeze.py).
The 14 samples use Inter at 16 pixels, scale one, 11 widths and both wrap
modes. They cover spaces, hard breaks, a combining mark and a nonbreaking
space. The fixture adapter infers soft boundaries after ASCII space runs.
The optional linebreak task uses Rune's Unicode rules and keeps supplied
ligature groups intact.
Mixed wrapping styles, partially hanging atoms, indentation, pretty wrapping,
justification and ellipses are outside this pass.
