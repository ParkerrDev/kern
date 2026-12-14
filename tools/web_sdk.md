# Kern for the web

Open **kern-paint.html** to render a scene, open **kern-paint-compact.html** for a smaller memory budget or try the interactive shader in **kern-web.html**. These files work offline.

Run `node check.mjs` to check the packaged programs. The examples include source and compiled WebAssembly. Each module imports nothing. The compiler is a separate Linux tool.

## Count newline bytes

Keep `kern.mjs`, `worker.mjs` and `kern.d.mts` together. Serve the files with your application. Use `application/wasm` for the modules and a JavaScript content type for the bindings. In a browser module, choose a scalar or vector implementation automatically.

```js
import { createKernStreamWorker } from './kern.mjs'

const worker = await createKernStreamWorker({
  scalar: './count.wasm',
  simd: './count-vector.wasm',
})
try {
  const bytes = new TextEncoder().encode('one\ntwo\n')
  if (bytes.length > 1024 * 1024) throw RangeError('Split the input into 1 MiB chunks')
  const reply = await worker.run(bytes, 8)
  if (reply.status) throw Error('Kern task failed')
  console.log(new DataView(reply.output.buffer).getBigUint64(0, true)) // 2n
} finally {
  worker.close()
}
```

Use `loadKernStream` in Node with bytes from `readFile`. A stream returns `{status, fault, output}`. The SDK discards all output on a nonzero status. A trap sets `fault` to true and returns status 2. Allocate a fresh transaction for each independent message. Use a worker if the computation might block the page.

| Program | Input | Output |
| --- | --- | --- |
| count | Up to 1 MiB per call. The example reads only the first MiB. | Newline count as one little-endian 64-bit word |
| utf8 | Bytes | Status 0 for valid UTF-8 or 1 for invalid input. Allow at least 11 output bytes for a diagnostic before failure. |
| paint | One .krs packet | RGBA bytes in row order |
| paint-compact | One .krs packet up to 1024 × 1024, 512 × 512 atlases and 4096 records | Same RGBA format |
| ripples | Use `loadKern` with the pure batch interface | Call `render(width, height, centerX, centerY, phase)` to obtain a pixel view |

Read [the web guide](https://github.com/ParkerrDev/kern/blob/master/docs/web.md) for the ABI, trust boundary and limits. From the Kern checkout, `python3 tools/web_sdk.py` rebuilds this archive. The SHA256SUMS file covers every other file in this directory.
