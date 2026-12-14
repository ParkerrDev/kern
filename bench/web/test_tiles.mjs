// Cross every candidate copy threshold, including incomplete final copies.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'

const names = ['Prior','Clamp','Scalar','Double','2 KiB','8 KiB','32 KiB','128 KiB','Combined']
const engines = names.map(name => {
  const wasm = readFileSync(join('build/web-bench/tiles',name+'.wasm'))
  const api = new WebAssembly.Instance(new WebAssembly.Module(wasm)).exports
  api.memory.grow(23)
  return {name,api,words:new Uint32Array(api.memory.buffer)}
})
const scalar = engines[0].api.main
const expected = new Uint32Array(engines[0].words.length)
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
for (const w of [4,7,8,31,160]) {
  const heights = new Set([7,8,1023,1024,1025,Math.floor(expected.length/w)])
  for (const limit of [2048,8192,32768,131072]) {
    let span = 1
    while (span*w*4 < limit) span *= 2
    for (const offset of [-1,0,1]) heights.add(1023+3*span+offset)
  }
  for (const h of heights) {
    assert.ok(w*h <= expected.length)
    check(w,h,[57n,1019n,BigInt(h%1024)])
  }
  check(w,1025,[-1n<<63n,(1n<<63n)-1n,0n])
}
for (const {api,words} of engines) {
  for (const [w,h] of [[4,98305],[8,49153],[0xffffffff,0xffffffff]]) {
    words.fill(marker)
    assert.throws(()=>api.render(w,h,0n,0n,0n),WebAssembly.RuntimeError)
    assert.ok(words.every(v=>v===marker))
    traps++
  }
}
console.log({checked,frames,traps})
