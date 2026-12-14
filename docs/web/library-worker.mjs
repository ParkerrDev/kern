import { loadKernLibrary } from './library.mjs'
import { mapWorkerRows } from './kern.mjs'

const node = typeof self === 'undefined'
const port = node ? (await import('node:worker_threads')).parentPort : self
let library
const bindings = new Map()

async function initialize(module) {
  library = await loadKernLibrary(module)
  const api = library.instance.exports
  return Object.entries(api).filter(([,fn]) => typeof fn === 'function').map(([name,fn]) => {
    const map = name === 'main' ? 'map' : 'map.' + name
    return [name, { arity: fn.length, batch: !!api.memory && typeof api[map] === 'function' }]
  })
}

function invoke(action, name, number, args) {
  const key = action + ':' + name
  let fn = bindings.get(key)
  if (!fn) {
    const arity = library.instance.exports[name]?.length
    if (action === 'run') {
      fn = (number ? library.bindI32 : library.bind)(name, arity)
    } else if (action === 'map') {
      const batch = (number ? library.bindMapI32 : library.bindMap)(name, arity)
      fn = (rows, count) => mapWorkerRows(batch, arity, rows, count)
    } else {
      throw new TypeError('Unknown Kern library operation')
    }
    bindings.set(key, fn)
  }
  return fn(...args)
}

async function receive({ id, action, name, number, args }) {
  try {
    const result = action === 'load' ? await initialize(args[0]) : invoke(action, name, number, args)
    port.postMessage({ id, result }, ArrayBuffer.isView(result) ? [result.buffer] : [])
  } catch (error) {
    const kind = error instanceof WebAssembly.RuntimeError ? 'trap' :
      error instanceof RangeError ? 'range' : error instanceof TypeError ? 'type' : 'error'
    port.postMessage({ id, error: { kind, message: error.message } })
  }
}

if (node) port.on('message', receive)
else port.onmessage = event => receive(event.data)
