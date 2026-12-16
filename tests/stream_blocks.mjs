// Keep each Wasm input bounded and defer publication until final EOF,
// matching the native host even when a later step rejects the request.
import {readFileSync, readSync, writeFileSync} from 'node:fs'
import {loadKernChunks} from '../docs/web/chunks.mjs'

const [path, limit, size] = process.argv.slice(2)
const outputLimit = Number(limit)
const chunkSize = Number(size ?? 1048576)
const task = await loadKernChunks(readFileSync(path))
const session = task.open({chunkSize, outputLimit})
const input = Buffer.alloc(session.chunkSize)
const parts = []
let total = 0
for (;;) {
  const n = readSync(0, input, 0, input.length)
  const result = n ? session.consume(input.subarray(0, n)) : session.finish()
  if (!result) continue
  if (result.status) process.exit(result.status)
  total += result.output.length
  if (total > outputLimit) process.exit(2)
  if (result.output.length) parts.push(result.output)
  if (!n) break
}
writeFileSync(1, Buffer.concat(parts, total))
