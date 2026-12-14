// One instance per worker. Structured cloning a compiled module avoids a
// second fetch. Reply buffers belong to the caller after postMessage.
import { loadKern } from './kern.mjs'

let kernel
self.onmessage = async ({ data: { id, action, args } }) => {
  try {
    let result
    if (action === 'load') {
      kernel = await loadKern(args[0])
      result = kernel.arity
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
