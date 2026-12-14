// Exercise the compiler's short countbyte path through the public stream ABI.
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {mkdtempSync, readFileSync, rmSync, writeFileSync} from 'node:fs'
import {loadKernStream} from '../docs/web/kern.mjs'

const dir = mkdtempSync('build/wasm-fixed-')
const input = new Uint8Array(272)
const keys = [0, 10, 127, 128, 255]
const bytes = (rows) => new Uint8Array(BigUint64Array.from(rows, BigInt).buffer)
let checks = 0

async function build(code, vector = true) {
  const source = dir + '/fixed.kn', binary = dir + '/fixed.wasm'
  writeFileSync(source, code)
  execFileSync('./kern', ['build', source, '--target', 'wasm32', '--io', '--stream',
    ...(vector ? ['--simd'] : []), '-o', binary])
  if (process.env.KERN_WABT) execFileSync('wasm-validate', [binary])
  return loadKernStream(readFileSync(binary))
}

function program(width) {
  return `task {
    buf data[272];
    buf out[128];
    proc probe(i,key){return countbyte(data,i,${width},key);}
    proc main(){
      if read(0,data,0,len(data))!=len(data){return 1;}
      var i=0;
      while i<16 {
        store64(out,8*i,bitcast_u64(probe(128+i,data[0])));
        i=i+1;
      }
      write(1,out,0,len(out));
      return 0;
    }
  }`
}

async function sizes() {
  for (let n=15; n<=129; n++) {
    const task = await build(program(n))
    for (const key of keys) {
      for (const pattern of [()=>key, ()=>key^255, i=>i%7===0?key:(i*37)&255]) {
        for (let i=0; i<input.length; i++) input[i]=pattern(i)
        input[0]=key
        const rows = Array.from({length:16}, (_,i)=>
          input.subarray(128+i,128+i+n).filter(v=>v===key).length)
        assert.deepEqual(task.run(input,128),{status:0,fault:false,output:bytes(rows)},String(n))
        checks+=rows.length
      }
    }
  }
  if (process.env.KERN_WABT) {
    for (const n of [15,16,31,64,127,128,129]) {
      await build(program(n))
      const wat = execFileSync('wasm2wat',[dir+'/fixed.wasm'],{encoding:'utf8'})
      const probe = wat.split('(func (;0;)')[1].split('(func (;1;)')[0]
      const fixed = n>=16 && n<=128
      assert.equal(probe.includes('call '),!fixed)
      if (fixed) {
        assert.equal((probe.match(/v128.load/g)??[]).length,Math.ceil(n/16))
        assert.ok(!wat.includes('i8x16.sub'))
      }
    }
  }
}

async function expressions() {
  const nested = 'countbyte(b,1,31,10)'
  const source = (expr)=>`task {buf b[128]; buf out[8];
    proc main(){
      if read(0,b,0,len(b))!=len(b){return 1;}
      store64(out,0,bitcast_u64(${expr}));write(1,out,0,8);return 0;
    }}`
  const data = new Uint8Array(128).fill(10)
  data[0] = 1
  for (const [args,want] of [
    ['0,16,10',15], ['0,128,10',127], ['97,31,10',31],
    ['0,16+dataKey,10',16], ['0,dataKey+64,10',64], ['0,64+0,10',63],
    ['0,64,dataKey+9',63], ['0,64,10+0',63], ['0,64,20/2',63],
    [`0,${nested},10`,30], [`0,64,${nested}-21`,63], [`${nested},32,10`,32],
    ['0,64,256',null], ['0,31,-1',null], ['0,64,4294967306',null],
    ['-1,32,10',null], ['98,31,10',null], ['1,128,10',null],
    ['4294967296,16,10',null], ['0,4294967360,10',null],
    ['0,64+128,10',null], ['0,64,10/(dataKey-1)',null]
  ]) {
    const code=source('countbyte(b,'+args.replaceAll('dataKey','b[0]')+')')
    const expected=want===null?{status:2,fault:true,output:new Uint8Array()}:
      {status:0,fault:false,output:bytes([want])}
    for (const vector of [true,false]) {
      assert.deepEqual((await build(code,vector)).run(data,8),expected,args)
      checks++
    }
  }
  // A field larger than its buffer must trap even when followed by
  // another buffer large enough for the physical load.
  for (const first of ['0', 'other[0]', 'countbyte(other,0,32,1)']) {
    const task = await build(`task {buf b[16]; buf other[256];proc main(){
      number(1,countbyte(b,${first},17,other[1]));return 0;}}`)
    assert.deepEqual(task.run(input,8),{status:2,fault:true,output:new Uint8Array()})
    checks++
  }
  const alias=await build(`task {buf b[128];proc main(){
    borrow a=b {borrow x=a {number(1,countbyte(x,0,len(x),0));}}
    return 0;}}`)
  assert.deepEqual(alias.run(input,8),{status:0,fault:false,output:new TextEncoder().encode('128')})
  checks++
  const code=source('countbyte(b,0,63,10)+countbyte(b,2,b[0]+63,10)')
  assert.deepEqual((await build(code)).run(data,8),{status:0,fault:false,output:bytes([126])})
  checks++
}

try {
  await sizes()
  await expressions()
  console.log(checks,'fixed and fallback counts checked')
} finally {
  rmSync(dir,{recursive:true,force:true})
}
