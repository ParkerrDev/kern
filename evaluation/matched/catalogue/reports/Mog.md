# Mog: blocked

The port can't be done with the published toolchain. mogc's only backend miscompiles ordinary integer arithmetic. The runtime also crashes at its first garbage collection on x86-64. Neither problem can be worked around in Mog source. I wrote the emitter and module in full (`evaluation/matched/catalogue/mog.py`). It generates all 96 kernels and a driver that compile with the published toolchain, but 82 of the 96 launches fail.

## Toolchain

- Source: https://github.com/voltropy/mog, commit `b64a7eb388f2fda66e014ffcc3d88635e914c694`, MIT. The compiler crate reports version 0.1.0.
- Tool: `tools/Mog/bin/mogc`, sha256 `8c21f2bac92670462549dd75816ff714c8b37474a8a3248783ec2cf4a2c6dd6c`. The runtime is `tools/Mog/libmog_runtime.a`, found through `MOG_RUNTIME_DIR`.
- Build: `MOG_RUNTIME_DIR=<tools> TMPDIR=<folder> mogc suite.mog -o suite -O2`. Launch: `./suite`. INPUT is `env`: Mog has no argv, and the built-in POSIX host offers `process.getenv`, so the arguments come from `MATCHED_ARGS`.
- `-O0/-O1/-O2` only reach the final `cc` link step and change nothing in the generated code. rqbe (an in-process Rust rewrite of QBE) is the only backend. No other execution route exists.

## Check results (published toolchain)

- Plain run: `82 failing launches, 14720 answers checked, slowest launch 0.32s`. There are 61 segfaults, 4 timeouts (collatz, luhn, palindromes, isbn) and the rest are wrong answers or bogus index errors. For example, root(1) gives 0, catalan(2) gives 1, and area raises "index 17, length 4". The 14 that pass do so by luck of register assignment: zeros, josephus, reverse, fraction, clock_time, ipv4, ones, trailing, mirror, varint, choose, partition, residue, inverse.
- `--extra` run: `121 failing launches, 17806 answers checked, slowest launch 1.35s`. The extra inputs add their own failing launches on top of the fixture launches (the check runs both per task).
- Miscompiled loops cause 4 timeouts in the plain run and 8 in the extra run. Among the launches that finish, the slowest takes 0.32 s (plain) and 1.35 s (extra), but those times mean little while the answers are wrong.

## Blocking bugs (reproductions in `probe/Mog/blocked/`)

1. **rqbe drops the register copy for commutative two-address operations** (`add_copy.mog`: expected 6, prints 3).
   - In `rqbe/src/amd64/emit_asm.rs`, `emitf` handles the `+` prefix (add, imul, and, or, xor) by swapping operands, but never falls through to the `-` branch that emits `mov arg0, dest`. Upstream QBE's `emit.c` does fall through.
   - When the register allocator gives the result a register other than the first operand's, the instruction reads whatever that register last held. For example, `mov (%rax),%rax; add $0x1,%rcx` comes out of `vhi := vn + 1`.
   - This is also the "slice miscompile" the triage saw (`add $0x1,%rdx` with rdx never loaded). It also explains why `y := f(); y + 1` and `(a.len as int) + 1` give garbage.
   - It can't be avoided in source: whether an `add` breaks depends on register allocation.
   - A three-line fix is in `rqbe-two-address-copy.patch`. With it, all those reproductions give the right answers.
2. **The runtime misaligns the stack on x86-64** (`gc_align.mog`: expected 900000, SIGSEGV).
   - `mog_protected_call_*` in `runtime-rs/src/stack_guard.rs` switches to a 16-aligned stack, does `push r11` and then `call`. Program code therefore starts with rsp ≡ 0 mod 16 instead of 8.
   - The first collection happens once 1 MB has been allocated. It runs `gc_collect`, which faults on `movaps %xmm0,(%rsp)`. Every program that allocates 1 MB dies.
   - The fix (`runtime-stack-align.patch`) adds `sub rsp, 8` before the push. The aarch64 path already keeps alignment.
3. **The GC does not trace strings held in arrays** (`gc_strings.mog`, run with fix 2 applied: expected alpha/beta/gamma, prints abcd three times).
   - `gc_trace_array` marks only the array's data block, which is OBJ_RAW. The strings from `split` are freed at the first collection and their memory is reused.
   - The driver keeps the arguments in a `split` array, so this alone would corrupt long launches.

## Workarounds already in the emitter, and other defects found

- **Byte access.** `s[i]` is rejected, `index_of` is missing from the runtime (link error), and map literals can't be the code table (see the last bullet). The driver turns each string input into an `[int]`:
  - `text.split("")` gives one string per byte (runtime behaviour, not documented).
  - A byte's code is 32 plus `.len` of the first part of splitting a printable-ASCII literal on that byte. A tab is handled separately as 9; it is the only other byte in the fixtures.
  - The kernel then reads `vs[i]` on the array. Like Kujo's bytes, the kernels index an int array, not the string.
- **`&&` and `||` don't short-circuit** (`short_circuit.mog`), although the guide says they do. Following rule 4, a right operand that could fault (index, division, remainder or call) becomes an if expression. Its constant arm is `0` or `1`, not `false`/`true`, because mogc types comparisons as int and rejects a bool `while` test.
- **`.len` is u64**, so `len(s)` is `(vs.len as int)`, inlined (O(1)). `.len()`, the form the collections chapter uses, fails to link.
- **No compound assignment.** `x += e` becomes `x = x + e`, and a table index is written twice.
- **No operator precedence.** Mixed operators are parenthesised; only a left operand of the same `+ * && ||` chains. `if`/`while` tests are always in parentheses (showcase style). A test that starts with `(` otherwise ends at its first `)`.
- **Map literal keys keep their escapes** (`map_escape.mog`: `{"\t": 9}["\t"]` gives 0), and a `"{"` key doesn't parse. Map index writes compile to `array_set`, so maps can only be filled through literals.
- **An element read from a `[string]` array compares as a pointer** unless it is bound to a `string`-annotated variable (`string_elements.mog`).
- A method call on a string literal doesn't parse. A map type can't be written as an annotation.
- Layout: the output is byte-identical to what `mogfmt --check` accepts (two-space indent). mogfmt isn't in the tools folder; I built it under `work/Mog/` to check.

## Diagnostic run with both fixes (not a result)

I built a patched mogc and runtime under `work/Mog/` (in `fake-tools`, not the published tools). After fix 1 and the short-circuit rewrite, the remaining 71 failures were almost all the bug 2 segfault. With fix 2 added, bug 3 appears. So upstream fixes for 1, 2 and 3 would very likely be enough. I did not try to get a full pass on patched tools, since that would not be the published toolchain.

## For a reviewer

- `evaluation/matched/catalogue/mog.py` is complete and its docstring starts with BLOCKED. It is not registered in `MODULES`. Delete it or keep it for when upstream fixes land.
- Speed of the byte conversion: each byte costs one `split` call on a 95-byte literal, inside the runtime. On the fixture sizes (at most 9 KB per launch) that is well under a few milliseconds.
