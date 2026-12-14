import { compileKern } from './kern.mjs'

function word(value) {
  if (Number.isSafeInteger(value)) return BigInt(value)
  if (typeof value === 'bigint' && BigInt.asIntN(64, value) === value) return value
  throw new RangeError('Expected a signed 64-bit BigInt or a safe integer')
}

// Bind once so the name lookup and signature check stay outside hot loops.
// Only pass trusted Kern libraries. JS function length gives arity, not types.
export async function loadKernLibrary(source) {
  const module = await compileKern(source)
  const instance = await WebAssembly.instantiate(module)
  const api = instance.exports
  if (api.memory && !(api.main && api.map)) throw new TypeError('Expected a Kern library')

  function bind(name, arity) {
    if (typeof name !== 'string' || name === 'map' || name === 'render' ||
        !Object.hasOwn(api, name) || typeof api[name] !== 'function') {
      throw new TypeError('Missing Kern function export')
    }
    const fn = api[name]
    if (arity !== fn.length) throw new TypeError('Unexpected Kern function arity')
    // A single event value needs neither a rest array nor a mapped copy.
    if (arity === 1) return function (value) {
      if (arguments.length !== 1) throw new TypeError('Incorrect Kern argument count')
      return fn(word(value))
    }
    return (...args) => {
      if (args.length !== arity) throw new TypeError('Incorrect Kern argument count')
      return fn(...args.map(word))
    }
  }
  return { module, instance, bind }
}
