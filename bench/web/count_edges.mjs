// Check the original Clang exports and every timed driver at reduction boundaries.
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'

const paths = process.argv.slice(2)
assert.equal(paths.length, 7)
const sizes = [0, 1, 14, 15, 16, 17, 63, 64, 65, 127, 128, 129, 255, 256, 257,
  511, 512, 513, 3967, 3968, 3969, 8063, 8064, 8065, 8192, 16127, 16128, 16129, 65536]
for (const path of paths) {
  const input = new WebAssembly.Memory({initial:18})
  const {instance} = await WebAssembly.instantiate(await readFile(path), {bench:{input}})
  const {memory, count, paired} = instance.exports
  const scan = count ?? paired
  if (memory.buffer.byteLength < 65536 + 31) memory.grow(1)
  const bytes = new Uint8Array(memory.buffer)
  for (const n of sizes) {
    for (let pad = 0; pad < 16; pad++) {
      // The last vector may touch the end of memory. Fill outside the slice
      // with a different key so including an extra byte cannot go unnoticed.
      const start = bytes.length - pad - n
      bytes.fill(42, start - 16)
      const slice = bytes.subarray(start, start + n)
      slice.fill(255)
      assert.equal(scan(start, n, 255), n, path)
      assert.equal(scan(start, n, 42), 0, path)
      let expected = 0
      for (let i = 0; i < n; i++) {
        slice[i] = (i * 17 + pad) % 29
        if (slice[i] === 7) expected++
      }
      assert.equal(scan(start, n, 7), expected, path)
    }
  }
}
console.log(paths.length * sizes.length * 16 * 3, 'matched counter checks passed')
