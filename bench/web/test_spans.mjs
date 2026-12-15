// Run from the repository root after building the span probes and comparison.
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'

const study = process.argv[2] ?? 'spans'
assert.ok(['spans','sums','bounds','vectors','placement','long-count','inline-blocks','reduction','vector-exits'].includes(study))
const root = join('build/web-bench',study)
const memory = new WebAssembly.Memory({initial:69, maximum:32767})
const data = new Uint8Array(memory.buffer,80,327600)
const out = new Uint32Array(memory.buffer,327680,16)
const seen = new Set()
let checks = 0

function query(batch,n,key) {
  out.fill(0xffffffff)
  batch(16,0,n,key)
  let count = 0
  for (let i=0;i<n;i++) count += data[i]===key
  for (let i=0;i<16;i++) {
    if (out[i]!==count) throw Error(`length ${n}, offset ${i}, key ${key}, got ${out[i]} expected ${count}`)
    if (i<15) count += (data[n+i]===key)-(data[i]===key)
    checks++
  }
}

function masks(batch) {
  // One match pattern per subset of the field, including the empty set.
  // Both zero and 255 can match padding if a lane mask is wrong.
  for (let n=0;n<16;n++) {
    for (const key of [0,255]) {
      data.fill(key,0,32)
      for (let bits=0;bits<1<<n;bits++) {
        for (let i=0;i<n;i++) data[i] = bits&(1<<i) ? key : 255-key
        query(batch,n,key)
      }
    }
  }
}

function boundaries(batch) {
  const lengths = [1023,1024,2047,4096,8063,8064,8065,8192,65536,327585]
  if (study==='vector-exits') {
    for (const size of [640,768,1024,2048]) {
      for (let d=-16;d<=16;d++) if (!lengths.includes(size+d)) lengths.push(size+d)
    }
  }
  if (study==='reduction' || study==='vector-exits') {
    for (const chunk of [3968,4032,4064,4096,7936,8064,8128,16128]) {
      for (let d=-1;d<=16;d++) if (!lengths.includes(chunk+d)) lengths.push(chunk+d)
    }
  }
  for (const key of [0,10,255]) {
    for (let i=0;i<data.length;i++) data[i]=(37*i+i%3)&255
    for (let n=0;n<=645;n++) query(batch,n,key)
    for (const n of lengths) query(batch,n,key)
    data.fill(key)
    for (const n of lengths) query(batch,n,key)
  }
}

function test(tag,folder,manifest) {
  for (const [name,{driver}] of Object.entries(manifest.modules)) {
    const raw = readFileSync(join(root,folder,name+'.driver.wasm'))
    assert.equal(raw.length,driver.bytes)
    assert.equal(createHash('sha256').update(raw).digest('hex'),driver.sha256)
    if (seen.has(driver.sha256)) continue
    seen.add(driver.sha256)
    const module = new WebAssembly.Module(raw)
    const {batch} = new WebAssembly.Instance(module,{bench:{input:memory}}).exports
    try {
      masks(batch)
      boundaries(batch)
    } catch (cause) {
      throw Error(tag+' '+name,{cause})
    }
  }
}

const probes = {
  spans:['groups','stores','edges','packed'],
  sums:['probes'],
  bounds:['probes','address'],
  vectors:['probes','pairs','split'],
  placement:['probes','guard'],
  'long-count':['probes','pairs','tail','exits'],
  'inline-blocks':['probes','tails','order'],
  reduction:['probes','steps','inline'],
  'vector-exits':['probes','bands','align','groups']
}[study]
for (const tag of [...probes,'compiled']) {
  const file = tag==='compiled' ? 'builds.json' : 'runs.json'
  test(tag,tag===probes[0] ? '' : tag,
    JSON.parse(readFileSync(join('bench/web/history',study,tag,file))))
}
console.log(checks,'queries checked across',seen.size,'distinct',study.replace(/s$/,''),'drivers')
