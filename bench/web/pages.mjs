// Node process counters include concurrent runtime work such as collection.
import {readFileSync} from 'node:fs'
import {fixture, schedule} from './readings.mjs'

const {files,labels,rounds,count,reverse} = JSON.parse(readFileSync(0,'utf8'))
const {input,verify,history} = fixture(count)
const modules = files.map(data=>new WebAssembly.Module(Buffer.from(data,'base64')))
const cases = {}
for (const key of reverse ? labels.slice().reverse() : labels) {
  const api = new WebAssembly.Instance(modules[labels.indexOf(key)%modules.length]).exports
  const pages = input.byteLength/65536
  const base = api.batch ? api.memory.grow(pages)*65536 : 0
  if (!api.batch) api.memory.grow(pages-1)
  const rows = new BigInt64Array(api.memory.buffer,base,count)
  const run = api.batch ? () => {
    if (api.batch(base,count) !== 0) throw Error('Rejected peer extent')
  } : () => api['map.push'](count)
  cases[key] = {api,rows,run}
}
const samples = Object.fromEntries(labels.map(k=>[k,[]]))
const groups = schedule(labels,rounds,reverse)
const faults = () => process.resourceUsage().minorPageFault
for (const [round,group] of groups.entries()) {
  for (const key of group) {
    const {api,rows,run} = cases[key]
    if (api.reset() !== 0n || api.recent(0n) !== 0n) throw Error(key+' reset')
    const p = faults(), a = performance.now()
    rows.set(input)
    const b = performance.now()
    run()
    const c = performance.now(), q = faults()
    const output = rows.slice()
    const d = performance.now(), r = faults()
    if (output.buffer === rows.buffer) throw Error(key+' result alias')
    verify(output)
    for (let age=0;age<64;age++) {
      if (api.recent(BigInt(age)) !== history[age]) throw Error(key+' history '+age)
    }
    if (round>=3) samples[key].push([b-a,c-b,d-c,d-a,q-p,r-q])
  }
}
console.log(JSON.stringify({count,samples,order:groups.slice(3),verified:count*labels.length*groups.length}))
