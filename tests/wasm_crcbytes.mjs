// Read the same zlib-generated packets as the two native backends.
import assert from 'node:assert/strict'
import {execFileSync, spawnSync} from 'node:child_process'
import {readFileSync, writeFileSync} from 'node:fs'
import {loadMetalStream, loadMetalChunks} from '../docs/web/metal.mjs'

const dir = process.argv[2]
const read = name => readFileSync(dir + '/' + name)
const source = dir + '/probe.kn'
const binary = dir + '/probe.wasm'
const flags = ['--target', 'wasm32', '--io']
function build(text, ...extra) {
  writeFileSync(source, text)
  execFileSync('./kern', ['build', source, ...flags, ...extra, '-o', binary])
  if (process.env.KERN_WABT) execFileSync('wasm-validate', [binary])
  return new WebAssembly.Module(read('probe.wasm'))
}

const inputs = read('inputs')
const expected = read('answers')
const invalid = read('invalid')
const stream = await loadMetalStream(build(read('crc.kn'), '--stream'))
const result = stream.run(inputs, expected.length)
assert.equal(result.status, 0)
assert.ok(expected.equals(result.output))
for (let i = 0; i < invalid.length; i += 536) {
  // A fault after a valid row must suppress the entire output.
  const packet = Buffer.concat([inputs.subarray(0, 536), invalid.subarray(i, i+536)])
  assert.deepEqual(stream.run(packet, 1104), {status:2, fault:true, output:new Uint8Array()})
}

// A list and both helper tables share one segment.
// Verify all four tables and their ordering.
const task = `list tags { 20 21 22 23 24 25 26 27 28 }
task {
  buf input[537]; buf reply[8]; var state;
  proc chunk(n) {
    if tags[n%9]!=20+n%9 { return 3; }
    let kept=dropbefore(input,0,n,65,66);
    state=crcbytes(input,0,kept,state);
    store64(reply,0,u64(state));
    write(1,reply,0,8);
    return 0;
  }
  proc main(){return 0;}
}`
function reference(bytes, prior) {
  let crc = ~prior
  for (const byte of bytes) {
    crc ^= byte
    for (let i = 0; i < 8; i++) crc = (crc >>> 1) ^ ((crc & 1) ? 0xedb88320 : 0)
  }
  return ~crc >>> 0
}
for (const simd of [false, true]) {
  const module = build(task, '--stream', '--chunks', ...(simd ? ['--simd'] : []))
  const app = await loadMetalChunks(module)
  const {memory, step, outputOffset} = new WebAssembly.Instance(module).exports
  assert.equal(step(0n, 0n), 0n)
  const base = outputOffset.value - (simd ? 2048 : 0) - 4096
  const view = new DataView(memory.buffer)
  for (let i = 0; i < 256; i++) {
    for (let lane = 0; lane < 4; lane++) {
      const want = reference([i, ...Array(lane).fill(0)], 0xffffffff)
      assert.equal(view.getUint32(base + 1024*lane + 4*i, true), ~want >>> 0)
    }
  }
  const session = app.open({outputLimit:8})
  let prior = 0
  for (let n = 1; n <= 537; n++) {
    const input = Buffer.alloc(n)
    for (let i = 0; i < n; i++) input[i] = i % 11 < 2 ? 65 + i%11 : (n+i)%256
    prior = reference(input.filter((v,i) => v !== 65 || input[i+1] !== 66), prior)
    const next = session.push(input)
    assert.equal(next.status, 0)
    assert.equal(Buffer.from(next.output).readBigUInt64LE(), BigInt(prior))
  }
  assert.equal(session.finish().status, 0)
}

// Named tasks initialize an active segment and seal on the first fault.
const named = build(`task {buf b[9];
  proc scan(start,n,prior){return crcbytes(b,start,n,prior);}
  proc main(){var i=0;while i<9 {b[i]=49+i;i+=1;}return 0;}
}`, '--export', 'scan')
const {scan} = new WebAssembly.Instance(named).exports
assert.equal(scan(0n,9n,0n), 0xcbf43926n)
assert.equal(scan(9n,0n,0xffffffffn), 0xffffffffn)
assert.throws(() => scan(1n,9n,0n), WebAssembly.RuntimeError)
assert.throws(() => scan(0n,9n,0n), WebAssembly.RuntimeError)

// The table storage counts against the task limit even for an empty slice.
writeFileSync(source, 'task {buf b[536870000];proc main(){return crcbytes(b,0,0,0);}}')
const large = spawnSync('./kern', ['--json','check',source,...flags,'--stream'])
assert.equal(large.status, 1)
assert.equal(JSON.parse(large.stderr).code, 'E01')
console.log(inputs.length/536, 'Wasm CRC pairs,', invalid.length/536, 'invalid slices and seeds, 1074 chunks')
