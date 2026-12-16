import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { loadKern, loadKernStream } from '../docs/web/kern.mjs'

const dir = mkdtempSync('build/wasm-stream-')
const file = dir+'/task.kn', binary = dir+'/task.wasm'
const flags = [file, '--target', 'wasm32', '--io', '--stream']
const blank = new Uint8Array()
const lo = -(1n<<63n), hi = -lo-1n, top = (1n<<64n)-1n
let comparisons = 0, builds = 0

function command(tool, args, status = 0, input) {
  const run = spawnSync(tool, args, { input, timeout: 15000, maxBuffer: 2**22 })
  assert.equal(run.status, status, `${tool} ${args.join(' ')}\n${run.error ?? run.stderr}`)
  return run
}

async function build(source, extra=[]) {
  writeFileSync(file, source+'\n')
  command('./kern',['check', ...flags,...extra])
  command('./kern',['build', ...flags,...extra,'-o',binary])
  const bytes = readFileSync(binary)
  assert.ok(WebAssembly.validate(bytes),source)
  if (process.env.KERN_WABT) command('wasm-validate',[binary])
  const stream = await loadKernStream(bytes)
  assert.deepEqual(WebAssembly.Module.imports(stream.module),[])
  assert.deepEqual(WebAssembly.Module.exports(stream.module).map(x => x.name), ['memory','inputOffset','run'])
  builds++
  return stream
}

function reject(source, extra=[]) {
  writeFileSync(file,source+'\n')
  writeFileSync(binary,'untouched')
  const check = command('./kern',['--json','check',...flags,...extra],1)
  const result = command('./kern',['--json','build',...flags,...extra,'-o',binary],1)
  assert.deepEqual(result.stderr,check.stderr)
  assert.equal(readFileSync(binary,'utf8'),'untouched')
}

const copy = `task {
 buf buffer[127];
 proc main() {
  var more=1;
  while more != 0 {
   let n=read(0,buffer,0,len(buffer));
   if n == 0 { more=0; }
   write(1,buffer,0,n);
  }
  return 0;
 }
}`
async function readable(stream, input) {
  const bounds = {inputLimit:input.length, outputLimit:input.length}
  const want = stream.run(input,input.length)
  const writer = stream.begin(bounds)
  const cuts = [0,1,2,65535,65536,65538,input.length]
  for (let i=1; i<cuts.length; i++) {
    const copy = Buffer.from(input.subarray(cuts[i-1],cuts[i]))
    writer.write(copy)
    copy.fill(0)
  }
  assert.deepEqual(writer.finish(),want)
  assert.throws(() => writer.finish(), /closed/)
  assert.throws(() => writer.write(blank), /closed/)
  const cancelled = stream.begin()
  cancelled.abort()
  assert.throws(() => cancelled.finish(), /closed/)
  const overflow = stream.begin(bounds)
  overflow.write(input)
  assert.throws(() => overflow.write(input.subarray(1,2)), RangeError)
  assert.throws(() => overflow.finish(), /closed/)
  for (const size of [-1,NaN,0.5,2**29+1]) {
    assert.throws(() => stream.begin({inputLimit:size}), RangeError)
    assert.throws(() => stream.begin({outputLimit:size}), RangeError)
  }
  const file = new Blob([input])
  assert.deepEqual(await stream.runStream(file,bounds),want)
  await assert.rejects(stream.runStream(file,{inputLimit:1}),RangeError)
  const source = file.stream()
  assert.deepEqual(await stream.runStream(source,bounds), want)
  assert.equal(source.locked,false)
  const short = await stream.runStream(new Response(file).body,{outputLimit:input.length-1})
  assert.deepEqual(short,{status:2,fault:true,output:blank})
  const empty = await stream.runStream(new Blob().stream(),{inputLimit:0,outputLimit:0})
  assert.deepEqual(empty,{status:0,fault:false,output:blank})
  let reason
  const large = new ReadableStream({
    start(c) { c.enqueue(input); c.enqueue(Uint8Array.of(3)) },
    cancel(error) { reason=error },
  })
  await assert.rejects(stream.runStream(large,bounds), RangeError)
  assert.ok(reason instanceof RangeError)
  assert.equal(large.locked,false)
  const text = new ReadableStream({start(c) { c.enqueue('hello') }})
  await assert.rejects(stream.runStream(text,bounds), TypeError)
  assert.equal(text.locked,false)
  const broken = new ReadableStream({pull(c) { c.error(new Error('broken source')) }})
  await assert.rejects(stream.runStream(broken,bounds), /broken source/)
  assert.equal(broken.locked,false)
  const controller = new AbortController()
  const options = {...bounds,signal:controller.signal}
  const pending = new ReadableStream({
    pull() { controller.abort(new Error('cancel read')) },
    cancel(error) { reason=error; return new Promise(() => {}) },
  },{highWaterMark:0})
  await assert.rejects(stream.runStream(pending,options), /cancel read/)
  assert.equal(reason,controller.signal.reason)
  assert.equal(pending.locked,false)
  const untouched = file.stream()
  await assert.rejects(stream.runStream(untouched,options), /cancel read/)
  assert.deepEqual(await stream.runStream(untouched,bounds),want)
}

async function io() {
  const stream = await build(copy)
  for (const source of [{scalar: stream.module}, {simd: stream.module}, {scalar:null,simd:stream.module}]) {
    await assert.rejects(loadKernStream(source), /both scalar and SIMD/)
  }
  await assert.rejects(loadKern(stream.module),TypeError)
  await assert.rejects(loadKernStream(readFileSync('docs/web/ripples.wasm')),TypeError)
  const input = Uint8Array.from({length:147001}, (_,i) => i*31)
  await readable(stream,input)
  const ok = stream.run(input,input.length)
  assert.equal(ok.status,0)
  assert.equal(ok.fault,false)
  assert.deepEqual(ok.output,input)
  assert.notEqual(ok.output.buffer,input.buffer)
  assert.deepEqual(stream.run(input,input.length-1), { status:2, fault:true, output:blank })
  assert.deepEqual(stream.run(blank,0), { status:0, fault:false, output:blank })
  assert.throws(() => stream.run('input'),TypeError)
  for (const limit of [-1,0.2,NaN,2**29+1]) assert.throws(() => stream.run(blank,limit),RangeError)
  const { run, memory, inputOffset } = new WebAssembly.Instance(stream.module).exports
  const before = new Uint8Array(memory.buffer).slice()
  for (const size of [-1n,1n<<32n,1n<<62n,65536n]) {
    assert.throws(() => run(size,1n), WebAssembly.RuntimeError)
    assert.throws(() => run(1n,size), WebAssembly.RuntimeError)
  }
  assert.deepEqual(new Uint8Array(memory.buffer), before)
  assert.equal(inputOffset.value,207)
  assert.equal(run(0n,0n),0n)
  assert.throws(() => run(0n,0n),WebAssembly.RuntimeError)
  for (const n of [1,2,255,-1,256]) {
    const program = await build(copy.replace('return 0;',`return ${n};`))
    const invalid = n<0 || n>255
    assert.deepEqual(program.run(input, input.length),{status:invalid ? 2 : n, fault:invalid,output:blank})
  }
  for (const [start,n,status] of [[0,1,9],[1,1,22],[-1,0,22],[0,-1,22]]) {
    const program = await build(`task {buf b[1]; proc main() {
      try let count=read(9,b,${start},${n}) else { return errno(); } return count;
    }}`)
    assert.deepEqual(program.run(blank,0),{status,fault:false,output:blank})
  }
  const overlap = await build(`task {buf b[10];proc main(){
    if read(0,b,0,10) != 10 { return 4; }
    copybytes(b,2,b,0,8);write(1,b,0,10);return 0;}}`)
  assert.deepEqual(overlap.run(input,10).output,Uint8Array.of(...input.slice(0,2),...input.slice(0,8)))
  const choose = `task {buf b[1];proc main(){
    if read(0,b,0,1)==0 {return 3;}
    else {if b[0]==1 {return 5;} else {return 7;}}
  }}`
  const branches = await build(choose)
  for (const [data,status] of [[blank,3],[Uint8Array.of(1),5],[Uint8Array.of(2),7]]) {
    assert.deepEqual(branches.run(data,0), {status,fault:false,output:blank})
  }
  reject(choose.replace('return 7;', ''))
  reject(choose.replace(/}}$/, 'return 9;}}'))
  const assign = `task {buf b[1];proc main(){
    let code;
    if read(0,b,0,1)==0 {return 3;}
    if b[0]==1 {code=5;} else {code=7;}
    return code;
  }}`
  const assigned = await build(assign)
  for (const [data,status] of [[blank,3],[Uint8Array.of(1),5],[Uint8Array.of(2),7]]) {
    assert.deepEqual(assigned.run(data,0), {status,fault:false,output:blank})
  }
  reject(assign.replace('code=7;', ''))
  reject(assign.replace('return code;', 'code=9;return code;'))
  for (const flag of ['--batch','--simd','--opt','--net','--parallel','--raw','--workers','--spawn','--files']) {
    reject(copy,[flag])
  }
  for (const stmt of ['say("oops");','say(1);','warn(2u);','fail(3);','close(0);']) {
    reject(`task { proc main(){ ${stmt} return 0; } }`)
  }
  reject('task {proc main(){fail("x");}}')
  reject('task {proc main(){return argc();}}')
  reject('task {buf b[8]; proc main(){return arg.i64(b,1);}}')
  reject('fn inc(x)=x task {proc main(){return inc(1);}}')
  reject('task {buf b[1]; proc main(){borrow x=b {b[0]=1; return x[0];}}}')
  reject('task {var v; proc main(){let x into v=1; return x;}}')
}

async function scalar(expr, expected) {
  const source=`task { buf b[8]; proc main(){store64(b,0,${expr}); write(1,b,0,8); return 0;} }`
  const program=await build(source)
  const got=program.run(blank,8)
  const native=dir+'/native'
  command('./kern',['build',file,'--io','-o',native])
  const peer=command(native,[],expected===null ? 2 : 0)
  if (expected===null) assert.deepEqual(got,{status:2,fault:true,output:blank},expr)
  else {
    assert.equal(got.status,0,expr)
    assert.equal(new DataView(got.output.buffer).getBigUint64(0,true),BigInt.asUintN(64,expected),expr)
  }
  assert.deepEqual(got.output,new Uint8Array(peer.stdout),expr)
  comparisons++
}

async function linking() {
  function expectBodies(count) {
    if (!process.env.KERN_WABT) return
    const text = dir+'/module.wat'
    command('wasm2wat',[binary,'-o',text])
    assert.equal(readFileSync(text,'utf8').match(/^  \(func /gm).length,count)
    command('wat2wasm',[text,'-o',dir+'/round.wasm'])
    assert.deepEqual(readFileSync(dir+'/round.wasm'),readFileSync(binary))
  }
  const none = await build('task {proc main(){return 0;}}')
  assert.deepEqual(none.run(blank,0),{status:0,fault:false,output:blank})
  expectBodies(2)
  const zero = await build('task {proc first(){return 19;}proc main(){return first();}}')
  assert.equal(zero.run(blank,0).status,19)
  expectBodies(3)
  // Cross the 127/128 boundary in library and user calls. A nested call
  // emits two consecutive sites. Constants contain opcode-like bytes.
  for (const count of [1,124,125,126,127,128,129]) {
    const chain = Array.from({length:count}, (_,i) =>
      `proc hop${i}(){return ${i ? 'hop'+(i-1)+'()' : '0'};}`).join('\n')
    const module = await build(`task {buf b[4]; ${chain}
      proc main(){
        byte(1,countbyte(b,0,4,0));number(1,1048848);byte(1,42);
        return hop${count-1}();
      }}`,['--simd'])
    const output = Uint8Array.of(4,...encode('1048848'),42)
    assert.deepEqual(module.run(blank,9),{status:0,fault:false,output})
    expectBodies(count+5)
  }
  // A word predicate may also be saved and used again. Do not evaluate
  // the trapping right operand unless the short-circuit condition allows it.
  const source = `task {buf b[1];proc main(){
    let n=read(0,b,0,1);
    let first=n==0;
    if first || 8/n>7 {
      if n==1 && b[0]==42 {return 5;} else {return 6;}
    } else {return 7;}
  }}`
  const cond = await build(source)
  for (const [value,status] of [[blank,6],[Uint8Array.of(42),5],[Uint8Array.of(0),6]]) {
    assert.equal(cond.run(value,0).status,status)
  }
  expectBodies(3)
}

async function updates() {
  await compareRuns(`task {var g;buf b[256];
    proc change(){g=90;return 2;}
    proc main(){
      g=5; g+=change(); number(1,g);
      var x=20; x-=3+4; x*=2+1; x/=10-7; x%=2*5; x+=countbyte(b,0,256,0); number(1,x);
      var y=12u; y-=3u; y/=3u; number(1,y);
      var z=f32(2); z*=f32(3); number(1,i64(z));
      return 0;
    }}`, [[blank,'725936']], true)
  for (const body of ['var x=0u;x-=1u;', 'var x=1;x%=0;', 'var x=9223372036854775807;x+=1;']) {
    await compareRuns(`task {proc main(){${body}number(1,x);return 0;}}`, [[blank,blank,2]])
  }
  for (const body of ['let x;x+=1;', 'var x=1;x*=2u;', 'var x=f32(1);x%=f32(1);']) {
    reject(`task {proc main(){${body}return 0;}}`)
  }
}

async function arithmetic() {
  for (const [op,evaluate] of [['+',(a,b)=>a+b],['-',(a,b)=>a-b],['*',(a,b)=>a*b],
                              ['/',(a,b)=>a/b],['%',(a,b)=>a%b]]) {
    for (const [a,b] of [[lo,-1n],[hi,1n],[lo,1n],[lo,0n],[hi,-2n],[1n,lo],[-83n,5n],[3n,-7n]]) {
      const div=op==='/'||op==='%'
      const value=div && (b===0n || (a===lo && b===-1n)) ? null : evaluate(a,b)
      await scalar(`bitcast_u64(${a} ${op} ${b})`,value<lo||value>hi ? null : value)
    }
    for (const [a,b] of [[0n,1n],[top,2n],[top,top],[hi,0n],[3n,5n]]) {
      const value=(op==='/'||op==='%') && !b ? null : evaluate(a,b)
      await scalar(`${a}u ${op} ${b}u`,value<0n||value>top ? null : value)
    }
  }
  for (const [expr,n] of [
    ['bitcast_u64(shr(-7,1))',-4n],['shl(1u,63)',1n<<63n],['shl(2u,63)',null],
    ['bitcast_u64(shl(-1,63))',lo],['bitcast_u64(shl(1,63))',null],
    ['u64(ushr(-3,1))',hi-1n],['shr(1u,64)',null],['ushr(1u,-1)',null],
    ['u64(-1)',null],['bitcast_u64(-(-9223372036854775808))',null],
    ['bnot(0u)',top],['wrap_mul(18446744073709551615u,2u)',top-1n],
    ['wrap_add(18446744073709551615u,1u)',0n],['wrap_sub(0u,1u)',top],
    ['bor(bit(5u,3u),bxor(6u,2u))',5n],['bitcast_u64(i64(18446744073709551615u))',null],
  ]) await scalar(expr,n)
}

async function boundaries() {
  for (const k of [2n,3n,7n,32n,257n,65535n,hi]) {
    for (const x of [lo/k-1n,lo/k,hi/k,hi/k+1n]) {
      const product = x*k
      await scalar(`bitcast_u64(${x} * ${k})`,product<lo || product>hi ? null : product)
    }
    await scalar(`${top/k}u * ${k}u`,(top/k)*k)
    await scalar(`${top/k+1n}u * ${k}u`,null)
  }
  for (const [x,y] of [[hi,lo],[0n,lo],[lo,lo],[hi,hi],[lo,hi]]) {
    for (const [op,r] of [['+',x+y],['-',x-y]]) {
      await scalar(`bitcast_u64(${x} ${op} ${y})`,r<lo || r>hi ? null : r)
    }
  }
  const terms = `list first { 3 4 5 -6 7 8 9 0 }
    list second { 10 20 30 40 50 60 70 80 90 }
    task {buf b[8];proc main(){
      if read(0,b,0,1) != 1 {return 64;}
      let i=b[0]; store64(b,0,bitcast_u64(first[i]+second[i]+first[i]));write(1,b,0,8);
      return 0; }}`
  const table = await build(terms)
  const expected = [16n,28n,40n,28n,64n,76n,88n,80n]
  for (const [i,n] of expected.entries()) {
    const { output } = table.run(Uint8Array.of(i),8)
    assert.equal(new DataView(output.buffer).getBigInt64(0,true),n)
  }
  assert.equal(table.run(Uint8Array.of(8),8).fault,true)
  // Passive data must overwrite even externally poisoned table bytes.
  const {inputOffset,memory,run} = new WebAssembly.Instance(table.module).exports
  const view = new Uint8Array(memory.buffer)
  view.fill(255,88,inputOffset.value)
  assert.equal(run(1n,8n),8n)
  assert.equal(new DataView(memory.buffer).getBigInt64(inputOffset.value+1,true),16n)
}

async function storage() {
  const fields = [['u8',255n],['i8',-128n],['u16',65535n],['i16',-32768n],
                  ['u32',4294967295n],['i32',-2147483648n],['u64',top],['i64',lo]]
  for (const [kind,n] of fields) {
    const read = kind==='u64' ? 'v[1].x' : 'bitcast_u64(v[1].x)'
    const body = `layout C {x:${kind}} task {
      buf v:C[2]; buf b[8];
      proc main(){ borrow var row=v {row[1].x=${n}${kind==='u64'?'u':''};}
        store64(b,0,${read});write(1,b,0,8);return 0;} }`
    const stream = await build(body)
    const result = stream.run(blank,8)
    assert.equal(result.status,0,kind)
    assert.equal(new DataView(result.output.buffer).getBigUint64(0,true),BigInt.asUintN(64,n))
    if (kind.endsWith('64')) continue
    const bad = await build(body.replace('x='+n,'x='+(n<0n?n-1n:n+1n)))
    assert.equal(bad.run(blank,8).fault,true)
  }
  const rows = stmt => `layout R { a:u8, b:i64 }
    task {buf d:R[4]; buf s:R[2]; proc main(){
      if read(0,d,0,64)!=64 {return 3;}
      ${stmt}
      write(1,d,0,64);write(1,s,0,32);return 0;
    }}`
  const payload = Uint8Array.from({length:64}, (_,i)=>i+1)
  const moved = await build(rows(`
    copyrows(d,1,d,0,3); copyrows(s,0,d,2,2);
    copyrows(d,0,d,1,3); copyrows(d,4,s,2,0);`))
  const expected = new Uint8Array([...payload.slice(0,48),...payload.slice(32,48),...payload.slice(16,48)])
  assert.deepEqual(moved.run(payload,96).output,expected)
  for (const args of ['d,4,d,0,1','s,1,d,0,2','d,0,s,1,2','s,3,d,0,0','d,-1,s,0,0',
                      'd,0,s,-1,0','d,0,s,0,-1','d,0,s,0,1152921504606846976']) {
    const invalid = await build(rows(`copyrows(${args});`))
    assert.deepEqual(invalid.run(payload,96),{status:2,fault:true,output:blank})
  }
  const flow = await build(`enum Color { Red, Blue }
    task { var total; words w:f64[2]; buf b[8];
      proc choose(n) { if n!=0 && 7/n>0 {return 9;} return 3; }
      proc main(){
        let next into total=total+choose(0);
        total=next;
        let color=Color.Blue;
        let v=match color { Red: 1/0, Blue: choose(2) };
        if total==3 || 1/0 > 1 { w[1]=f64(total+v); }
        store64(b,0,to_bits(w[1]));write(1,b,0,8);return 0;
      }}`)
  for (let i=0; i<3; i++) {
    const {output} = flow.run(blank,8)
    assert.equal(new DataView(output.buffer).getFloat64(0,true),12)
  }
  const bad = [
    'b[0]=256;', 'b[-1]=0;', 'b[8]=0;', 'store32(b,5,1);', 'store32(b,0,-1);',
    'store64(b,1,1u);', 'b[0]=load32(b,-1);', 'write(2,b,0,0);',
    'copybytes(b,1,b,0,8);', 'copybytes(b,0,b,1,8);','copybytes(b,9,b,0,0);',
  ]
  for (const stmt of bad) {
    const task = await build(`task {buf b[8];proc main(){write(1,b,0,8);${stmt}return 0;}}`)
    assert.deepEqual(task.run(blank,8),{status:2,fault:true,output:blank})
  }
}

async function floats() {
  for (const fmt of [32,64]) {
    const f=`f${fmt}`
    const nan=fmt===32 ? 0x7fc00000n : 0x7ff8000000000000n
    const inf=fmt===32 ? 0x7f800000n : 0x7ff0000000000000n
    const neg=1n<<BigInt(fmt-1)
    await scalar(`to_bits(-${f}(0))`,neg)
    await scalar(`to_bits(${f}(1)/${f}(0))`,inf)
    await scalar(`to_bits(-from_bits${fmt}(${inf+neg+1n}u))`,nan)
    await scalar(`to_bits(sqrt(${f}(-3)))`,nan)
    await scalar(`bitcast_u64(i64(${f}(-3)))`,-3n)
    await scalar(`bitcast_u64(i64(-${f}(0)))`,0n)
    await scalar(`bitcast_u64(i64(${f}(7)/${f}(2)))`,null)
    await scalar(`bitcast_u64(i64(${f}(1)/${f}(0)))`,null)
    await scalar(`bitcast_u64(i64(${f}(${hi})))`,null)
    await scalar(`bitcast_u64(i64(${f}(${lo})))`,lo)
    await scalar(`to_bits(${f}(18446744073709551615u))`,fmt===32 ? 0x5f800000n : 0x43f0000000000000n)
  }
  await scalar('to_bits(from_bits32(4294967296u))',null)
  await scalar('to_bits(f32(f64(42)))',0x42280000n)
  await scalar('to_bits(f64(f32(42)))',0x4045000000000000n)
}

const encode = text => new TextEncoder().encode(text)

async function compareRuns(source, rows, vector=false) {
  const variants = [await build(source)]
  if (vector) variants.push(await build(source,['--simd']))
  const exe = dir+'/task'
  command('./kern',['build',file,'--io','-o',exe])
  for (const [bytes, answer, status=0] of rows) {
    const want = typeof answer === 'string' ? encode(answer) : answer
    const native = command(exe,[],status,bytes)
    if (status===0) assert.deepEqual(new Uint8Array(native.stdout),want)
    for (const task of variants) {
      const actual = task.run(bytes,1024)
      assert.deepEqual(actual,{status, fault:status===2, output:want})
      comparisons++
    }
  }
}

async function meshes() {
  const panel = readFileSync('examples/mesh.kn','utf8')
  const task = panel.slice(panel.indexOf('task {'))
  const bodies = readdirSync('forms/solids').filter(name => name.endsWith('.solid')).sort()
    .map(name => readFileSync('forms/solids/'+name,'utf8'))
  const points = Array.from({length:128},(_,i) => i+' '+i*i).join(' ')
  bodies.push('prism 5 '+points,'cube 2000000 at -1000000 -1000000 -1000000')
  for (const source of [panel, ...bodies.map(body => 'solid part{'+body+'}\n'+task)]) {
    const stream = await build(source)
    const exe = dir+'/mesh'
    command('./kern',['build',file,'--io','-o',exe])
    const output = new Uint8Array(command(exe,[]).stdout)
    assert.ok(output.length > 0)
    assert.deepEqual(stream.run(blank,output.length),{status:0,fault:false,output})
    assert.deepEqual(stream.run(blank,output.length-1),{status:2,fault:true,output:blank})
    comparisons++
  }
}

async function countSlices() {
  // Compare every alignment and tail length with a separate prefix sum.
  const source = `task {
    buf b[32768];
    buf out[32768];
    proc main() {
      if read(0,b,0,32768) != 32768 { return 1; }
      var offset=0;
      while offset < 16 {
        var j=0;
        while j < 256 {
          let size=(j%32)+bitcast_i64(load64(b,32704+8*(j/32)));
          store64(out,8*(offset*256+j),bitcast_u64(countbyte(b,offset,size,10)));
          j=j+1;
        }
        offset=offset+1;
      }
      write(1,out,0,32768);
      return 0;
    }
  }`
  const fast = await build(source,['--simd'])
  const plain = await build(source)
  const patterns = [i=>10, i=>11, i=>i%17===0?10:255, i=>(i*159+i*i*3)%23===1 ? 10 : 0]
  const short = [0,32,64,96,128,160,192,224]
  const boundaries = [0,240,496,512,3952,3968,7920,7952]
  const widened = [8048,8064,8176,8304,16112,16128,24176,32240]
  // Exercise every possible remainder after a full 8064-byte chunk.
  const reentry = short.map(n=>n+8064)
  for (const bases of [short,boundaries,widened,reentry]) for (const pattern of patterns) {
    const packet = Buffer.from(Uint8Array.from({length:32768},(_,i)=>pattern(i)))
    bases.forEach((n,i)=>packet.writeBigInt64LE(BigInt(n),32704+i*8))
    const sums = new Uint32Array(packet.length+1)
    for (let i=0; i<packet.length; ++i) sums[i+1] = sums[i] + (packet[i]===10)
    const expected = Buffer.alloc(32768)
    for (let k=0; k<4096; k++) {
      const off=k>>8, length=bases[(k>>5)&7]+(k&31)
      expected.writeBigInt64LE(BigInt(sums[off+length]-sums[off]),k*8)
    }
    for (const task of [fast,plain]) {
      const result = task.run(packet, expected.length)
      assert.equal(result.status,0)
      assert.deepEqual(Buffer.from(result.output), expected)
    }
  }
  const large = Buffer.alloc(1048576+1,10)
  const count = Buffer.alloc(8)
  count.writeBigInt64LE(BigInt(large.length))
  await compareRuns(readFileSync('bench/web/count.kn','utf8'),[[large,new Uint8Array(count)]],true)
  for (const args of ['-1,0,10','8193,0,10','8192,1,10','1,8192,10','1,-1,10','0,64,256','0,64,-1']) {
    const bad = await build(`task {buf b[8192];proc main(){
      number(1,countbyte(b,${args}));return 0;}}`,['--simd'])
    assert.deepEqual(bad.run(blank,128),{status:2,fault:true,output:blank},args)
  }
  console.log('98304 slice counts matched independent prefix sums')
}

async function prefixSlices() {
  const source = `task {
    buf a[256];
    proc main(){
      let n=read(0,a,0,len(a));
      number(1,cmpbytes.prefix(a,1,n-1));byte(1,10);
      number(1,sadbytes.prefix(a,1,n-1));byte(1,10);
      number(1,findbytes.prefix(a,1,n-1,4));byte(1,10);
      return 0;
    }
  }`
  const full = source.replaceAll('bytes.prefix(a,1,n-1)', 'bytes(a,1,a,0,n-1)')
    .replace('findbytes.prefix(a,1,n-1,4)', 'findbytes(a,1,n-1,a,0,4)')
  assert.ok(!full.includes('.prefix'))
  for (const flags of [[], ['--simd']]) {
    await build(full,flags)
    const image = readFileSync(binary)
    const task = await build(source,flags)
    assert.deepEqual(readFileSync(binary),image)
    for (let n=1; n<=256; n++) {
      const data=Buffer.alloc(n)
      for (let j=0; j<n; j++) data[j]=(j%(n%13+1)*197+n)&255
      const left=data.subarray(1), right=data.subarray(0,n-1)
      let sad=0
      for (let j=0; j<n-1; j++) sad+=Math.abs(left[j]-right[j])
      const at=n<5 ? -1 : data.indexOf(data.subarray(0,4),1)
      const answer=[Math.sign(left.compare(right)),sad,at<0 ? n : at].join('\n')+'\n'
      assert.deepEqual(task.run(data,128),{status:0,fault:false,output:encode(answer)})
      comparisons++
    }
  }
}

async function scans() {
  const code = `task {
    buf data[8192];
    proc main(){
      let n=read(0,data,0,len(data));
      let m=n-5;
      let key=data[0];
      number(1,findbyte(data,1,m,key));byte(1,10);
      number(1,rfindbyte(data,1,m,key));byte(1,10);
      number(1,countbyte(data,1,m,key));byte(1,10);
      number(1,countbyte(data,1,m,255));byte(1,10);
      number(1,findbytes(data,1,m,data,n-4,4));byte(1,10);
      number(1,cmpbytes(data,1,data,4,m));byte(1,10);
      number(1,sadbytes(data,1,data,4,m));byte(1,10);
      number(1,wrap_sum64(data,1,m-m%8));byte(1,10);
      return 0;
    }
  }`
  const rows = []
  for (const n of [...Array.from({length:69},(_,i)=>i),127,128,129,255,256,257,513,
                   2047,2048,2049,3967,3968,3969,4095,4096,4097,7936,8187]) {
    for (const k of [0,1,2,3]) {
      const data = Buffer.alloc(n+5, k===2 ? 255 : 0)
      if (k===1) data[0]=255
      if (k===3) {
        for (let i=0;i<data.length;i++) data[i]=(i*i*39+i*17+n)&255
        data[0]=data[Math.floor(n/2)+1]
        if (n>=4) data.copy(data,n+1,1,5)
      }
      const a=data.subarray(1,n+1), b=data.subarray(4,n+4)
      const off = idx => idx<0 ? n+1 : idx+1
      let sum=0n, sad=0
      for (let i=0;i+8<=n;i+=8) sum+=a.readBigUInt64LE(i)
      for (let i=0;i<n;i++) sad+=Math.abs(a[i]-b[i])
      const expected=[off(a.indexOf(data[0])),off(a.lastIndexOf(data[0])),
        a.filter(x=>x===data[0]).length,a.filter(x=>x===255).length,
        off(a.indexOf(data.subarray(n+1))),Math.sign(a.compare(b)),sad,BigInt.asUintN(64,sum)]
      rows.push([data,expected.join('\n')+'\n'])
    }
  }
  await compareRuns(code,rows,true)
  for (const expr of ['findbyte(b,8,0,256)','rfindbyte(b,-1,1,0)','countbyte(b,0,0,-1)',
      'findbytes.prefix(b,8,0,9)','cmpbytes.prefix(b,2,7)','sadbytes.prefix(b,0,-1)',
      'findbytes(b,1,0,b,9,0)','cmpbytes(b,1,b,2,7)','sadbytes(b,0,b,0,-1)',
      'utf8(b,8,1)','sum64(b,1,8)','wrap_sum64(b,0,7)','parse64(b,8,1)','putnum(b,7,-1)']) {
    const bad=await build(`task {buf b[8];proc main(){number(1,${expr});return 0;}}`)
    assert.deepEqual(bad.run(blank,128),{status:2,fault:true,output:blank},expr)
  }
}

async function textOps() {
  const prefix = `task {buf b[256];proc main(){
    let n=read(0,b,1,255);
    number(1,utf8(b,1,n));return 0;
  }}`
  const rows=[]
  for (const len of [0,1,14,15,16,17,31,32,63,64]) {
    for (const hex of ['80','c0af','c1bf','f5808080','eda080','e09f80','f08f8080','f4908080',
        'ff','c2','c241','e0a0','e1b341','f090','f09080','f0908041']) {
      const good = encode('a'.repeat(len)+'¢ࠀ퟿𐀀'+String.fromCodePoint(0x10ffff))
      rows.push([Buffer.concat([good,Buffer.from(hex,'hex')]),String(good.length+1)])
    }
    rows.push([encode('A'.repeat(len)),String(len+1)])
  }
  await compareRuns(prefix,rows,true)
  await compareRuns(readFileSync('examples/utf8.kn','utf8'),[
    [encode('Kern'),blank],[encode('☆'),blank],[Uint8Array.of(255),blank,1],
  ],true)
  const decimal=`task {buf b[40];proc main(){
    let n=read(0,b,0,40);
    try let x=parse64(b,0,n) else {number(1,errno());return 0;}
    let pos=putnum(b,0,x);
    write(1,b,0,pos);byte(1,10);
    let end=putnum(b,0,bitcast_u64(x));
    write(1,b,0,end);return 0;
  }}`
  await compareRuns(decimal, ['0','-0','-75','-22','0000000000000000001',String(lo),String(hi),
      '9223372036854775808','-9223372036854775809','999999999999999999x','00000000000000000000',
      '','-','+4',' 0','00x','4.0','3\n'].map(s=>{
    if (!/^-?[0-9]{1,19}$/.test(s)) return [encode(s),'22']
    const x=BigInt(s)
    return [encode(s),x<lo||x>hi ? '75' : `${x}\n${BigInt.asUintN(64,x)}`]
  }))
  const sum=`task {buf b[33];proc main(){
    let n=read(0,b,1,32);
    try let s=sum64(b,1,n) else {number(1,errno());return 0;}
    number(1,s);return 0;
  }}`
  const words = (...v)=>new Uint8Array(BigInt64Array.from(v).buffer)
  await compareRuns(sum,[[blank,'0'],[words(-75n),'-75'],[words(lo),String(lo)],
    [words(hi,1n,-1n),'75'],[words(lo,-1n,1n),'75'],[words(hi,lo),'-1'],[encode('x'),blank,2]])
  for (const stmt of ['byte(1,-1);','byte(1,256);','number(2,100);','number(1,-25);byte(1,0);']) {
    const bad = await build(`task {proc main(){${stmt} return 0;}}`)
    assert.deepEqual(bad.run(blank,3),{status:2,fault:true,output:blank})
  }
}

try {
  await linking()
  await io()
  await updates()
  await arithmetic()
  await boundaries()
  await storage()
  await floats()
  await scans()
  await prefixSlices()
  await countSlices()
  await textOps()
  await meshes()
  console.log(`${builds} stream modules, ${comparisons} native and reference comparisons passed`)
} finally {
  rmSync(dir,{recursive:true,force:true})
}
