import { isUtf8 } from "node:buffer"
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { mkdtempSync, readFileSync, writeFileSync, rmSync } from 'node:fs'
import { loadKernChunks } from '../docs/web/chunks.mjs'
import { loadKernStream } from '../docs/web/kern.mjs'

const dir = mkdtempSync('build/wasm-chunks-')
const file = dir+'/program.kn'
const path = dir+'/step.wasm'
const flags = ['--target','wasm32','--io','--stream','--chunks']
const empty = new Uint8Array()
const encode = text => new TextEncoder().encode(text)
const bytes = n => Uint8Array.of(n)
const word = a => new DataView(a.buffer,a.byteOffset,a.byteLength).getBigUint64(0,true)
const ok = output => ({status:0, fault:false, output})
const fault = {status:2, fault:true, output:empty}
const source = name => readFileSync('examples/'+name+'.kn','utf8')

function command(tool, args, input, expected = 0) {
  const result = spawnSync(tool,args,{input,timeout:20000})
  assert.equal(result.status,expected,`${tool} ${args.join(' ')}\n${result.error ?? result.stderr}`)
  return result
}

async function build(code, simd = false, slice = false) {
  writeFileSync(file,code+'\n')
  const args = [file,...flags,...(simd ? ['--simd'] : [])]
  command('./kern',['check',...args])
  command('./kern',['build',...args,'-o',path])
  if (process.env.KERN_WABT) command('wasm-validate',[path])
  const task = await loadKernChunks(readFileSync(path))
  assert.deepEqual(WebAssembly.Module.imports(task.module),[])
  const extra = code.includes('proc chunk(n)') ? ['inputCapacity','outputOffset'] : []
  assert.deepEqual(WebAssembly.Module.exports(task.module).map(x=>x.name),['memory','inputOffset',...extra,'step',...(slice?['stepSlice']:[])])
  await assert.rejects(loadKernStream(task.module),TypeError)
  return task
}

function reject(code,args=flags) {
  writeFileSync(file,code+'\n')
  writeFileSync(path,'preserve')
  const check = command('./kern',['--json','check',file,...args],null,1)
  const build = command('./kern',['--json','build',file,...args,'-o',path],null,1)
  assert.equal(check.stderr.toString(),build.stderr.toString(),args.join(' '))
  assert.equal(readFileSync(path,'utf8'),'preserve')
}

async function contracts() {
  const code = source('linecount')
  for (const args of [['--chunks'],['--io','--stream','--chunks'],[...flags,'--batch'],
      [...flags,'--chunks'],['--target','wasm32','--io','--chunks'],flags.filter(x=>x!=='--io')]) {
    reject(code,args)
  }
  reject('task {proc main(){return 0;}}')
  reject('task {proc chunk(n){return n;}proc main(){return 0;}}')
  reject('task {var input;proc chunk(n){return n+input;}proc main(){return 0;}}')
  reject('task {buf input[2];proc chunk(n:u64){return input[bitcast_i64(n)];}proc main(){return 0;}}')
  reject('task {buf input[2];proc chunk(a,b){return input[a]+b;}proc main(){return 0;}}')
  reject('task {proc chunk():u64{return 1u;}proc main(){return 0;}}')
  reject('fn main() = 3')
  await assert.rejects(loadKernChunks(readFileSync('docs/web/ripples.wasm')),TypeError)
  const table = await build(`list values { 5 2 1 7 9 10 11 12 }
    task {buf b[2];var last;
      proc chunk(){
        let n=read(0,b,0,2);
        try let i=parse64(b,0,n) else {return 55;}
        last=values[i];
        byte(1,last);
        return 0;
      }
      proc main(){byte(1,last);return 0;}
    }`)
  const {step,memory,inputOffset} = new WebAssembly.Instance(table.module).exports
  const base = inputOffset.value
  const view = new Uint8Array(memory.buffer)
  view.fill(255,96,base)
  const prior = view.slice()
  for (const count of [-1n,1n<<32n,536870913n,65536n]) {
    assert.throws(()=>step(count,1n),WebAssembly.RuntimeError)
    assert.throws(()=>step(1n,count),WebAssembly.RuntimeError)
  }
  assert.deepEqual(view,prior)
  for (const [i,expected] of [5,2,1,7,9,10,11,12].entries()) {
    view[base]=48+i
    assert.equal(step(1n,1n),1n)
    assert.equal(view[base+1],expected)
  }
  assert.equal(step(0n,1n),1n)
  assert.equal(view[base],12)
  assert.throws(()=>step(1n,1n),WebAssembly.RuntimeError)
  const malformed = table.open()
  assert.deepEqual(malformed.push(bytes(65)),{status:55,fault:false,output:empty})
  assert.throws(()=>malformed.finish(),/closed/)
  const silent = table.open()
  assert.deepEqual(silent.consume(bytes(48)),ok(bytes(5)))
  assert.deepEqual(silent.consume(bytes(65)),{status:55,fault:false,output:empty})
  assert.throws(()=>silent.finish(),/closed/)
  for (const body of ['return 0;', 'byte(1,99);return 12;', 'byte(1,99);return 256;',
                      'byte(1,99);return 9223372036854775807+1;']) {
    const invalid = await build('task {proc chunk(){'+body+'}proc main(){return 0;}}')
    const raw = new WebAssembly.Instance(invalid.module).exports
    const session = invalid.open()
    if (body.includes('return 12')) {
      assert.equal(raw.step(1n,1n),-12n)
      assert.deepEqual(session.push(bytes(1)),{status:12,fault:false,output:empty})
    } else {
      assert.throws(()=>raw.step(1n,1n),WebAssembly.RuntimeError)
      assert.deepEqual(session.push(bytes(1)),fault)
    }
    assert.throws(()=>raw.step(0n,1n),WebAssembly.RuntimeError)
    assert.throws(()=>session.finish(),/closed/)
    const other = invalid.open()
    assert.deepEqual(other.consume(bytes(1)),body.includes('return 12') ?
      {status:12,fault:false,output:empty} : fault)
    assert.throws(()=>other.consume(bytes(1)),/closed/)
  }
}

async function slices() {
  const emit = (body,main='return 0;') =>
    'task {buf input[8];'+(body.includes('other')?'buf other[8];':'')+
    'proc chunk(n){if n>len(input) {return 1;}'+body+'}proc main(){'+main+'}}'
  const write = 'write(1,input,1,n-1);'
  const code = emit(`
    if input[0]==0 { byte(1,17); }
    if input[0]==1 { write(1,input,0,1); }
    if input[0]==2 { return 23; }
    if read(0,other,0,8)!=0 { return 19; }
    ${write}return 0;`, 'let status=chunk(3);input[1]=88;byte(1,9);return status;')
  const app = await build(code,false,true)
  const raw = new WebAssembly.Instance(app.module).exports
  const {memory,step,stepSlice} = raw
  const src = raw.inputOffset.value, dst = raw.outputOffset.value
  const view = new Uint8Array(memory.buffer)
  const pack = (at,n) => (BigInt(at)<<32n) | BigInt(n)
  for (const bad of [-1n,9n,1n<<32n]) {
    assert.throws(()=>stepSlice(bad,8n),WebAssembly.RuntimeError)
  }
  for (const bad of [-1n,536870913n,1n<<32n]) {
    assert.throws(()=>stepSlice(3n,bad),WebAssembly.RuntimeError)
  }
  view.set([8,4,5],src)
  view.fill(222,dst,dst+8)
  assert.equal(stepSlice(3n,2n),pack(src+1,2))
  assert.deepEqual([...view.slice(dst,dst+8)],Array(8).fill(222))
  assert.equal(step(3n,2n),2n)
  assert.deepEqual([...view.slice(dst,dst+2)],[4,5])
  assert.equal(stepSlice(1n,0n),0n)
  for (const first of [0,1]) {
    view[src]=first
    assert.equal(stepSlice(3n,3n),pack(dst,3))
    assert.deepEqual([...view.slice(dst,dst+3)],[first||17,4,5])
  }
  view[src]=8
  assert.equal(stepSlice(0n,3n),pack(dst,3))
  assert.deepEqual([...view.slice(dst,dst+3)],[4,5,9])
  assert.throws(()=>step(1n,8n),WebAssembly.RuntimeError)
  assert.throws(()=>stepSlice(1n,8n),WebAssembly.RuntimeError)

  const saved = app.open({outputLimit:8})
  const data = Uint8Array.of(8,4,5)
  const got = saved.push(data)
  data.fill(91)
  assert.deepEqual(saved.consume(data),ok(Uint8Array.of(91,91)))
  assert.deepEqual(got,ok(Uint8Array.of(4,5)))
  assert.deepEqual(saved.finish(),ok(Uint8Array.of(91,91,9)))
  assert.deepEqual(app.open().push(bytes(2)),{status:23,fault:false,output:empty})
  const short = app.open({outputLimit:1})
  assert.deepEqual(short.push(data),fault)
  assert.throws(()=>short.finish(),/closed/)
  for (const args of ['2,input,0,n','1,input,-1,n','1,input,4294967296,0',
      '1,input,1,8','1,input,8,4294967296']) {
    const invalid = await build(emit('write('+args+');return 0;'),false,true)
    const raw = new WebAssembly.Instance(invalid.module).exports
    assert.throws(()=>raw.stepSlice(1n,8n),WebAssembly.RuntimeError)
    assert.throws(()=>raw.step(1n,8n),WebAssembly.RuntimeError)
    assert.deepEqual(invalid.open().push(bytes(5)),fault)
  }

  // Forwarding a write before later mutation would publish the wrong bytes.
  for (const body of [write+'input[1]=77;return 0;', 'if n>1 {'+write+'return 0;}return 0;',
      'var i=0;while i<1 {'+write+'i=i+1;}return 0;', write+'return 9;']) {
    const normal = await build(emit(body))
    const result = normal.open().push(Uint8Array.of(8,4,5))
    assert.deepEqual(result, body.endsWith('9;') ?
      {status:9,fault:false,output:empty} : ok(Uint8Array.of(4,5)))
  }
  const other = await build(emit('other[2]=99;write(1,other,2,1);return 0;'),false,true)
  const fixed = new WebAssembly.Instance(other.module).exports
  assert.equal(fixed.stepSlice(1n,1n),pack(fixed.outputOffset.value,1))
  assert.deepEqual(other.open().push(bytes(4)),ok(bytes(99)))
}

async function rejectedSlices() {
  if (!process.env.KERN_WABT) return
  const wat = dir + '/result.wat'
  async function stub(result, signature='i64 i64') {
    writeFileSync(wat,`(module
      (memory (export "memory") 1)
      (global (export "inputOffset") i32 (i32.const 80))
      (global (export "inputCapacity") i32 (i32.const 8))
      (global (export "outputOffset") i32 (i32.const 128))
      (func (export "step") (param i64 i64) (result i64) i64.const 0)
      (func (export "stepSlice") (param ${signature}) (result i64) i64.const ${result}))`)
    command('wat2wasm',[wat,'-o',path])
    return loadKernChunks(readFileSync(path))
  }
  const wrong = await stub(0,'i64')
  assert.throws(()=>wrong.open(),/slice interface/)
  // Reject empty packed results, access outside either region, quota
  // violations, invalid statuses and references to input after EOF.
  for (const [start,n] of [[80,0],[0,1],[79,2],[87,2],[90,1],[129,1],[128,9],[128,0xffffffff]]) {
    const bad = await stub((BigInt(start)<<32n) | BigInt(n))
    const session = bad.open({outputLimit:8})
    assert.throws(()=>session.push(bytes(1)),TypeError)
    assert.throws(()=>session.finish(),/closed/)
  }
  const status = await stub(-256)
  assert.throws(()=>status.open().push(bytes(1)),TypeError)
  const eof = await stub((80n<<32n) | 1n)
  assert.throws(()=>eof.open().finish(),TypeError)
}

async function differential() {
  let comparisons=0
  const lengths = [1,2,3,7,15,16,17,63,64,65,127,255,256,513,1023,4093,65535,65536,65537]
  const bytes = Uint8Array.from({length:150001},(_,i)=>[13,13,10,0,255,i&255,10,13][i%8])
  const reference = Buffer.from(Buffer.from(bytes).toString('latin1').replaceAll('\r\n','\n'),'latin1')
  const count = Buffer.alloc(8)
  count.writeBigUInt64LE(BigInt(bytes.reduce((n,x)=>n+Number(x===10),0)))
  for (const [name,expected] of [['normalize',reference],['linecount',count]]) {
    command('./kern',['build','examples/'+name+'.kn','--io','-o',dir+'/native'])
    assert.deepEqual(command(dir+'/native',[],bytes).stdout,expected)
    for (const vector of [false,true]) {
      const app = await build(source(name),vector,name==='normalize')
      for (const n of lengths) {
        const session = app.open({chunkSize:n,outputLimit:Math.max(8,n+1)})
        const results = []
        for (let i=0; i<bytes.length; i+=session.chunkSize) {
          const result = session.push(bytes.subarray(i,i+session.chunkSize))
          assert.equal(result.status,0)
          if (result.output.length) results.push(result.output)
        }
        const end = session.finish()
        assert.equal(end.status,0)
        assert.deepEqual(Buffer.concat([...results,end.output]),expected)
        assert.throws(()=>session.finish(),/closed/)
        comparisons++
      }
    }
  }
  for (const vector of [false,true]) {
    const app = await build(source('utf8'),vector)
    const text = encode('aØ水🌐b')
    for (const value of [text, text.subarray(0,8), Uint8Array.of(0xc0,0x90),
        Uint8Array.of(0xed,0xa0,0x80),Uint8Array.of(0xf4,0x90,0x80,0x80)]) {
      for (let split=1;split<=value.length;split++) {
        const session = app.open({chunkSize:16,outputLimit:32})
        let result=session.push(value.subarray(0,split))
        if (!result.status && split<value.length) result=session.push(value.subarray(split))
        if (!result.status) result=session.finish()
        assert.equal(result.status,isUtf8(value) ? 0 : 1)
        assert.equal(result.fault,false)
        assert.deepEqual(result.output,empty)
        comparisons++
      }
    }
  }
  console.log(comparisons,'chunked output and UTF-8 comparisons passed')
}

async function normalizeEdges() {
  const full = new Uint8Array(65536).fill(120)
  for (const vector of [false,true]) {
    const app = await build(source('normalize'),vector,true)
    const session = app.open({outputLimit:65537})
    assert.equal(session.memoryBytes,196608)
    assert.deepEqual(session.push(bytes(13)),ok(empty))
    assert.deepEqual(session.push(full),ok(new Uint8Array([13,...full])))
    assert.deepEqual(session.push(bytes(13)),ok(empty))
    assert.deepEqual(session.finish(),ok(bytes(13)))
    const short = app.open({outputLimit:65536})
    assert.deepEqual(short.push(bytes(13)),ok(empty))
    assert.deepEqual(short.push(full),fault)
    assert.throws(()=>short.finish(),/closed/)
    const flush = app.open({outputLimit:0})
    assert.deepEqual(flush.push(bytes(13)),ok(empty))
    assert.deepEqual(flush.finish(),fault)
    for (const part of [empty,bytes(13),encode('a\r\r\n'),encode('\r\n'.repeat(17)+'z\r')]) {
      for (let at=0;at<=part.length;at++) {
        const file=app.open()
        const pieces=[part.subarray(0,at),part.subarray(at)].filter(x=>x.length)
        const got=[...pieces.map(x=>file.push(x)),file.finish()]
        for (const item of got) assert.equal(item.status,0)
        assert.deepEqual(Buffer.concat(got.map(x=>x.output)),
          Buffer.from(Buffer.from(part).toString('latin1').replaceAll('\r\n','\n'),'latin1'))
      }
    }
  }
}

async function capacity() {
  const task = await build(source('linecount'),true)
  const session = task.open({chunkSize:65536,outputLimit:8})
  const raw = new WebAssembly.Instance(task.module).exports
  assert.equal(raw.inputCapacity.value,65536)
  assert.ok(raw.inputOffset.value+raw.inputCapacity.value<=raw.outputOffset.value)
  assert.throws(()=>raw.step(1n,8n),WebAssembly.RuntimeError)
  raw.memory.grow(1)
  for (const n of [-1n,65537n,2n**32n+1n]) assert.throws(()=>raw.step(n,8n),WebAssembly.RuntimeError)
  new Uint8Array(raw.memory.buffer,raw.inputOffset.value,65536).fill(10)
  assert.equal(raw.step(65536n,0n),0n)
  assert.equal(raw.step(1n,0n),0n)
  assert.equal(raw.step(0n,8n),8n)
  assert.equal(new DataView(raw.memory.buffer).getBigUint64(raw.outputOffset.value,true),65537n)
  assert.throws(()=>raw.step(1n,0n),WebAssembly.RuntimeError)
  const bytes = new Uint8Array(65536).fill(10)
  for(let i=0;i<8193;i++) assert.equal(session.consume(bytes),null)
  assert.equal(word(session.finish().output),8193n*65536n)
  assert.equal(session.memoryBytes,2*65536)
  assert.equal(word(task.open().finish().output),0n)
  assert.deepEqual(task.open({outputLimit:7}).finish(),fault)
  const mixed = task.open({chunkSize:5,outputLimit:8})
  assert.equal(mixed.consume(bytes.subarray(0,5)),null)
  const first = mixed.push(bytes.subarray(0,1))
  assert.deepEqual(first,ok(empty))
  structuredClone(first.output,{transfer:[first.output.buffer]})
  assert.deepEqual(mixed.push(bytes.subarray(0,2)),ok(empty))
  assert.equal(word(mixed.finish().output),8n)
  assert.throws(()=>mixed.consume(bytes),/closed/)
  for (const input of [empty, new Uint8Array(65537), null, 'bad']) {
    const tiny = task.open()
    assert.throws(()=>tiny.push(input))
    assert.throws(()=>tiny.finish(),/closed/)
    const quiet = task.open()
    assert.throws(()=>quiet.consume(input))
    assert.throws(()=>quiet.finish(),/closed/)
  }
  for (const n of [0,-1,1.5,NaN,2**29+1]) {
    assert.throws(()=>task.open({chunkSize:n}),RangeError)
    if(n!==0) assert.throws(()=>task.open({outputLimit:n}),RangeError)
  }
  const stopped=task.open()
  stopped.abort()
  assert.throws(()=>stopped.push(bytes),/closed/)
  console.log('536936448 bytes counted with 131072 bytes of Wasm memory')
}

async function pipes() {
  const normalize = await build(source('normalize'),false,true)
  const options = {chunkSize:2,outputLimit:3}
  let pulls=0, resolveWrite
  const input = new ReadableStream({pull(c) {
    pulls++
    if (pulls===1) c.enqueue(encode('x\r'))
    if (pulls===2) c.enqueue(encode('\ny\r\rz\r'))
    if (pulls===3) c.close()
  }},{highWaterMark:0})
  const parts = []
  const output = new WritableStream({write(b) {
    parts.push(b)
    if (parts.length===1) return new Promise(resolve=>{resolveWrite=resolve})
  }})
  const job = normalize.pipe(input,output,options)
  await new Promise(resolve=>setImmediate(resolve))
  assert.equal(pulls,1)
  assert.deepEqual(parts,[bytes(120)])
  resolveWrite()
  const report = await job
  assert.equal(Buffer.concat(parts).toString(),'x\ny\r\rz\r')
  assert.equal(report.inputBytes,8)
  assert.equal(report.outputBytes,7)
  assert.equal(report.steps,5)
  assert.ok(!input.locked && !output.locked)
  const file = new Blob(['one\ntwo\n'])
  for (const limits of [{maxInput:7},{maxOutput:7},{maxOutput:-1}]) {
    await assert.rejects(normalize.pipe(file,new WritableStream(),limits),RangeError)
  }
  const sourceError = new ReadableStream({pull(c) { c.error(new Error('read error')) }})
  let aborted
  await assert.rejects(normalize.pipe(sourceError,new WritableStream({
    abort(reason) {aborted=reason}
  })),/read error/)
  assert.match(aborted.message,/read error/)
  const badSink = new WritableStream({write() {throw Error('write error')}})
  await assert.rejects(normalize.pipe(file,badSink),/write error/)
  const ac = new AbortController()
  const waiting = new WritableStream({write() {
    ac.abort(Error('stop writing'))
    return new Promise(()=>{})
  }})
  await assert.rejects(normalize.pipe(file,waiting,{signal:ac.signal}),/stop writing/)
  assert.equal(waiting.locked,false)
  const app = await build(`list digits { 0 1 2 3 4 5 6 7 }
    task { var seen; buf input[2]; proc chunk(n) {
      try let x=parse64(input,0,n) else { return 17; }
      seen=seen+digits[x];byte(1,seen);
      return 0;
    } proc main(){byte(1,seen);return 0;} }`)
  assert.equal(app.open().chunkSize,2)
  const run = async (s, status, wanted) => {
    const got=[]
    let cancelled=false
    const sink=new WritableStream({write(b){got.push(...b)},abort(){cancelled=true}})
    const result=await app.pipe(new Blob([s]),sink)
    assert.equal(result.status,status)
    assert.equal(result.fault,status===2)
    assert.deepEqual(got,wanted)
    assert.equal(cancelled,status!==0)
    assert.equal(sink.locked,false)
  }
  await Promise.all([run('010203',0,[1,3,6,6]),run('02x',17,[2]),run('0309',2,[3]),run('',0,[0])])
}

try {
  await contracts()
  await slices()
  await rejectedSlices()
  await differential()
  await normalizeEdges()
  await capacity()
  await pipes()
} finally {
  rmSync(dir,{recursive:true,force:true})
}
