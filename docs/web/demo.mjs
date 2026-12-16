import { loadMetalLang } from './metallang.mjs'

const canvas = document.querySelector('canvas')
const { width, height } = canvas
const hint = document.querySelector('#hint')
const output = document.querySelector('output')
const motion = matchMedia('(prefers-reduced-motion: reduce)')

async function start() {
  const context = canvas.getContext('2d', { alpha: false })
  const kernel = await loadMetalLang({
    scalar: new URL('ripples.wasm', import.meta.url),
    simd: new URL('ripples-simd.wasm', import.meta.url)
  })
  const frame = kernel.prepareRender(width, height)
  const image = new ImageData(frame.pixels, width, height)
  let x = 620, y = 205, pending = 0, elapsed = 0, frames = 0, last = 0
  hint.textContent = 'Move, tap or use the arrow keys to steer the wave.'

  function schedule() {
    if (!pending && !document.hidden) pending = requestAnimationFrame(draw)
  }
  function draw(now) {
    pending = 0
    const phase = motion.matches ? 0 : Math.floor(now / 42) % 1024
    const before = performance.now()
    frame.run(x, y, phase)
    elapsed += performance.now() - before
    frames++
    context.putImageData(image, 0, 0)
    if (!last || now - last >= 600 || motion.matches) {
      output.textContent = `${(elapsed / frames).toFixed(2)} ms compute`
      frames = elapsed = 0
      last = now
    }
    if (!motion.matches) schedule()
  }
  function move(a, b) {
    x = Math.min(width - 1, Math.max(0, Math.round(a)))
    y = Math.min(height - 1, Math.max(0, Math.round(b)))
    schedule()
  }
  function point(event) {
    const box = canvas.getBoundingClientRect()
    move((event.clientX - box.left) * width / box.width, (event.clientY - box.top) * height / box.height)
  }
  canvas.addEventListener('pointermove', point)
  canvas.addEventListener('pointerdown', point)
  canvas.addEventListener('keydown', event => {
    const delta = { ArrowLeft: [-16, 0], ArrowRight: [16, 0], ArrowUp: [0, -16], ArrowDown: [0, 16] }[event.key]
    if (delta) {
      event.preventDefault()
      move(x + delta[0], y + delta[1])
    }
  })
  document.addEventListener('visibilitychange', schedule)
  motion.addEventListener('change', schedule)
  schedule()
}

start().catch(error => {
  hint.textContent = `Could not load the demo. ${error.message}`
})
