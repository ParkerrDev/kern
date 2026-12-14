// Reuse pure kernels and instantiate stream tasks per call. Structured
// cloning a compiled module avoids a second fetch. Transfer result buffers.
import { loadKern, loadKernStream } from './kern.mjs'

let kernel
const writers = new Map()
self.onmessage = async ({ data: { id, action, args } }) => {
  try {
    let result
    if (action === 'load') {
      kernel = await loadKern(args[0])
      result = kernel.arity
    } else if (action === 'loadStream') {
      kernel = await loadKernStream(args[0])
    } else if (action === 'begin') {
      writers.set(id, kernel.begin(args[0]))
      result = id
    } else if (action === 'write') {
      writers.get(args[1]).write(args[0])
    } else if (action === 'abort') {
      writers.delete(args[0])
    } else if (action === 'stream' || action === 'finish' || action === 'blob') {
      if (action === 'blob') {
        result = await kernel.runStream(...args)
      } else if (action === 'stream') {
        result = kernel.run(...args)
      } else {
        const writer = writers.get(args[0])
        writers.delete(args[0])
        result = writer.finish()
      }
      self.postMessage({ id, result }, [result.output.buffer])
      return
    } else if (action === 'run') {
      result = kernel.run(...args)
    } else if (action === 'map') {
      result = kernel.map(...args)
    } else if (action === 'mapTransferred') {
      const [rows] = args
      result = kernel.arity === 1 ? kernel.mapInto(rows, rows) : kernel.map(...args)
    } else if (action === 'render') {
      result = kernel.render(...args).slice()
    } else {
      throw new TypeError('Unknown Kern worker operation')
    }
    self.postMessage({ id, result }, ArrayBuffer.isView(result) ? [result.buffer] : [])
  } catch (error) {
    // A cloned Blob can be unreadable in a worker. The failed read
    // discarded its transaction before execution. Retry at the source.
    if (action === 'blob' && error instanceof DOMException && error.name === 'NotReadableError') {
      self.postMessage({ id, result: null })
    } else {
      self.postMessage({ id, error: error.message })
    }
  }
}
