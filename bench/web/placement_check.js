// Check the original exported modules in each engine, without the timing adapter.
async function measure({inputs}) {
  const totals = {}
  for (const {name,cap,mask,bytes} of inputs) {
    const module = await WebAssembly.compile(Uint8Array.from(atob(bytes), c=>c.charCodeAt(0)))
    const fresh = ()=>new WebAssembly.Instance(module).exports.scan
    const scan = fresh()
    let valid=0, faults=0
    function trap(pos,width,key) {
      const bad = fresh()
      try { bad(pos,width,key) } catch (e) {
        if (!(e instanceof WebAssembly.RuntimeError)) throw e
        faults++
        return
      }
      throw Error(name+" missed a trap at "+[pos,width,key])
    }
    const limit = BigInt(cap)
    for (const width of [...Array.from({length:258},(_,i)=>BigInt(i)),
                         -1n,-(1n<<63n),1n<<32n,(1n<<32n)+17n,(1n<<63n)-1n]) {
      const n = BigInt.asUintN(64,mask===null ? width : width & BigInt(mask))
      if (n<=limit) {
        const last = limit-n
        // The buffer is zero initialized, including every byte of the last vector.
        if (scan(last,width,0n)!==n || scan(0n,width,255n)!==0n)
          throw Error(name+" wrong result at "+width)
        valid+=2
      } else trap(0n,width,0n)
    }
    for (const width of [0n,1n,15n,16n,17n,31n,64n,112n,127n,128n]) {
      const n = mask===null ? width : width & BigInt(mask)
      if (n>limit) continue
      trap(limit-n+1n,width,0n)
      trap(-1n,width,0n)
      trap(0n,width,256n)
      trap(0n,width,-1n)
    }
    totals[name]={valid,faults}
  }
  return {totals}
}

if (typeof process!=='undefined') {
  const data = JSON.parse(require('node:fs').readFileSync(0,'utf8'))
  measure(data).then(result=>process.stdout.write(JSON.stringify(result)))
}
