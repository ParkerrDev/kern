# Codong port

## Toolchain

- Codong 0.1.3 (`codong version`), built from https://github.com/brettinhere/Codong
  at commit `90cbbfc0f43d86dd68756e3bb9624a2d722ba521` (the triage clone).
- License MIT. TOOL `codong`, sha256
  `fb23238ae94d5472ccc68711337342595f9cb50f7f1205d1975ae9dc0cc32a96`.
- Host toolchain: Go 1.26.11 through `mise x go@1.26.11` (codong shells out to
  `go mod tidy` and `go build`). The generated go.mod says `go 1.22`.
- Module: `evaluation/matched/catalogue/codong.py` (slug `codong`, KEY `codong`).

## Build and launch

- Source: one file, `suite.cod` (96 kernels, a `codes` table, the driver).
- Build (in the build folder):
  `mise x go@1.26.11 -- <tools>/Codong/codong build suite.cod -o suite`.
  `codong build` is the documented compile-to-binary route; it writes main.go,
  runs `go mod tidy`, then `go build -ldflags "-s -w"` with CGO off. No extra
  flags. `codong run` builds the same Go and caches a binary under
  ~/.codong/cache; the explicit build is used so the program is a fixed file.
- Build environment: `TMPDIR=<tools>/Codong/tmp`, `GOTOOLCHAIN=local`,
  `GOPROXY=file://$(go env GOMODCACHE)/cache/download`, `GOSUMDB=off`,
  `GOFLAGS=-p=4`. The proxy and sumdb settings make `go mod tidy` resolve the
  runtime's modules from the local module cache, so the build is offline
  (`GOPROXY=off` alone fails because tidy queries module versions). None of
  these change the produced binary's code. Warm build: 1.5 to 2.3 s; a cold Go
  build cache takes longer (10 to 30 s per the triage).
- Launch: `suite <k> <inputs...>` (13 MB static Go binary). RUN_ENV empty; the
  study's `GOMAXPROCS=1` applies through run.ENV.

## Check results

- `check codong`: 0 failing launches, 15360 answers checked, slowest launch
  0.08 s (edit).
- `check codong --extra`: 0 failing launches, 18580 answers checked, slowest
  launch 0.08 s (edit).

## Float semantics

Every Codong number is a Go float64 (no integer type). Integer results are
exact while every intermediate stays within 2^53. I evaluated all 96 trees
exactly in Python on the 40 fixtures and every extra input and recorded the
largest magnitude of any operand or arithmetic result
(`work/Codong/magnitude.py`): the largest is `root` at 2.5e15 (`mid * mid`,
just under 2^52), then `catalan` and `choose` near 2^41, `modpower` near 2^40;
every other task stays under 2^33. Nothing exceeds 2^53, so **no program gives
a wrong answer because of float semantics** on the study's inputs, and the
checks confirm it. `root` is the one with little headroom: inputs about 3.6x
larger would push `mid * mid` past 2^53. Division is exact by the same bound
(`int(a / b)` truncates the correctly rounded quotient, which cannot cross an
integer while |a| < 2^53), and `%` is `math.Mod`, which is exact.

## How the tree maps to Codong

- `while`, `if` / `else if` / `else` and early `return` map one to one.
  Layout follows SPEC.md section 18 (4 spaces, `{` on the same line) and the
  official examples, because `codong fmt` prints "not yet implemented" in this
  release. Kernels are `fn q0(vn)` / `fn q12(vs)` without type annotations
  (optional, used only for agent tool schemas).
- `and`/`or` become `&&`/`||`; the generated Go short-circuits them
  (`cAnd(a, func() Value {...})`), so no rewriting was needed.
- `+ - *` and comparisons are the float operators. `%` is `math.Mod`
  (truncating, sign of the dividend, as C). `//` becomes `int(a / b)`: `/` is
  float division and `int()` (documented in SPEC_FOR_AI.md "Type conversion")
  truncates, which is C's rule.
- Compound assignment exists for `+= -= *=` (and `/=`, which is float
  division), so `+= -= *=` are kept; `//=` and `%=` are spelled out.
- Parentheses: minimal, by SPEC.md section 16 precedence (same grouping as C
  for every operator the trees use). `int(...)` counts as an atom.
- `len(s)` is `vs.len()`, Go `len` on the string (O(1)), inlined at each use.

## Departures from the shared conventions

1. Byte reads. Codong has no `ord`/char-code function, and `s[i]` returns a
   one-character string. A global map `codes` is built once at program start
   with the documented `chr()` (`codes[chr(c)] = c` for c in 0..255), and
   `s[i]` becomes `codes[vs[vi]]`: a string index plus a Go map lookup per
   byte read. This is the only way to get a byte's value in the language.
2. Scratch table. No `[0] * n`; `table = [0] * 257` becomes
   `vtable = range(0, 257).map(fn(x) => 0)`, a fresh 257-element list per call
   using the documented `range` and `map`.
3. Driver: `args.all()` from the args module (documented in SPEC_FOR_AI.md;
   `args.get(i)` is broken for number literals, as the triage found, so it is
   not used). `k = int(argv[0])`, numeric inputs parsed with `int()` (which
   goes through ParseFloat and truncates; exact for the study's inputs).
   Dispatch is a `match k` with one arm per kernel, inside the loop over
   inputs; each arm is `print(qK(...))`. `print` writes each line with
   `fmt.Println` (unbuffered).

## Compiler bugs found

None that affect the port. Noted but avoided: `args.get(i)` with a number
literal (triage), and `codong fmt` being a stub. Side note: a named
function's body treats any name that is also a top-level variable as the
global (codegen skips declaring it as a local), so the driver's top-level names
(`codes`, `c`, `argv`, `k`, `a`) were kept clear of the `v` prefix; no kernel
variable can collide.

## For a reviewer

- Performance is dominated by boxing: every value is a Go `interface{}`
  holding a float64, every operator is a runtime call, each byte read is a
  string index plus map lookup, and each kernel call goes through `cCallFn`
  with a deferred `recover`. That is Codong's own code generation, not a
  port choice.
- The build depends on the Go module cache already holding the runtime's
  modules (it did after the triage build). On a machine with an empty cache
  the offline build would fail at `go mod tidy`.
- `root` is the only task near the float64 exactness limit (2^52 of 2^53).
