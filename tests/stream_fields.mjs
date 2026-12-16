// Run the same transaction with and without SIMD, including fault publication.
import assert from 'node:assert/strict'
import {readFileSync, writeFileSync} from 'node:fs'
import {loadKernStream} from '../docs/web/kern.mjs'

const [scalar, simd, limit] = process.argv.slice(2)
const input = readFileSync(0)
async function execute(path) {
  const stream = await loadKernStream(readFileSync(path))
  assert.deepEqual(WebAssembly.Module.imports(stream.module), [])
  return stream.run(input, Number(limit))
}
const result = await execute(scalar)
assert.deepEqual(await execute(simd), result)
writeFileSync(1, result.output)
process.exitCode = result.status
