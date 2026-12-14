import { compileKern } from './kern.mjs'

// (module (memory 0) (memory 0)). Only batched tasks need two memories.
export function supportsKernTaskBatches() {
  return WebAssembly.validate(Uint8Array.of(0,97,115,109,1,0,0,0, 5,5,2,0,0,0,0))
}

function word(value) {
  if (Number.isSafeInteger(value)) return BigInt(value)
  if (typeof value === 'bigint' && BigInt.asIntN(64, value) === value) return value
  throw new RangeError('Expected a signed 64-bit BigInt or a safe integer')
}

function i32(value) {
  if (Number.isInteger(value) && value >= -2147483648 && value <= 2147483647) return value
  throw new RangeError('Expected a signed 32-bit integer Number')
}

// Bind once so the name lookup and signature check stay outside hot loops.
// Only pass trusted Kern libraries. JS function length gives arity, not types.
export async function loadKernLibrary(source) {
  const module = await compileKern(source)
  const instance = await WebAssembly.instantiate(module)
  const api = instance.exports
  if (api.memory && !(api.main && api.map) && !Object.keys(api).some(k => k.startsWith('map.'))) {
    throw new TypeError('Expected a Kern library')
  }

  const narrow = new Set()
  for (const bytes of WebAssembly.Module.customSections(module, 'kern.i32')) {
    const names = new TextDecoder('utf-8', {fatal:true}).decode(bytes)
    for (const name of names.split('\0')) if (name) narrow.add(name)
  }

  function lookup(name, arity, number) {
    if (typeof name !== 'string' || name.startsWith('map.') || name === 'map' || name === 'render' ||
        !Object.hasOwn(api, name) || typeof api[name] !== 'function') {
      throw new TypeError('Missing Kern function export')
    }
    const fn = api[name]
    if (arity !== fn.length) throw new TypeError('Unexpected Kern function arity')
    if (narrow.has(name) !== number) throw new TypeError('Unexpected Kern function width')
    return fn
  }
  function bind(name, arity) {
    const fn = lookup(name, arity, false)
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
  function bindI32(name, arity) {
    const fn = lookup(name, arity, true)
    if (arity === 1) return function (value) {
      if (arguments.length !== 1) throw new TypeError('Incorrect Kern argument count')
      return fn(i32(value))
    }
    return (...args) => {
      if (args.length !== arity) throw new TypeError('Incorrect Kern argument count')
      return fn(...args.map(i32))
    }
  }
  function batch(name, arity, Type) {
    lookup(name, arity, Type === Int32Array)
    const memory = api.memory
    const run = api[name === 'main' ? 'map' : 'map.' + name]
    if (!memory || typeof run !== 'function') throw new TypeError('Build with --batch to map rows')
    const stride = Math.max(1, arity) * Type.BYTES_PER_ELEMENT
    function prepareMap(count) {
      if (!Number.isSafeInteger(count) || count < 0 || count > Math.floor(32767 * 65536 / stride)) {
        throw new RangeError('Invalid Kern row count')
      }
      const extra = count * stride - memory.buffer.byteLength
      if (extra > 0) memory.grow(Math.ceil(extra / 65536))
      const buffer = memory.buffer
      const input = new Type(buffer, 0, arity * count)
      const output = new Type(buffer, 0, count)
      return {
        input,
        run() {
          if (memory.buffer !== buffer) throw new Error('Memory grew, call prepareMap again')
          run(count)
          return output
        },
      }
    }
    function map(rows, count = arity ? rows?.length / arity : 0) {
      if (!(rows instanceof Type) || !Number.isSafeInteger(count) || count < 0 ||
          rows.length !== arity * count) {
        throw new TypeError(`Expected complete ${Type.name} rows of width ${arity}`)
      }
      const prepared = prepareMap(count)
      prepared.input.set(rows)
      return prepared.run().slice()
    }
    return { map, prepareMap }
  }
  return {
    module, instance, bind, bindI32,
    bindMap: (name, arity) => batch(name, arity, BigInt64Array),
    bindMapI32: (name, arity) => batch(name, arity, Int32Array),
  }
}
