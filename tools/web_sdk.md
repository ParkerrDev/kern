# Metal for the web

Open **metallang-paint.html** to render a scene, open **metallang-paint-compact.html** for a smaller memory budget or open **metal-web.html** to try Ripples, Header, Eclipse, Contours, Prism and Halftone. Select a preview to run the program and inspect its Metal source. Move the pointer, tap or use the arrow keys on the canvas. These files work offline.

The gallery shades a 1920 by 800 frame, with the 1760 by 436 header centered inside it. On smaller displays it halves the frame in steps to keep narrow curves visible. The five animated programs take pointer coordinates in frame pixels and a phase from 0 to 16383. The gallery uses `ripples-hd.metl` with `ripples-hd.wasm` or `ripples-hd-simd.wasm`. The benchmark still uses `ripples.kn` and the original modules.

Run `node check.mjs` to check the packaged programs. The examples include source and compiled WebAssembly. Each module imports nothing. The compiler is a separate Linux tool.

Import the public API from `metal.mjs`. Keep all the SDK’s `.mjs` files in the same directory. Older imports from `slop.mjs`, `kern.mjs`, `library.mjs` and `chunks.mjs` still work. The APIs share the same implementation and Wasm formats.

## Render the Metal header

Open Header in the gallery and move the pointer. The 3D model, depth buffer and shader live in `header.metl`. The homepage uses `motion.metl` to track the pointer and scroll position. [Build both modules](https://github.com/ParkerrDev/metal-lang/blob/master/docs/web.md#render-the-3d-logo) or use the included binaries.

```js
import { loadMetalLibrary, supportsMetalTaskBatches } from './metal.mjs'
import { loadHeader } from './header.mjs'

const setup = await loadHeader(loadMetalLibrary, supportsMetalTaskBatches(), name => './' + name)
const frame = setup(1760, 436)
const canvas = document.querySelector('canvas')
canvas.width = 1760
canvas.height = 436
canvas.style.maxWidth = '100%'
canvas.getContext('2d').putImageData(frame(6650, 4468), 0, 0)
```

Call `frame(x, y)` with coordinates from 0 to 10000. Each call overwrites the previous frame. For a new size, replace the frame function with another call to `setup`. The maximum frame is 1760 by 436.

## Relight a texture

For the separate `silver.metl` example, load `silver.wasm` with `loadMetalLibrary` on a browser with `supportsMetalTaskBatches()`. Pass two equally sized RGBA8 ImageData objects to `library.prepareImageFilter("shade", surface, relief)`. The relief image holds horizontal and vertical offsets centered on 128 in red and green, with gloss in blue. Call `library.bindI32("light", 4)` once and use that function to set the width, height and light position before each `frame.run()`. See the [image filter example](https://github.com/ParkerrDev/metal-lang/blob/master/docs/web.md#filter-a-canvas-image) for the full code and memory limits.

## Call several functions from one module

Serve `colors.wasm` alongside the SDK modules. In Node, pass bytes from `readFile` in place of the URL. Keep the adjacent declaration files for TypeScript.

```js
import { loadMetalLibrary } from './metal.mjs'

const colors = await loadMetalLibrary('./colors.wasm')
const rgba = colors.bind('rgba', 4)
const mix = colors.bind('mix', 3)
const luma = colors.bind('luma', 3)
console.log(rgba(24, mix(0, 255, 128), 255, 255)) // 0xffff8018n
console.log(luma(255, 0, 0)) // 77n
```

Each binding checks the expected arity and accepts safe integers or signed 64-bit BigInts. Results are BigInts. To rebuild with the Linux compiler and solver, run `metal build colors.kn --target wasm32 --export rgba --export luma --export mix -o colors.wasm`. The helper `channel` stays private.

## Filter packed bytes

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
metal build filters.kn --target wasm32 --batch --simd --no-solver \
  --export clip:u8 --export lower:u8 --export middle:u8 --export ascending:u8 \
  --export choose:u8 --export intensity:u8 -o filters-batch-u8-simd.wasm
```

Remove `--simd` and change the output to `filters-batch-u8.wasm` for the scalar build. Keep the `kern.u8` custom section so the loader can distinguish these exports from signed words.

## Filter signed integers in batches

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
metal build filters.kn --target wasm32 --batch --simd --no-solver \
  --export clip:i32 --export lower:i32 --export middle:i32 --export ascending:i32 \
  --export choose:i32 --export intensity:i32 --export median64 --export choose64 \
  -o filters-batch-simd.wasm
```

## Measure distances

The three `vectors` modules compute `sqrt(x*x + y*y)` with f32 or f64 arithmetic. Load the scalar library when task batches are unavailable. The loader automatically selects SIMD when given both batch modules.

```js
import { loadMetalLibrary, supportsMetalTaskBatches } from './metal.mjs'

const bulk = supportsMetalTaskBatches()
const vectors = await loadMetalLibrary(bulk ? {
  scalar: './vectors-batch.wasm',
  simd: './vectors-batch-simd.wasm',
} : './vectors.wasm')
console.log(vectors.bindF64('length64', 2)(3, 4)) // 5
if (bulk) {
  const length = vectors.bindMapF32('length32', 2)
  console.log(length.map(Float32Array.of(3, 4, 5, 12))) // Float32Array [5, 13]
}
```

Use `bindF32` or `bindF64` for Numbers and `bindMapF32` or `bindMapF64` for matching float arrays. Workers accept the same bindings. The f32 entry rounds inputs to single precision. Infinities and NaNs are valid floating-point values. Large coordinates can overflow when squared.

Rebuild with `metal build vectors.kn --target wasm32 --io --export length32:f32 --export length64:f64 -o vectors.wasm`. Add `--batch` for the packed version and `--batch --simd` for vector instructions. Keep the `kern.f32` and `kern.f64` custom sections for the loader.

## Keep state between calls

Open **metallang-rolling.html** offline. Drag the slider or use the arrow keys to change the sample. The chart shows the last 64 values in the same Wasm instance. It embeds `rolling-i32.wasm`. To use its signed 32-bit Number interface in your own code, bind each method once.

```js
import { loadMetalLibrary } from './metal.mjs'

const meter = await loadMetalLibrary('./rolling-i32.wasm')
const send = meter.bindI32('push', 1)
console.log(send(8), send(11)) // 8 19
```

Rebuild with `metal build rolling.kn --target wasm32 --io --export push:i32 --export recent:i32 --export reset:i32 -o rolling-i32.wasm`. Keep the `kern.i32` custom section for the SDK. `bindI32` rejects fractions, BigInts and Numbers outside -2147483648 through 2147483647 before entering Wasm. A result outside this range traps and closes a stateful instance. The same Metal source also builds the full-width version.

```js
import { loadMetalLibrary } from './metal.mjs'

const windowSum = await loadMetalLibrary('./rolling.wasm')
const push = windowSum.bind('push', 1)
const recent = windowSum.bind('recent', 1)
console.log(push(8), push(11), recent(1)) // 8n 19n 8n
console.log(push(-1)) // -1n, no change
windowSum.bind('reset', 0)()
```

Run `metal build rolling.kn --target wasm32 --io --export push --export recent --export reset -o rolling.wasm` to rebuild. The task keeps its memory private. Its `main` runs once and must return zero. A trap closes the instance. Use `await loadMetalLibrary(windowSum.module)` for fresh state. The rolling example accepts unsigned 16-bit samples, returns a signed BigInt sum and reads ages 0 through 63, newest first.

## Batch a named export

Add `--batch` to a library build. Each requested function or procedure gets a loop that calls the same checked entry once per row, in order. The SDK includes both examples.

```sh
metal build colors.kn --target wasm32 --batch \
  --export rgba --export luma:i32 --export mix:i32 -o colors-batch.wasm
metal build rolling.kn --target wasm32 --io --batch \
  --export push:i32 --export recent:i32 --export reset:i32 -o rolling-batch.wasm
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

For long batches of readings you can try Metal's grouped loop. It checks four readings together. The SIMD version checks eight readings at a time. It updates the rolling sum in order for one or two valid readings or three consecutive valid readings. It fills the other positions with the rejection value. More complex groups return to individual checks. Choose a pair based on the input type and measure it with your data. On some inputs the extra checks cost time.

```js
// After supportsMetalTaskBatches() succeeds
const grouped = await loadMetalLibrary({
  scalar: './rolling-batch-opt.wasm',
  simd: './rolling-batch-opt-simd.wasm',
})
const totals = grouped.bindMapI32('push', 1).map(Int32Array.of(1, -1, 65536, 4)) // 1, -1, -1, 5
```

For BigInt use `rolling-batch-i64-opt.wasm` and `rolling-batch-i64-opt-simd.wasm` with `bindMap` and `BigInt64Array`. To rebuild either pair add `--opt` or `--opt --simd` to the rolling batch command above and change the output name. For BigInt also remove each `:i32`.

Use `mapInto` to reuse an output array. Its length sets the row count, including for zero arguments. Use the same typed array class for both arguments.

```js
const pixels = Int32Array.of(255, 0, 0, 0, 0, 255)
const output = new Int32Array(2)
luma.mapInto(pixels, output) // returns output containing 77 and 29
```

The SDK stages the complete input before writing to the destination, so the views may overlap. It copies the results back only after every row succeeds. The destination must be outside this instance's scratch memory. When sharing arrays between agents, synchronize access to the arrays yourself.

To work directly in Wasm memory, call `const block = luma.prepareMap(2)`, fill `block.input` with six signed integers and read the two results from `block.run()`. Every method on one instance shares this scratch space. Copy any borrowed results before refilling it. Prepare again after memory grows.

Only batched tasks require WebAssembly multi-memory. The public buffer is separate from the private task state and tables. The SDK rejects wrong widths, incomplete rows and oversized counts before entering Wasm. A raw extent error traps before the first row. A trap during a row can leave a completed prefix in scratch memory. The SDK throws and a faulted task stays closed, including for empty batches. Create a fresh instance to recover.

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

## Run a library in a worker

`createMetalLibraryWorker` keeps one library instance in a browser module worker or a Node worker thread. Serve the worker and all SDK modules together. In Node, pass bytes from `readFile` or a compiled module. The same worker can run named pure functions and batches from a pure library, or stateful procedures from one task.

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

Use the same scalar and batch bindings as on a local library, including the floating-point bindings. A wrong name, arity or type throws when binding. Calls return promises and execute in submission order. Each worker has separate state. Use `job.module` to start another worker without recompiling. Batch tasks require WebAssembly multi-memory.

- `map(rows)` snapshots just the supplied view. You can reuse the input immediately.
- `mapTransferred(rows)` needs a view covering a complete transferable ArrayBuffer. Sending detaches every view of it, even if a later row traps. With one argument per row the worker reuses that buffer for output. For either method, pass an explicit count when mapping a zero-argument export.
- Invalid host arguments reject before execution. A task trap rejects with `WebAssembly.RuntimeError`, publishes no partial result and leaves the instance closed. Call `job.close()` to terminate a worker and reject pending work. Start a new worker to recover.

## Run a pure main in a worker

`createMetalWorker` runs a pure `main` in a module worker. With a batch build, `await worker.map(rows)` keeps your input. Use `await worker.mapTransferred(rows)` to give the worker a whole `BigInt64Array` buffer. The call checks row width, count and buffer coverage before sending. A successful send detaches all your views even if the computation later traps. A unary worker reuses the transferred input for the result. The worker still copies rows through Wasm memory.

## Count newline bytes

Keep `metal.mjs`, `worker.mjs` and `metal.d.mts` together. Serve the files with your application. Use `application/wasm` for the modules and a JavaScript content type for the bindings. In a browser module, choose a scalar or vector implementation automatically.

```js
import { createMetalStreamWorker } from './metal.mjs'

const worker = await createMetalStreamWorker({
  scalar: './count.wasm',
  simd: './count-vector.wasm',
})
try {
  const bytes = new TextEncoder().encode('one\ntwo\n')
  const reply = await worker.run(bytes, 8)
  if (reply.status) throw Error('Metal task failed')
  console.log(new DataView(reply.output.buffer).getBigUint64(0, true)) // 2n
} finally {
  worker.close()
}
```

Use `loadMetalStream` in Node with bytes from `readFile`. A stream returns `{status, fault, output}`. The SDK discards all output on a nonzero status. A trap sets `fault` to true and returns status 2. Allocate a fresh transaction for each independent message. Use a worker if the computation might block the page.

For a File, Blob or ReadableStream of bytes, call `await worker.runStream(input, { inputLimit: 32 << 20, outputLimit: 8 })` before closing the worker. The SDK collects the input in private Wasm memory and runs the program at end of input. A signal can cancel collection. The same method works on the object returned by `loadMetalStream`.

If you own a whole disposable ArrayBuffer, `await worker.runTransferred(bytes, 8)` transfers it to the worker. This detaches every view of that buffer. Use `run` to keep your bytes. Both methods copy the input into Wasm memory.

| Program | Input | Output |
| --- | --- | --- |
| count | Bytes up to the SDK limit of 512 MiB. The task reads 64 KiB at a time. | Newline count as one little-endian 64-bit word |
| utf8 | Bytes | Status 0 for valid UTF-8 or 1 for invalid input. Allow at least 11 output bytes for a diagnostic before failure. |
| paint | One .krs packet | RGBA bytes in row order |
| paint-compact | One .krs packet up to 1024 × 1024, 512 × 512 atlases and 4096 records | Same RGBA format |
| ripples | Use `loadMetal({ scalar: './ripples.wasm', simd: './ripples-simd.wasm' })` | Call `render(width, height, centerX, centerY, phase)` to obtain a pixel view |

The browser loads one shader based on SIMD support. The SIMD variant computes four pixels at a time. The shader clamps the column at 1,023. Starting at width 1,025, the loop repeats the last color through the end of the row. It stores eight pixels at a time, then up to seven individual pixels. Shorter rows can end with up to three scalar calls.

The vertical coordinate also stops changing at 1,023. At height 1,025 or more, both SIMD builds can copy the completed row through the rest of the frame. Each copy uses only initialized pixels. The frame must fit in memory before the first write. Widths below four and uniforms outside the signed 32-bit range use scalar calls.

On frames at least eight rows tall and four pixels wide, Metal can save both horizontal terms in the last row it computes directly. This takes one word per computed column, at most 4 KiB. Metal computes both vertical terms once per row with 32-bit arithmetic and broadcasts their packed value to all four lanes. Each load supplies both ripple indices for four pixels. The loop handles 16 pixels per step when possible. It reads each saved vector before writing the corresponding final pixels over it. Portable SIMD computes each intensity by subtracting the absolute distance from the peak radius and clamping at zero. Both files use the same interface and need only four bytes per pixel. Copy the view with `slice()` to keep it across calls.

The optional third file uses a relaxed SIMD lookup in a 16-byte table. It gives the same intensities for every index the shader produces. Keep both fallbacks. `supportsMetalRelaxedSIMD()` checks engine support. Benchmark your target devices before opting in. The offline demo uses portable SIMD.

```js
import { loadMetal } from './metal.mjs'

const kernel = await loadMetal({
  scalar: './ripples.wasm',
  simd: './ripples-simd.wasm',
  relaxed: './ripples-relaxed.wasm'
})
```

For repeated draws, call `const frame = kernel.prepareRender(width, height)` once, then `frame.run(x, y, phase)` for each update. Build one `ImageData` from `frame.pixels`, `frame.width` and `frame.height`. The same array receives every result. Prepare again after resizing or growing Wasm memory. Other operations on the same instance can overwrite those bytes.

A module worker with 2D `OffscreenCanvas` support can transfer a bitmap. Call `await worker.renderBitmap(width, height, x, y, phase)` and close the bitmap after drawing it. For exact RGBA bytes or a worker without `transferToImageBitmap`, use `await worker.render(width, height, x, y, phase)` instead.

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

## Process files larger than memory

Use `chunks.mjs` alongside `metal.mjs` and `chunk-worker.mjs`. The incremental modules reuse a fixed amount of Wasm memory per file. Each successful step can publish output immediately.

```js
import { createMetalChunkWorker } from './metal.mjs'

const job = await createMetalChunkWorker({
  scalar: './normalize-chunks.wasm',
  simd: './normalize-chunks-vector.wasm',
})
try {
  const input = new Blob(['one\r\ntwo\r\n'])
  const output = new WritableStream({ write(bytes) { console.log(bytes) } })
  const report = await job.pipe(input, output, { chunkSize: 65536, outputLimit: 65537 })
  if (report.status) throw Error('Normalization failed')
} finally {
  job.close()
}
```

`normalize-chunks.wasm` converts CRLF to LF and preserves bare CR. `linecount-chunks.wasm` emits one eight-byte count at end of input. `utf8-chunks.wasm` validates UTF-8 across boundaries. All three have optional `-vector.wasm` builds. A later failure cannot recall bytes already sent to a sink. For atomic output use the single-transaction SDK instead.

With a local session, `session.consume(bytes)` returns `null` only for success without output. All errors and nonempty output return the same result as `session.push(bytes)`. Always check `session.finish()` for a final result. Both versions of `pipe` handle this automatically.

### Count fields in tab-separated rows

`columns.kn` emits one unsigned 64-bit little-endian word per row. It counts every tab, including consecutive and trailing tabs, and adds one. LF ends a row. An empty line has one field. Empty input has no rows. A final row without LF appears at the end of the stream. The task treats quotes as ordinary bytes.

```js
import { loadMetalChunks } from './metal.mjs'

const task = await loadMetalChunks({
  scalar: './columns-chunks.wasm',
  simd: './columns-chunks-vector.wasm',
})
const rows = new WritableStream({
  write(bytes) {
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.length)
    for (let i = 0; i < view.byteLength; i += 8) {
      console.log(view.getBigUint64(i, true))
    }
  },
})
const input = new Blob(['city\tstate\nOakland\tCA\nSeattle'])
const chunkSize = 65536
const result = await task.pipe(input, rows, { chunkSize, outputLimit: 8 * chunkSize })
if (result.status) throw Error('Column count failed')
// Prints 2n, 2n, 1n
```

A chunk of only LF bytes produces one word per byte. Reserve eight times the chunk size for output. Partial rows can span many chunks. The task remembers the count and whether the row still needs a final word.

Rebuild with `metal build columns.kn --target wasm32 --io --stream --chunks -o columns-chunks.wasm`. Add `--simd` and change the output name for the vector version.

Read [the web guide](https://github.com/ParkerrDev/metal-lang/blob/master/docs/web.md) for the ABI, trust boundary and limits. From the Metal checkout, `python3 tools/web_sdk.py` rebuilds this archive. The SHA256SUMS file covers every other file in this directory.
