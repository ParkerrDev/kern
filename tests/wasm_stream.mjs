import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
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

async function build(source) {
  writeFileSync(file, source+'\n')
  command('./kern',['check', ...flags])
  command('./kern',['build', ...flags,'-o',binary])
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
async function io() {
  const stream = await build(copy)
  await assert.rejects(loadKern(stream.module),TypeError)
  await assert.rejects(loadKernStream(readFileSync('docs/web/ripples.wasm')),TypeError)
  const input = Uint8Array.from({length:147001}, (_,i) => i*31)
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
  for (const flag of ['--batch','--simd','--opt','--net','--parallel','--raw','--workers','--spawn','--files']) {
    reject(copy,[flag])
  }
  for (const stmt of ['say("oops");','close(0);','number(1,42);','byte(1,2);','fail("x");']) {
    reject(`task { proc main(){ ${stmt} return 0; } }`)
  }
  reject('task {proc main(){return argc();}}')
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

try {
  await io()
  await arithmetic()
  await boundaries()
  await storage()
  await floats()
  console.log(`${builds} stream modules, ${comparisons} native and reference comparisons passed`)
} finally {
  rmSync(dir,{recursive:true,force:true})
}
