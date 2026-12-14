// Node diagnostic for the one copied batch that got slower. Each
// process uses only the two Kern modules, with two instances per build.
const {files, count, labels, rounds, reverse} = JSON.parse(require('node:fs').readFileSync(0,'utf8'))
const programs = files.map(b=>new WebAssembly.Module(Buffer.from(b,'base64')))
const cases = {}
let seed = 0x154a7
function random() {
  seed ^= seed<<13
  seed ^= seed>>>17
  seed ^= seed<<5
  return seed>>>0
}
const input = new BigInt64Array(count), expected = new BigInt64Array(count)
const edges = [-1n,65536n,-(1n<<63n),(1n<<63n)-1n,0n,65535n]
const history = []
for (let i=0;i<count;i++) {
  const value = edges[i%97] ?? BigInt(random()&65535)
  input[i] = value
  if (value < 0 || value > 65535) {
    expected[i] = -1n
    continue
  }
  history.push(Number(value))
  if (history.length>64) history.shift()
  expected[i] = BigInt(history.reduce((a,b)=>a+b,0))
}
for (const name of reverse ? labels.slice().reverse() : labels) {
  const api = new WebAssembly.Instance(programs[labels.indexOf(name)%2]).exports
  api.memory.grow(input.byteLength/65536-1)
  cases[name] = {api,rows:new BigInt64Array(api.memory.buffer)}
}
const want = new Int32Array(expected.buffer)
const samples = Object.fromEntries(labels.map(k=>[k,[]])), order = []
seed = 0x431bb1
for (let round=-3;round<rounds;round++) {
  const group = labels.slice()
  for (let k=group.length-1;k>0;k--) {
    const j = random()%(k+1)
    ;[group[k],group[j]] = [group[j],group[k]]
  }
  if (reverse) group.reverse()
  if (round>=0) order.push(group)
  for (const name of group) {
    const {api,rows} = cases[name]
    if (api.reset() !== 0n || api.recent(0n) !== 0n) throw Error(name+' reset')
    const a = performance.now()
    rows.set(input)
    const b = performance.now()
    api['map.push'](count)
    const c = performance.now()
    const output = rows.slice()
    const d = performance.now()
    const got = new Int32Array(output.buffer)
    if (got.length !== want.length || rows.buffer === output.buffer) throw Error(name+' output')
    for (let i=0;i<want.length;i++) {
      if (got[i] !== want[i]) throw Error(name+' mismatch '+i)
    }
    for (let age=0;age<64;age++) {
      if (api.recent(BigInt(age)) !== BigInt(history[63-age])) throw Error(name+' history '+age)
    }
    if (round>=0) samples[name].push([b-a,c-b,d-c,d-a])
  }
}
console.log(JSON.stringify({count,samples,order,verified:count*labels.length*(rounds+3)}))
