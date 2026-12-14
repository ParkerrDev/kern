// Compare the new row loop with both the old compiler's loop and an
// independent integer model. Check the entire scratch prefix after faults.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'

const grouped = process.argv[2] === '--opt'
const old = grouped ? './kern' : process.argv[2]
if (!old) throw new Error('Pass the compiler built at 206e386 or use --opt')
const dir = mkdtempSync('build/carry-')
const file = dir+'/task.kn', out = dir+'/program.wasm'
let cases = 0, cached = 0, attempted = 0, faults = 0, closed = 0

function compile(compiler, narrow, optimize) {
  const methods = ['value', 'last', narrow ? 'add:i32' : 'add']
  execFileSync(compiler,['build',file,'--target','wasm32','--io','--batch',
    ...(optimize ? ['--opt'] : []),...methods.flatMap(m=>['--export',m]),'-o',out],{timeout:30000})
  const bytes = readFileSync(out)
  assert.ok(WebAssembly.validate(bytes))
  return bytes
}

function program(n, slot, initial, alias) {
  const args = Array.from({length:n},(_,i)=>'x'+i)
  const operand = n ? args.reduce((a,b)=>'bit('+a+','+b+')') : '1'
  const pads = Array.from({length:slot},(_,i)=>'pad'+i)
  const guard = n ? 'if x0<0 {return -1;}' : ''
  const assign = alias ? `borrow var t=s {t=t+${operand};}` : `s=s+${operand};`
  return `task {
    ${pads.map(x=>'var '+x+';').join(' ')} var s; var marker;
    proc add(${args}){${guard}${assign}marker=${n?'x0':'42'};return s;}
    proc last(){return marker;}
    proc value(){return ${[...pads,'s'].join('+')};}
    proc main(){marker=1234;s=${initial};return 0;}
  }`
}

function check(n, slot, narrow, initial, alias) {
  const source = program(n,slot,initial,alias)
  writeFileSync(file,source)
  const bytes = [compile(old,narrow,false),compile('./kern',narrow,grouped)]
  const changed = !bytes[0].equals(bytes[1])
  if (grouped) assert.equal(changed,n===1 && slot<4,source)
  else if (slot<4 && n<=4) assert.ok(changed,'Expected cached scalar in '+source)
  if (changed) cached++
  cases++
  const apps = bytes.map(b=>new WebAssembly.Instance(new WebAssembly.Module(b)).exports)
  const Type = narrow ? Int32Array : BigInt64Array
  const cast = narrow ? Number : BigInt
  const max = narrow ? 2147483647n : (1n<<63n)-1n
  let s = initial, marker = 1234n
  for (const count of [0,1,13,65,513,11]) {
    const input = new Type(n*count)
    for (let i=0;i<count;i++) {
      for (let j=0;j<n;j++) {
        // Exercise multi-byte offsets, early exits and the last argument.
        input[i*n+j] = cast(j===0 && i%13===0 ? -31 : j===n-1 ? i%101+1 : 255)
      }
    }
    const expect = new Type(Math.max(1,n)*count)
    expect.set(input)
    let fault = false
    for (let i=0;i<count;i++) {
      attempted++
      const row = Array.from(input.subarray(i*n,(i+1)*n),BigInt)
      if (n && row[0]<0n) { expect[i]=cast(-1); continue }
      const x = n ? row.reduce((a,b)=>a&b) : 1n
      if (s+x>max) { fault=true; faults++; break }
      s += x
      marker = n ? row[0] : 42n
      expect[i] = cast(s)
    }
    for (const api of apps) {
      const pages = Math.ceil(expect.byteLength/65536)
      if (api.memory.buffer.byteLength < expect.byteLength) {
        api.memory.grow(pages-api.memory.buffer.byteLength/65536)
      }
      const view = new Type(api.memory.buffer,0,expect.length)
      view.fill(cast(0))
      view.set(input)
      if (fault) {
        assert.throws(()=>api['map.add'](count),WebAssembly.RuntimeError,source)
        for (const fn of [api.value,api.last,()=>api['map.add'](0)]) {
          assert.throws(fn,WebAssembly.RuntimeError,source)
          closed++
        }
      } else {
        api['map.add'](count)
        assert.equal(api.value(),s,source)
        assert.equal(api.last(),marker,source)
      }
      assert.deepEqual(view,expect,source)
    }
    if (fault) return
  }
}

try {
  for (const narrow of [false,true]) {
    for (let n=0;n<=32;n++) check(n,n%5,narrow,11n,n%2===0)
    for (let slot=0;slot<=4;slot++) {
      for (const n of [0,1,2,4]) {
        const max = narrow ? 2147483647n : (1n<<63n)-1n
        check(n,slot,narrow,max-18n,slot%2===0)
      }
    }
  }
  assert.ok(cached>0 && cached<cases && faults>0)
  console.log({cases,changed:cached,attempted,faults,closed})
} finally {
  rmSync(dir,{recursive:true,force:true})
}
