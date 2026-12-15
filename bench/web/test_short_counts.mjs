// Expose the same checked functions as the timed modules for direct edge tests.
import {readFileSync} from 'node:fs'
import {join} from 'node:path'
import {strict as assert} from 'node:assert'

const [, , folder, ...names] = process.argv
assert(names.length)
const input = new WebAssembly.Memory({initial:18})
const bytes = new Uint8Array(input.buffer)
const probes = names.map(name => {
  const module = new WebAssembly.Module(readFileSync(join(folder, name+'.test.wasm')))
  return new WebAssembly.Instance(module, {bench:{input}}).exports.probe
})
const lengths = Array.from({length:273}, (_,i)=>i)
for (const base of [512, 1024, 8064, 8192, 16128, 262144]) {
  for (const d of [-15, -1, 0, 1, 15, 16, 127, 128]) lengths.push(base+d)
}
const end = bytes.length
let checks = 0
for (const dense of [false, true]) {
  for (let i=0; i<end; i++) bytes[i] = dense || i%13===0 ? 255 : (i*71) % 253
  const snapshot = bytes.slice()
  for (const n of lengths) {
    // The final slice touches the memory boundary. Others vary alignment.
    for (let pad=0; pad<16; pad++) {
      const first = end-pad-n
      const args = [BigInt(first-19), BigInt(n+19), 19n, BigInt(n)]
      for (const key of [0, 254, 255]) {
        let expected = 0
        for (let i=first; i<first+n; i++) expected += bytes[i]===key
        for (let j=0; j<names.length; j++) {
          const count = probes[j](...args, BigInt(key))
          assert.equal(count, BigInt(expected), names[j]+' '+[n,pad,key])
          checks++
        }
      }
    }
  }
  assert.deepEqual(bytes, snapshot)
}
for (const probe of probes) {
  for (const length of [0n, 1n, 16n, 31n, 32n, 64n, 128n, 240n, 255n, 256n, 8064n]) {
    for (const bad of [-1n, 256n, 1n<<32n, 1n<<62n]) {
      assert.throws(()=>probe(80n, length, 0n, length, bad), WebAssembly.RuntimeError)
      assert.throws(()=>probe(80n, length+10n, bad, length, 0n), WebAssembly.RuntimeError)
      assert.throws(()=>probe(80n, length+10n, 11n, length, 0n), WebAssembly.RuntimeError)
      checks += 3
    }
    assert.throws(()=>probe(80n, length, 0n, (1n<<32n)+length, 0n), WebAssembly.RuntimeError)
    assert.throws(()=>probe(80n, length, 0n, -1n, 0n), WebAssembly.RuntimeError)
    checks += 2
  }
}
console.log(checks+' checked counts and traps')
