# Metal for the web

[Try the six examples](https://metal-lang.org/web/) · [Metal source](web/) · [JavaScript bindings](web/metal.mjs) · [Measurements](../bench/web)

Compile checked Metal functions, [stateful procedures](#keep-state-between-events) or [a byte stream task](#process-a-byte-stream) to standalone WebAssembly. The compiler runs on x86-64 Linux. The output runs in a browser, a module worker or Node. It imports nothing. The default build exposes only `main` and needs no memory export or JavaScript library.

Import the public API from `metal.mjs`. Keep all the SDK’s `.mjs` files in the same directory. Older imports from `slop.mjs`, `kern.mjs`, `library.mjs` and `chunks.mjs` still work. The APIs share the same implementation and Wasm formats.

## Try the portable SDK

[Download the SDK](downloads/metal-web.zip) · [SHA-256](downloads/metal-web.sha256)

Extract the archive and open `metal-web.html` to run all six examples offline. Each preview is a frame from the Metal program. Pick a preview, then move the pointer, tap or use arrow keys on the canvas. The Metal tab shows the running program and the JavaScript tab shows how to call it. The SDK includes the sources, compiled modules, textures and JavaScript and TypeScript bindings. Run `node check.mjs` in the extracted folder to verify the checksums and examples.

The [header](https://metal-lang.org/web/#header) uses the homepage [3D renderer](effects/header.metl) and [motion](effects/motion.metl) programs. It falls back to `header-scalar.wasm` on browsers without WebAssembly multi-memory. The gallery uses a 1920 × 800 canvas with the 1760 × 436 header centered inside it. Each of the other five examples computes all 1,536,000 pixels in Metal. For smaller displays the gallery halves both dimensions in steps, using the screen’s pixel density to select the output size. Each 480 × 200 preview comes from the same renderer.

[Ripples](web/ripples-hd.metl) selects SIMD when available. [Eclipse](web/eclipse.metl), [Contours](web/contours.metl), [Prism](web/prism.metl) and [Halftone](web/halftone.metl) each compile with the same command as Ripples. For example, run `./metal build docs/web/prism.metl --target wasm32 --batch -o docs/web/prism.wasm`.

The five animated programs take pointer coordinates in the 1920 × 800 frame and a phase from 0 to 16383. Run `./metal build docs/web/ripples-hd.metl --target wasm32 --batch --simd -o docs/web/ripples-hd-simd.wasm` to rebuild the vector version. The original [benchmark shader](web/ripples.kn) keeps its own inputs and binaries.

To rebuild, run `python3 tools/web_sdk.py` from the checkout with Node and the solver installed. The build verifies the extracted archive before replacing `build/metal-web.zip`. Add `--check` to compare against the repository copy or `--stage` to refresh the local files in `docs/downloads`.

## Ship a function

Run from the repository root. The first example needs GNU Make and binutils. The compiler’s integer order checker can discharge this specification locally.

```sh
make metal
./metal build bench/clamp.kn --target wasm32 \
  --spec examples/specs/clamp.kn --order --no-solver -o build/cap.wasm
```

Serve `cap.wasm` beside your page. In a JavaScript module, call the export directly.

```js
const { instance } = await WebAssembly.instantiateStreaming(fetch('./cap.wasm'))
console.log(instance.exports.main(145n)) // 100n
```

Use [the Wasm MIME type](https://developer.mozilla.org/en-US/docs/WebAssembly/Reference/JavaScript_interface/instantiateStreaming_static) `application/wasm`. For automatic fallback on a static host with another content type, copy [metal.mjs](web/metal.mjs) next to the page.

```js
import { loadMetal } from './metal.mjs'
const cap = await loadMetal('./cap.wasm')
console.log(cap.run(-7)) // 0n
```

In Node, pass `await readFile('build/cap.wasm')` from `node:fs/promises` to `loadMetal`. It also accepts a Response, a compiled WebAssembly.Module, a typed array or an ArrayBuffer. Supply modules you trust. For TypeScript, keep [metal.d.mts](web/metal.d.mts) beside the JavaScript file.

Raw `main` takes 0 to 32 signed 64-bit arguments and returns a signed 64-bit result. JavaScript uses BigInt at this boundary. The wrapper checks arity and rejects out-of-range BigInts, fractions and unsafe Numbers before calling Wasm. Direct calls follow JavaScript’s Wasm conversions, including wrapping. A helper with an input precondition stays private.

## Ship a library

Use one `--export NAME` per public function. The [color library](web/colors.kn) packs canvas pixels, estimates luma and blends two channels. It shares a private helper that clamps signed inputs to bytes. This example needs the solver.

```sh
./metal build docs/web/colors.kn --target wasm32 \
  --export rgba --export luma --export mix -o build/colors.wasm
```

Serve `colors.wasm` alongside the SDK modules. Bind a function once with its expected argument count. TypeScript uses the count to check calls via [library.d.mts](web/library.d.mts).

```js
import { loadMetalLibrary } from './metal.mjs'

const colors = await loadMetalLibrary('./colors.wasm')
const rgba = colors.bind('rgba', 4)
const mix = colors.bind('mix', 3)
const luma = colors.bind('luma', 3)
const green = mix(0, 255, 128)
console.log(rgba(24, green, 255, 255)) // 0xffff8018n in little-endian RGBA order
console.log(luma(255, 0, 0)) // 77n
```

The wrapper checks the name and arity at bind time and each argument at call time. The same module works in Node with `await readFile('build/colors.wasm')`. For direct BigInt calls use `colors.instance.exports.mix(0n, 255n, 128n)`. Supply trusted Metal modules. The wrapper cannot verify arbitrary Wasm signatures.

- A pure library can omit `main`. If present, `main` is always public. `--batch` maps [each named export](#batch-a-named-export). `main` drives rendering and `createMetalWorker`. Use [a library worker](#run-a-library-in-a-worker) for named exports. The names `main`, `memory`, `map` and `render` are reserved.
- Both `check` and `build` require unrestricted i64 parameters and an i64 result for each named `fn`. Helpers with `req`, refined parameters or other types remain private. Unknown and duplicate names fail before publication.
- Use contracts, inline laws or `--laws` to check a library. The `--spec` and `--strict` checks target only `main` and cannot be combined with `--export`.

## Pass JavaScript Numbers

Use `--export NAME:i32` when all arguments and the result fit in a signed 32-bit integer. This works for both pure functions and stateful procedures. The exported name stays `NAME`. You can mix widths on different names in one module. Each name can appear only once.

```sh
./metal build docs/web/rolling.kn --target wasm32 --io \
  --export push:i32 --export recent:i32 --export reset:i32 -o build/rolling-i32.wasm
```

```js
import { loadMetalLibrary } from './metal.mjs'

const meter = await loadMetalLibrary('./rolling-i32.wasm')
const push = meter.bindI32('push', 1)
console.log(push(8), push(11), meter.bindI32('recent', 1)(1)) // 8 19 8
```

`bindI32` accepts integer Numbers from -2147483648 through 2147483647. It rejects other values before calling Wasm. Direct calls to `meter.instance.exports.push` use JavaScript's Wasm conversions, which can truncate fractions or wrap large values. Keep the `kern.i32` custom section when optimizing a module for the SDK. It lists the Number exports as NUL-terminated names. The SDK uses it to check the requested width even for zero-argument functions.

The compiler sign-extends inputs to i64. All internal calls, arithmetic and safety checks keep their original semantics. An out-of-range result traps before returning to JavaScript. A trap closes a stateful instance. Instantiate the module again to start with fresh state. Use the default BigInt interface when you need the full signed 64-bit range. [See the costs of both interfaces](../bench/web#signed-overflow-comparisons).

## Pass floating-point coordinates

The [vector example](web/vectors.kn) evaluates `sqrt(x*x + y*y)` at two precisions. Use `--export NAME:f32` or `--export NAME:f64` with `--io`. The suffix must match every parameter and the result of that procedure. Separate exports in one library can use different types.

```sh
./metal build docs/web/vectors.kn --target wasm32 --io \
  --export length32:f32 --export length64:f64 -o build/vectors.wasm
./metal build docs/web/vectors.kn --target wasm32 --io --batch \
  --export length32:f32 --export length64:f64 -o build/vectors-batch.wasm
./metal build docs/web/vectors.kn --target wasm32 --io --batch --simd \
  --export length32:f32 --export length64:f64 -o build/vectors-batch-simd.wasm
```

In a browser, put the SDK files together and use the following module. In Node, pass bytes from `readFile` for each URL.

```js
import { loadMetalLibrary, supportsMetalTaskBatches } from './metal.mjs'

const bulk = supportsMetalTaskBatches()
const vectors = await loadMetalLibrary(bulk ? {
  scalar: './vectors-batch.wasm',
  simd: './vectors-batch-simd.wasm',
} : './vectors.wasm')
const length = vectors.bindF64('length64', 2)
console.log(length(3, 4)) // 5

const xy = Float32Array.of(3, 4, 5, 12, 8, 15)
const single = vectors.bindF32('length32', 2)
const distances = bulk
  ? vectors.bindMapF32('length32', 2).map(xy)
  : Float32Array.from([0, 2, 4], i => single(xy[i], xy[i+1]))
console.log(distances) // Float32Array [5, 13, 17]
```

| Procedure | Scalar binding | Batch binding | Row and result storage |
| --- | --- | --- | --- |
| `NAME:f32` | `bindF32` | `bindMapF32` | `Float32Array` |
| `NAME:f64` | `bindF64` | `bindMapF64` | `Float64Array` |

Both scalar bindings accept JavaScript Numbers, including infinities, signed zero and NaN. Wasm rounds each f32 input on entry. The example squares each component at the chosen precision, so large coordinates can overflow even when the final distance would fit. A NaN result has the canonical bit pattern `0x7fc00000` or `0x7ff8000000000000` in packed memory. Keep the `kern.f32`, `kern.f64` and `kern.i32` custom sections when distributing a library. The loader uses these names to check the requested binding.

The [compiler](../src/wasm_float.s) keeps arguments as floating-point values on the Wasm stack for straight-line expressions made of parameter reads, negation, square root and the four basic arithmetic operations. This path requires a complete match and no internal callers. Procedures with calls, mutable state, branches or exact conversions keep a checked adapter. Both paths reject calls after a task fault.

With `--batch --simd`, an eligible expression with one to 32 parameters runs on four f32 rows or two f64 rows at a time. Inputs remain interleaved by row. The loop loads an entire group before writing its results, then sends any leftover rows through the scalar method. Other exports keep their usual behavior. E08 rejects a SIMD request if the module has no supported vector operation. See [the measured vector lengths](../bench/web#packed-vector-lengths) for the cost of both precisions.

### Measure 3D and 4D points

The [points library](web/points.kn) adds `xyz32`, `xyz64`, `xyzw32` and `xyzw64`. The suffix selects the precision. The four-coordinate functions include the fourth value in the length. The SDK includes `points.wasm` for scalar calls, plus two batch builds. This example computes a length for each group of three numbers.

```js
import { loadMetalLibrary, supportsMetalTaskBatches } from './metal.mjs'

const bulk = supportsMetalTaskBatches()
const points = await loadMetalLibrary(bulk ? {
  scalar: './points-batch.wasm',
  simd: './points-batch-simd.wasm',
} : './points.wasm')
const input = Float32Array.of(2, 3, 6, 1, 2, 2, 0, 3, 4, 4, 0, 0)
const length = points.bindF32('xyz32', 3)
const sizes = bulk
  ? points.bindMapF32('xyz32', 3).map(input)
  : Float32Array.from([0, 3, 6, 9], i => length(input[i], input[i+1], input[i+2]))
console.log(sizes) // Float32Array [7, 3, 5, 4]
```

To rebuild the SIMD version, run the following command from the repository root.

```sh
./metal build docs/web/points.kn --target wasm32 --io --batch --simd \
  --export xyz32:f32 --export xyzw32:f32 --export xyz64:f64 --export xyzw64:f64 \
  -o build/points-batch-simd.wasm
```

For three or four f32 fields, Metal loads complete 16-byte vectors and shuffles their lanes into columns. Three or four f64 fields use individual lane loads. Metal preserves the original expression order and canonicalizes NaN results. The [point measurements](../bench/web/points.md) found consistent improvements for the f32 examples. The f64 results were uncertain.

### Process wider rows

For five to 32 fields, keep the same row order and pass the number of rows to the batch method. Metal reads four adjacent f32 fields from each of four rows, or two adjacent f64 fields from each of two rows. It loads each block when the expression first needs one of its fields and reuses those columns for later reads. A partial block uses individual lane loads. No padding is required.

For example, a six-field f32 batch reads the first four fields as a block and gathers the last two separately. In a batch of nine rows, two groups run with SIMD and the last row runs through the scalar function. See the [wide row measurements](../bench/web/wide.md) for the speed and code size tradeoff.

## Keep state between events

The [rolling sum](web/rolling.kn) keeps the last 64 samples in a private ring. Open `metallang-rolling.html` from the SDK and move the slider. Each input event updates the sum, and the chart reads back the history. The page works offline.

```sh
./metal build docs/web/rolling.kn --target wasm32 --io \
  --export push --export recent --export reset -o build/rolling.wasm
```

Use the same loader for a stateful task. A compiled module is reusable. Each instance gets fresh state.

```js
import { loadMetalLibrary } from './metal.mjs'

const meter = await loadMetalLibrary('./rolling.wasm')
const push = meter.bind('push', 1)
const recent = meter.bind('recent', 1)
const reset = meter.bind('reset', 0)
console.log(push(8), push(11), recent(1)) // 8n 19n 8n
const second = await loadMetalLibrary(meter.module)
console.log(second.bind('recent', 1)(0)) // 0n
reset()
```

`push` accepts samples from 0 through 65535. It returns the new sum, or `-1n` without changing the window for a value outside that range. `recent(0)` reads the newest sample. Ages 0 through 63 read zero until filled. An invalid age returns `-1n`.

- Declare up to 32 arguments per procedure. The default, `:u8` and `:i32` interfaces require i64 parameters and an i64 result. The [floating-point interfaces](#pass-floating-point-coordinates) require matching f32 or f64 types. Only the requested names are public. The same reserved names apply as for a pure library. Private procedures can use other task types.
- End the task with `proc main()`. Wasm runs it once during instantiation, after loading constant tables. A trap or a nonzero status rejects instantiation. No caller can invoke it again.
- The compiler sizes private memory for declared storage and tables. The module imports nothing. A batch build exposes only a separate scratch memory. `--io` selects the task language. Descriptor operations such as `read`, `write`, `number` and `byte` are rejected. Use `--simd` with a supported vector operation. The stream and chunk interfaces are separate builds.
- A trap during a method closes every entry point, including a user-defined reset. Instantiate the module again to recover. A caught task error or a normal return, including a negative result, permits the next call. The SDK rejects invalid argument counts and values before entering Wasm. The default exports take and return BigInts when called directly.
- A synchronous call runs on the calling thread. Use a worker for expensive or potentially unbounded work. [Compare one call per event with buffering many events](../bench/web#rolling-sum).

A short method with no callers inside Metal can use a [direct entry](../src/wasm_leaf.s). The compiler checks that all possible faults pass through explicit guards and that nothing can call back into the instance. The method reads the seal on entry and closes it on the shared failure path. Arithmetic and result width checks that can still fail use the same path. Methods with loops, calls or potentially trapping division keep the ordinary protection that closes the instance before running the body and reopens it after success. See the [measurements for both interfaces](../bench/web#direct-task-entries).

The [Lean model](../proofs/WasmSigned.lean) proves that a direct Number entry produces the same result and private state as a full-width method followed by a checked conversion, or closes the instance on the same fault. This includes early returns of signed constants encoded in one byte. The proof assumes complete guards and correct instruction decoding. The [differential check](../bench/web/check_ranges.mjs) tests the compiler and the [browser tests](../tests/wasm_browser.py) retry every method after a fault.

The compiler can prove bounds for private scalar variables in the first four storage slots. For example, `cursor` starts at zero. Both `reset` and `bit(cursor + 1, 63)` keep it below 64. The [linker](../src/wasm_stream.s) waits for all procedures before deciding which index and addition checks it can remove. A write through an alias counts as a write to the original variable. An unknown value keeps the runtime checks. The [Lean model](../proofs/WasmChunks.lean) covers the arithmetic behind these rules. It assumes the emitter records every relevant write and matches each check to the correct operand.

The rolling sum also rejects readings outside 0 through 65535 before updating the window. When a runtime check is needed for signed addition or subtraction with a proven nonnegative right operand, the compiler checks whether the result moved in the wrong direction. A sum below the original value or a difference above it still traps. The linker checks all writers of a private word array, including writes through aliases. If it cannot prove the sign, it keeps the general overflow test. See the [arithmetic proofs](../proofs/WasmSigned.lean) and [paired measurements](../bench/web#signed-overflow-comparisons).

In Wasm tasks, Metal can also prove that either operand of a signed addition is nonnegative. For example, in `ushr(x,11) + salt` the logical shift clears the sign bit. The sum traps if it wraps below `salt`. In `width + bit(ushr(x,4),mask)` the mask cannot set that bit, so the sum is checked against `width`. A direct `load32` or `countbyte` result also has a clear sign bit. A shift by zero provides no such guarantee. The [row measurements](../bench/web/sums.md) show the effect on the complete loop.

A replacement such as `total = total - values[cursor] + x` followed by `values[cursor] = x` preserves the difference between the total and the sum of the cells. The [compiler](../src/wasm_balance.s) uses that fact even if a reset leaves old samples in the array. With 64 cells holding at most 65535 each, the sum is at most 4,194,240. After zeroing the total, its difference from the sum lies between −4,194,240 and zero. Removing one reading and inserting its replacement therefore keep the intermediate and final totals within signed 32-bit range.

The optimization requires an exact match for both statements, the same proven index, a bounded input and a single nonzero assignment to the total. The compiler checks all array writers, including aliases. A separate procedure may change the cells if it has no calls to other procedures and ends by zeroing the total before its only return. An unknown writer, an excessive bound or a different index keeps runtime checks. The [Lean proof](../proofs/WasmSigned.lean) covers the arithmetic given these conditions. The [tests](../bench/web/check_balance.mjs) check the compiler against the previous compiler and a BigInt model. See [the measured costs](../bench/web#private-totals).

## Batch a named export

Add `--batch` to a library build. Each requested function or procedure gets a loop that preserves the results and state changes of calling the checked entry once per row, in order. The SDK includes both examples.

```sh
./metal build docs/web/colors.kn --target wasm32 --batch \
  --export rgba --export luma:i32 --export mix:i32 -o build/colors-batch.wasm
./metal build docs/web/rolling.kn --target wasm32 --io --batch \
  --export push:i32 --export recent:i32 --export reset:i32 -o build/rolling-batch.wasm
```

```js
import { loadMetalLibrary, supportsMetalTaskBatches } from './metal.mjs'

const colors = await loadMetalLibrary('./colors-batch.wasm')
const luma = colors.bindMapI32('luma', 3)
const shades = luma.map(Int32Array.of(255, 0, 0, 0, 0, 255)) // 77, 29
const rgba = colors.bindMap('rgba', 4)
const pixel = rgba.map(BigInt64Array.of(24n, 128n, 255n, 255n)) // 0xffff8018n

const bulk = supportsMetalTaskBatches()
const meter = await loadMetalLibrary(bulk ? './rolling-batch.wasm' : './rolling-i32.wasm')
const input = Int32Array.of(5, 7, -1, 3)
const push = meter.bindI32('push', 1)
const sums = bulk ? meter.bindMapI32('push', 1).map(input) : input.map(x => push(x))
console.log(sums) // Int32Array [5, 12, -1, 15]
console.log(meter.bindI32('recent', 1)(0)) // 3
```

`map` returns an independent result. For a method with no arguments, pass an explicit row count, as in `meter.bindMapI32('reset', 0).map(new Int32Array(), 2)`. For ordinary external arrays above 512 KiB of packed rows, the SDK processes whole rows in blocks of at most 128 KiB. The result still holds every row in order. Shared input and views into the instance's own memory use a single full batch.

Use `mapInto` to reuse an output array. Its length sets the row count, including for zero arguments. Use the same typed array class for both arguments.

```js
const pixels = Int32Array.of(255, 0, 0, 0, 0, 255)
const output = new Int32Array(2)
luma.mapInto(pixels, output) // returns output containing 77 and 29
```

The SDK stages the complete input before writing to the destination, so the views may overlap. It copies the results back only after every row succeeds. The destination must be outside this instance's scratch memory. When sharing arrays between agents, synchronize access to the arrays yourself.

To work directly in Wasm memory, call `const block = luma.prepareMap(2)`, fill `block.input` with six signed integers and read the two results from `block.run()`. Every method on one instance shares this scratch space. Copy any borrowed results before refilling it. Prepare again after memory grows.

Only batched tasks require WebAssembly multi-memory. The public buffer is separate from the private task state and tables. The SDK rejects wrong widths, incomplete rows and oversized counts before entering Wasm. A raw extent error traps before the first row. A trap during a row can leave a completed prefix in scratch memory. The SDK throws and a faulted task stays closed, including for empty batches. Create a fresh instance to recover.

For a short method that reads and updates private scalars, the [batch compiler](../src/wasm_batch.s) can keep those values in Wasm locals throughout the loop. It loads the current values before the first row, including any field that an early return could leave untouched. On success it writes the changed fields back once. The task is closed throughout the loop, so a failed check leaves it closed. Array updates still happen in row order. Scalar calls and later batches see the same state after a successful batch.

This path requires a guarded, call-free method of at most 192 encoded bytes with at most 32 additional locals. The compiler checks that every temporary read follows an assignment in that row. An unrecognized instruction, a call or a loop inside the method keeps the ordinary per-row call. The [Lean model](../proofs/WasmSigned.lean) covers final state and the output prefix on a fault, assuming each translated row matches its checked call. The [differential tests](../bench/web/check_carry.mjs) exercise that assumption against the previous compiler and an integer model. See [the batch measurements](../bench/web#private-scalars-across-rows).

### Reuse input rows

Add `--preserve-input` to `--batch` to keep the input rows intact across calls. For example, an application can update just the points that moved before measuring the next frame. Both point builds below ship in the SDK.

```js
import { loadMetalLibrary } from './metal.mjs'

const points = await loadMetalLibrary({
  scalar: './points-batch-preserve.wasm',
  simd: './points-batch-preserve-simd.wasm',
})
const length = points.bindMapF32('xyz32', 3)
if (!length.preservesInput) throw Error('Expected separate output')
const block = length.prepareMap(2)
block.input.set([2, 3, 6, 3, 4, 0])
console.log([...block.run()]) // [7, 5]
block.input[0] = 6
block.input[1] = 8
block.input[2] = 0
console.log([...block.run()]) // [10, 5]
```

The input starts at byte zero. The output starts immediately after the last field. A batch of `count` rows needs `count * (arity + 1)` elements. The default compact layout uses `count * max(1, arity)` elements. Both layouts check the full extent before the first store. A later trap can leave partial results. The separate layout keeps the inputs intact even then.

`preservesInput` is available on the kernel and on each local map binding. Raw separate exports are `map-out` for a pure main and `map-out.NAME` for named methods. Both accept a row count. The SDK selects the layout from these names. Calls still update private task state. Another operation on the same instance can overwrite the shared scratch space. Copy results you need to keep and prepare again after memory grows. Workers continue to return independent output arrays.

See the [copy and execution measurements](../bench/web/refill.md) for repeated calls on the same rows.

### Filter packed bytes

Use `--export NAME:u8` for whole numbers from 0 through 255. The SDK includes scalar and SIMD versions of six filters in `filters.kn`. One RGB row takes three bytes. The result takes one.

```js
import { loadMetalLibrary } from './metal.mjs'

const bytes = await loadMetalLibrary({
  scalar: './filters-batch-u8.wasm',
  simd: './filters-batch-u8-simd.wasm',
})
const gray = bytes.bindMapU8('intensity', 3)
const rgb = Uint8Array.of(255, 0, 0, 0, 0, 255)
console.log(gray.map(rgb)) // Uint8Array [77, 29]
console.log(bytes.bindU8('clip', 1)(255)) // 100
```

`bindU8` checks each argument before calling Wasm. A fraction, BigInt or value outside 0 through 255 raises a RangeError. A result outside that range traps. For batch calls, pass a `Uint8Array`. Other views, including `Uint8ClampedArray`, are rejected. Assigning to a byte array already converts the element, so validate numbers before storing them if you need to detect that conversion.

Use `gray.mapInto(rgb, output)` to reuse a destination or `gray.prepareMap(count)` for in-place processing. The prepared output overwrites the first `count` bytes. On a library worker, `bindMapU8` supports `map` and `mapTransferred`. The latter detaches the complete input buffer on send.

```sh
./metal build docs/web/filters.kn --target wasm32 --batch --simd --no-solver \
  --export clip:u8 --export lower:u8 --export middle:u8 --export ascending:u8 \
  --export choose:u8 --export intensity:u8 -o build/filters-batch-u8-simd.wasm
```

Remove `--simd` and change the output to `filters-batch-u8.wasm` for the scalar build. Keep the `kern.u8` custom section so the loader can distinguish these exports from signed words.

The suffix changes the public interface. Pure functions and task procedures still take unrestricted i64 parameters and return i64. Calls inside the module use those original types. Direct scalar exports take and return Wasm i32 values. JavaScript converts raw arguments to i32 before Wasm can check them. Use the SDK to catch values like `2 ** 32`. A trap in a task call seals the instance. A rejected SDK argument leaves the instance usable.

With SIMD enabled, byte extrema, bitwise operations and comparisons on up to three fields can process 16 rows per group. For example, `ascending` checks two adjacent pairs per row and writes 1 or 0. Comparisons preserve unsigned order across 127 and 128. Keep three-field rows interleaved. Metal separates their [three byte columns](../bench/web/byte-shuffles.md) inside the loop.

For [weighted RGB sums](../bench/web/byte-weights.md) such as `intensity`, Metal can process 16 pixels at a time. The three weights and optional bias must be nonnegative, the sum including bias must fit in 16 unsigned bits, and the right shift must be at most eight places. Other eligible expressions use four 32-bit lanes. The compiler requires a proof that the result fits one byte. Unproven results and leftover rows use the checked scalar call. Batch maps check capacity before writing. A later scalar trap can leave an already written prefix in scratch memory.

### Filter signed integers in batches

Load one module with eight named filters. Each row of `middle` holds three signed 32-bit integers. The five rows below use one vector group and one scalar call on a SIMD engine.

```js
import { loadMetalLibrary } from './metal.mjs'

const filters = await loadMetalLibrary({
  scalar: './filters-batch.wasm',
  simd: './filters-batch-simd.wasm',
})
const middle = filters.bindMapI32('middle', 3)
const rows = Int32Array.of(5,6,3, 8,9,-1, 0,-1,1, 55,23,49, 4,5,6)
console.log(middle.map(rows)) // Int32Array [5, 8, 0, 49, 5]
```

Use `bindMap('median64', 3)` with a `BigInt64Array` for 64-bit inputs. To rebuild the SIMD library, run the following command. Omit `--simd` and change the output name to build the scalar version.

```sh
./metal build docs/web/filters.kn --target wasm32 --batch --simd --no-solver \
  --export clip:i32 --export lower:i32 --export middle:i32 --export ascending:i32 \
  --export choose:i32 --export intensity:i32 --export median64 --export choose64 \
  -o build/filters-batch-simd.wasm
```

The [example](web/filters.kn) has no `main`. With `--batch --simd`, at least one named function must qualify in a pure library without `main`, or the compiler reports E08. When present, `main` still has to qualify independently. Other exports keep their scalar loops if the compiler cannot vectorize them.

The compiler groups four `:i32` rows or two i64 rows. It reads each group before writing the result vector. The [bounds proof](../proofs/WasmChunks.lean) covers cursor advance and in-place writes. Incomplete groups use scalar calls. The i32 path requires a straight-line expression of at most 256 nodes with a proven signed 32-bit result. It checks the ranges of comparisons and shifts and preserves the low bits of intermediate values. An uncertain conversion keeps the checked scalar loop, including the trap and the completed prefix on overflow.

For three `:i32` arguments, the named SIMD loop reads four rows at a time. It normally takes the first and last words of two overlapping vector loads per column. The reads stay inside the 48 bytes of the group, even at the end of memory. No padding is required. See the [layout comparison](../bench/web/word-triples.md).

The `intensity` example in [filters.kn](web/filters.kn) clamps three signed inputs to bytes, multiplies them by weights, adds a rounding bias and divides by a power of two. Metal can combine the products into two SIMD dot products. Each of the three fields must appear once, clamped to 0 through 255. The weights and optional bias must be signed 16-bit constants. You can change the coefficients or reorder the fields. The compiler still checks the output range and uses scalar calls for the last one to three rows. See the [weighted filter measurements](../bench/web/channel-dots.md).

For a signed 64-bit median of three arguments, the SIMD loop makes three pairwise comparisons and selects one input. The same optimization applies to `fn main(a,b,c) = median(a,b,c)` and the explicit min/max expression in `filters.kn`. It handles repeated values and both signed limits. See the [four-engine comparison](../bench/web/median-pairs.md) for the tradeoffs.

### Unroll a task loop

For a large batch of single-argument calls, try `--opt` and compare it with the default on your target engine.

```sh
./metal build docs/web/rolling.kn --target wasm32 --io --batch --opt \
  --export push:i32 --export recent:i32 --export reset:i32 -o build/grouped.wasm
```

In a named task batch, `--opt` repeats an eligible row body four times before checking the loop bound. It requires the private scalar optimization above, one argument and a translated row body of at most 128 bytes. Other methods retain their ordinary loops. Rows run in order, including a final group of one to three rows. A trap still leaves only the completed prefix in scratch space and closes the task.

When a short method starts by rejecting inputs above an unsigned limit, Metal can check four readings together. For example, `if bitcast_u64(x) > 65535u { return -1; }` accepts all four if their bitwise OR fits the limit. Metal still runs the updates in order. If the test fails, the general loop checks each input separately. Three consecutive failed groups keep the individual checks for the rest of that call. This applies to i32 and i64 methods with at most 64 translated bytes and a leading `>` or `>=` comparison against a constant.

For a checked [rolling sum](web/rolling.kn), Metal saves the four inputs. If their OR passes, it calculates four byte offsets from the starting cursor and updates the cells in order. A one-cell window still sees the preceding write. If even their bitwise AND exceeds the limit, the whole group is rejected without changing the window. Metal then checks 32 bytes at a time while enough complete groups remain. If the AND of all readings in those bytes proves that every reading fails, it writes four pairs of i32 results or four i64 results. Otherwise it retries at the same position with the ordinary four-reading checks.

When neither check settles a group, Metal decides each replacement individually. A rejected reading leaves the cell, cursor and sum unchanged. After four rows Metal tests another group. If the next test is inconclusive too, it checks individual rows up to the next multiple of 16. A third inconclusive test extends that work to the next multiple of 256.

For 2,048 rows after that boundary, two consecutive inconclusive tests suffice to continue to the next multiple of 2,048. Each such extension starts another 2,048-row interval. A fully accepted or rejected group breaks the sequence of misses. The second test must start before the interval ends. All spans stop before the final one to three rows, which use the original method. Each batch starts fresh.

The compiler requires a complete match for the update and return, a low-bit mask and a cursor bound that holds for every writer. Both in-place and `--preserve-input` batches qualify. The i32 library is 778 bytes by default and 1,627 bytes with `--opt`. The [previous version](../bench/web/transitions.md) used 1,571 bytes with `--opt`. See the [fifteen input patterns](../bench/web/window-spans.md) for timings and limits. The downloadable SDK includes all three loops.

Add `--simd` to the `--opt` command for a 2,191-byte i32 module. For an exact mask such as the range 0 through 65,535, Metal checks eight readings together. A bit in the mask records each accepted position. Metal can process one match, two matches at any distance or three adjacent matches without leaving the scan. All other nonempty masks send the untouched block to individual checks.

Metal updates the window in input order. It saves earlier results and reads the last accepted input before filling the block with rejection values. It then writes each result to its position. This works even if all three readings replace the same private cell.

The scan skips empty blocks until the first match. From there to the planned stop, it can handle an empty block by writing back the same private cell, advancing the cursor by zero and returning rejection values. Past the stop it skips empty blocks again. The last one to three readings still use the scalar method.

For an upper bound of 1,000, the smallest covering mask extends to 1,023. Metal uses the earlier 32-byte rejection test for these inexact bounds and checks possible matches individually.

Load `rolling-batch-opt.wasm` and `rolling-batch-opt-simd.wasm` as the scalar and SIMD options to `loadMetalLibrary` after checking `supportsMetalTaskBatches()`. For BigInt use `rolling-batch-i64-opt.wasm` and `rolling-batch-i64-opt-simd.wasm`. See [the previous scan](../bench/web/window-pairs.md) and [the comparison with three adjacent readings](../bench/web/window-triples.md).

## Run a library in a worker

`createMetalLibraryWorker` keeps one library instance in a browser module worker or a Node worker thread. Serve the worker and all SDK modules together. In Node, pass bytes from `readFile` or a compiled module. The same worker can run named pure functions and batches from a pure library, or stateful procedures from one task.

For a Node process launched with `--max-old-space-size=256`, the
[SDK](web/library.mjs) gives each library worker the same 256 MiB V8
old-generation limit. This is a per-worker heap setting. WebAssembly
linear memory, external buffers and total process memory can exceed it.
The [worker test](../tests/wasm.mjs) checks the reported limit and calls
a guarded division function from a module read through standard input.

```js
import { createMetalLibraryWorker } from './metal.mjs'

const job = await createMetalLibraryWorker('./rolling-batch.wasm')
try {
  const push = job.bindMapI32('push', 1)
  const recent = job.bindI32('recent', 1)
  let rows = Int32Array.of(5, 7, 3)
  const pending = push.mapTransferred(rows)
  const newest = recent(0)
  rows = await pending
  console.log(rows, await newest) // Int32Array [5, 12, 15], 3
  rows.set([1, 2, 3])
  rows = await push.mapTransferred(rows)
  console.log(rows) // Int32Array [16, 18, 21]
} finally {
  job.close()
}
```

Workers support the same scalar and batch bindings as a local library, including `bindF32`, `bindF64`, `bindMapF32` and `bindMapF64`. A wrong name, arity or type throws when binding. Calls return promises and execute in submission order. Each worker has separate state. Use `job.module` to start another worker without recompiling. Batch tasks require WebAssembly multi-memory.

- `map(rows)` snapshots just the supplied view. You can reuse the input immediately.
- `mapTransferred(rows)` needs a view covering a complete transferable ArrayBuffer. Sending detaches every view of it, even if a later row traps. With one argument per row the worker reuses that buffer for output. For either method, pass an explicit count when mapping a zero-argument export.
- Invalid host arguments reject before execution. A task trap rejects with `WebAssembly.RuntimeError`, publishes no partial result and leaves the instance closed. Call `job.close()` to terminate a worker and reject pending work. Start a new worker to recover.

See the [worker measurements](../bench/web#worker-round-trips) for the cost of keeping or transferring a 32 MiB input.

## Process many rows

```sh
./metal build bench/median.kn --target wasm32 --batch \
  --spec examples/specs/median.kn --order --no-solver -o build/median.wasm
```

```js
const median = await loadMetal('./median.wasm')
const rows = BigInt64Array.of(8n, 2n, 5n, 9n, 0n, -3n)
console.log(median.map(rows)) // BigInt64Array [5n, 0n]
```

`map` computes every row inside Wasm. The helper copies inputs in and returns an independent result array. For zero-argument programs pass an empty array and an explicit row count. To reuse an existing output, call `median.mapInto(rows, output)` with one `BigInt64Array` element per row. The [same rules](#batch-a-named-export) apply to named exports and `main`.

To skip both copies, fill a batch in Wasm memory. A hot loop can refill the same input and call `run()` repeatedly.

```js
const batch = median.prepareMap(2)
batch.input.set([8n, 2n, 5n, 9n, 0n, -3n])
const values = batch.run() // 5n, 0n
```

The output overwrites the input prefix. All batches and frames on one instance share the same scratch space. Keep a copy with `values.slice()` if you need it across writes. If memory grows, call `prepareMap` again. The previous batch will reject a call with a stale buffer.

## Use two lanes at a time

```sh
./metal build bench/median.kn --target wasm32 --batch --simd -o build/median2.wasm
```

In a SIMD-capable engine the same `map` API now processes two rows at a time using 128-bit vectors. One remaining row uses the scalar function. Empty batches return immediately. `main` still computes one result. [Frame rendering](#render-a-canvas) can process four pixels at a time.

The SIMD compiler accepts straight-line kernels with at least one parameter. It supports constants, locals, normalized comparisons, select, min, max, median, bitwise operations, addition, subtraction, multiplication and constant arithmetic and logical right shifts. Calls, loops, arbitrary branches, indexing and any remaining division or remainder instructions are outside this subset. Some scalar expressions simplify before this check, including the divisions in [ripples.kn](web/ripples.kn). E08 means the requested vector kernel could not be built.

Signed division and remainder by positive literal powers of two work in both scalar and SIMD builds. The compiler adds a bias for negative inputs to preserve rounding toward zero. For example, `-33 / 32` and `-33 % 32` both evaluate to `-1`. [Lean proofs](../proofs/WasmSigned.lean) cover the signed arithmetic and a scalar optimization for clamping to a positive constant with lower bound zero. [See the machine code and tradeoffs](../bench/web/codegen.md).

Build a scalar and a vector version with the same interface. `loadMetal`, `compileMetal` and `createMetalWorker` check engine support before fetching one file. A malformed or unavailable file still raises an error. Use `supportsMetalSIMD()` to query the capability directly.

```js
const selected = await loadMetal({ scalar: './median.wasm', simd: './median2.wasm' })
```

### Opt into relaxed SIMD

The SDK includes a third ripple renderer. Supply all three files to let the loader choose the relaxed build where supported. Keep the scalar and portable SIMD fallbacks. Use `supportsMetalRelaxedSIMD()` to test for the instruction. A selected module that fails to load still raises an error.

```js
import { loadMetal } from './metal.mjs'

const shader = await loadMetal({
  scalar: './ripples.wasm',
  simd: './ripples-simd.wasm',
  relaxed: './ripples-relaxed.wasm'
})
```

To rebuild it, run `./metal build docs/web/ripples.kn --target wasm32 --batch --relaxed-simd -o build/ripples-relaxed.wasm`. This flag includes SIMD. The compiler uses relaxed swizzles only where it can preserve exact pixel values. The [timing study](../bench/web/swizzle.md) found a slowdown on WebKit, so the demo keeps portable SIMD.

## Render the 3D logo

[Header](effects/header.metl) defines the five letters as six closed outlines, including the hole in the A. It extrudes the sides, builds seven rings of triangles and rotates the mesh. A depth buffer selects the visible surface at each pixel. The inside corners follow circular arcs. A slight curve at the edge of each letter bends the studio reflections into the polished bevel. Brushed grain follows the surface as the light moves. [Motion](effects/motion.metl) tracks the pointer and scroll position. The [browser](web/header.mjs) sends those coordinates to the model and draws the RGBA buffer on a canvas.

Rebuild both paths from the same source. The batch version keeps an array of pixel indices between frames. The scalar version calls `pixel` once per index. The last command uses Node and ImageMagick to combine nine subpixel samples per pixel into four poster sizes for the homepage and reduced motion. The live homepage draws one sample per moving frame and combines four samples when the light stops. The gallery renders at double resolution on each axis.

The `project(width, height, x, y)` export samples pixel centers. Its companion `sampleAt(width, height, x, y, dx, dy)` takes two offsets in units of 1/256 pixel, from -128 to 128 inclusive. Both return the original outline point count on success and zero for invalid input.

```sh
./metal build docs/effects/motion.metl --target wasm32 --io \
  --export position:i32 --export aim:i32 --export ease:i32 --export sparkle:i32 -o docs/effects/motion.wasm
./metal build docs/effects/header.metl --target wasm32 --io --batch --preserve-input \
  --export project:i32 --export pixel:i32 --export sampleAt:i32 -o docs/effects/header.wasm
./metal build docs/effects/header.metl --target wasm32 --io \
  --export project:i32 --export pixel:i32 --export sampleAt:i32 -o docs/effects/header-scalar.wasm
node tools/header_poster.mjs
```

## Filter a canvas image

The separate [Silver](effects/silver.metl) example shades an existing image. A second image stores the bevel direction and gloss.

```sh
./metal build docs/effects/silver.metl --target wasm32 --io --batch --preserve-input \
  --export light:i32 --export shade:i32 -o docs/effects/silver.wasm
```

Call `prepareImageFilter(name, first, ...rest)` with one or more equally sized RGBA8 images. Metal receives an i32 row for each pixel in scan order, starting at the top left. Each row has zero-based x and y followed by one signed little-endian RGBA word per image. Return a signed word in the same format. The first example below takes two `ImageData` objects and a canvas context.

```js
import { loadMetalLibrary, supportsMetalTaskBatches } from './metal.mjs'

async function studio(ctx, surface, relief) {
  if (!supportsMetalTaskBatches()) return () => ctx.putImageData(surface, 0, 0)
  const metal = await loadMetalLibrary('./silver.wasm')
  const light = metal.bindI32('light', 4)
  const frame = metal.prepareImageFilter('shade', surface, relief)
  const { width, height } = frame
  let image
  return (x, y) => {
    if (!light(width, height, x, y)) throw RangeError('Outside the studio bounds')
    const pixels = frame.run()
    image ??= new ImageData(pixels, width, height)
    ctx.putImageData(image, 0, 0)
  }
}
```

The silver example accepts images up to 2048 × 1024 and light coordinates from −10000 to 20000, with 10000 equal to one image width or height. The SDK stages the source images once. Later edits to the source arrays do not affect the filter. Scalar calls such as `light` change private state between draws. The output is a borrowed `Uint8ClampedArray`. Copy it with `.slice()` to save a frame. All batch operations share scratch space. Prepare again after a different batch, a resize or memory growth. The example needs WebAssembly multi-memory for its private state.

## Render a canvas

```sh
make solver
make wasm
```

To open the demo offline, run `python3 tools/web_demo.py` and open `build/metal-web.html`. The gallery embeds both high-resolution ripple modules, the other five examples and their source. It works without a server.

The build target compiles [ripples.kn](web/ripples.kn) into `build/ripples.wasm` and `build/ripples-simd.wasm`. The postcondition requires an opaque 32-bit pixel. This benchmark example supplies the center and phase as extra arguments. The host owns the DOM, animation clock and input events. Metal computes the pixels.

```js
const kernel = await loadMetal({
  scalar: './ripples.wasm',
  simd: './ripples-simd.wasm'
})
const canvas = document.querySelector('canvas')
const pixels = kernel.render(canvas.width, canvas.height, 620, 205, 0)
const frame = new ImageData(pixels, canvas.width, canvas.height)
canvas.getContext('2d').putImageData(frame, 0, 0)
```

A pure `--batch --simd` build can pack four consecutive pixels into one 16-byte store. The renderer checks the full frame against memory before writing, then evaluates shared inputs once per frame and row-dependent expressions once per row. For ordinary rows it calls the scalar function for up to three remaining pixels.

If every part of a pixel expression becomes constant after some column, the compiler can fill the rest of each row with the last computed color. For example, `min(x,1023)` stops changing at column 1,023. A second use of the raw `x` can prevent this optimization. For a variable limit such as `min(x,b)`, the compiler checks both the upper bound of `b` and the column where `b` itself stops changing.

Metal computes groups of four through the first constant pixel. If any pixels remain, the [fill loop](../bench/web/suffix.md) repeats the last lane of that group. It writes eight pixels at a time with two vector stores, then writes up to seven single pixels. At width 1,027 with `min(x,1023)`, the final three pixels use the known color. Each store stays inside the row and writes its pixels once.

Metal checks the row coordinate separately. If every column has the same color in all rows from some point onward, the renderer can [reuse completed rows](../bench/web/repeated.md). For example, a shader using only `min(y,1023)` for its vertical coordinate computes through row 1,023, including any scalar tail. A frame 2,400 rows tall then needs 1,376 copies of that row. Each `memory.copy` can use all the matching rows already written. The first call copies one row, the second copies two and the last copies only the remaining rows. The original capacity check still covers all 2,400 rows. Widths below four and uniforms outside the signed 32-bit range keep the scalar path.

When a pixel formula repeats work on the same column across many rows, the compiler can save one or two vectors per group in the last one or two rows it computes directly. The cache needs at least eight computed rows and one complete vector. Its 128 KiB limit counts only saved columns. That permits up to 16,384 computed pixels per row for two vectors or 32,768 for one. Repeated colors and scalar tails consume no cache space. The distance between two saved rows still equals the full output stride. Ordinary cached expressions compute the final rows directly.

The [ripple shader](web/ripples.kn) reuses both horizontal squared distances. For a bounded quotient such as `(sx*sx+sy*sy)/768`, the cache can hold a scaled column term. The compiler scales each row once. Each group then needs an addition and a shift by ten to recover the exact quotient. It checks the reciprocal and range before transforming the loop and keeps the original operations for shared inputs that cannot be replaced. A sufficiently small mask also lets it move a row offset before the shift. It can also combine `max(0,a-b)` into unsigned saturating subtraction when the operands fit in 16 bits. The [Lean checks](../proofs/WasmChunks.lean) cover the constant suffix, its last store, the repeated rows, the scratch region, masked arithmetic and two halfwords of one color.

The [paired SIMD pass](../src/wasm_lanes.s) can combine two periodic heights of the form `max(0,r-min(v,period-v))` when each index comes from a masked shift or a cached quotient. The period must be the same power of two from 2 through 32,768. Each shift and its index width must fit together in 16 bits. The radii and weights can differ. Each must fit in a positive signed halfword.

All four pixels in a vector share the same row. When only the paired lookup needs those row values, Metal can [compute them once](../bench/web/broadcast.md) with scalar 32-bit operations. It packs the results in a single word and broadcasts it to the four lanes. The compiler checks that the computed rows stay within the lower bound of a vertical clamp before dropping it. A varying bound, a separate use of the row in the final color or an unsupported operation can keep the vector calculation.

One saved word carries both column terms. The two halfwords wrap independently on addition. Portable SIMD uses a signed right shift to measure position relative to the nearest peak. For a period of 32, indices 15, 16 and 31 become 15, −16 and −1. The absolute values are the distances 15, 16 and 1. An unsigned saturating subtraction computes each height. A signed dot product then combines the two heights with their weights.

With `--relaxed-simd`, Metal can instead use a single 16-byte table for both peaks when the period is at most 32 and the radii are equal, at most eight and at most half the period. Otherwise it uses the same arithmetic as portable SIMD. See the [comparison](../bench/web/radii.md) and [arithmetic proofs](../proofs/WasmDivision.lean).

The ripple demo saves at most 1,024 columns (4 KiB), even at a width of 48,000. On the final row, each group reads its saved values immediately before replacing them with pixels. Short expressions process four vectors per iteration, then one at a time until fewer than four pixels remain. The [row bounds](../proofs/WasmChunks.lean) cover both steps. Unmatched expressions keep the existing arithmetic.

After the dot product, the compiler can keep a chain of up to seven operations on the Wasm stack. Each step combines the previous result with a value that stays constant for the row or frame. Supported operations are addition, multiplication, signed minimum and maximum, and bitwise AND, OR and XOR. The [renderer measurements](../bench/web/stack-frames.md) show the effect on module size, compressed size and frame time.

For a color of the form `base + scale * min(cap, sum)`, a second signed dot product can combine the multiplication and addition. The compiler checks that the scaled sum and the cap fit in signed 16-bit lanes and that the constants factor exactly. Other expressions retain their original operations. See the [arithmetic proof](../proofs/WasmDivision.lean) and [matched renderer timings](../bench/web/palette.md).

Only the low 32 bits reach the canvas. The compiler tracks ranges to ensure that narrower lanes preserve comparisons and shifts. When it cannot establish that, or the graph exceeds 256 nodes, it keeps the scalar renderer. If a uniform is outside the signed 32-bit range at runtime, the whole frame takes the scalar path using the original 64-bit arguments. The [division proof](../proofs/WasmDivision.lean) covers the reciprocal, the change of scale and recovery of the quotient in a 32-bit lane. The [store proof](../proofs/WasmChunks.lean) covers the last lane and byte of each group. The interval analysis and code generator are tested separately.

`render` returns a borrowed Uint8ClampedArray. Use `pixels.slice()` before another call if you need the previous frame. A subsequent draw can overwrite it, and [memory growth](https://developer.mozilla.org/en-US/docs/WebAssembly/Reference/JavaScript_interface/Memory/grow) can detach a previous view.

### Reuse a frame

For an animation at a fixed size, prepare the pixel view once. The first call to `run` writes the first image. Each call returns the same borrowed array, so an `ImageData` built from it picks up the new pixels.

```js
const frame = kernel.prepareRender(canvas.width, canvas.height)
const image = new ImageData(frame.pixels, frame.width, frame.height)
function draw(x, y, phase) {
  frame.run(x, y, phase)
  context.putImageData(image, 0, 0)
}
draw(620, 205, 0)
```

`map`, `render` and prepared operations share the instance's scratch memory. Copy with `frame.pixels.slice()` before reusing the memory if you need a snapshot. Prepare a new frame and image after a resize or memory growth. A stale frame rejects `run` before drawing.

### Reuse an RGBA buffer across worker calls

For a sequence of same-sized frames, pass a complete `Uint8ClampedArray` to `renderTransferred`. The worker copies pixels from Wasm memory into that buffer and transfers it back. Always use the returned view for the next call.

```js
import { createMetalWorker } from './metal.mjs'

const worker = await createMetalWorker({ scalar: './ripples.wasm', simd: './ripples-simd.wasm' })
const width = 960, height = 400
let pixels = new Uint8ClampedArray(width * height * 4)
try {
  for (const phase of [0, 1, 2]) {
    pixels = await worker.renderTransferred(pixels, width, height, 620, 205, phase)
    context.putImageData(new ImageData(pixels, width, height), 0, 0)
  }
} finally {
  worker.close()
}
```

The call checks dimensions, uniform values and length before sending. A view into part of a buffer, shared memory or a detached buffer is rejected. A successful [transfer](https://developer.mozilla.org/en-US/docs/Web/API/Web_Workers_API/Transferable_objects) detaches every previous view immediately, including any `ImageData` that used it. If execution fails after sending, allocate a replacement. Use `worker.render` when you want to retain earlier frames.

### Receive a bitmap from a worker

A worker can render into a 2D `OffscreenCanvas` and transfer an `ImageBitmap` to the caller. This requires support for `transferToImageBitmap` inside a worker. The returned bitmap belongs to the caller. Close it after drawing, or transfer ownership to a bitmap renderer. Reuse the worker across frames.

```js
import { createMetalWorker } from './metal.mjs'

const worker = await createMetalWorker(kernel.module)
try {
  const bitmap = await worker.renderBitmap(canvas.width, canvas.height, 620, 205, 0)
  try {
    context.drawImage(bitmap, 0, 0)
  } finally {
    bitmap.close()
  }
} finally {
  worker.close()
}
```

The worker keeps one prepared frame and canvas for the most recent size. An unsupported bitmap request rejects without closing the worker. Use `await worker.render(width, height, ...uniforms)` for an independent array of RGBA bytes. The bitmap path goes through canvas color and alpha processing, which can change translucent colors.

## Move work off the main thread

Keep [worker.mjs](web/worker.mjs) beside [metal.mjs](web/metal.mjs). Share a compiled module across workers. Each instance has separate memory. Calls return promises. The worker transfers independent output buffers back to the caller.

`createMetalWorker` runs a pure `main` in a module worker. With a batch build, `await worker.map(rows)` keeps your input. Use `await worker.mapTransferred(rows)` to give the worker a whole `BigInt64Array` buffer. The call checks row width, count and buffer coverage before sending. A successful send detaches all your views even if the computation later traps. A unary worker reuses the transferred input for the result. The worker still copies rows through Wasm memory.

```js
import { compileMetal, createMetalWorker } from './metal.mjs'
const module = await compileMetal({ scalar: './ripples.wasm', simd: './ripples-simd.wasm' })
const worker = await createMetalWorker(module)
try {
  const rgba = await worker.render(960, 400, 620, 205, 0)
  console.log(rgba.byteLength) // 1536000
} finally {
  worker.close()
}
```

## Process a byte stream

To run a complete example offline, run `python3 tools/web_paint.py` and open `build/metallang-paint.html`. Pick one of five scenes or open a local Rune Paint packet. A worker computes the image, including geometry, transforms, Gaussian blur, texture sampling and backdrop filters. The page can save a PNG and download the actual Wasm binary. The elapsed time covers one worker round trip after compilation.

For a smaller memory budget, run `python3 tools/web_paint.py --compact` and open `build/metallang-paint-compact.html`. The compact module reserves 15,836,304 bytes before input and output, compared with 195,536,016 in the full build. This is the WebAssembly input offset. The host and browser need additional memory. The [compact limits](../rune/paint#smaller-devices) apply to uploaded scenes. The [browser tests](../tests/wasm_paint.py) check both pages against the five bundled reference images and the five [Metal site scenes](../rune/paint/test_mark.py) in Chromium, Firefox and WebKit on Linux. To try one, open [metallang-paint.krs](metallang-paint.krs) in either page and compare it with [the published image](metallang-paint.png).

Use the same task source as a native stream program. Metal checks types, buffers and ownership before emitting Wasm. For example, save this as `copy.kn`.

```metal
task {
  buf buffer[4096];
  proc main() {
    var more = 1;
    while more != 0 {
      let n = read(0, buffer, 0, len(buffer));
      if n == 0 { more = 0; }
      write(1, buffer, 0, n);
    }
    return 0;
  }
}
```

```sh
./metal check copy.kn --target wasm32 --io --stream
./metal build copy.kn --target wasm32 --io --stream -o build/copy.wasm
```

Serve `copy.wasm` with both JavaScript files. The SDK compiles once and creates an isolated instance for every input. Give each operation a tight output limit. The host owns files, network access and the user interface.

```js
import { createMetalStreamWorker } from './metal.mjs'
const worker = await createMetalStreamWorker('./copy.wasm')
try {
  const input = new TextEncoder().encode('hello')
  const { output, status, fault } = await worker.run(input, input.length)
  if (status) throw Error(fault ? 'Metal trapped' : `Task exited with ${status}`)
  console.log(new TextDecoder().decode(output)) // hello
} finally {
  worker.close()
}
```

For synchronous execution, call `const task = await loadMetalStream(source)`, then `task.run(input, outputLimit)`. In Node the source can be the bytes from `readFile`. The SDK accepts a Uint8Array input and defaults to 64 MiB of output space. Each region has a 512 MiB ceiling. A task status from 1 to 255 or a trap discards the output. A trap returns status 2 with `fault: true`. Invalid host arguments, compilation, allocation and transport failures raise exceptions. A size limit cannot bound computation time. Use a worker and `close()` to cancel outstanding work.

### Read a file or response

Compile the [newline counter](../bench/web/count.kn) or take both variants from the SDK. The task loops over 64 KiB reads and returns an eight-byte word.

```sh
./metal build bench/web/count.kn --target wasm32 --io --stream -o build/count.wasm
./metal build bench/web/count.kn --target wasm32 --io --stream --simd -o build/count-vector.wasm
```

```js
import { createMetalStreamWorker } from './metal.mjs'

const counter = await createMetalStreamWorker({
  scalar: './count.wasm', simd: './count-vector.wasm',
})
const limits = { inputLimit: 32 * 1024 * 1024, outputLimit: 8 }
try {
  const file = new File(['one\ntwo\n'], 'lines.txt')
  const { output, status } = await counter.runStream(file, limits)
  if (status) throw Error('Count failed')
  console.log(new DataView(output.buffer).getBigUint64(0, true)) // 2n
} finally {
  counter.close()
}
```

Choose the input path based on who owns the data.

| Input | Operation | Ownership and copies |
| --- | --- | --- |
| Borrowed bytes | `worker.run(bytes, 8)` | The caller keeps its bytes. For a subarray, only the selected range goes to the worker. |
| Disposable bytes | `worker.runTransferred(bytes, 8)` | Transfers the complete ArrayBuffer. Sending detaches every view of it, even if the task later fails. Subarrays with extra backing bytes and shared buffers are rejected. |
| File or Blob | `worker.runStream(file, limits)` | The worker reads the file directly when supported. If the worker cannot read the cloned file, the caller sends chunks instead. |
| Fetch response | `worker.runStream(response.body, { ...limits, signal })` | Check `response.ok` and `response.body` first. The SDK waits for the worker to accept each chunk before reading another. |

`loadMetalStream` also provides `runStream` in browsers and Node. For an input producer that already yields bytes, call `const writer = task.begin(limits)`, then `writer.write(chunk)` for each chunk. Call `writer.finish()` once to get the result or `writer.abort()` to discard the input. Each write copies the selected bytes immediately. A failed write closes the writer.

**Execution starts at end of input.** The SDK collects bytes in private Wasm memory. This avoids building an extra full JavaScript array, but the complete input must fit in memory. The input limit is cumulative and defaults to 512 MiB. Set a smaller limit when possible. Passing an AbortSignal keeps file reads on the caller side and cancels pending input. Use `worker.close()` to terminate running code. The [browser measurements](../bench/web#browser-input-time-in-milliseconds) separate file reads from moving bytes already in memory.

## Process one chunk at a time

Use `--chunks` for large files and for tasks that need to produce output before the input ends. A single Wasm instance holds task state until the last step. The SDK waits for each downstream write before submitting the next step. Each new file gets a fresh instance.

```sh
./metal build examples/linecount.kn --target wasm32 --io --stream --chunks --simd -o build/linecount-chunks-vector.wasm
./metal build examples/normalize.kn --target wasm32 --io --stream --chunks -o build/normalize-chunks.wasm
./metal build examples/normalize.kn --target wasm32 --io --stream --chunks --simd -o build/normalize-chunks-vector.wasm
```

The [line ending converter](../examples/normalize.kn) turns CRLF into LF and preserves bare CR. Its direct input buffer and output region use [192 KiB of Wasm memory](../bench/web/README.md#streaming-line-endings) at the sizes below. The converter holds a final CR until the next chunk or end of input. A chunk can produce one extra byte when the previous chunk ended in a carriage return. Keep `chunks.mjs`, `chunk-worker.mjs` and `metal.mjs` together.

```js
import { createMetalChunkWorker } from './metal.mjs'

const worker = await createMetalChunkWorker({
  scalar: './normalize-chunks.wasm',
  simd: './normalize-chunks-vector.wasm',
})
try {
  const source = new Blob(['one\r\ntwo\r\n'])
  const sink = new WritableStream({ write(bytes) { console.log(bytes) } })
  const result = await worker.pipe(source, sink, {
    chunkSize: 65536, outputLimit: 65537,
    maxInput: 2 ** 30, maxOutput: 2 ** 30,
  })
  if (result.status) throw Error('Conversion failed')
  console.log(result.inputBytes, result.outputBytes, result.memoryBytes)
} finally {
  worker.close()
}
```

`pipe` accepts a File, Blob or ReadableStream of bytes. Keep a submitted buffer stable until the reader is ready for more. Each input step is limited to `chunkSize`, default 64 KiB. Each output step is limited to `outputLimit`, defaulting to that size. Both have a 512 MiB ceiling. The cumulative limits `maxInput` and `maxOutput` default to the largest safe JavaScript integer. Pass `signal` to cancel between steps. Use `close()` to terminate a busy worker.

The report counts successful input and output bytes, calls including the last step, and Wasm memory capacity. Host buffers and engine allocations are additional. The [capacity test](../tests/wasm_chunks.mjs) counts 512 MiB plus 64 KiB in a 128 KiB instance. See the [file comparison](../bench/web#counting-lines-in-a-file) for end-to-end times.

**Each successful step can publish output.** A later nonzero status or trap cancels the source, aborts the sink and returns the status with no bytes from the failed step. Earlier output remains visible. Host errors reject the promise. Use single-use `runStream` when the whole output must succeed together.

### Choose the chunk entry

| Procedure | Input | Example |
| --- | --- | --- |
| `proc chunk()` | Use `read` until it returns zero for the current chunk. Success with unread input traps. | [UTF-8 validation](../examples/utf8.kn) |
| `proc chunk(n)` | Declare `buf input[N]`. The host fills its first `n` bytes directly. Bytes beyond `n` may retain previous contents. `read` sees EOF. | [Line count](../examples/linecount.kn) |

Both procedures return an i64 status. Zero means success. Status 1 through 255 ends the session. Task variables and buffers persist, while procedure locals start fresh. The host calls `proc main()` once at end of input to flush pending state. The [native chunk host](../native/stream#chunked-input) accepts the same two entry forms and buffers the entire output until success. Ordinary native executables start at `main`, so the examples also call `chunk` from `main` to handle standard input.

The [normalizer](../examples/normalize.kn) and [UTF-8 validator](../examples/utf8.kn) also build as [native chunks](../native/stream#text-and-numbers). To match native publication, keep successful output private through `finish()` and discard it on any failure. The [comparison host](../tests/stream_blocks.mjs) enforces a cumulative output limit as well.

On the calling thread, `loadMetalChunks(source)` provides the same `pipe` method and a manual interface. Call `const session = task.open(options)` with the per-step limits, `session.push(nonemptyBytes)` for each part and `session.finish()` once. Each result contains `status`, `fault` and an owned `output`. `session.chunkSize` reflects the declared buffer capacity. A failed push closes the session. `session.abort()` discards it.

For counters and validators, `session.consume(bytes)` skips creating a result object and an empty byte array on each successful step with no output. Only that case returns `null`. Output, nonzero status and faults still return a full result. Both local and worker pipes use this path. Keep checking `finish()` even if every step returned `null`.

```js
import { loadMetalChunks } from './metal.mjs'

const task = await loadMetalChunks('./linecount-chunks-vector.wasm')
const session = task.open({ outputLimit: 8 })
const text = new TextEncoder()
for (const bytes of [text.encode('one\n'), text.encode('two\n')]) {
  const result = session.consume(bytes)
  if (result?.status) throw Error('Metal step failed')
  if (result?.output.length) throw Error('Unexpected early count')
}
const last = session.finish()
if (last.status) throw Error('Metal finish failed')
if (last.output.length !== 8) throw Error('Missing count')
console.log(new DataView(last.output.buffer, last.output.byteOffset, 8).getBigUint64(0, true)) // 2n
```

### Count fields in a tab-separated file

The SDK includes [columns.kn](web/columns.kn) in scalar and SIMD builds. It emits one little-endian 64-bit word per row, including an unterminated final row. Every tab starts a field and LF ends a row. Empty input has no rows. An empty line has one field. Quotes have no special meaning.

A row can span many chunks. The task keeps the running count and a flag for unfinished input. A chunk made entirely of LF bytes needs eight output bytes per input byte. See the [SDK example](../tools/web_sdk.md#count-fields-in-tab-separated-rows) for a complete stream reader and build commands.

## Work with text and arrays

Compile [the UTF-8 validator](../examples/utf8.kn) directly. It preserves incomplete code points between 64 KiB reads. The caller can test the exit status. The SDK discards the printed offset on failure, so tasks returning diagnostic bytes should encode the result in a successful reply.

```sh
./metal build examples/utf8.kn --target wasm32 --io --stream -o build/text.wasm
./metal build examples/utf8.kn --target wasm32 --io --stream --simd -o build/text-vector.wasm
```

```js
import { loadMetalStream } from './metal.mjs'
const text = await loadMetalStream({ scalar: './text.wasm', simd: './text-vector.wasm' })
const good = text.run(new TextEncoder().encode('Δ'), 32)
const bad = text.run(Uint8Array.of(0xc0, 0xaf), 32)
console.log(good.status, bad.status) // 0 1
```

The compiler includes only the helpers a task calls. Every operation validates the entire slice before accessing bytes. See the [task reference](tasks.md) for exact syntax and error rules.

| Operation | Stream support |
| --- | --- |
| `findbyte`, `rfindbyte`, `countbyte` | First, last or count of one byte. Optional SIMD. |
| `cmpbytes`, `sadbytes` | Lexicographic comparison or summed absolute differences. Optional SIMD. |
| `utf8` | Absolute end of the valid prefix. Optional SIMD for ASCII blocks. |
| `wrap_sum64` | Modular little-endian sum. Optional SIMD. |
| `findbytes` | First matching byte sequence. Optional SIMD. |
| `findrun` | First run of bytes accepted by a 32-byte bitmap. Optional SIMD. |
| `wordspans` | Start and end offsets of words separated by spaces or tabs. Optional SIMD. |
| `dropbefore` | Remove the first byte of each matching pair in place. Optional SIMD. |
| `copybytes` | Overlap-safe copying. |
| `parse64`, `sum64` | Checked decimal parsing and signed reduction. `try let` handles format and overflow errors. Invalid slices trap. |
| `putnum`, `number`, `byte` | Format into a buffer or write decimal numbers and bytes to descriptor 1. |

Stream `--simd` requires at least one vector operation. An unsupported request fails with E08. Vector loads support unaligned inputs. The [counter](../bench/web/count.kn) uses the same source for both variants. The [helper definitions](../tools/wasm_ops.py) compile to a checked-in include, so ordinary builds need no external Wasm tools. Run `python3 tools/wasm_ops.py --check` with WABT to reproduce it.

Use `let kept=dropbefore(input,0,n,13,10);` to convert CRLF pairs within a single slice. Only the first `kept` bytes hold the result. The operation clears the vacated bytes. A final CR needs the next chunk, so the [streaming example](../examples/normalize.kn) holds it back before calling the helper. The SIMD version reserves 2,048 bytes of the 512 MiB storage budget for a shared shuffle table. [Differential tests](../tests/wasm_dropbefore.mjs) check complete buffers, equal keys, invalid inputs and table initialization.

With `--simd`, `findbytes` tests the endpoints of 16 possible matches together. For two-byte patterns with at least 64 possible starts, the loop tests four groups in order and stops at the first matching group. For longer patterns it checks interior bytes before accepting a match. The scalar tail handles fewer than 16 candidates. Both slices must be valid even for an empty pattern, which matches at the starting offset. [Tests](../tests/wasm_findbytes.mjs) cover overlapping slices, alignment and failures. The [Lean model](../proofs/WasmChunks.lean) checks the load bounds and the converter’s chunk boundary rule.

Use `findrun(data,start,n,mask,width)` for a run of accepted bytes. Set bit `c % 8` in `mask[c / 8]` to accept byte `c`. The result is an absolute offset, or `start+n` on a miss. The SIMD path checks windows of 16 bytes for widths from one through eight, overlapping the windows so a run can cross a boundary. Larger widths use a scalar scan. Width zero returns the start after validation. See the [mask example](tasks.md) and [tests](../tests/find_skip.mjs).

Use `let found=wordspans(data,start,n,spans,limit);` with a writable signed word array of at least `2*limit` elements. Each pair gives an absolute start and exclusive end. Only the first `2*found` elements change. A word crossing a chunk boundary needs the next chunk. The [field processor](fields.md#a-portable-field-processor) holds incomplete lines until LF or the end of the stream.

For a fixed field, `countbyte(data,start,64,key)` with `--simd` compiles to four loads and population counts inside the calling procedure. The compiler can use this path for literal widths from 16 through 128 bytes that fit the declared buffer. It compares the full 64-bit start against capacity minus width and checks that the key is a byte before reading memory. A trailing partial vector ends exactly at the slice boundary. This trades additional instructions at each call site for avoiding a call and, when all counts qualify, omitting the general helper. Complex expressions can still select the general helper. See [fixed records](../bench/web/record.kn) and the [measurements](../bench/web/README.md#record-study).

Inside a loop, `countbyte(data,start,size,key)` with `--simd` can also inline a variable field. The compiler looks for single local reads of both `size` and `key` with local indices below 128, and a declared buffer of at least 16 bytes. It evaluates `start` once. The whole slice and key must be valid before reading. For short fields, a directly initialized `let key=bit(x,255);` proves that the key is a byte. A bound such as `let start=bit(i,15);` also proves the start fits when the buffer has at least 270 bytes, enough for a 255-byte field at offset 15. Mutable locals keep their runtime checks. An empty field reads nothing. A one-byte field uses a scalar load.

For 2 through 15 bytes, Metal takes two equal reads from opposite ends and compares both in one vector. For a ten-byte field it reads bytes 0 through 7 and 2 through 9. It drops the six repeated comparison bits, so each byte contributes once. Both reads stay in the field. For 16 through 255 bytes, Metal counts [consecutive full vectors](../bench/web/vector-scans.md) from the original start. If any bytes remain, a final 16-byte load ends at the field boundary and a shift discards lanes already counted. See the [packed comparison](../bench/web/spans.md) for the size cost and slower cases.

The [inline counter](../bench/web/inline-blocks.md) uses one unsigned 64-bit range test to select fields from 16 through 255 bytes. For example, a 175-byte field needs ten full loads and one final load covering the last 16 bytes. Metal discards the first lane of that final load. When the buffer holds fewer than 256 bytes, or a directly initialized length such as `let size=bit(width,63);` limits every field to fewer than 256 bytes, Metal omits the long path and any full vectors beyond the bound. A length that exceeds the buffer still traps. With the 63-byte mask, Metal needs at most three full vectors and a final load for the remainder.

If both the short and long paths are present, the checked 16 to 255 byte path has a [shortcut for complete vectors](../bench/web/vector-exits.md). Lengths of 16, 32, 48 and 64 bytes finish after one to four loads. A field can start at any byte. The shortcut adds code to the caller and some other lengths take longer.

At 256 bytes and above, Metal can [put the checked bulk loop in the caller](../bench/web/reduction.md) when just one site in the module needs it. The caller must have at most 112 parameters and locals combined, including compiler temporaries. The loop needs 16 additional locals. It resets both running totals for each field. If several sites need the bulk loop or the caller has too many locals, they use a separate helper. A general count elsewhere in the module keeps the shared helper valid at all lengths.

For `load32`, `load64`, `store32` and `store64`, a local index times a positive literal can use [one unsigned comparison](../bench/web/bounds.md) to check the product and the entire word. Metal checks the 64-bit index before forming the 32-bit address. Stores qualify when the value is a literal, a local read or a complete inline count with three local operands. Other stores preserve the original order of arithmetic checks, value evaluation and destination checks.

A `store32` of a direct `countbyte` or `load32` result still checks the destination. Its input already fits an unsigned 32-bit word. A count cannot exceed its buffer capacity, and `load32` zero extends. Arithmetic on the result restores the value check. For example, adding one to a loaded 4,294,967,295 and storing it with `store32` traps.

The general SIMD `countbyte` helper handles [short fields](../bench/web/fields.md) without a vector loop. Inputs of 128 through 255 bytes start with eight vector loads. After that, or immediately for smaller fields, the counter consumes groups of 64, 32 and 16 bytes at most once each. A masked final load ends at the slice boundary. Fields shorter than 16 bytes use scalar loads.

At 256 bytes the general counter switches to a bulk loop. For inputs of at least 512 bytes it first counts enough bytes to align that loop. Each 128-byte step updates four byte vectors. After at most 63 steps (8,064 bytes), the counter combines the vectors in pairs, widens to 16 bits and adds the pairs. Four 32-bit counts accumulate across groups and combine once per slice. The bulk loop leaves fewer than 128 bytes for the short path.

For the loop form, Metal can use a [smaller checked counter](../bench/web/long-count.md) when only the long branches call it. Those branches now pass lengths of at least 256. This counter uses a 128-byte loop, scans up to seven remaining vectors and loads a final vector only for a partial group. It waits until 2,048 bytes to align the loop. For example, an unaligned 512-byte field takes four full steps. Aligning first would leave three steps and a long tail. If any call in the module can send a shorter field to the helper, all callers share the general version. Either version checks the full 64-bit slice and key before loading.

Run `make wasm-proofs` with Lean to check signed and bounded division, clamping and [byte count arithmetic](../proofs/WasmCount.lean). The latter covers the zero-byte marker, carry bound, alignment, prefix and suffix bounds and masks, packed lane selection, store widths, entry into the long counter, SIMD chunk sizes, modular lane counts, widening and final count range. The correspondence between the model and the emitted instructions still requires testing.

### Stream ABI

`--io --stream` emits a [single-use transaction](../src/wasm_stream.s). Use the SDK for isolation. A raw host owns all bytes and can see partial writes, even after failure.

1. Instantiate a fresh module with no imports. Read the immutable i32 `inputOffset.value`. Leave the preceding bytes untouched for task storage and lookup tables.
2. Grow `memory` to fit that offset plus the input and output limits. It starts at one 64 KiB page and permits 32,767 pages. Write the complete input at the offset.
3. Call `run(inputLength, outputLimit)` with two i64 values. The actual input length determines where output starts. On success the i64 result gives the byte count immediately following the input. A negative result encodes the negated exit status. Discard the instance after use.

The task can read from descriptor 0 and write to 1. The compiler supports procedures, conditionals, loops, checked signed and unsigned words, bit operations, f32 and f64 arithmetic, byte buffers, layouts, indexed lists and overlap-safe byte copies. Trap conditions include checked integer overflow, invalid exact float conversions and writes past the budget. The module uses bulk memory operations. Native file operations, process creation, sockets, native threads, `map32` and kernel-specific system calls are outside this profile.

Run `make wasm-paint` to build the complete renderer and its float probe. The [measurement script](../bench/web/paint.py) checks RGBA and raw float hashes and rejection statuses in Node and browsers.

### Incremental ABI

The `--chunks` module exports `step(inputLength, outputLimit)` in place of `run`. Both arguments and the result are i64. A positive length invokes `chunk`. Zero calls `main` and seals the instance. The result is a byte count or the negated status. Discard a failed or trapped instance. Never reuse one file’s instance for another file.

Write the payload at `inputOffset.value`. For the reader entry, output follows the actual input. For direct input, honor `inputCapacity.value` and use `outputOffset.value` after all task storage and tables. Reserve memory for both regions before calling. The [Lean model](../proofs/WasmChunks.lean) checks the region arithmetic, cursor bounds and invariance of line counts under partitioning.

Some direct-input modules also export `stepSlice(inputLength, outputLimit)`. The SDK selects it automatically and always returns independently owned bytes. Raw callers can keep using `step` with its fixed output location. Both functions share one session, including status, quota checks and the final seal.

The optional entry uses the same arguments. Zero means no output and a negative result is the negated task status. For a positive result, the high 32 bits hold the byte offset and the low 32 bits hold the byte count. The entire slice lies either in the declared input buffer or at the ordinary output offset. Copy it before changing memory or invoking another step. Keep reserving the full output region, even when a particular result uses input storage.

The [compiler](../src/wasm_stream.s) can forward a final `write(1,input,start,count);` immediately followed by `return 0;` in `chunk(n)`. Earlier output, another source buffer and end-of-file processing use the normal output area. In the [line ending converter](../examples/normalize.kn), a pending CR sometimes adds an output byte before the final write. That step takes the copy path.

## Batch ABI

`--batch` adds public scratch memory at index 0 in pure modules and index 1 in tasks. Memory starts at one 64 KiB page and can grow to 32,767 pages. The caller grows it before invoking the raw exports. The wrapper handles this automatically.

| Export | Input and output |
| --- | --- |
| `main(...i64) → i64` | Same checked function as a scalar build. |
| `memory` | Little-endian scratch space from byte zero. No Metal tables, private arrays or call frames are stored here. |
| `map(count: i32)` | Read `count` interleaved rows, each containing one i64 per parameter. Write `count` consecutive i64 results in place from byte zero. Reserve `8 × count × max(1, arity)` bytes. |
| `map.NAME(count: i32)` | Same packing as `map`. Reserve `width × count × max(1, arity)` bytes at offset 0. Width is 4 for `NAME:i32` or `NAME:f32` and 8 for `NAME:f64` or the default i64. Each row produces one result of that width. |
| `render(width: i32, height: i32, ...i64)` | Available for a pure `main` with two or more parameters. Write the low 32 bits of each `main(x,y,...uniforms)` result in row order as red, green, blue, alpha. The renderer may use space within the frame for temporary values. Reserve `4 × width × height` bytes. |

The [row bounds proof](../proofs/WasmChunks.lean) checks that the output prefix cannot overwrite unread rows and byte offsets fit below 2 GiB after the capacity check. The `packedGroup` theorem checks that one full SIMD group advances both byte cursors to the scalar tail’s next row without touching unread input. It assumes all group loads precede the store. The raw loops treat sizes as unsigned i32. A zero extent does no work. Oversize requests trap before any write. The helper rejects nonpositive image dimensions. Very long folds or large images can occupy an entire thread. Budget work on the host.

## Arithmetic on repeated local reads

When two adjacent operands read the same i64 local, the [emitter](../src/wasm.s)
can replace subtraction and remainder with zero and division with one.
The source checker still requires a nonzero divisor. A local alias can qualify
when it reads the same slot. The [Lean proof](../proofs/WasmSigned.lean)
covers the arithmetic identities. The [execution tests](../tests/wasm.mjs)
check emitted bytes, signed boundaries, distinct inputs and rejected programs.

Local, unscored module sizes compared with [8329b57](https://github.com/ParkerrDev/metal-lang/commit/8329b57aaabf0ff02b8565f64efd4645b34ef032)
follow. Save each line as `case.kn` and run
`./kern build case.kn --target wasm32 --no-solver -o case.wasm` and
`wc -c case.wasm` with each compiler.

| Program | Before (bytes) | After (bytes) |
| --- | ---: | ---: |
| `fn main(x)=if x!=0 {x/x} else {7}` | 54 | 51 |
| `fn main(x)=if x!=0 {x%x} else {7}` | 54 | 51 |
| `fn main(x)=x-x` | 41 | 38 |
| `fn main(x)={let y=x; if x!=0 {x/y+y%x} else {x-y}}` | 69 | 60 |
| `fn main(x)=if x!=0 {x/x} else {0}` | 54 | 42 |

The last case also folds the conditional to a Boolean result. The x86-64
compiler text grew by 62 bytes. Execution speed and compile time remain unmeasured.

## Scope and verification

The [binary emitter](../src/wasm.s) shares Metal’s parser, ownership checks, arithmetic checks, laws, specs, assumptions and solver policy. It emits [Wasm instructions](https://webassembly.github.io/spec/core/binary/instructions.html) directly. Rejected builds preserve the old file. Specify `--target wasm32` when generating an assumption policy so a native policy cannot stand in for a Wasm one.

The [stack scheduler](../src/wasm_stack.s) removes unnecessary temporaries in short straight-line functions. Calls, control flow, monitors and potentially trapping operations retain their original order. For division by a positive literal, the compiler can replace division with multiplication and a logical shift when the input bounds prove the product fits and the quotient is exact. Run `lean proofs/WasmDivision.lean` to check [the arithmetic rule](../proofs/WasmDivision.lean) and the example for division by 768. This proof assumes the compiler supplies correct bounds and emits the stated operations.

- Pure i64 arithmetic, bitwise functions, signed division and remainder, Boolean short-circuiting, helpers, enums, matches, watches, folds, arrays, lists, tables, queries and geometry work within the existing [language limits](language.md).
- E08 rejects machine code, `keep` and native-only flags. Task streams and pure functions have separate interfaces. Pure builds and named task libraries accept `--batch`. Proof specifications require a pure build. Browser APIs live in host code. This target has no WASI runtime, direct DOM bindings or browser-hosted compiler.
- Proofs cover the stated source properties. The emitter, batch loops, JavaScript and browser remain trusted. Wasm validation, byte comparisons and differential tests check implementations. They do not constitute a proof of compiler correctness. Native ELF audit and CRC claims do not apply to a Wasm file.
- Use `make wasm-test` with Node and the solver. `KERN_WABT=1 make wasm-test` also checks output with WABT. With WABT and Chromium installed, run `uv run --no-project --with playwright make wasm-browser`. Set `KERN_WEB_ENGINES=chromium,firefox,webkit` with all three installed. Tests exercise real browser APIs without a server.
- Run `tsc --strict --noEmit --target es2022 --module nodenext tests/wasm_types.mts` to check the TypeScript example and `python3 bench/web/report.py` to validate the published sample tables.

The [stream linker](../src/wasm_stream.s) emits only the helpers a program calls. It records call sites during compilation and writes minimal unsigned indices once all functions have numbers. A program that only writes bytes can omit the read and copy routines. [The SDK size study](../bench/web#sdk-module-sizes) compares every shipped Wasm file before and after linking.

Run `./goal WEB` for remaining work. [The public study](../bench/web) reports overlaps, slow cases and measurement limits.
