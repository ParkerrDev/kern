# Matched CLI study, edition 5

Add Omega and Koru to all 45 [edition 4](edition4.md) entries before timing.
Keep the [original design](design.md), 96 programs, 24 families, 160 answers
per launch and both sessions. Run a fresh permutation of all 47 entries for
every warmup and measured block pair. Reverse each pair. Check source, build
plan, executable and runtime hashes before reusing a build. Reuse no timings.
Run the separate startup probe, extra correctness inputs and 24-program
batch-size control across this same field. Keep those controls separate from
the primary comparison. The index uses the existing scoring rule.

Apply Holm and simultaneous intervals to 46 planned elapsed-time comparisons
with C. The 1,081 possible pairs and alternate metrics remain exploratory.
This extension follows earlier results and a user request. The workloads and
implementations are deliberately selected, with correlated programs and a
single host. Neither inclusion nor a rank establishes a general language effect.

## Which Omega this measures

[Omega](https://www.aienos.com/) is the language of the AienOS project. Its
[GitHub repository](https://github.com/drakestapleton/omega-mv) keeps the
earlier history and points to [Interplane](https://interplane.io/omega/),
which publishes the compiler. This edition uses compiler release dbc6fed8c,
built from source commit dbc6fed8cab1574f59b485df4f5093f24cddff06, in the
OM-2 profile with the native x86-64 Linux target.

OM-2 is deliberately small and strict. It takes one statement per line,
prefix operators and typed values with no implicit conversion. Signed
overflow, division by zero and out-of-range indexes stop the program. Every
loop keeps Omega's default bound of 1,000,000 passes, like the fuel in the
Rust programs. No checked input reaches it.

Omega's `and` and `or` evaluate both sides. [The emitter](omega.py) splits a
condition where C would skip a read or a division, either into nested tests or
into a flag. Byte comparisons skip widening. Names keep the shared `v` prefix,
and blocks indent two spaces, as in the sample on Omega's site. The loops,
flags and tables count toward each program's tokens. Parsing, the 4,096-byte
output buffer, dispatch and `main` count in the complete source total. The
executable is static.

## Which Koru this measures

[Koru](https://korulang.org/) is an event continuation language that compiles
through Zig. This edition uses koruc 0.1.7 from commit
b5e68b409a6dcc8c7e585d49924b15fe7ab206b3, the head of `main` when this edition
was prepared. Koru publishes no release tags. The build uses Zig 0.15.2 and
ReleaseFast, the mode Koru's own benchmarks use.

[The emitter](koru.py) lowers the shared program trees to tail-recursive tors,
which koruc turns into loops. Names keep the shared `v` prefix. A loop returns
one value or a record. A value that is read once is written inline, as Koru's
own kernels do. Other values bind through a one-line `val` tor. Tables use a
257-cell `std/grid`, which checks every index. String reads and integer
overflow are unchecked in ReleaseFast, as in the Zig entry.

koruc 0.1.7 reuses a block label when an equality test sits inside an `if`
expression, and the generated Zig fails to compile. Those conditions use
`if` arms instead. The loop tors count toward each program's tokens. The `val`
and table helpers, parsing, dispatch and output count in the complete source
total.

Koru's `std/args` stops at 64 arguments, and every launch here passes at least
161. A Zig facet with two one-line procs reads the process arguments directly,
which is what `std/args` does below 64. The complete source total includes it.
Each answer prints with `std/io:print.ln`, which writes once per line.

Zig 0.15.2 cannot link this host's glibc 2.44 startup files. The build sets
`KORU_BACKEND_TARGET=x86_64-linux-gnu.2.39`, so Zig links its own copy of the
glibc 2.39 interface. A named target also drops native CPU features, so the
build sets `KORU_BACKEND_CPU=native` to keep Zig's default, which the Zig
entry also uses.

## Rebuild Omega

Use Linux x86-64. From a fresh directory, run the following in one shell.

```sh
base=https://interplane.io/omega/downloads
curl -fsSLO "$base/omega-compiler-dbc6fed8c-linux-x86_64.tar.gz"
echo "aa65e0121d7698a980716ffd2949b920b9c32b227c93d2ddf15b5318cad87d65  omega-compiler-dbc6fed8c-linux-x86_64.tar.gz" | sha256sum -c
mkdir omega && tar xzf omega-compiler-dbc6fed8c-linux-x86_64.tar.gz -C omega
export OMEGA_ROOT="$PWD/omega"
```

The builder checks the `omc` digest and compiles one OM-2 file.

## Rebuild Koru

Use Linux x86-64 with git. From a fresh directory, run the following in one
shell.

```sh
curl -fsSLO https://ziglang.org/download/0.15.2/zig-x86_64-linux-0.15.2.tar.xz
echo "02aa270f183da276e5b5920b1dac44a63f1a49e55050ebde3aecc9eb82f93239  zig-x86_64-linux-0.15.2.tar.xz" | sha256sum -c
tar xJf zig-x86_64-linux-0.15.2.tar.xz
git clone https://github.com/korulang/koru
git -C koru checkout b5e68b409a6dcc8c7e585d49924b15fe7ab206b3
(cd koru && ../zig-x86_64-linux-0.15.2/zig build)
export KORU_ROOT="$PWD/koru" KORU_ZIG="$PWD/zig-x86_64-linux-0.15.2/zig"
```

`KORU_ZIG` names the Zig that koruc uses, so the Zig entry keeps its own Zig.
The builder checks the commit, both versions and compiles `Suite.k` with its
facet `Suite.kz`.

## Kit

The kit bundles the static Omega program with Omega's license and notice.
It does not bundle Koru. The Koru repository names the MIT license in its
README but ships no license text. Build Koru as above and add it with
`--add Koru`.

## Other builds

The other 45 entries kept their verified edition 4 builds.
