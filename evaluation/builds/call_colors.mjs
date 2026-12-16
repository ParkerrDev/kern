import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'

const edge = [-(1n<<63n),-1n,0n,1n,127n,128n,254n,255n,256n,(1n<<63n)-1n]
function clamp(x) {
  return x < 0n ? 0n : x > 255n ? 255n : x
}
for (const file of process.argv.slice(2)) {
  const {instance} = await WebAssembly.instantiate(readFileSync(file))
  const {rgba, luma, mix} = instance.exports
  for (const x of edge) for (const y of edge) for (const z of edge) {
    const [r,g,b] = [x,y,z].map(clamp)
    assert.equal(rgba(x,y,z,x), r + (g<<8n) + (b<<16n) + (r<<24n))
    assert.equal(luma(x,y,z), (77n*r+150n*g+29n*b+128n)/256n)
    assert.equal(mix(x,y,z), (r*(255n-b)+g*b+127n)/255n)
  }
}
