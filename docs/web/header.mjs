// Metal builds the mesh and writes RGBA pixels. The browser owns the canvas.
// Each module has one depth buffer, so resizing replaces the active frame.
export async function loadHeader(loadLibrary, batches, asset) {
  const model = await loadLibrary(asset(batches ? 'header.wasm' : 'header-scalar.wasm'))
  const project = model.bindI32('sampleAt', 6)
  const pixel = model.instance.exports.pixel
  const map = batches && model.bindMapI32('pixel', 1)
  return (width, height) => {
    if (!Number.isInteger(width) || !Number.isInteger(height) ||
        width < 1 || width > 1760 || height < 1 || height > 436) {
      throw new RangeError('Header dimensions exceed the depth buffer')
    }
    const count = width * height
    const block = map && map.prepareMap(count)
    const scalar = block ? null : new Int32Array(count)
    if (block) for (let i = 0; i < count; i++) block.input[i] = i
    let image
    return (x, y, dx = 0, dy = 0) => {
      if (!project(width, height, x, y, dx, dy)) throw new RangeError('Invalid light position or sample offset')
      if (scalar) for (let i = 0; i < count; i++) scalar[i] = pixel(i)
      const out = scalar || block.run()
      return image ??= new ImageData(
        new Uint8ClampedArray(out.buffer, out.byteOffset, out.byteLength), width, height)
    }
  }
}
