import {fixture,schedule} from './readings.mjs'
import {createKernLibraryWorker as kern} from './sdk/library.mjs'
import {createKernLibraryWorker as peer} from './peer/library.mjs'

export async function measure({files,names,count,rounds,reverse,labels}) {
  const {input,verify,history} = fixture(count)
  const modules = await Promise.all(files.map(s=>WebAssembly.compile(Uint8Array.from(atob(s),c=>c.charCodeAt(0)))))
  const groups = schedule(labels,rounds,reverse)
  const samples = Object.fromEntries(labels.map(k=>[k,[]]))
  const cases = {}, jobs = []
  try {
    for (const name of reverse ? names.slice().reverse() : names) {
      const load = name.endsWith(' loop') ? peer : kern
      const job = await load(modules[names.indexOf(name)])
      jobs.push(job)
      const push = job.bindMap('push',1)
      const shared = {reset:job.bind('reset',0),recent:job.bind('recent',1)}
      cases['copy '+name] = {...shared,call:push.map}
      cases['move '+name] = {...shared,call:push.mapTransferred,buffer:new BigInt64Array(count)}
    }
    for (const [round,group] of groups.entries()) {
      for (const name of group) {
        const task = cases[name]
        if (await task.reset() !== 0n || await task.recent(0) !== 0n) throw Error(name+' reset')
        // Move gives up the input. Model a producer filling the returned
        // buffer before the call. Copy starts with an immutable fixture.
        const rows = task.buffer || input
        if (task.buffer) rows.set(input)
        const start = performance.now()
        const output = await task.call(rows)
        const elapsed = performance.now()-start
        if (task.buffer) {
          if (rows.byteLength !== 0) throw Error(name+' input still attached')
          task.buffer = output
        }
        verify(output)
        const state = await Promise.all(history.map((_,age)=>task.recent(age)))
        if (!state.every((x,i)=>x===history[i])) throw Error(name+' history')
        if (round>=3) samples[name].push(elapsed)
      }
    }
    return {count,samples,order:groups.slice(3),verified:count*labels.length*groups.length}
  } finally {
    for (const job of jobs) job.close()
  }
}

if (typeof process !== 'undefined') {
  const {readFileSync} = await import('node:fs')
  console.log(JSON.stringify(await measure(JSON.parse(readFileSync(0,'utf8')))))
}
