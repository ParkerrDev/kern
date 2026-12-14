// One signed 32-bit event and one result per call. Keep full-width
// calls with preloaded BigInts separate from the Number conversion cost.
async function measure({modules, library, rust, labels, rounds, count, reverse}) {
  const {loadKernLibrary} = await import(library)
  const bytes = key => Uint8Array.from(atob(modules[key]), ch => ch.charCodeAt(0))
  async function raw(key) {
    return (await WebAssembly.instantiate(bytes(key))).instance.exports
  }
  async function checked(key, method) {
    const bind = (await loadKernLibrary(bytes(key)))[method]
    return {push:bind('push',1), recent:bind('recent',1), reset:bind('reset',0)}
  }
  const apps = {}
  for (const name of Object.keys(modules)) {
    if (name === 'Identity' || name === 'Kern i64') continue
    const api = await raw(name)
    apps[name] = Object.fromEntries(Object.keys(rust).map(k=>[k,api[name === 'Rust' ? rust[k] : k]]))
  }
  const full = await raw('Kern i64')
  const sdk = await checked('Kern i64','bind')
  apps.BigInt = await raw('Kern i64')
  apps.Convert = {
    push:x=>Number(full.push(BigInt(x))), recent:i=>Number(full.recent(BigInt(i))), reset:()=>Number(full.reset())
  }
  apps['Convert SDK'] = {
    push:x=>Number(sdk.push(x)), recent:i=>Number(sdk.recent(i)), reset:()=>Number(sdk.reset())
  }
  apps['Kern SDK'] = await checked('Kern','bindI32')
  const identity = await raw('Identity')
  apps['Identity i32'] = {push:identity.id32}
  apps['Identity i64'] = {push:identity.id64}

  const ring = new Int32Array(64)
  let cursor = 0, total = 0
  apps.JavaScript = {
    push(x) {
      if (x < 0 || x > 65535) return -1
      total = total - ring[cursor] + x
      ring[cursor] = x
      cursor = (cursor + 1) % 64
      return total
    },
    recent(age) {
      if (age < 0 || age >= 64) return -1
      return ring[(cursor + 63 - age) % 64]
    },
    reset() {
      ring.fill(0)
      cursor = 0
      total = 0
      return 0
    },
  }
  // A shared indirect call can cost more than the work. Give each
  // implementation a separate call site with a stable callee as well.
  const {Kern:k, C:c, 'C++':cpp, Zig:z, AssemblyScript:a, Rust:r, JavaScript:js, BigInt:b} = apps
  apps['Fixed Kern'] = {...k, push:x=>k.push(x)}
  apps['Fixed C'] = {...c, push:x=>c.push(x)}
  apps['Fixed C++'] = {...cpp, push:x=>cpp.push(x)}
  apps['Fixed Zig'] = {...z, push:x=>z.push(x)}
  apps['Fixed AssemblyScript'] = {...a, push:x=>a.push(x)}
  apps['Fixed Rust'] = {...r, push:x=>r.push(x)}
  apps['Fixed JavaScript'] = {...js, push:x=>js.push(x)}
  apps['Fixed BigInt'] = {...b, push:x=>b.push(x)}
  apps['Fixed Identity i32'] = {push:x=>identity.id32(x)}
  apps['Fixed Identity i64'] = {push:x=>identity.id64(x)}
  const input = new Int32Array(count), output = new Int32Array(count)
  const expected = new Int32Array(count), history = []
  let seed = 0x154a7
  function random() {
    seed ^= seed<<13
    seed ^= seed>>>17
    seed ^= seed<<5
    return seed>>>0
  }
  const extremes = [-1,65536,-2147483648,2147483647,0,65535]
  for (let i=0;i<count;i++) {
    const x = i%97 < extremes.length ? extremes[i%97] : random()&65535
    input[i] = x
    if (x < 0 || x > 65535) {
      expected[i] = -1
      continue
    }
    history.push(x)
    if (history.length > 64) history.shift()
    expected[i] = history.reduce((sum,n)=>sum+n,0)
  }
  const words = BigInt64Array.from(input,BigInt), sums = BigInt64Array.from(expected,BigInt)
  const results = new BigInt64Array(count)
  function direct(push) {
    for (let i=0;i<count;i++) output[i] = push(input[i])
  }
  function wide(push) {
    for (let i=0;i<count;i++) results[i] = push(words[i])
  }
  seed = 0x431bb1
  const order = [], samples = Object.fromEntries(labels.map(key=>[key,[]]))
  for (let round=-3;round<rounds;round++) {
    const group = labels.slice()
    for (let k=group.length-1;k>0;k--) {
      const j = random()%(k+1)
      ;[group[k],group[j]] = [group[j],group[k]]
    }
    if (reverse) group.reverse()
    if (round>=0) order.push(group)
    for (const name of group) {
      const api = apps[name], big = name.endsWith('BigInt') || name.endsWith('Identity i64')
      const cast = big ? BigInt : Number
      const actual = big ? results : output
      const wanted = api.reset ? (big ? sums : expected) : (big ? words : input)
      actual.fill(cast(-2))
      if (api.reset && (api.reset() !== cast(0) || api.recent(cast(0)) !== cast(0) ||
          api.recent(cast(-1)) !== cast(-1) || api.recent(cast(64)) !== cast(-1))) throw Error(name+' reset')
      const start = performance.now()
      if (big) wide(api.push)
      else direct(api.push)
      const elapsed = performance.now()-start
      for (let i=0;i<count;i++) {
        if (actual[i] !== wanted[i]) throw Error(name+' event '+i)
      }
      if (api.recent) for (let i=0;i<64;i++) {
        if (api.recent(cast(i)) !== cast(history[63-i])) throw Error(name+' history')
      }
      if (round>=0) samples[name].push(elapsed)
    }
  }
  return {count, order, samples, verified:count*labels.length*(rounds+3)}
}

if (typeof process !== 'undefined') {
  measure(JSON.parse(require('node:fs').readFileSync(0,'utf8'))).then(r=>console.log(JSON.stringify(r)))
}
