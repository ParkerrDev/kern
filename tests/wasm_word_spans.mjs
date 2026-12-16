// Exercise full-width operands, persistent state and fault publication.
import assert from 'node:assert/strict'
import {spawnSync, execFileSync} from 'node:child_process'
import {mkdtempSync, readFileSync, rmSync, writeFileSync} from 'node:fs'
import {loadKernChunks} from '../docs/web/chunks.mjs'

const dir = mkdtempSync('build/word-spans-')
const src = dir + '/scan.kn', binary = dir + '/scan.wasm'
const flags = ['build',src,'--io','--stream','--target','wasm32','--chunks','-o',binary]
const source = `task {
  buf input[65792];
  buf out[88];
  words spans[11];
  proc chunk(n) {
    if n!=len(input) { return 1; }
    var i=0;
    while i<11 { spans[i]=-1; i+=1; }
    let count=wordspans(input,bitcast_i64(load64(input,0)),
                        bitcast_i64(load64(input,8)),spans,bitcast_i64(load64(input,16)));
    store64(out,0,bitcast_u64(count));
    i=0;
    while i<10 {
      store64(out,8+8*i,bitcast_u64(spans[i]));
      i+=1;
    }
    if spans[10]!=-1 { return 3; }
    write(1,out,0,88);
    return 0;
  }
  proc main(){return 0;}
}`

async function suite(simd) {
  const args = simd ? [...flags,'--simd'] : flags
  writeFileSync(src,source)
  execFileSync('./kern',args)
  const bytes = readFileSync(binary)
  if (process.env.KERN_WABT || process.env.METALLANG_WABT || process.env.SLOP_WABT) {
    execFileSync('wasm-validate',[binary])
    const wat = execFileSync('wasm2wat',[binary],{encoding:'utf8'})
    assert.equal(wat.includes('i8x16.bitmask'),simd)
    assert.equal(wat.includes('i32.ctz'),simd)
  }
  const task = await loadKernChunks(bytes)
  const data = Buffer.alloc(65792)
  const open = () => task.open({chunkSize:data.length,outputLimit:88})
  const session = open()
  let count = 0
  function set(start,n,limit) {
    for (const [i,v] of [start,n,limit].entries()) data.writeBigInt64LE(BigInt(v),8*i)
  }
  function check(start,n,limit) {
    set(start,n,limit)
    const expected = Buffer.alloc(88,255)
    let words = 0
    for (const match of data.toString('latin1',start,start+n).matchAll(/[^ \t]+/g)) {
      if (words === limit) break
      const p = start + match.index
      expected.writeBigInt64LE(BigInt(p),8+16*words)
      expected.writeBigInt64LE(BigInt(p+match[0].length),16+16*words)
      words++
    }
    expected.writeBigInt64LE(BigInt(words))
    const result = session.push(data)
    assert.equal(result.status,0)
    assert.deepEqual(Buffer.from(result.output),expected)
    count++
  }
  for (const n of [0,1,15,16,17,31,32,33,63,64,65,255,65536,65768]) {
    const start = data.length-n
    data.fill(255,24)
    check(start,n,5)
    data.fill(9,24)
    check(start,n,5)
    for (let j=1;j<=20 && j<=n;j+=2) data[data.length-j]=j
    for (let limit=0;limit<=5;limit++) check(start,n,limit)
  }
  assert.equal(session.finish().status,0)
  for (const values of [[-1,0,0],[65793,0,0],[65792,1,0],[0,-1,0],[0,65793,1],
                         [0,0,-1],[0,0,6],[0,0,2n**63n-1n],[2**32,1,1],[0,2**32,1],
                         [0,0,2**32+1],[0,0,-(2n**63n)]]) {
    const fresh = open()
    set(...values)
    assert.deepEqual(fresh.push(data),{status:2,fault:true,output:new Uint8Array()})
    assert.throws(()=>fresh.finish(),/closed/)
  }
  for (const [decl,body,code] of [
    ['buf spans[11];','return wordspans(input,0,n,spans,1);','E12'],
    ['words spans:u64[11];','return wordspans(input,0,n,spans,1);','E12'],
    ['words spans[11];','borrow alias=spans {return wordspans(input,0,n,alias,1);} return 0;','E97'],
  ]) {
    writeFileSync(src,`task { buf input[32]; ${decl} proc chunk(n){${body}} proc main(){return 0;} }`)
    const result = spawnSync('./kern',['--json',...args])
    assert.equal(result.status,1)
    assert.equal(JSON.parse(result.stderr).code,code)
    assert.deepEqual(readFileSync(binary),bytes)
  }
  console.log(simd ? 'SIMD' : 'scalar',count,'chunk checks and 12 rejected ranges')
}

// Exported procedures share storage. A write through wordspans must
// invalidate any earlier small bound on a destination element.
function exported(simd) {
  writeFileSync(src,`task {
    buf text[33];
    words spans[4];
    buf small[2];
    proc scan(start,n,limit) {return wordspans(text,start,n,spans,limit);}
    proc at(i) {return spans[i];}
    proc useEnd(n) {
      spans[1]=0;
      let found=wordspans(text,0,n,spans,1);
      return small[spans[1]]+found;
    }
    proc main() {text[16]=32;small[1]=7;return 0;}
  }`)
  execFileSync('./kern',['build',src,'--io','--target','wasm32','-o',binary,
    '--export','scan','--export','at','--export','useEnd',...(simd ? ['--simd'] : [])])
  const mod = new WebAssembly.Module(readFileSync(binary))
  const {scan,at,useEnd} = new WebAssembly.Instance(mod).exports
  const spans = () => [0n,1n,2n,3n].map(i => at(i))
  assert.equal(scan(0n,33n,2n),2n)
  assert.deepEqual(spans(),[0n,16n,17n,33n])
  assert.equal(scan(5n,12n,1n),1n)
  assert.deepEqual(spans(),[5n,16n,17n,33n])
  assert.equal(useEnd(1n),8n)
  assert.throws(() => useEnd(2n),WebAssembly.RuntimeError)
  assert.throws(() => at(0n),WebAssembly.RuntimeError)
}

try {
  exported(false)
  exported(true)
  await suite(false)
  await suite(true)
} finally {
  rmSync(dir,{recursive:true,force:true})
}
