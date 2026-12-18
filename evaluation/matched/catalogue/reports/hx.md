# BHC (Haskell): port report

Catalogue entry "BHC/hx". hx only drives a Haskell compiler, so the entry is
Haskell compiled by BHC, the Basel Haskell Compiler. Board name
`BHC (Haskell)` (DISPLAY). NAME is `hx`, the tools folder.

## Toolchain

- bhc 0.2.35, the prebuilt x86_64-linux release archive from
  https://github.com/arcanist-sh/bhc (tag v0.2.35, commit
  a1ab0c1a6fe1132ac1780ce1d8617f490607cf36), BSD-3-Clause.
- TOOL `bhc`, sha256 f9f61f1eff33eb6ba88599101d5ba4892895e86675c0ef8c01542eafa666c40a.
- The source clone for reading docs and the stdlib is in
  `src/arcanist-sh_bhc` (shallow, at the tag).
- Module: `evaluation/matched/catalogue/bhc.py` (slug `bhc`, KEY `bhc`).

## Build and launch

- Build: `bhc Suite.hs -o suite` in the build folder. This is the documented
  form (docs/getting-started.md). It uses the default profile and `-O2`, which
  is bhc's default. The `server` profile runs the same compiled pipeline
  (docs/profiles.md). Native code through LLVM. The build took 137 to 215 s
  depending on machine load, under the 15 minute limit.
- Launch: `LAUNCH = ["./suite"]`, `RUN_ENV = {}`, argv input.

## Source

The program is the GHC Haskell entry's generated source,
`ports.source("Haskell")`, so the two entries run the same program under
different compilers. All 96 kernels are byte for byte the GHC entry's
kernels (`kernels()` returns `ports.kernel("Haskell", task, i)`). The driver
is the same too.

The unchanged source does not build. bhc 0.2.35 implements `Data.Array.IO`
only as stubs: `newArray`, `readArray` and `writeArray` (74 uses in the 12
table kernels) make the build fail with "`newArray` is not implemented by
bhc" (log in `work/hx/log.txt`). `--allow-stubs` would only replace them with
runtime aborts. bhc also stubs `Data.Array.MArray` and `Data.Array.ST`.

Every change, all in the header (`files()` applies them and refuses to build
if the header changes):

1. `import Data.Array.IO` becomes `import Data.Array (Array, listArray, (!), (//))`.
2. After the last import, seven lines are added:

```haskell
type IOUArray i e = IORef (Array i e)
newArray :: (Int, Int) -> Int -> IO (IOUArray Int Int)
newArray (lo, hi) x = newIORef (listArray (lo, hi) (replicate (hi - lo + 1) x))
readArray :: IOUArray Int Int -> Int -> IO Int
readArray a i = fmap (! i) (readIORef a)
writeArray :: IOUArray Int Int -> Int -> Int -> IO ()
writeArray a i x = modifyIORef' a (// [(i, x)])
```

So the scratch table is an immutable array in an `IORef`, updated with `(//)`.
That is the functional update the porting rules name for a language without a
mutable array. The kernel text is unchanged and the shim adds tokens to the
counted source. I named the shim after the stubbed API on purpose, to keep the
kernels identical.

I tried `Data.Array.Unboxed` (`UArray`) first because it is closer to
`IOUArray`. bhc builds `UArray` on the boxed array and forces all of its
elements on every `(//)`, so each write costs O(257). That made `edit` and
`partition` exceed 20 s. The boxed `Data.Array` does one `IntMap.insert` per
write, O(log n). The kernels already write with `writeArray temp i $! v`, so
the stored values are evaluated. bhc's `Data.Array` is backed by an `IntMap`,
so reads are O(log n) where GHC's are O(1). That cost belongs to the
compiler's library.

## Check results

- `check bhc`: 0 failing launches, 15360 answers checked, slowest launch
  3.91 s (edit).
- `check bhc --extra`: 0 failing launches, 18580 answers checked, slowest
  launch 6.25 s (common).
- The first attempt, with `UArray`, failed only on `q47 edit` and
  `q80 partition`, both by timeout.

## For a reviewer

- Memory. bhc's compiled programs never free memory: its docs/profiles.md says
  the garbage collector is not connected to compiled code. One launch of 160
  inputs reaches a high peak RSS. I measured edit at 7.7 GB, partition 6.2 GB,
  common 4.8 GB, fibonacci 3.5 GB and lis 2.7 GB, while the machine was busy
  (edit took 8.3 s then and 3.9 s in the check). Tasks without the table, such
  as common and fibonacci, also use gigabytes, so the leak comes from the
  general IORef and ExceptT code as well as the shim. Running several bhc
  launches in parallel during collection could exhaust RAM or swap and slow
  the launches. Watch the 20 s limit on a loaded machine.
- Integers: `Int` is 64-bit and wraps. `quot` and `rem` truncate, the same as
  under GHC.
- Short-circuit `and`/`or` and the order of reads come from the GHC emitter
  unchanged.
- An O(1) mutable alternative exists: `Foreign.Marshal.Array`
  (`callocArray`, `peekElemOff`, `pokeElemOff`). I did not use it because it
  is foreign-memory marshalling, and the rules prefer the functional update.
- No compiler bugs were found. The only blocker was the stubbed mutable array
  library, which bhc documents.
