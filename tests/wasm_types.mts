import { compileKern, createKernWorker, loadKern, loadKernStream, createKernStreamWorker } from '../docs/web/kern.mjs'

const compiled = await compileKern({scalar: './shader.wasm', simd: './vector.wasm'})
const shader = await loadKern(compiled)
const batch = shader.prepareMap(2)
batch.input.set([1n,2n,3n,4n,5n,6n,7n,8n,9n,10n])
const words: BigInt64Array = batch.run()
const value: bigint = shader.run(2,1,0,0,0)
const frame = new ImageData(shader.render(8, 4, 0, 0, 0), 8, 4)
const worker = await createKernWorker(compiled)
const rows: BigInt64Array = await worker.map(batch.input)
worker.close()

// @ts-expect-error Kern words are signed BigInts or safe integers
shader.run('5')
// @ts-expect-error Packed batches are signed i64 arrays
shader.map(new Uint32Array(4))

const stream = await loadKernStream('./task.wasm')
const result = stream.run(new TextEncoder().encode('Kern'), 20)
const remote = await createKernStreamWorker(stream.module)
const choices = { scalar: './count.wasm', simd: './count-vector.wasm' }
const selected = await loadKernStream(choices)
const offscreen = await createKernStreamWorker(choices)
offscreen.close()
// @ts-expect-error A SIMD alternative requires a scalar source.
loadKernStream({ simd: './count-vector.wasm' })
// @ts-expect-error Modules cannot be used as task inputs.
selected.run(stream.module)
const bytes: Uint8Array = (await remote.run(result.output)).output
const writer = stream.begin({inputLimit: 1024, outputLimit: 16})
writer.write(result.output)
const local = writer.finish()
const file = new Blob([local.output])
await remote.runStream(file, {inputLimit: 0, outputLimit: 8})
const counted = await remote.runStream(file.stream(), {signal: new AbortController().signal})
const transferred = await remote.runTransferred(counted.output, 8)
await stream.runStream(new Response(transferred.output).body!, {inputLimit: 1024})
// @ts-expect-error Shared memory cannot be transferred
remote.runTransferred(new Uint8Array(new SharedArrayBuffer(64)))
// @ts-expect-error The stream must provide bytes
stream.runStream(new ReadableStream<string>())
// @ts-expect-error A writer only accepts byte chunks
writer.write('a')
remote.close()
// @ts-expect-error Streams consume bytes, callers choose their text encoding
stream.run('Kern')
