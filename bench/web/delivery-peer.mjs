// The worker endpoint and client are the SDK's. Adapt only the five peers'
// single-memory batch(base,count) signature and Rust's exported names.
export async function loadKernLibrary(module) {
  const {exports} = new WebAssembly.Instance(module)
  function method(name) {
    const keys = Object.keys(exports).filter(k=>k === name || k.endsWith('_7rolling'+name.length+name))
    if (keys.length !== 1) throw Error('Expected one '+name)
    return exports[keys[0]]
  }
  const memory = exports.memory, run = method('batch')
  const base = memory.grow(4194304*8/65536)*65536
  const api = {memory, reset:method('reset'), recent:method('recent'), push:method('push'), 'map.push':run}
  function prepareMap(count) {
    if (!Number.isSafeInteger(count) || count<0 || count>4194304) throw RangeError('Invalid extent')
    const input = new BigInt64Array(memory.buffer,base,count)
    return {input, run() {
      if (run(base,count) !== 0) throw Error('Rejected valid extent')
      return input
    }}
  }
  return {
    instance:{exports:api}, bind:name=>api[name],
    bindMap(name,arity) {
      if (name !== 'push' || arity !== 1) throw TypeError('Expected unary push')
      return {prepareMap}
    },
  }
}
