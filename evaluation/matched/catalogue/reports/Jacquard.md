# Jacquard: blocked

Status: blocked. No module was written; `evaluation/matched/catalogue/jacquard.py`
does not exist.

## Toolchain

- Release `jacquard-core-0.3.0` (prebuilt `jacquard-linux-x86_64.tar.gz`,
  sha256 verified at triage), tag commit
  `daf87fb4837cc69339116746818f64821dc4cb8e`, Apache-2.0.
- Launcher `tools/Jacquard/jacquard-0.3.0-linux-x86_64/bin/jac`
  (sha256 `2182e6968908d8a88d4b44247379d6860d9f072f17000f9d5093ce7d33ce1d40`),
  native executable `libexec/jacquard/jacquard`.
- Source read: main at `60b0c4151ea60373b831294ec22a6c89065d3473`
  (`src/FriendMachine_jacquard-lang`).

## Input channel

Jacquard cannot read argv (triage), so the port would use `INPUT = "stdin"`:
`next-line()` under `--allow console` reads k and then one input per line.
That part works.

## Why it is blocked

Every bare top-level expression's value is printed to stdout after the
program's own output, followed by a newline, and nothing can turn that off:

- Interpreter: `bin/main.ml` line 403, `unmetered_print (fun () -> Value.display v)`
  for every top-level expression that evaluates successfully. There is no
  condition on the value or its type.
- Native build: `src/native/emit.ml` line 1122 emits
  `{ char *s = jq_display(_v); puts(s); free(s); fflush(stdout); }` for every
  top-level expression, again unconditionally. Even a value that displays as
  empty would still add a `\n` from `puts`.
- The documentation states the same contract: `docs/SKILL.md` ("`run` loads
  declarations, then evaluates each bare top-level expression in order"),
  `docs/tutorial.md` (`fact(5)` prints `120`), `docs/designs/project-structure.md`
  ("`project run` evaluates and prints each value in order, exactly as
  `jacquard run` prints every top-level value"), and the native console example
  in `docs/stdlib.md` (`stdlib-console-input-native`), whose expected stdout
  ends with the extra line `2`, the value of `loop(0)`.
- `Unit` displays as `()`, `Text` displays quoted (`"total: 3 of {limit}"`),
  `Int` in decimal.

Routes checked and ruled out:

- A file with only declarations runs nothing (`jac run` prints nothing and
  exits 0 without reading stdin). There is no `main` entry convention.
- The prelude has no exit or halt effect (effects: async, eval, abort, throw,
  state, emit, console, clock, net, fs, infer, console-input, dist, channel,
  check, fault, audit, approval, secret, judge, workspace and instance
  variants). An unhandled `abort` or a runtime failure exits 2, an ungranted
  effect exits 3; neither is exit 0 with clean output.
- `jac project run` prints entry values the same way; `jac test` forbids
  top-level expressions and prints PASS/FAIL lines and a summary; `jac host`
  speaks its own protocol.
- `jac run` and `jac build` have no option that suppresses the value print
  (`--help` checked for both).

The only way to get byte-exact output would be to print every answer but the
last with `println` and make the last answer the top-level value (an `Int`
displays in decimal). That splits the printing over two mechanisms, depends on
there being at least one input, and is not a documented way to end a program,
so I did not use it. If the study accepts it, the rest of the port looks
feasible: the triage's stdin probe computes popcount, adler and distinct
correctly when built natively.

## Reproduction

`probe/Jacquard/trailing-unit.jac`:

```
echo() = match next-line() {
  | None -> ()
  | Some(line) -> { println(line); echo() }
}

echo()
```

```
J=tools/Jacquard/jacquard-0.3.0-linux-x86_64/bin/jac
printf '1\n2\n' | $J run probe/Jacquard/trailing-unit.jac --allow console | od -c
# 1 \n 2 \n ( ) \n      exit 0
$J build probe/Jacquard/trailing-unit.jac -o /tmp/x && printf '1\n2\n' | /tmp/x --allow console | od -c
# 1 \n 2 \n ( ) \n
```

`probe/Jacquard/decls-only.jac` (the same function with no top-level call)
prints nothing and never reads stdin.

## Compiler bugs

None found. The trailing value print is documented, intended behaviour.

## Check results

Not run: there is no module to check.
