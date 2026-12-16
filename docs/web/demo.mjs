import { compileMetal, loadMetal, loadMetalLibrary, supportsMetalTaskBatches } from './metal.mjs'
import { loadHeader } from './header.mjs?v=57997b3c0613'

// The SDK replaces this table with local data URLs for the offline gallery.
const embedded = {}
function asset(name) {
  if (embedded[name]) return embedded[name]
  const url = new URL(name, import.meta.url)
  url.search = new URL(import.meta.url).search
  return url.href
}

const canvas = document.querySelector('#screen')
const { width, height } = canvas
const context = canvas.getContext('2d')
const viewport = canvas.parentElement
const glints = [...viewport.querySelectorAll('.flare')]
const hint = document.querySelector('#hint')
const output = document.querySelector('output')
const play = document.querySelector('#play')
const motion = matchMedia('(prefers-reduced-motion: reduce)')
const links = [...document.querySelectorAll('.examples a')]
const examples = {
  ripples:  [1240, 410, 'Move the second wave and watch the rings intersect.'],
  header:   [1240, 360, 'Tilt the 3D logo and move the light across its bevels.'],
  eclipse:  [1098, 350, 'Move the sun behind the moon.'],
  contours: [1024, 430, 'Drag a peak through the contour lines.'],
  prism:    [1168, 272, 'Bend the light and separate its colors.'],
  halftone: [950, 400, 'Move the center of the dot pattern.']
}

function surface(w, h) {
  const c = document.createElement('canvas')
  c.width = w
  c.height = h
  return c.getContext('2d')
}

async function header() {
  const w = 1760, h = 436
  const [setup, motion] = await Promise.all([
    loadHeader(loadMetalLibrary, supportsMetalTaskBatches(), name => asset('../effects/' + name)),
    loadMetalLibrary(asset('../effects/motion.wasm'))
  ])
  const { position, aim, sparkle } = motion.instance.exports
  const frame = setup(w, h)
  return (x, y, phase, live) => {
    const u = position(x - (width-w)/2, w)
    const v = position(y - (height-h)/2, h)
    const shine = aim(u, 0, 0)
    if (live) {
      viewport.style.setProperty('--glint', shine / 100 + '%')
      glints.forEach((star, i) => { star.style.opacity = sparkle(shine, [2380, 7650, 6700][i]) / 1000 })
    }
    return frame(shine, aim(v, 0, 1))
  }
}

// The original ripples.kn and its binaries remain the fixed benchmark inputs.
function shaderName(name) {
  return name === 'ripples' ? 'ripples-hd' : name
}

// Cache compiled shaders so inactive previews can release their pixel buffers.
const programs = new Map()
async function program(name) {
  if (name === 'header') {
    if (!programs.has(name)) programs.set(name, header())
    return programs.get(name)
  }
  if (!programs.has(name)) {
    const scalar = asset(shaderName(name) + '.wasm')
    const source = name === 'ripples' ? { scalar, simd: asset('ripples-hd-simd.wasm') } : scalar
    programs.set(name, compileMetal(source))
  }
  const kernel = await loadMetal(await programs.get(name))
  const frame = kernel.prepareRender(width, height)
  const image = new ImageData(frame.pixels, width, height)
  return (x, y, phase) => {
    frame.run(x, y, phase)
    return image
  }
}

// Reduce by exact powers of two before the browser scales to the layout.
// Skipping straight from 1920 pixels to a narrow phone can miss whole rings.
const full = surface(width, height)
const half = surface(width/2, height/2)
function present(ctx, image) {
  const w = ctx.canvas.width, h = ctx.canvas.height
  const target = w === width ? ctx : full
  if (image.width !== width) target.clearRect(0, 0, width, height)
  target.putImageData(image, (width - image.width)/2, (height - image.height)/2)
  if (target === ctx) return
  ctx.globalCompositeOperation = 'copy'
  if (w === width/2) ctx.drawImage(full.canvas, 0, 0, w, h)
  else {
    half.globalCompositeOperation = 'copy'
    half.drawImage(full.canvas, 0, 0, width/2, height/2)
    ctx.drawImage(half.canvas, 0, 0, w, h)
  }
}

async function previews() {
  const small = surface(width/4, height/4)
  for (const link of links) {
    const name = link.hash.slice(1)
    const [x, y] = examples[name]
    try {
      await new Promise(requestAnimationFrame)
      const preview = current === name && render ? render : await program(name)
      present(small, preview(x, y, 0))
      const thumb = new Image(small.canvas.width, small.canvas.height)
      thumb.alt = ''
      thumb.src = small.canvas.toDataURL()
      link.prepend(thumb)
    } catch {
      // A failed preview must not keep the other programs from running.
      programs.delete(name)
    }
  }
}

let current, render, pending, x, y, phase = 0, playing
let elapsed = 0, frames = 0, last = 0, previous = 0

function schedule() {
  if (render && !pending && !document.hidden) pending = requestAnimationFrame(draw)
}

function resize() {
  const pixels = canvas.getBoundingClientRect().width * devicePixelRatio
  const divisor = pixels <= width/4 ? 4 : pixels <= width/2 ? 2 : 1
  if (canvas.width !== width/divisor) {
    canvas.width = width/divisor
    canvas.height = height/divisor
    schedule()
  }
}

new ResizeObserver(resize).observe(canvas)
window.addEventListener('resize', resize)
resize()

function draw(now) {
  pending = 0
  if (!render || document.hidden) return
  if (playing && previous) {
    const rate = current === 'contours' || current === 'prism' ? 14 : 42
    phase = (phase + (now - previous)/rate) % 1024
  }
  previous = now
  const before = performance.now()
  const image = render(x, y, Math.floor(phase * 16), true)
  elapsed += performance.now() - before
  frames++
  present(context, image)
  if (!last || now - last >= 600 || !playing) {
    output.textContent = (elapsed / frames).toFixed(2) + ' ms compute'
    frames = elapsed = 0
    last = now
  }
  if (playing) schedule()
}

function playback(active) {
  previous = 0
  play.hidden = current === 'header'
  playing = active && !play.hidden
  play.toggleAttribute('data-playing', playing)
  play.setAttribute('aria-label', playing ? 'Pause animation' : 'Play animation')
  schedule()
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
  const delta = { ArrowLeft: [-32, 0], ArrowRight: [32, 0], ArrowUp: [0, -32], ArrowDown: [0, 32] }[event.key]
  if (delta) {
    event.preventDefault()
    move(x + delta[0], y + delta[1])
  }
})
play.addEventListener('click', () => playback(!playing))
document.addEventListener('visibilitychange', () => { previous = 0; schedule() })
motion.addEventListener('change', () => {
  if (motion.matches) phase = 0
  playback(!motion.matches)
})

const source = document.querySelector('#source')
const downloads = document.querySelector('#downloads')
const buttons = [...document.querySelectorAll('[data-code]')]
const copy = document.querySelector('#copy')
let language = 'metal', metalCode, resetCopy

function download(path) {
  const file = path.split('/').pop()
  const link = document.createElement('a')
  link.href = asset(path)
  link.download = file
  link.textContent = file + ' ↓'
  downloads.append(link)
}

function jsExample(name) {
  if (name === 'header') return `import { loadMetalLibrary, supportsMetalTaskBatches } from './metal.mjs'
import { loadHeader } from './header.mjs'

const canvas = document.querySelector('canvas')
const width = canvas.width = 1760
const height = canvas.height = 436
canvas.style.maxWidth = '100%'
const context = canvas.getContext('2d')
const setup = await loadHeader(loadMetalLibrary, supportsMetalTaskBatches(), name => './' + name)
const frame = setup(width, height)
function draw(x, y) {
  context.putImageData(frame(x, y), 0, 0)
}
draw(6650, 4468)
canvas.onpointermove = event => draw(
  Math.round(10000 * event.offsetX / canvas.clientWidth),
  Math.round(10000 * event.offsetY / canvas.clientHeight)
)`
  const [x, y] = examples[name]
  const url = name === 'ripples' ? "{ scalar: './ripples-hd.wasm', simd: './ripples-hd-simd.wasm' }" : "'./" + name + ".wasm'"
  return `import { loadMetal } from './metal.mjs'

const canvas = document.querySelector('canvas')
const width = canvas.width = ${width}
const height = canvas.height = ${height}
canvas.style.maxWidth = '100%'
const context = canvas.getContext('2d')
const kernel = await loadMetal(${url})
const frame = kernel.prepareRender(width, height)
const image = new ImageData(frame.pixels, width, height)
frame.run(${x}, ${y}, 0)
context.putImageData(image, 0, 0)`
}

function showCode() {
  const metal = language === 'metal'
  for (const button of buttons) button.setAttribute('aria-pressed', button.dataset.code === language)
  copy.textContent = 'Copy code'
  copy.disabled = metal && !metalCode
  source.replaceChildren()
  const text = metal ? metalCode || 'Loading source…' : jsExample(current)
  const tokens = text.split(/(#[^\n]*|\/\/[^\n]*|\b(?:fn|let|var|if|else|ens|task|proc|while|return|const|await|import|from|new)\b)/)
  tokens.forEach((token, i) => {
    if (i % 2 === 0) return source.append(token)
    const span = document.createElement(/^(#|\/\/)/.test(token) ? 'span' : 'em')
    span.textContent = token
    source.append(span)
  })
  source.parentElement.scrollTo(0, 0)
  document.querySelector('#instructions').textContent = metal
    ? 'Move the pointer, tap or use the arrow keys on the canvas.'
    : 'Serve the extracted Web SDK over HTTP. Run this module beside metal.mjs on a page with a canvas.'
}

async function exampleCode(name) {
  const path = name === 'header' ? '../effects/header.metl' : shaderName(name) + '.metl'
  downloads.replaceChildren()
  download(path)
  if (name === 'header') {
    download('../effects/header.wasm')
    download('../effects/header-scalar.wasm')
    download('header.mjs')
    download('../effects/motion.metl')
    download('../effects/motion.wasm')
  } else {
    download(shaderName(name) + '.wasm')
    if (name === 'ripples') download('ripples-hd-simd.wasm')
  }
  metalCode = ''
  showCode()
  try {
    const response = await fetch(asset(path))
    if (!response.ok) throw Error()
    const text = await response.text()
    if (name === current) metalCode = text
  } catch {
    if (name === current) metalCode = 'Could not load the source. Try the download above.'
  }
  if (name === current && language === 'metal') showCode()
}

for (const button of buttons) button.addEventListener('click', () => {
  language = button.dataset.code
  showCode()
})
copy.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(source.textContent)
    copy.textContent = 'Copied'
  } catch {
    window.getSelection().selectAllChildren(source)
    copy.textContent = 'Selected'
  }
  clearTimeout(resetCopy)
  resetCopy = setTimeout(() => { copy.textContent = 'Copy code' }, 1800)
})

async function select() {
  const link = links.find(item => item.hash === location.hash) || links[0]
  const name = link.hash.slice(1)
  current = name
  play.hidden = true
  viewport.classList.toggle('chrome', name === 'header')
  render = null
  for (const item of links) {
    if (item === link) item.setAttribute('aria-current', 'true')
    else item.removeAttribute('aria-current')
  }
  hint.textContent = 'Loading WebAssembly…'
  output.textContent = ''
  context.clearRect(0, 0, canvas.width, canvas.height)
  exampleCode(name)
  try {
    const next = await program(name)
    if (name !== current) return
    render = next
    const [initialX, initialY, help] = examples[name]
    x = initialX
    y = initialY
    hint.textContent = help
    canvas.setAttribute('aria-label', link.textContent + '. Move the pointer, tap or use arrow keys.')
    phase = last = frames = elapsed = 0
    playback(!motion.matches)
  } catch (error) {
    if (name !== current) return
    programs.delete(name)
    play.hidden = true
    hint.textContent = 'Could not load the example. ' + error.message
  }
}
window.addEventListener('hashchange', select)
select().then(previews)
