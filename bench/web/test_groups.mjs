// Compare each cache loop to scalar calls, including the last row in place.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'

const scratch = 'build/web-bench/groups'
const names = ['Prior','Swap','Exact','Three','Four','Six','Eight']
const engines = []
for (const mode of ['portable','relaxed']) {
  for (const variant of names) {
    const name = variant+' '+mode
    const wasm = readFileSync(join(scratch,name+'.wasm'))
    const api = new WebAssembly.Instance(new WebAssembly.Module(wasm)).exports
    engines.push({name,api,words:new Uint32Array(api.memory.buffer)})
  }
}
const scalar = engines[0].api.main
const expected = new Uint32Array(16384)
const marker = 0xbac0a3f1
let checked = 0, frames = 0, traps = 0
function check(w,h,args) {
  expected.fill(marker)
  for (let y=0; y<h; y++)
    for (let x=0; x<w; x++)
      expected[y*w+x] = Number(scalar(BigInt(x),BigInt(y),...args))
  for (const {name,api,words} of engines) {
    words.fill(marker)
    api.render(w,h,...args)
    assert.deepEqual(words,expected,name+' '+w+' × '+h+' '+args)
    checked += w*h
    frames++
  }
}
for (let w=0; w<=132; w++)
  for (const h of [0,1,7,8,9,13])
    check(w,h,[BigInt(w),BigInt(137*h),BigInt(251*w)])
for (const w of [4,11,17,32,99,1023,1024,1025,1027,2048]) {
  check(w,8,[-1n<<63n,(1n<<63n)-1n,0n])
  check(w,Math.floor(16384/w),[377n,211n,103n])
}
for (const {api,words} of engines) {
  for (const [w,h] of [[2049,8],[4,4097],[0xffffffff,0xffffffff]]) {
    words.fill(marker)
    assert.throws(()=>api.render(w,h,0n,0n,0n),WebAssembly.RuntimeError)
    assert.ok(words.every(v=>v===marker))
    traps++
  }
}
console.log({checked,frames,traps})
