// Exactly one module and first pixel per fresh Node process.
// File I/O and Node startup finish before we start the clock.
const fs = require('node:fs')
const bytes = fs.readFileSync(process.argv[2])
const name = process.argv[3]
const tick = process.hrtime.bigint
const start = tick()
const compiled = new WebAssembly.Module(bytes)
const loaded = tick()
const instance = new WebAssembly.Instance(compiled)
const ready = tick()
const value = instance.exports[name](620n, 205n, 620n, 205n, 1n)
const done = tick()

// The wave phases at this point are 1 and 8 modulo 32, giving a glow of 6.
if (value !== 4278979851n + 6n * 859671n) throw new Error('Unexpected first pixel')
const memories = Object.values(instance.exports).filter(e => e instanceof WebAssembly.Memory)
console.log(JSON.stringify({
  module_ns: Number(loaded - start),
  instance_ns: Number(ready - loaded),
  call_ns: Number(done - ready),
  total_ns: Number(done - start),
  exported_memory_bytes: memories.reduce((size, m) => size + m.buffer.byteLength, 0),
}))
