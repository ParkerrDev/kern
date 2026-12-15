// Run after all three builders. Check each distinct kernel at an exact memory end.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'

const seen = new Set()
const kernels = []
for (const stage of ['probes','bias','compiled']) {
  const dir = 'build/web-bench/byte-weights/'+stage+'/'
  const {modules} = JSON.parse(readFileSync(dir+'builds.json'))
  for (const [name,meta] of Object.entries(modules)) {
    const fn = meta.maps.intensity.export
    if (fn!=='map.intensity' && !name.startsWith('C ')) continue
    const bytes = readFileSync(dir+name+'.wasm')
    assert.equal(createHash('sha256').update(bytes).digest('hex'),meta.sha256)
    if (seen.has(meta.sha256)) continue
    seen.add(meta.sha256)
    const {instance:{exports:api}} = await WebAssembly.instantiate(bytes)
    const base = fn==='map.intensity' ? 0 : 131072
    api.memory.grow((base+196608-api.memory.buffer.byteLength)/65536)
    const buffer = new Uint8Array(api.memory.buffer,base)
    kernels.push({name,buffer,run:n=>base ? api[fn](base,n) : api[fn](n)})
    let state = 17
    const input = buffer.map(()=>((state=(Math.imul(state,1664525)+1013904223)>>>0)>>>24))
    for (const n of [0,1,3,4,5,15,16,17,31,32,33,65536]) {
      buffer.set(input)
      const expected = input.slice()
      for (let i=0;i<n;i++) expected[i]=(77*input[3*i]+150*input[3*i+1]+29*input[3*i+2]+128)>>>8
      if (base) api[fn](base,n)
      else api[fn](n)
      assert.equal(Buffer.compare(expected,buffer),0,name+' rows '+n)
    }
  }
}
// Enumerate each byte triple exactly once, including all rounding boundaries.
// Every call consumes three entire pages and compacts to one page in place.
const source = new Uint8Array(3*65536)
const expected = new Uint8Array(source.length)
for (let r=0;r<256;r++) {
  for (let i=0;i<65536;i++) {
    source[i*3] = r
    source[i*3+1] = i>>>8
    source[i*3+2] = i&255
    expected[i] = Math.floor((77*r+150*(i>>>8)+29*(i&255)+128)/256)
  }
  expected.set(source.subarray(65536),65536)
  for (const {name,buffer,run} of kernels) {
    buffer.set(source)
    run(65536)
    assert.equal(Buffer.compare(expected,buffer),0,name+' red '+r)
  }
}
console.log('All 16777216 RGB values, tails and whole buffers passed for',seen.size,'modules')
