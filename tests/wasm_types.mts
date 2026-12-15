import type { SlopKernel } from '../docs/web/slop.mjs'
import { supportsSlopRelaxedSIMD, compileSlop, createSlopWorker, loadSlop, loadSlopStream, createSlopStreamWorker } from '../docs/web/slop.mjs'

const compiled = await compileSlop({scalar: './shader.wasm', simd: './vector.wasm'})
const relaxed: boolean = supportsSlopRelaxedSIMD()
await compileSlop({scalar: 'a', simd: 'b', relaxed: compiled})
// @ts-expect-error A relaxed build needs both portable alternatives.
await compileSlop({scalar: 'a', relaxed: compiled})
// @ts-expect-error A relaxed source alone is not a module.
await compileSlop({relaxed: 'c'})
const shader: SlopKernel = await loadSlop(compiled)
const shaderPreserves: boolean = shader.preservesInput
const batch = shader.prepareMap(2)
batch.input.set([1n,2n,3n,4n,5n,6n,7n,8n,9n,10n])
const words: BigInt64Array = batch.run()
const value: bigint = shader.run(2,1,0,0,0)
const frame = new ImageData(shader.render(8, 4, 0, 0, 0), 8, 4)
const prepared = shader.prepareRender(8, 4)
const pixels: Uint8ClampedArray<ArrayBuffer> = prepared.run(1n, 2, 3)
const picture = new ImageData(prepared.pixels, prepared.width, prepared.height)
// @ts-expect-error A frame accepts signed integers, never strings
prepared.run('5', 2, 3)
const worker = await createSlopWorker(compiled)
const movedFrame: Uint8ClampedArray<ArrayBuffer> = await worker.renderTransferred(
  new Uint8ClampedArray(8 * 4 * 4), 8, 4, 1, 2n, 3)
// @ts-expect-error Transferred pixels must be clamped bytes.
worker.renderTransferred(new Uint8Array(128), 8, 4, 1, 2, 3)
// @ts-expect-error A shared pixel buffer cannot be transferred.
worker.renderTransferred(new Uint8ClampedArray(new SharedArrayBuffer(128)), 8, 4, 1, 2, 3)
const bitmap: ImageBitmap = await worker.renderBitmap(8, 4, 1, 2n, 3)
bitmap.close()
// @ts-expect-error Dimensions must be numbers
worker.renderBitmap(8n, 4, 1, 2, 3)
const rows: BigInt64Array = await worker.map(batch.input)
const resultBuffer: BigInt64Array<ArrayBuffer> = shader.mapInto(batch.input, new BigInt64Array(2))
const moved: BigInt64Array<ArrayBuffer> = await worker.mapTransferred(batch.input.slice())
// @ts-expect-error Shared buffers cannot be transferred
worker.mapTransferred(new BigInt64Array(new SharedArrayBuffer(40)))
worker.close()

// @ts-expect-error Slop words are signed BigInts or safe integers
shader.run('5')
// @ts-expect-error Packed batches are signed i64 arrays
shader.map(new Uint32Array(4))

const stream = await loadSlopStream('./task.wasm')
const result = stream.run(new TextEncoder().encode('Slop'), 20)
const remote = await createSlopStreamWorker(stream.module)
const choices = { scalar: './count.wasm', simd: './count-vector.wasm' }
const selected = await loadSlopStream(choices)
const offscreen = await createSlopStreamWorker(choices)
offscreen.close()
// @ts-expect-error A SIMD alternative requires a scalar source.
loadSlopStream({ simd: './count-vector.wasm' })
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
stream.run('Slop')

import { loadSlopChunks, createSlopChunkWorker } from '../docs/web/slop.mjs'

const incremental = await loadSlopChunks(choices)
const session = incremental.open({chunkSize: 32, outputLimit: 2})
const part = session.push(bytes)
const emitted: typeof part | null = session.consume(bytes)
// @ts-expect-error A successful step can have no output
session.consume(bytes).output
const end = session.finish()
const sink = new WritableStream<Uint8Array>()
const stats = await incremental.pipe(file, sink, {maxInput: 512, maxOutput: 1024})
const size: number = stats.memoryBytes
const background = await createSlopChunkWorker(incremental.module)
await background.pipe(file.stream(), sink, {signal:new AbortController().signal})
background.close()
// @ts-expect-error The pipe expects a byte sink
incremental.pipe(file, new WritableStream<string>())
// @ts-expect-error A chunk is already encoded
session.push('bytes')
// @ts-expect-error Independent sessions only exist on the local path
background.open()

import { createSlopLibraryWorker, loadSlopLibrary } from '../docs/web/slop.mjs'

const backgroundColors = await createSlopLibraryWorker('./colors-batch.wasm')
const rgbaWord: bigint = await backgroundColors.bind('rgba',4)(1,2n,3,4)
const remoteLuma = backgroundColors.bindMapI32('luma',3)
const grayWords: Int32Array<ArrayBuffer> = await remoteLuma.mapTransferred(new Int32Array(6))
const bgWide: BigInt64Array<ArrayBuffer> = await backgroundColors.bindMap('rgba',4).map(new BigInt64Array(4))
// @ts-expect-error A scalar worker call must supply exactly three Numbers.
backgroundColors.bindI32('luma',3)(0,1)
// @ts-expect-error A shared view cannot be transferred to the worker.
remoteLuma.mapTransferred(new Int32Array(new SharedArrayBuffer(12)))
// @ts-expect-error i32 rows require signed Number storage.
remoteLuma.map(new BigInt64Array(3))
backgroundColors.close()
const colors = await loadSlopLibrary('./colors.wasm')
const batchRGBA = colors.bindMap('rgba', 4)
const packed: BigInt64Array = batchRGBA.map(new BigInt64Array(8))
const batchLuma = colors.bindMapI32('luma', 3)
const lumaPreserves: boolean = batchLuma.preservesInput
const shades: Int32Array = batchLuma.prepareMap(2).run()
const reused: Int32Array<ArrayBuffer> = batchLuma.mapInto(new Int32Array(6),new Int32Array(2))
// @ts-expect-error A destination must have the method's width
batchLuma.mapInto(shades, packed)
// @ts-expect-error Number batches cannot take i64 input
batchLuma.map(packed)
// @ts-expect-error Full-width batches require BigInt64Array
batchRGBA.map(shades)
const rgba = colors.bind('rgba', 4)
const pixel: bigint = rgba(8, 10n, 12, 255)
const empty: bigint = colors.bind('empty', 0)()
// @ts-expect-error The selected export takes four words
rgba(1, 2, 3)
// @ts-expect-error The checked wrapper rejects strings
rgba(1, 2, 3, '4')

const rolling = await loadSlopLibrary('./rolling.wasm')
const push = rolling.bind('push', 1)
const sum: bigint = push(12)
const newest: bigint = rolling.bind('recent', 1)(0n)
const cleared: bigint = rolling.bind('reset', 0)()
const numbers = await loadSlopLibrary('./rolling-i32.wasm')
const send = numbers.bindI32('push', 1)
const numberSum: number = send(10)
const reset: number = numbers.bindI32('reset', 0)()
// @ts-expect-error BigInts cannot be passed through i32 entry points
send(10n)
// @ts-expect-error incorrect arity
send(1, 2)
// @ts-expect-error result is a Number
const wideSum: bigint = send(1)
// @ts-expect-error One sample per call
push(1, 2)

const vectors = await loadSlopLibrary('./vectors-batch.wasm')
const distance: number = vectors.bindF64('length64', 2)(0.25, 1)
const lengths: Float32Array = vectors.bindMapF32('length32', 2).map(Float32Array.of(3,4))
const vectorsWorker = await createSlopLibraryWorker(vectors.module)
const norm: number = await vectorsWorker.bindF32('length32', 2)(3,4)
const norms: Float64Array<ArrayBuffer> =
  await vectorsWorker.bindMapF64('length64', 2).mapTransferred(Float64Array.of(3,4))
// @ts-expect-error f32 rejects signed integer storage of the same width
vectors.bindMapF32('length32', 2).map(Int32Array.of(3,4))
// @ts-expect-error A float scalar requires Numbers
vectorsWorker.bindF64('length64', 2)(3, 4n)
// @ts-expect-error Transferring a shared float array would detach shared memory
vectorsWorker.bindMapF32('length32', 2).mapTransferred(new Float32Array(new SharedArrayBuffer(8)))
vectorsWorker.close()

const octets = await loadSlopLibrary('./filters-batch-u8.wasm')
const grayByte: number = octets.bindU8('intensity',3)(127,128,255)
const grayBlock: Uint8Array = octets.bindMapU8('intensity',3).map(Uint8Array.of(0,1,2))
// @ts-expect-error Each row must contain bytes.
octets.bindMapU8('clip',1).map(new Int32Array(1))
// @ts-expect-error Byte arguments are Numbers.
octets.bindU8('clip',1)(10n)
const remoteBytes = await createSlopLibraryWorker(octets.module)
const byteCall: Promise<number> = remoteBytes.bindU8('clip',1)(255)
const byteRows = remoteBytes.bindMapU8('clip',1)
const byteOutput: Uint8Array<ArrayBuffer> = await byteRows.mapTransferred(Uint8Array.of(17))
// @ts-expect-error Shared backing stores cannot transfer ownership.
byteRows.mapTransferred(new Uint8Array(new SharedArrayBuffer(3)))
remoteBytes.close()
