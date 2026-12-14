// Reuse pure kernels and instantiate stream tasks per call. Structured
// cloning a compiled module avoids a second fetch. Transfer result buffers.
import { loadKern, loadKernStream } from './kern.mjs'

let kernel
self.onmessage = async ({ data: { id, action, args } }) => {
  try {
    let result
    if (action === 'load') {
      kernel = await loadKern(args[0])
      result = kernel.arity
    } else if (action === 'loadStream') {
      kernel = await loadKernStream(args[0])
    } else if (action === 'stream') {
      result = kernel.run(...args)
      self.postMessage({ id, result }, [result.output.buffer])
      return
    } else if (action === 'run') {
      result = kernel.run(...args)
    } else if (action === 'map') {
      result = kernel.map(...args)
    } else if (action === 'render') {
      result = kernel.render(...args).slice()
    } else {
      throw new TypeError('Unknown Kern worker operation')
    }
    self.postMessage({ id, result }, ArrayBuffer.isView(result) ? [result.buffer] : [])
  } catch (error) {
    self.postMessage({ id, error: error.message })
  }
}
