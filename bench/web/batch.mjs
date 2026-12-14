// Compare Kern map variants with the same input layout, odd tail and capacity.
// Input restoration and result validation are outside the timed interval.
import { execFileSync } from 'node:child_process'
import { readFileSync, mkdirSync } from 'node:fs'
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { loadKern } from '../../docs/web/kern.mjs'

const rows = 524289, rounds = 31
const dir = 'build/web-bench'
mkdirSync(dir, {recursive:true})
const report = { runtime: process.version, rows, rounds, tasks:{} }
for (const path of ['bench/clamp.kn','bench/median.kn','bench/between.kn','examples/mask.kn']) {
  const name = path.split('/').at(-1).slice(0,-3)
  const variants = report.tasks[name] = {}
  const code = {}
  for (const variant of ['scalar','simd']) {
    const target = `${dir}/${name}.${variant}.wasm`
    execFileSync('./kern', ['build',path,'--target','wasm32','--batch',
                 ...(variant === 'simd' ? ['--simd'] : []), '-o',target])
    const bytes = readFileSync(target)
    const kernel = await loadKern(bytes)
    const { memory, map } = kernel.instance.exports
    const words = rows * kernel.arity
    memory.grow(Math.ceil(words / 8192) - 1)
    code[variant] = { map, view:new BigInt64Array(memory.buffer,0,words) }
    variants[variant] = { bytes:bytes.length, sha256:createHash('sha256').update(bytes).digest('hex'), ms:[] }
  }
  const input = BigInt64Array.from({length:code.scalar.view.length}, (_,i) =>
    i%2 ? BigInt(i%301-100) : BigInt(i+1)*6364136223846793005n)
  for (let block=-6; block<rounds; block++) {
    for (const variant of block%2 ? ['scalar','simd'] : ['simd','scalar']) {
      const { map, view } = code[variant]
      view.set(input)
      const t = performance.now()
      map(rows)
      const ms = performance.now()-t
      if (block >= 0) variants[variant].ms.push(ms)
    }
    assert.deepEqual(code.scalar.view.subarray(0,rows), code.simd.view.subarray(0,rows))
  }
}
console.log(JSON.stringify(report))
