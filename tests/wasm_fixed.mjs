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

// The fast path must consume only the two complete local reads, never
// the start expression or another count in an enclosing argument list.
async function movingFields() {
  for (const cap of [15,16,17,31,63,126,127,128,272]) {
    const source = `task {
      buf data[${cap}]; buf hdr[24]; buf out[8]; buf calls[1];
      proc at(pos){calls[0]=calls[0]+1;return pos;}
      proc tally(pos,n,key){
        var j=0;
        var total=0;
        while j<2 {
          var k=0;
          while k<2 {
            total=total+countbyte(data,at(pos),n,key);
            k=k+1;
          }
          j=j+1;
        }
        return total;
      }
      proc main(){
        if read(0,hdr,0,24)!=24{return 1;}
        if read(0,data,0,len(data))!=len(data){return 1;}
        let pos=bitcast_i64(load64(hdr,0));
        let n=bitcast_i64(load64(hdr,8));
        let key=bitcast_i64(load64(hdr,16));
        store32(out,0,tally(pos,n,key));
        store32(out,4,calls[0]);
        write(1,out,0,8);
        return 0;
      }
    }`
    const simd = await build(source)
    if (process.env.KERN_WABT) {
      const wat = execFileSync('wasm2wat',[dir+'/fixed.wasm'],{encoding:'utf8'})
      const tally = wat.split('(func (;1;)')[1].split('(func (;2;)')[0]
      assert.equal(tally.includes('i8x16.bitmask'),cap>=16)
      assert.ok(tally.includes('call 0') && tally.includes('call 6'))
    }
    const packet = Buffer.alloc(24+cap), result = Buffer.alloc(8)
    const data = packet.subarray(24)
    result.writeUInt32LE(4,4)
    function query(pos,n,key,expected=null) {
      ;[pos,n,key].forEach((v,i)=>packet.writeBigInt64LE(BigInt(v),i*8))
      const got=simd.run(packet,8)
      if (expected===null) assert.deepEqual(got,{status:2,fault:true,output:new Uint8Array()})
      else {
        result.writeUInt32LE(4*expected)
        assert.equal(got.status,0)
        assert.deepEqual(Buffer.from(got.output),result)
      }
      checks++
    }
    for (let n=0;n<=cap;n++) {
      const pos=cap-n
      data.fill(255)
      query(pos,n,255,n)
      query(pos,n,0,0)
      data.fill(0)
      query(pos,n,0,n)
      for (let i=0;i<cap;i++) data[i]=i%5===1?10:0
      query(pos,n,10,data.subarray(pos).filter(x=>x===10).length)
    }
    for (const n of [0,1,15,16,17,31,32,63,64,96,112,127,128,cap]) {
      query(cap+1-n,n,0)
      query(0,n+2**32,0)
      if (n<=cap) for (const bad of [-1,256,2**32,2n**62n]) query(0,n,bad)
      for (const bad of [-1,2**32,2n**62n]) query(bad,n,0)
    }
    query(0,-1,255)
  }
}

async function variableExpressions() {
  const source = (expression,extra='')=>`task {
    buf b[160]; buf out[8];
    proc main(){
      if read(0,b,0,len(b))!=len(b){return 1;}
      var i=0;
      var n=16;
      let key=10;
      ${extra}
      while i<2 {
        store32(out,4*i,${expression});
        n=n+1;
        i=i+1;
      }
      write(1,out,0,8);
      return 0;
    }
  }`
  const data=new Uint8Array(160).fill(10)
  const extra=Array.from({length:130},(_,i)=>
    'let pad'+i+'='+(i?'pad'+(i-1):'key')+';').join('')+'let late=pad129;'
  for (const [expr,want,locals=''] of [
    ['countbyte(b,i,n,key)',[16,17]],
    ['countbyte(b,i,n,key)+countbyte(b,i,n,key)',[32,34]],
    ['countbyte(b,countbyte(b,i,n,key),n,key)',[16,17]],
    ['countbyte(b,0,countbyte(b,i,n,key),key)',[16,17]],
    ['countbyte(b,0,n,countbyte(b,i,n,key))',[0,0]],
    ['countbyte(b,0,n+1,key)',[17,18]],
    ['countbyte(b,0,n,key+1)',[0,0]],
    ['countbyte(b,i,n,late)',[16,17],extra],
    ['countbyte(b,0,n,key/(1-i))',null],
    ['countbyte(b,0,n,key)+4294967296',null]
  ]) {
    const got=(await build(source(expr,locals))).run(data,8)
    if (want===null) assert.deepEqual(got,{status:2,fault:true,output:new Uint8Array()})
    else assert.deepEqual(got,{status:0,fault:false,output:new Uint8Array(new Uint32Array(want).buffer)},expr)
    checks++
  }
}

// A direct load32 or countbyte fits u32. Any other expression still
// has to pass the value check. Both paths must check the destination.
async function narrowStores() {
  const count='countbyte(b,0,len(b),255)'
  const load='load32(b,0)'
  const input=new Uint8Array(8).fill(255)
  const cases=[
    [count,8,true],['(('+count+'))',8,true],[load,0xffffffff,true],
    ['countbyte(b,0,0,0)',0,true],['load32(b,4)',0xffffffff,true],
    [count+'+4294967287',0xffffffff,false],
    [count+'+4294967288',null,false],[count+'-9',null,false],
    [load+'+1',null,false],['1+'+load,null,false],['-('+load+')',null,false],
    [count+'*536870912',null,false],['('+count+'+4294967296)/1',null,false],
    ['bitcast_i64(4294967296u)',null,false],[load+'+'+count,null,false],
    ['load32(b,5)',null,true],['countbyte(b,1,8,255)',null,true],
    ['countbyte(b,0,0,256)',null,true],
    [load,null,true,'1'],[count,null,true,'-1'],[count,null,true,'4294967296']
  ]
  for (const [expr,want,narrow,index='0'] of cases) {
    const source=`task {
      buf b[8]; buf out[4];
      proc main(){
        if read(0,b,0,8)!=8{return 1;}
        if countbyte(b,0,8,255)!=8{return 1;}
        store32(out,${index},${expr});
        write(1,out,0,4);
        return 0;
      }
    }`
    for (const simd of [false,true]) {
      const runner=await build(source,simd)
      if (process.env.KERN_WABT) {
        const wat=execFileSync('wasm2wat',[dir+'/fixed.wasm'],{encoding:'utf8'})
        const before=wat.split('i64.store32')[0]
        assert.ok(before.length<wat.length)
        assert.equal(before.includes('i64.shr_u'),!narrow,expr)
      }
      const got=runner.run(input,4)
      if (want===null) assert.deepEqual(got,{status:2,fault:true,output:new Uint8Array()},expr)
      else assert.deepEqual(got,{status:0,fault:false,output:new Uint8Array(new Uint32Array([want]).buffer)},expr)
      checks++
    }
  }
}

try {
  await narrowStores()
  await movingFields()
  await variableExpressions()
  await sizes()
  await expressions()
  console.log(checks,'fixed, moving and fallback counts checked')
} finally {
  rmSync(dir,{recursive:true,force:true})
}
