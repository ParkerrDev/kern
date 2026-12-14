// Run alone, outside the timed study, with JavaScriptCore disassembly enabled.
async function measure({driver, occupied}) {
  const allocate = () => new WebAssembly.Memory({initial:18})
  const held = Array.from({length:occupied},allocate)
  const input = allocate()
  const module = new WebAssembly.Module(Uint8Array.from(atob(driver),c => c.charCodeAt(0)))
  const {memory,count} = new WebAssembly.Instance(module,{bench:{input}}).exports
  if (memory !== input) throw Error('Unexpected input')
  new Uint8Array(input.buffer).fill(42)
  for (let i=0; i<15000; i++) {
    const match = i & 1
    if (count(i & 15,32768,42+match) !== (match ? 0 : 32768)) throw Error('Incorrect count')
  }
  if (held.some(m => m.buffer.byteLength !== 18*65536)) throw Error('Prior allocation changed')
  return {checks:15000}
}
