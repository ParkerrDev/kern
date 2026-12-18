# Calor port

Module: `evaluation/matched/catalogue/calor.py` (slug `calor`, KEY `calor`).

## Toolchain

- Calor 0.34.0, the published NuGet global tool (`dotnet tool install --tool-path tools/Calor calor`),
  tag commit `d839bb2ce772074e3eed7565766631ed0a884ace`, Apache-2.0.
- TOOL `calor` (the tool's apphost; the compiler itself is under `tools/Calor/.store/calor/0.34.0`),
  sha256 `cc7e35f98dacec9d43148806b9f6190f821ae43c86dca0ef8de81341effce766`.
- Generated program: built by the system SDK 11.0.101 (`/usr/share/dotnet/dotnet`) for net10.0,
  and launched on the study's private .NET 10 runtime (Microsoft.NETCore.App 10.0.14) at
  `<release>/dotnet10/usr/share/dotnet/dotnet`, the same runtime as the C#,
  VB and F# entries. That folder holds only a runtime (`dotnet --info`: "No SDKs were found"),
  so it cannot build; the system SDK is the only SDK on the host. The calor transpiler itself
  still runs on the system .NET 11 runtime (its apphost finds the global install, also with the
  private folder first on PATH).

## Build and launch

```
calor --input suite.calr --output Suite.g.cs
/usr/share/dotnet/dotnet build -c Release -o out --nologo -p:UseSharedCompilation=false -p:NuGetAudit=false
launch: <release>/dotnet10/usr/share/dotnet/dotnet out/Suite.dll <k> <inputs...>
```

The csproj is `build.PROJECT` unchanged (net10.0). Calor needs no RootNamespace or Compile
items: the SDK globs `Suite.g.cs`, and its single `Main` (namespace `Suite`, class `SuiteModule`)
is found without a StartupObject. The build flags are `toolchains.NET`. ARTIFACT is
`out/Suite.dll` (runtimeconfig: net10.0, Microsoft.NETCore.App 10.0.0, rolls forward to 10.0.14).
Build time 17 to 29 s, offline (the net10.0 reference pack comes from the local NuGet cache).

## Check results

Both runs with `<release>/dotnet10/usr/share/dotnet` first on PATH:

- `check calor`: 0 failing launches, 15360 answers checked, slowest launch 0.11 s (zeros, the
  first launch after the build).
- `check calor --extra`: 0 failing launches, 18580 answers checked, slowest launch 0.04 s (water).
- No input after k: prints nothing, exits 0.

## Emitter and conventions

- Every kernel comes from `emit.body(task)`. Locals are `long`: `let long:vx = ...` when the tree
  assigns the name once, `var long:vx = ...` otherwise (the mutated set from `emit.Kernel`),
  `set vx ...` for updates and table writes. Declarations go at the first assignment, the same
  rule as the C# entry. Kernels are `func q0 .. q95`.
- Expressions use C# precedence with minimal parentheses, the style of the official samples.
  `calor format --check` and `calor lint --check` both accept the generated file unchanged (the
  formatter only normalises indentation; it keeps expressions verbatim).
- An `else` whose body is a single `if` is written `else if`: Calor rejects the other form
  (Calor0100).
- String byte: `(long)vs[(int)vi]`, the same casts as the C# entry. `vs.Length` is O(1) and
  is inlined at each use (the C# entry binds it once; rule 5 asks for inlining here).
- Table: `let long[]:vtable = new long[257]`, indexed with the `long` index directly.
- Effects: kernels using the table declare `! alloc,mut` (the compiler rejects them otherwise,
  Calor0410); the others are `!` (pure). The dispatcher and Main carry the union, Main adds `cw`.
- `&&`/`||` are C#'s short-circuit operators, unchanged.
- Integers: Calor wraps every `+ - *` and every cast (including the string-index `(int)` cast) in
  C# `checked(...)`, so overflow traps. That is the language's default and is kept; it costs a
  little against the unchecked C# entry.
- Driver: `long.Parse` for k and numeric inputs (C#'s own parsing), dispatch through
  `return match k` with 96 `case i → qi(...)` arms and `case _ → 0` (the reference says to use
  `match` for three or more constants; it lowers to a C# switch expression), and a
  `for i from 1 to args.Length - 1` loop (the reference's form for a fixed bound) printing with
  `Console.WriteLine`, like the C# entry. Calor lowers that `for` to a while with a checked
  increment inside a try; it runs once per input.

## Departures

- The build uses the system SDK by absolute path rather than `dotnet` from PATH, because the
  private .NET 10 folder that the collection puts first on PATH has no SDK. Reviewer: the
  existing entries' `dotnet build` would hit the same "No .NET SDKs were found" if run with that
  PATH; check how they are built.
- The documented MSBuild integration (Calor.Sdk targets, Calor.Tasks, Calor.Runtime project
  references) needs building the compiler repo with the pinned .NET 10 SDK, which is not
  installed, so the CLI compile plus a plain console csproj is used. The generated C# does not
  reference Calor.Runtime (no contracts are used).
- No `--contract-mode` or other compiler flags: there are no contracts, and defaults are kept.

## Compiler bugs

None found.

## For a reviewer

- Launches take 20 to 40 ms on the .NET 10 runtime.
- The emitted C# is in the build folder as `Suite.g.cs` if you want to compare it with the C#
  entry; apart from `checked(...)` and `#line` directives it matches the C# kernels' shape.
