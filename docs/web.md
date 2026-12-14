# Kern for the web

[Run the live demo](https://parkerrdev.github.io/kern/web/) · [Kern source](web/ripples.kn) · [JavaScript bindings](web/kern.mjs) · [Measurements](../bench/web)

An agent can compile a checked Kern function to a standalone WebAssembly module. The compiler runs on x86-64 Linux. The output runs in a browser, a module worker or Node. It imports nothing. The default build exposes only `main` and needs no memory export or JavaScript library.

## Ship a function

Run from the repository root. The first example needs GNU Make and binutils. The compiler’s integer order checker can discharge this specification locally.

```sh
make kern
./kern build bench/clamp.kn --target wasm32 \
  --spec examples/specs/clamp.kn --order --no-solver -o build/cap.wasm
```

Serve `cap.wasm` beside your page. In a JavaScript module, call the export directly.

```js
const { instance } = await WebAssembly.instantiateStreaming(fetch('./cap.wasm'))
console.log(instance.exports.main(145n)) // 100n
```

Use [the Wasm MIME type](https://developer.mozilla.org/en-US/docs/WebAssembly/Reference/JavaScript_interface/instantiateStreaming_static) `application/wasm`. For automatic fallback on a static host with another content type, copy [kern.mjs](web/kern.mjs) next to the page.

```js
import { loadKern } from './kern.mjs'
const cap = await loadKern('./cap.wasm')
console.log(cap.run(-7)) // 0n
```

In Node, pass `await readFile('build/cap.wasm')` from `node:fs/promises` to `loadKern`. It also accepts a Response, a compiled WebAssembly.Module, a typed array or an ArrayBuffer. Supply modules you trust. For TypeScript, keep [kern.d.mts](web/kern.d.mts) beside the JavaScript file.

Raw `main` takes 0 to 32 signed 64-bit arguments and returns a signed 64-bit result. JavaScript uses BigInt at this boundary. The wrapper checks arity and rejects out-of-range BigInts, fractions and unsafe Numbers before calling Wasm. Direct calls follow JavaScript’s Wasm conversions, including wrapping. A helper with an input precondition stays private.

## Process many rows

```sh
./kern build bench/median.kn --target wasm32 --batch \
  --spec examples/specs/median.kn --order --no-solver -o build/median.wasm
```

```js
const median = await loadKern('./median.wasm')
const rows = BigInt64Array.of(8n, 2n, 5n, 9n, 0n, -3n)
console.log(median.map(rows)) // BigInt64Array [5n, 0n]
```

`map` computes every row inside Wasm. The helper copies inputs in and returns an independent result array. For zero-argument programs pass an empty array and an explicit row count.

To skip both copies, fill a batch in Wasm memory. A hot loop can refill the same input and call `run()` repeatedly.

```js
const batch = median.prepareMap(2)
batch.input.set([8n, 2n, 5n, 9n, 0n, -3n])
const values = batch.run() // 5n, 0n
```

The output overwrites the input prefix. All batches and frames on one instance share the same scratch space. Keep a copy with `values.slice()` if you need it across writes. If memory grows, call `prepareMap` again. The previous batch will reject a call with a stale buffer.

## Use two lanes at a time

```sh
./kern build bench/median.kn --target wasm32 --batch --simd -o build/median2.wasm
```

In a SIMD-capable engine the same `map` API now processes two rows at a time using 128-bit vectors. One remaining row uses the scalar function. Empty batches return immediately. `main` and `render` keep their scalar behavior.

The SIMD compiler accepts straight-line kernels with at least one parameter. It supports constants, locals, normalized comparisons, select, min, max, median, bitwise operations, addition, subtraction, multiplication and constant logical right shifts. Calls, loops, arbitrary branches, indexing and any remaining division or remainder instructions are outside this subset. Some scalar expressions simplify before this check, including the divisions in [ripples.kn](web/ripples.kn). E08 means the requested vector kernel could not be built.

Build a scalar and a vector version with the same interface. `loadKern`, `compileKern` and `createKernWorker` check engine support before fetching one file. A malformed or unavailable file still raises an error. Use `supportsKernSIMD()` to query the capability directly.

```js
const selected = await loadKern({ scalar: './median.wasm', simd: './median2.wasm' })
```

## Render a canvas

```sh
make solver
make wasm
```

To open the demo offline, run `python3 tools/web_demo.py` and open `build/kern-web.html`. The file embeds the Wasm module and works without a server.

The build target compiles [ripples.kn](web/ripples.kn) into `build/ripples.wasm`. The postcondition requires an opaque 32-bit pixel. The interactive example supplies the center and phase as extra arguments. The host owns the DOM, animation clock and input events. Kern computes the pixels.

```js
const kernel = await loadKern('./ripples.wasm')
const canvas = document.querySelector('canvas')
const pixels = kernel.render(canvas.width, canvas.height, 620, 205, 0)
const frame = new ImageData(pixels, canvas.width, canvas.height)
canvas.getContext('2d').putImageData(frame, 0, 0)
```

`render` returns a borrowed Uint8ClampedArray. Use `pixels.slice()` before another call if you need the previous frame. A subsequent draw can overwrite it, and [memory growth](https://developer.mozilla.org/en-US/docs/WebAssembly/Reference/JavaScript_interface/Memory/grow) can detach a previous view.

## Move work off the main thread

Keep [worker.mjs](web/worker.mjs) beside [kern.mjs](web/kern.mjs). Share a compiled module across workers. Each instance has separate memory. Calls return promises. The worker transfers independent output buffers back to the caller.

```js
import { compileKern, createKernWorker } from './kern.mjs'
const module = await compileKern('./ripples.wasm')
const worker = await createKernWorker(module)
try {
  const rgba = await worker.render(960, 400, 620, 205, 0)
  console.log(rgba.byteLength) // 1536000
} finally {
  worker.close()
}
```

## Batch ABI

Only `--batch` adds linear memory. Memory starts at one 64 KiB page and can grow to 32,767 pages. The caller grows it before invoking the raw exports. The wrapper handles this automatically.

| Export | Input and output |
| --- | --- |
| `main(...i64) → i64` | Same checked function as a scalar build. |
| `memory` | Little-endian scratch space from byte zero. No Kern tables, private arrays or call frames are stored here. |
| `map(count: i32)` | Read `count` interleaved rows, each containing one i64 per parameter. Write `count` consecutive i64 results in place from byte zero. Reserve `8 × count × max(1, arity)` bytes. |
| `render(width: i32, height: i32, ...i64)` | Available for two or more parameters. Call `main(x,y,...uniforms)` in row order, storing the low 32 bits as red, green, blue, alpha. Reserve `4 × width × height` bytes. |

The raw loops treat sizes as unsigned i32. A zero extent does no work. Oversize requests trap before any write. The helper rejects nonpositive image dimensions. Very long folds or large images can occupy an entire thread. Budget work on the host.

## Scope and verification

The [binary emitter](../src/wasm.s) shares Kern’s parser, ownership checks, arithmetic checks, laws, specs, assumptions and solver policy. It emits [Wasm instructions](https://webassembly.github.io/spec/core/binary/instructions.html) directly. Rejected builds preserve the old file. Specify `--target wasm32` when generating an assumption policy so a native policy cannot stand in for a Wasm one.

The [stack scheduler](../src/wasm_stack.s) removes unnecessary temporaries in short straight-line functions. Calls, control flow, monitors and potentially trapping operations retain their original order. For division by a positive literal, the compiler can replace division with multiplication and a logical shift when the input bounds prove the product fits and the quotient is exact. Run `lean proofs/WasmDivision.lean` to check [the arithmetic rule](../proofs/WasmDivision.lean) and the example for division by 768. This proof assumes the compiler supplies correct bounds and emits the stated operations.

- Pure i64 arithmetic, bitwise functions, signed division and remainder, Boolean short-circuiting, helpers, enums, matches, watches, folds, arrays, lists, tables, queries and geometry work within the existing [language limits](language.md).
- E08 rejects machine code, `keep` and native-only flags. Task I/O, native threads, raw instructions, native modules and address maps have no Wasm lowering here. Browser APIs live in host code. This target has no WASI runtime, DOM bindings, floating-point task support or browser-hosted compiler.
- Proofs cover the stated source properties. The emitter, batch loops, JavaScript and browser remain trusted. Wasm validation, byte comparisons and differential tests check implementations. They do not constitute a proof of compiler correctness. Native ELF audit and CRC claims do not apply to a Wasm file.
- Use `make wasm-test` with Node and the solver. `KERN_WABT=1 make wasm-test` also checks output with WABT. To exercise a local Chromium installation, run `uv run --no-project --with playwright python tests/wasm_browser.py`. Set `KERN_WEB_ENGINES=chromium,firefox,webkit` with all three installed. Tests intercept local files and exercise real browser APIs without a server.
- Run `tsc --strict --noEmit --target es2022 --module nodenext tests/wasm_types.mts` to check the TypeScript example and `python3 bench/web/report.py` to validate the published sample tables.

Run `./goal WEB` for remaining work. [The public study](../bench/web) reports overlaps, slow cases and measurement limits.
