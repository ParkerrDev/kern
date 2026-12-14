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
remote.close()
// @ts-expect-error Streams consume bytes, callers choose their text encoding
stream.run('Kern')
