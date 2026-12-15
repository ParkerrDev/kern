// Exercise the public exports directly. Each field starts and ends
// next to a matching byte outside the requested range.
async function measure({inputs,cap,more}) {
  const totals = {}
  for (const {name,bytes,mixed} of inputs) {
    const raw = Uint8Array.from(atob(bytes), c=>c.charCodeAt(0))
    const module = await WebAssembly.compile(raw)
    const fresh = ()=>new WebAssembly.Instance(module).exports
    const api = fresh()
    const set = (pos,key)=>api.mark(BigInt(pos),key)
    const calls = mixed ? ['scan','plain'] : ['scan']
    let checked=0, faults=0
    for (const method of calls) {
      const scan = api[method]
      function test(n,all) {
        const start=1+n%16, end=start+n
        const first=BigInt(start), size=BigInt(n)
        set(start-1,255n)
        set(end,255n)
        function expect(key,want) {
          if (scan(first,size,key)!==want)
            throw Error(name+" "+method+" wrong count at "+[start,n,key])
          checked++
        }
        expect(255n,0n)
        expect(0n,size)
        for (let i=0;i<n;i++) {
          if (!all && i>=16 && i<n-128 && i%128!==0) continue
          set(start+i,255n)
          expect(255n,1n)
          set(start+i,0n)
        }
        set(start-1,0n)
        set(end,0n)
      }
      for (let n=0;n<=513;n++) test(n,true)
      for (const n of more) test(n,false)
      if (scan(0n,BigInt(cap),0n)!==BigInt(cap)) throw Error(name+" full slice")
      checked++
      for (const args of [[0n,-1n,0n],[-1n,128n,0n],[0n,128n,256n],[0n,384n,-1n],
                          [BigInt(cap-127),128n,0n],[0n,(1n<<32n)+128n,0n],[0n,1n<<62n,0n]]) {
        const bad=fresh()[method]
        try { bad(...args) } catch (e) {
          if (!(e instanceof WebAssembly.RuntimeError)) throw e
          faults++
          continue
        }
        throw Error(name+" "+method+" missed a trap at "+args)
      }
    }
    totals[name]={checked,faults}
  }
  return {totals}
}

if (typeof process!=='undefined') {
  const data = JSON.parse(require('node:fs').readFileSync(0,'utf8'))
  measure(data).then(result=>process.stdout.write(JSON.stringify(result)))
}
