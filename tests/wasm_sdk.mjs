// Run inside the extracted SDK, using only its packaged modules and Node.
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { loadMetal, loadMetalStream, supportsMetalSIMD } from './metal.mjs'
import { createMetalLibraryWorker, loadMetalLibrary, supportsMetalTaskBatches } from './metal.mjs'
import { loadMetalChunks } from './metal.mjs'

import * as bindings from './metal.mjs'
import * as previous from './metallang.mjs'
import * as legacy from './slop.mjs'

for (const [name, value] of Object.entries(legacy)) {
  assert.equal(bindings[name.replace('Slop', 'Metal')], value, name)
}

for (const [name, value] of Object.entries(previous)) {
  assert.equal(bindings[name.replace('MetalLang', 'Metal')], value, name)
}

const read = name => readFile(new URL(name, import.meta.url))
const hash = bytes => createHash('sha256').update(bytes).digest('hex')
const manifest = (await read('SHA256SUMS')).toString().trimEnd().split('\n')
for (const line of manifest) {
  const [sha, name] = line.split('  ')
  assert.equal(hash(await read(name)), sha, name)
}
async function load(name, stream = true) {
  const program = await (stream ? loadMetalStream : loadMetal)(await read(name + '.wasm'))
  assert.deepEqual(WebAssembly.Module.imports(program.module), [])
  return program
}

// The offline demo uses the same motion module as the public site.
const motion = await read('motion.wasm')
assert.ok((await read('metal-web.html')).toString().includes(motion.toString('base64')))
const effects = await loadMetalLibrary(motion)
const position = effects.bindI32('position', 2)
assert.deepEqual([-1,0,25,100,110].map(x => position(x,100)), [0,0,2500,10000,10000])
assert.equal(position(0,0), 5000)
const ease = effects.bindI32('ease',3)
for (const [initial, target] of [[0,10000], [10000,0], [999,1000]]) {
  let x = initial
  for (let tick = 0; tick < 120 && x !== target; tick++) {
    const next = ease(x,target,16)
    assert.ok(Math.abs(next-target) < Math.abs(x-target))
    x = next
  }
  assert.equal(x,target)
}

// Both builds must tilt the mesh, preserve the counter of the A and agree
// on every pixel when the same depth buffer is reused at a different size.
const single = await loadMetalLibrary(await read('header-scalar.wasm'))
const { project, pixel, sampleAt } = single.instance.exports
assert.equal(project(1761, 436, 0, 0), 0)
assert.equal(project(1760, 437, 0, 0), 0)
assert.equal(project(880, 218, -1, 0), 0)
assert.equal(sampleAt(880, 218, 6650, 4468, -129, 0), 0)
assert.equal(sampleAt(880, 218, 6650, 4468, 0, 129), 0)
const batchHeader = supportsMetalTaskBatches() && await loadMetalLibrary(await read('header.wasm'))
for (const [width, height] of [[880, 218], [440, 109]]) {
  const count = width * height
  const block = batchHeader && batchHeader.bindMapI32('pixel', 1).prepareMap(count)
  if (block) for (let i = 0; i < count; i++) block.input[i] = i
  const areas = new Set()
  for (const [x, y] of [[6650, 4468], [0, 0], [10000, 11000]]) {
    assert.equal(project(width, height, x, y), 49)
    assert.equal(pixel(-1), 0)
    assert.equal(pixel(count), 0)
    const pixels = Int32Array.from({ length: count }, (_, i) => pixel(i))
    const area = pixels.reduce((n, value) => n + (value !== 0), 0)
    assert.ok(area > count * 0.4 && area < count * 0.5)
    areas.add(area)
    if (width === 880 && x === 6650) {
      assert.equal(pixel(67 * width + 625), 0)
      assert.notEqual(pixel(100 * width + 615), 0)
    }
    if (block) {
      assert.equal(batchHeader.instance.exports.project(width, height, x, y), 49)
      assert.deepEqual(block.run(), pixels)
    }
  }
  assert.equal(areas.size, 3)
  // Shared geometry and lighting for the poster and both live paths.
  const capture = () => Int32Array.from({ length: count }, (_, i) => pixel(i))
  project(width, height, 6650, 4468)
  const center = capture()
  for (const [dx, dy] of [[-85, 85], [96, 32], [128, -128], [0, 0]]) {
    const args = [width, height, 6650, 4468, dx, dy]
    assert.equal(sampleAt(...args), 49)
    const shifted = capture()
    if (dx || dy) assert.notDeepEqual(shifted, center)
    else assert.deepEqual(shifted, center)
    if (block) {
      assert.equal(batchHeader.instance.exports.sampleAt(...args), 49)
      assert.deepEqual(block.run(), shifted)
    }
  }
}

if (supportsMetalTaskBatches()) {
  const silver = await loadMetalLibrary(await read('silver.wasm'))
  const light = silver.bindI32('light',4)
  const shade = silver.bindI32('shade',4)
  const rgba = new Uint8ClampedArray(25).subarray(1)
  rgba.set([0,0,0,0, 80,96,120,40, 92,100,110,255, 0,0,0,255, 40,50,60,255, 210,212,214,255])
  const texture = {width:3, height:2, data:rgba}
  const relief = {...texture, data:Uint8ClampedArray.from({length:24}, (_,i)=>i%4<2 ? 128 : 255)}
  const prepare = (...planes) => silver.prepareImageFilter('shade',...planes)
  assert.throws(()=>prepare(texture), TypeError)
  assert.throws(()=>prepare(texture,{...relief,width:2,height:3}), RangeError)
  assert.throws(()=>prepare(texture,{...relief,data:rgba.subarray(1)}), RangeError)
  assert.throws(()=>prepare(texture,{...relief,data:new Uint8Array(24)}), TypeError)
  const filter = prepare(texture,relief)
  assert.equal(light(3,2,0,0),1)
  const pixels = filter.run()
  const first = pixels.slice()
  assert.deepEqual(first.slice(0,4),rgba.slice(0,4))
  assert.equal(light(3,2,3333,7200),1)
  assert.equal(filter.run(),pixels)
  assert.notDeepEqual(pixels,first)
  // Compare with individual calls, including negative i32 words and a byte offset.
  const readPixel = (data,i) => new DataView(data.buffer,data.byteOffset).getInt32(i*4,true)
  for (let i=0; i<6; i++) {
    assert.equal(readPixel(pixels,i),shade(i%3,Math.floor(i/3),readPixel(rgba,i),readPixel(relief.data,i)))
    assert.equal(pixels[i*4+3],rgba[i*4+3])
  }
  assert.equal(light(2049,2,0,0),0)
  silver.instance.exports.memory.grow(1)
  assert.throws(()=>filter.run(),/Memory grew/)
}

for (const suffix of ['', '-simd']) {
  if (suffix && !supportsMetalSIMD()) continue
  const bytes = await loadMetalLibrary(await read('filters-batch-u8'+suffix+'.wasm'))
  const clip = bytes.bindU8('clip',1)
  assert.equal(clip(255),100)
  for (const x of [-1,256,2.5,2n]) assert.throws(()=>clip(x), RangeError)
  assert.throws(()=>bytes.bindI32('clip',1),TypeError)
  const middle = bytes.bindMapU8('middle',3)
  const rows = Uint8Array.from({length:51},(_,i)=>(i*127)&255)
  const ref = Uint8Array.from({length:17},(_,i)=>rows.slice(i*3,i*3+3).sort()[1])
  assert.deepEqual(middle.map(rows),ref)
  const worker = await createMetalLibraryWorker(bytes.module)
  try {
    assert.equal(await worker.bindU8('intensity',3)(255,0,0),77)
    assert.deepEqual(await worker.bindMapU8('middle',3).mapTransferred(rows),ref)
    assert.equal(rows.byteLength,0)
  } finally { worker.close() }
}

const filters = await loadMetalLibrary({scalar:await read('filters-batch.wasm'),
                                       simd:await read('filters-batch-simd.wasm')})
const limits = filters.bindMapI32('clip',1).prepareMap(5)
limits.input.set([-2147483648,5,101,-1,2147483647])
assert.deepEqual([...limits.run()],[0,5,100,0,100])
const triplets = BigInt64Array.of(1n,4n,3n,7n,-7n,0n,1n<<49n,1n<<50n,-6n)
assert.deepEqual([...filters.bindMap('median64',3).map(triplets)],[3n,0n,1n<<49n])
const operator = await createMetalLibraryWorker(filters.module)
try {
  const rows = Int32Array.of(5,6,3,8,9,-1,0,-1,1,55,23,49,4,5,6)
  const middle = await operator.bindMapI32('middle',3).mapTransferred(rows)
  assert.equal(rows.byteLength,0)
  assert.deepEqual([...middle],[5,8,0,49,5])
} finally { operator.close() }

const points = await loadMetalLibrary(await read('points.wasm'))
assert.equal(points.bindF32('xyz32',3)(2,3,6),7)
assert.equal(points.bindF64('xyzw64',4)(1,2,2,4),5)
if (supportsMetalTaskBatches()) {
  for (const suffix of ['', '-simd', '-preserve', '-preserve-simd']) {
    if (suffix.endsWith('-simd') && !supportsMetalSIMD()) continue
    const lib = await loadMetalLibrary(await read('points-batch'+suffix+'.wasm'))
    const job = await createMetalLibraryWorker(lib.module)
    try {
      for (const [width,Type] of [[32,Float32Array],[64,Float64Array]]) {
        for (const row of [[2,3,6],[1,2,2,4]]) {
          const n = row.length, key = 'xyzw'.slice(0,n)+width, method = 'bindMapF'+width
          const input = Type.from({length:17*n},(_,i)=>row[i%n])
          const expected = new Type(17).fill(n===3 ? 7 : 5)
          const bound = lib[method](key,n)
          assert.equal(bound.preservesInput,suffix.startsWith('-preserve'))
          assert.deepEqual(bound.map(input),expected)
          const block = bound.prepareMap(17)
          block.input.set(input)
          assert.deepEqual(block.run(),expected)
          if (bound.preservesInput) {
            assert.deepEqual(block.input,input)
            assert.deepEqual(block.run(),expected)
          }
          assert.deepEqual(await job[method](key,n).mapTransferred(input),expected)
          assert.equal(input.byteLength,0)
        }
      }
    } finally { job.close() }
  }
}

const vectors = await loadMetalLibrary(await read('vectors.wasm'))
assert.equal(vectors.bindF32('length32',2)(3,4),5)
assert.equal(vectors.bindF64('length64',2)(5,12),13)
assert.throws(()=>vectors.bindI32('length32',2), TypeError)
if (supportsMetalTaskBatches()) {
  const coords = await loadMetalLibrary({ scalar: await read('vectors-batch.wasm'),
                                         simd: await read('vectors-batch-simd.wasm') })
  assert.deepEqual(coords.bindMapF64('length64',2).map(Float64Array.of(3,4,5,12)),Float64Array.of(5,13))
  const job = await createMetalLibraryWorker(coords.module)
  try {
    const points = Float32Array.of(3,4,8,15)
    const results = await job.bindMapF32('length32',2).mapTransferred(points)
    assert.equal(points.byteLength,0)
    assert.deepEqual(results,Float32Array.of(5,17))
  } finally { job.close() }
}

const colors = await loadMetalLibrary(await read('colors.wasm'))
assert.deepEqual(WebAssembly.Module.imports(colors.module), [])
assert.deepEqual(Object.keys(colors.instance.exports), ['rgba','luma','mix'])
assert.equal(colors.bind('rgba',4)(24,128,255,255), 0xffff8018n)
assert.equal(colors.bind('luma',3)(255,0,0), 77n)
assert.equal(colors.bind('mix',3)(0,255,128), 128n)
assert.throws(() => colors.bind('channel',1), TypeError)

const packed = await loadMetalLibrary(await read('colors-batch.wasm'))
assert.deepEqual(WebAssembly.Module.imports(packed.module), [])
assert.deepEqual([...packed.bindMapI32('luma',3).map(Int32Array.of(255,0,0,0,0,255))],[77,29])
assert.deepEqual([...packed.bindMap('rgba',4).map(BigInt64Array.of(24n,128n,255n,255n))],[0xffff8018n])
assert.deepEqual([...packed.bindMapI32('mix',3).map(Int32Array.of(0,255,128))],[128])
const rgb = new Int32Array(50003*3).fill(100)
const luma = packed.bindMapI32('luma',3)
assert.ok(luma.map(rgb).every(x=>x===100))
const shades = rgb.subarray(1,50004)
assert.equal(luma.mapInto(rgb,shades),shades)
assert.ok(shades.every(x=>x===100))
if (supportsMetalTaskBatches()) {
  const bulk = await loadMetalLibrary(await read('rolling-batch.wasm'))
  assert.deepEqual(WebAssembly.Module.imports(bulk.module), [])
  const sums = bulk.bindMapI32('push',1).map(Int32Array.of(5,7,-1,3))
  const readback = bulk.bindMapI32('recent',1).prepareMap(3)
  readback.input.set([0,1,2])
  assert.deepEqual([...readback.run()],[3,7,5])
  assert.deepEqual([...sums],[5,12,-1,15])
  assert.equal(bulk.bindI32('reset',0)(),0)
  for (const wide of [false,true]) {
    const Type = wide ? BigInt64Array : Int32Array
    const cast = wide ? BigInt : Number
    const stem = wide ? 'rolling-batch-i64-opt' : 'rolling-batch-opt'
    const scalar = await read(stem+'.wasm')
    const simd = await read(stem+'-simd.wasm')
    const app = await loadMetalLibrary({scalar,simd})
    const normal = await loadMetalLibrary(scalar)
    const input = Type.from({length:131077},(_,i)=>cast(i%509 ? (i%2 ? -2147483648 : 65536) : i%65536))
    const map = lib => (wide ? lib.bindMap : lib.bindMapI32)('push',1).map(input)
    const sums = map(app)
    assert.deepEqual(sums,map(normal))
    let sum = 0
    for (let i=0;i<input.length;i++) {
      if (!(i%509)) sum += i%65536 - (i<64*509 ? 0 : (i-64*509)%65536)
      assert.equal(sums[i],cast(i%509 ? -1 : sum))
    }
    assert.equal(app.instance.exports.recent(cast(0)),cast((input.length-1-(input.length-1)%509)%65536))
    // Cross a partial group and keep the previous history across calls.
    input.set(Type.from({length:4099},(_,i)=>cast(i%256<8 ? i : 2**(16+i%15))))
    assert.deepEqual(map(app),map(normal))
    // Include isolated hits at irregular positions in successive SDK chunks.
    let seed = 0x154a7
    for (let i=0;i<input.length;i++) {
      seed ^= seed<<13
      seed ^= seed>>>17
      seed ^= seed<<5
      input[i] = cast((seed>>>26)===0 ? seed&65535 : 2**(16+(seed>>>28)%15))
    }
    assert.deepEqual(map(app),map(normal))
    // Rotate short runs through every start, including block boundaries.
    for (let i=0;i<input.length;i++) {
      input[i] = cast(i%61<3 ? i%65536 : 2**(16+i%15))
    }
    assert.deepEqual(map(app),map(normal))
    // Cycle through the masks while keeping the previous window.
    for (let offset=0;offset<input.length;offset+=8) {
      const mask = (offset>>>3)&255
      for (let j=0;j<8 && offset+j<input.length;j++) {
        input[offset+j] = cast(mask&(1<<j) ? j*301+mask : 2**(16+(offset+j)%15))
      }
    }
    assert.deepEqual(map(app),map(normal))
    for (let age=0;age<64;age++) {
      assert.equal(app.instance.exports.recent(cast(age)),normal.instance.exports.recent(cast(age)))
    }
  }
}
const palette = await createMetalLibraryWorker(packed.module)
try {
  assert.throws(()=>palette.bindI32('rgba',4),TypeError)
  assert.throws(()=>palette.bindMap('rgba',3),TypeError)
  assert.throws(()=>palette.bindMapI32('map.luma',1),TypeError)
  assert.throws(()=>palette.bind('toString',0),TypeError)
  await assert.rejects(palette.bindI32('luma',3)(256,0,1.5),RangeError)
  const pixels = palette.bindMapI32('luma',3)
  const source = Int32Array.of(1,255,0,0,0,0,255,1)
  const part = source.subarray(1,7)
  const shared = new Int32Array(new SharedArrayBuffer(12))
  shared.set([255,0,0])
  assert.deepEqual([...await pixels.map(shared)],[77])
  for (const bad of [source,part,shared,new Uint32Array(3)]) {
    await assert.rejects(pixels.mapTransferred(bad),TypeError)
    assert.ok(bad.length)
  }
  const rgb = part.slice()
  await assert.rejects(pixels.mapTransferred(rgb,1),TypeError)
  assert.deepEqual([...await pixels.map(part)],[77,29])
  const moved = pixels.mapTransferred(rgb)
  assert.equal(rgb.byteLength,0)
  assert.deepEqual([...await moved],[77,29])
  await assert.rejects(pixels.mapTransferred(rgb),TypeError)
  assert.equal(await palette.bind('rgba',4)(24,128,255,255),0xffff8018n)
} finally {
  palette.close()
}
if (supportsMetalTaskBatches()) {
  const meter = await createMetalLibraryWorker(await read('rolling-batch.wasm'))
  try {
    const push = meter.bindMapI32('push',1), reset = meter.bindMapI32('reset',0)
    const input = Int32Array.of(2,3,4)
    const first = push.mapTransferred(input)
    const second = push.map(Int32Array.of(6))
    assert.equal(input.length,0)
    assert.deepEqual([...await first],[2,5,9])
    assert.deepEqual([...await second],[15])
    await assert.rejects(reset.mapTransferred(new Int32Array(),2**30),RangeError)
    assert.deepEqual([...await reset.mapTransferred(new Int32Array(),3)],[0,0,0])
    assert.equal(await meter.bindI32('recent',1)(0),0)
  } finally {
    meter.close()
  }
}
const rolling = await loadMetalLibrary(await read('rolling.wasm'))
assert.deepEqual(WebAssembly.Module.imports(rolling.module), [])
assert.deepEqual(Object.keys(rolling.instance.exports), ['push','recent','reset'])
const push = rolling.bind('push',1)
for (let i=0;i<64;i++) assert.equal(push(10), BigInt(i+1)*10n)
assert.equal(push(-1), -1n)
assert.equal(push(3), 633n)
assert.equal(rolling.bind('recent',1)(0), 3n)
assert.equal((await loadMetalLibrary(rolling.module)).bind('recent',1)(0), 0n)
assert.equal(rolling.bind('reset',0)(), 0n)
assert.equal(push(1), 1n)
const scalarWorker = await createMetalLibraryWorker(rolling.module)
try {
  assert.throws(()=>scalarWorker.bindMap('push',1),TypeError)
  const accept = scalarWorker.bind('push',1)
  await assert.rejects(accept(),TypeError)
  await assert.rejects(accept(Number.MAX_SAFE_INTEGER+1),RangeError)
  assert.equal(await accept(3),3n)
} finally {
  scalarWorker.close()
}
await assert.rejects(createMetalLibraryWorker(await read('count.wasm')),TypeError)
const numbers = await loadMetalLibrary(await read('rolling-i32.wasm'))
const send = numbers.bindI32('push',1)
assert.equal(send(4),4)
assert.throws(()=>send(2**32),RangeError)
assert.throws(()=>numbers.bind('reset',0),TypeError)
assert.equal(send(5),9)
assert.equal(numbers.bindI32('recent',1)(1),4)
assert.equal(numbers.bindI32('reset',0)(),0)
const page = (await read('metallang-rolling.html')).toString()
assert.ok(page.includes((await read('rolling-i32.wasm')).toString('base64')))

function checkColumns(task) {
  const encode = text => new TextEncoder().encode(text)
  function rows(parts, expected) {
    const session = task.open({outputLimit: 8 * 65536})
    const words = []
    function accept(result) {
      assert.equal(result.status, 0)
      const bytes = result.output
      assert.equal(bytes.length % 8, 0)
      const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.length)
      for (let i = 0; i < view.byteLength; i += 8) words.push(view.getBigUint64(i, true))
    }
    for (const part of parts) accept(session.push(encode(part)))
    accept(session.finish())
    assert.deepEqual(words, expected.map(BigInt))
  }
  rows([], [])
  const text = '\tA\t\r\n\n水\tb\n\t'
  for (let i = 1; i < text.length; i++) rows([text.slice(0, i), text.slice(i)], [3, 1, 2, 2])
  rows(['\t'.repeat(65536), '\t'.repeat(65536), '\n'], [131073])
  const widths = [0, 1, 15, 16, 127, 255, 256, 257, 512, 8064, 8065, 16129]
  rows([widths.map(n => '\t'.repeat(n) + '\n').join('')], widths.map(n => n + 1))
  const dense = task.open({outputLimit: 8 * 65536})
  const result = dense.push(new Uint8Array(65536).fill(10))
  assert.equal(result.status, 0)
  assert.equal(result.output.length, 8 * 65536)
  assert.ok(result.output.every((byte, i) => byte === (i % 8 === 0 ? 1 : 0)))
  assert.equal(dense.finish().output.length, 0)
  const short = task.open({outputLimit: 15})
  assert.deepEqual(short.push(encode('a\nb\n')), {status: 2, fault: true, output: new Uint8Array()})
  assert.throws(() => short.finish())
  const final = task.open({outputLimit: 7})
  assert.equal(final.consume(encode('a\tb')), null)
  assert.deepEqual(final.finish(), {status: 2, fault: true, output: new Uint8Array()})
}

const data = new TextEncoder().encode('one\ntwo\n')
for (const suffix of (supportsMetalSIMD() ? ['', '-vector'] : [''])) {
  const counter = await load('count' + suffix)
  const result = counter.run(data, 8)
  assert.equal(result.status, 0)
  assert.equal(new DataView(result.output.buffer).getBigUint64(0, true), 2n)
  assert.equal(counter.run(data, 7).fault, true)
  const large = new Uint8Array((1 << 20) + 17)
  for (const i of [0, 65535, 65536, 1048575, 1048576, large.length - 1]) large[i] = 10
  assert.equal(new DataView(counter.run(large, 8).output.buffer).getBigUint64(0, true), 6n)
  const stream = new Blob([large]).stream()
  const answer = await counter.runStream(stream, {inputLimit: large.length, outputLimit: 8})
  assert.deepEqual(answer, counter.run(large, 8))
  assert.deepEqual(await counter.runStream(new Blob([large]), {outputLimit: 8}), answer)
  assert.equal(stream.locked, false)
  const utf8 = await load('utf8' + suffix)
  assert.equal(utf8.run(data, 16).status, 0)
  assert.equal(utf8.run(Uint8Array.of(0xff), 16).status, 1)
  checkColumns(await loadMetalChunks(await read('columns-chunks' + suffix + '.wasm')))
  const lines = await loadMetalChunks(await read('linecount-chunks' + suffix + '.wasm'))
  const session = lines.open({outputLimit:8})
  assert.equal(session.consume(data.subarray(0,4)),null)
  assert.equal(session.push(data.subarray(4)).status,0)
  assert.deepEqual(session.finish(),result)
  const text = await loadMetalChunks(await read('utf8-chunks' + suffix + '.wasm'))
  const input = new Blob(['aØ水🌐'])
  assert.equal((await text.pipe(input,new WritableStream(),{chunkSize:1,outputLimit:16})).status,0)
  const normalize = await loadMetalChunks(await read('normalize-chunks'+suffix+'.wasm'))
  const pieces = []
  const sink = new WritableStream({write(bytes) {pieces.push(bytes)}})
  const stats = await normalize.pipe(new Blob(['a\r\nb\r']),sink,{chunkSize:1,outputLimit:2})
  assert.equal(stats.status,0)
  assert.equal(await new Blob(pieces).text(),'a\nb\r')
  const dense = normalize.open({outputLimit:65537})
  const sample = new TextEncoder().encode('a'.repeat(31)+'\r\n'+'\r\r\n'.repeat(17)+'\r')
  const step = dense.push(sample)
  assert.equal(step.status,0)
  assert.equal(new TextDecoder().decode(step.output),'a'.repeat(31)+'\n'+'\r\n'.repeat(17))
  assert.deepEqual(dense.finish().output,Uint8Array.of(13))
}
const scenes = JSON.parse(await read('scenes.json'))
for (const name of ['paint', 'paint-compact']) {
  const task = await load(name)
  for (const [file, expected] of Object.entries(scenes)) {
    const packet = await read(file)
    const limit = packet.readUInt32LE(4) * packet.readUInt32LE(8) * 4
    const result = task.run(packet, limit)
    assert.equal(result.status, 0)
    assert.equal(hash(result.output), expected, file)
  }
}
// Probe the far half of the gallery. A larger canvas alone would stretch the
// last column and row of each old shader across this whole region.
for (const name of ['ripples-hd', 'eclipse', 'contours', 'prism', 'halftone']) {
  const scalar = await load(name, false)
  const frame = scalar.prepareRender(1920, 800)
  const simd = name === 'ripples-hd' && supportsMetalSIMD() && await load('ripples-hd-simd', false)
  for (const uniforms of [[1240,410,0], [0,0,321], [1919,799,16383]]) {
    const pixels = frame.run(...uniforms)
    if (simd) assert.deepEqual(simd.render(1920, 800, ...uniforms), pixels)
    const rgba = new DataView(pixels.buffer, pixels.byteOffset, pixels.byteLength)
    const colors = new Set()
    for (let y = 412; y < 800; y += 29) {
      for (let x = 1055; x < 1920; x += 32) {
        const color = rgba.getUint32((y * 1920 + x) * 4, true)
        assert.equal(BigInt(color), scalar.run(x, y, ...uniforms), name)
        assert.equal(color >>> 24, 255)
        colors.add(color)
      }
    }
    assert.ok(colors.size > 8, name)
  }
}
const shader = await load('ripples', false)
const view = shader.render(32, 16, 10, 8, 0)
assert.equal(view.length, 2048)
assert.equal(view[3], 255)
const sources = {scalar:await read('ripples.wasm'), simd:await read('ripples-simd.wasm')}
const selected = await loadMetal(sources)
const preferred = await loadMetal({...sources, relaxed:await read('ripples-relaxed.wasm')})
for (const [width,height] of [[1,113],[4,7],[4,8],[15,8],[16,8],[23,9],[30,8],[33,113],[1026,113],[1028,113],[1041,113],[959,113],[2048,8],[2049,8],[16384,8],[16385,8],[32771,8],[48000,8]]) {
  const args = [width,height,17,213,1023]
  const expected = shader.render(...args)
  assert.deepEqual(selected.render(...args), expected)
  assert.deepEqual(preferred.render(...args), expected)
  const prepared = selected.prepareRender(width,height)
  assert.equal(prepared.run(17,213,1023),prepared.pixels)
  assert.deepEqual(prepared.pixels,expected)
  assert.deepEqual(prepared.run(55,21,9),shader.render(width,height,55,21,9))
}
console.log('Verified', manifest.length, 'files, filters, color, rolling, point and vector libraries, both paint profiles, shader and streaming examples.')
if (!supportsMetalSIMD()) console.log('SIMD unavailable in this engine. Vector examples skipped.')
