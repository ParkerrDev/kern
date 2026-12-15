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

// The short arms follow the long counter's final widening, if present.
// Count only their loads and guards when checking the short paths.
function shortArms(body) {
  if (!body.includes('i8x16.sub')) return body
  const fold=body.indexOf('i64x2.extract_lane 1')
  assert.ok(fold>0)
  const end=body.indexOf('i64.extend_i32_u',fold)
  assert.ok(end>0)
  return body.slice(end)
}

// The fast path must consume only the two complete local reads, never
// the start expression or another count in an enclosing argument list.
async function movingFields() {
  for (const cap of [15,16,17,31,32,47,48,63,64,79,80,95,96,111,112,126,127,128,143,144,191,192,239,240,254,255,256,288]) {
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
      // One full load per reachable 16-byte group and a masked suffix.
      // Dynamic lengths also have four complete vectors in a separate branch.
      const groups = Math.floor(Math.min(cap,255)/16)
      const complete=cap>=256 ? 4 : 0
      assert.equal(shortArms(tally).includes('i64.const -49'),complete>0)
      assert.equal((shortArms(tally).match(/v128\.load\b/g) ?? []).length,groups ? groups+1+complete : 0)
      if (groups) assert.ok(tally.includes('block (result i32)'))
      assert.ok(tally.includes('call 0'))
      assert.equal(tally.includes('call 6'),cap<16)
      assert.equal(tally.includes('i8x16.sub'),cap>=256)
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
    if (cap===288) {
      // No lane may go missing or count twice, including in the
      // overlap with the final vector. Matches outside must be ignored.
      for (let n=16;n<256;n++) {
        const pos=16+n%16
        data.fill(255)
        data[pos-1]=data[pos+n]=0
        query(pos,n,0,0)
        for (let i=pos;i<pos+n;i++) {
          data[i]=0
          query(pos,n,0,1)
          data[i]=255
        }
      }
    }
    for (const n of [0,1,15,16,17,31,32,47,48,63,64,79,80,95,96,111,112,127,128,129,143,144,191,192,239,240,254,255,256,257,cap]) {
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

// The short path needs a proof about this binding in this procedure
// for each omitted guard. Check both sides of the exact capacity cutoff.
async function maskedFields() {
  const startGuards=body=>(body.match(/i64\.lt_u\s+if\s+;;[^\n]*\n\s+unreachable/g) ?? []).length
  const code = (cap,defs,size='n') => `task {
    buf b[${cap}];buf out[4];
    proc scan(x,y,n){
      ${defs}
      var i=0;
      while i<1 {
        store32(out,i*4,countbyte(b,start,${size},key));
        i=i+1;
      }
      return load32(out,0);
    }
    proc main(){return 0;}
  }`
  const simple = 'let start=bit(x,15);let key=bit(y,255);'
  const cases = [
    [270,simple,false,false],
    [269,simple,true,false],
    [142,simple,true,false],
    [141,simple,true,false],
    [127,'let start=bit(x,0);let key=bit(y,255);',false,false],
    [126,'let start=bit(x,1);let key=bit(y,511);',true,true],
    [142,'var start=bit(x,15);var key=bit(y,255);start=x;key=y;',true,true],
    [142,'let start;let key;if x==0 {start=bit(x,15);key=bit(y,255);} else {start=x;key=y;}',true,true],
    [142,'let start=bit(x,-1);let key=bit(y,-1);',true,true],
    [142,'let start=bit(x,15)+x;let key=bit(y,255)+y;',true,true],
  ]
  for (const [cap,defs,startTest,keyTest] of cases) {
    const src=dir+'/masked.kn',path=dir+'/masked.wasm'
    writeFileSync(src,code(cap,defs))
    execFileSync('./slop',['build',src,'--target','wasm32','--io','--export','scan','--simd','-o',path])
    const module=new WebAssembly.Module(readFileSync(path))
    const scan=(...args)=>new WebAssembly.Instance(module).exports.scan(...args.map(BigInt))
    if (process.env.KERN_WABT) {
      execFileSync('wasm-validate',[path])
      const wat=execFileSync('wasm2wat',[path],{encoding:'utf8'})
      const body=wat.split('(func (;0;)')[1].split('(func (;1;)')[0]
      assert.ok(body.includes('i8x16.bitmask'))
      assert.equal(startGuards(body)>0,startTest,defs)
      assert.equal(shortArms(body).includes('i64.gt_u'),keyTest,defs)
    }
    assert.equal(scan(0,0,16),16n)
    assert.throws(()=>scan(0,0,-1),WebAssembly.RuntimeError)
    assert.throws(()=>scan(0,0,2**32+16),WebAssembly.RuntimeError)
    if (defs===simple) {
      assert.equal(scan(15,256,cap-15),BigInt(cap-15))
      assert.throws(()=>scan(15,256,cap-14),WebAssembly.RuntimeError)
      assert.equal(scan(0,256,cap),BigInt(cap))
    }
    if (keyTest) assert.throws(()=>scan(1,256,16),WebAssembly.RuntimeError)
    if (startTest && cap===142 && defs!==simple) assert.throws(()=>scan(143,0,16),WebAssembly.RuntimeError)
    checks++
  }
  // The tiny path admits 15 bytes, the vector path 255. A mask on
  // the length can instead bound both paths with one comparison.
  for (const [cap,limit,guards] of [
    [141,null,1],[142,null,1],[254,null,1],[255,null,1],[256,null,1],
    [381,null,1],[382,null,0],[157,31,1],[158,31,0],[254,127,0],[382,255,0],
  ]) {
    const expr=limit===null ? 'n' : 'bit(n,'+limit+')'
    const defs='let start=bit(x,127);let key=bit(y,255);let size='+expr+';'
    const src=dir+'/cutoff.kn',path=dir+'/cutoff.wasm'
    writeFileSync(src,code(cap,defs,'size'))
    execFileSync('./slop',['build',src,'--target','wasm32','--io','--export','scan','--simd','-o',path])
    const module=new WebAssembly.Module(readFileSync(path))
    const run=n=>new WebAssembly.Instance(module).exports.scan(127n,0n,BigInt(n))
    if (process.env.KERN_WABT) {
      const wat=execFileSync('wasm2wat',[path],{encoding:'utf8'})
      const body=wat.split('(func (;0;)')[1].split('(func (;1;)')[0]
      assert.equal(startGuards(body),guards)
    }
    const last=cap-127
    assert.equal(run(last),BigInt(last))
    if (last===limit) assert.equal(run(last+1),0n)
    else assert.throws(()=>run(last+1),WebAssembly.RuntimeError)
    checks++
  }
  // The next procedure reuses the same slots with unmasked inputs.
  const src=dir+'/reuse.kn',path=dir+'/reuse.wasm'
  writeFileSync(src,code(270,simple).replace('proc main(){return 0;}',`
    proc unmasked(x,y,n){
      let start=x;let key=y;var i=0;
      while i<1 {
        store32(out,i*4,countbyte(b,start,n,key));
        i=i+1;
      }
      return load32(out,0);
    }
    proc main(){return 0;}`))
  execFileSync('./slop',['build',src,'--target','wasm32','--io','--export','scan','--export','unmasked','--simd','-o',path])
  const module=new WebAssembly.Module(readFileSync(path))
  const run=(x,y)=>new WebAssembly.Instance(module).exports.unmasked(x,y,16n)
  assert.equal(run(0n,0n),16n)
  assert.throws(()=>run(271n,0n),WebAssembly.RuntimeError)
  assert.throws(()=>run(0n,256n),WebAssembly.RuntimeError)
  checks++
}

// Local masks may limit a count even when the buffer is much larger.
// The short path must still reject a bad start or key and, for small
// buffers, a masked length just beyond capacity.
async function boundedLengths() {
  for (const [cap,mask] of [[16,31],[31,63],[47,47],[95,127],[127,255],[128,127],
    [256,0],[256,1],[256,7],[256,15],[256,16],[256,31],[256,48],[256,63],
    [256,80],[256,95],[256,111],[256,112],[256,127],[256,128],[256,255],
    [143,255],[191,255],[254,255],[255,512],[256,256],[288,511],
    [256,4294967327],[256,-1]]) {
    const src=dir+'/short.kn',path=dir+'/short.wasm'
    writeFileSync(src,`task {
      buf data[${cap}];
      proc scan(pos,width,key){
        let n=bit(width,${mask});
        data[${cap-1}]=1;
        var i=0;
        var hits=0;
        while i<1 {
          hits=countbyte(data,pos,n,key);
          i=i+1;
        }
        return hits;
      }
      proc main(){return 0;}
    }`)
    execFileSync('./slop',['build',src,'--target','wasm32','--io','--export','scan','--simd','-o',path])
    const module=new WebAssembly.Module(readFileSync(path))
    const fresh=()=>new WebAssembly.Instance(module).exports.scan
    const call=fresh()
    if (process.env.KERN_WABT) {
      execFileSync('wasm-validate',[path])
      const wat=execFileSync('wasm2wat',[path],{encoding:'utf8'})
      const body=wat.split('(func (;0;)')[1].split('(func (;1;)')[0]
      const bound=Math.min(cap,mask<0 ? cap : mask)
      const groups=Math.floor(Math.min(bound,255)/16)
      assert.ok(!/\bcall \d+/.test(body))
      assert.equal(body.includes('i8x16.sub'),bound>=256)
      const complete=bound>=256 ? 4 : 0
      assert.equal(shortArms(body).includes('i64.const -49'),complete>0)
      assert.equal((shortArms(body).match(/v128\.load\b/g) ?? []).length,groups ? groups+1+complete : 0)
      assert.ok(!wat.includes('(param i64 i64 i64 i64 i64)'))
    }
    const fault=(pos,width,key)=>assert.throws(()=>fresh()(pos,width,key),WebAssembly.RuntimeError)
    for (const width of [0n,1n,2n,15n,16n,17n,31n,32n,33n,47n,48n,49n,63n,64n,65n,127n,128n,129n,143n,144n,191n,192n,239n,240n,254n,255n,
      256n,...[16n,17n,32n,48n,64n].map(n=>2n**32n+n),2n**63n-1n,-1n,-(2n**63n)]) {
      const n=BigInt.asUintN(64,width&BigInt(mask))
      if (n>BigInt(cap)) fault(0n,width,0n)
      else {
        const last=BigInt(cap)-n
        assert.equal(call(last,width,1n),n ? 1n : 0n)
        assert.equal(call(last,width,0n),n ? n-1n : 0n)
        if (last>0n) assert.equal(call(last-1n,width,1n),0n)
        fault(last+1n,width,0n)
        fault(last,width,256n)
        fault(-1n,width,1n)
      }
      checks++
    }
  }
  // A deferred binding, a mutable slot and a longer expression can
  // have a larger value than the most recently evaluated mask.
  for (const init of [
    'var n=bit(width,31);n=width;',
    'let n;if width<32 {n=bit(width,31);} else {n=width;}',
    'let n=bit(width,31)+width;',
  ]) {
    const src=dir+'/wide.kn',path=dir+'/wide.wasm'
    writeFileSync(src,`task {buf b[256];proc scan(width,key){
      ${init}
      var i=0;var hits=0;
      while i<1 {hits=countbyte(b,0,n,key);i=i+1;}
      return hits;
    }proc main(){return 0;}}`)
    execFileSync('./slop',['build',src,'--target','wasm32','--io','--export','scan','--simd','-o',path])
    const module=new WebAssembly.Module(readFileSync(path))
    const call=n=>new WebAssembly.Instance(module).exports.scan(n,0n)
    assert.equal(call(256n),256n)
    assert.throws(()=>call(257n),WebAssembly.RuntimeError)
    checks++
  }
}

// The largest single-byte index is 127. Five parameters and eleven
// more locals fit after 112 slots. At 113 the helper must stay separate.
function countSlots() {
  const src=dir+'/slots.kn',path=dir+'/slots.wasm'
  for (const [slots,twice,other] of [[9,false,false],[112,false,false],[113,false,false],
                                     [9,true,false],[9,false,true]]) {
    let defs='',last='pos'
    for (let j=0;j<slots-9;j++) {
      defs+='let a'+j+'='+last+';'
      last='a'+j
    }
    const count='countbyte(b,begin,n,key)'
    const scan='(pos,n,key){'+defs+'let begin='+last+';var i=0;var hits=0;'+
      'while i<3 {hits=hits+'+count+(twice?'+'+count:'')+';i=i+1;}return hits;}'
    writeFileSync(src,'task {buf b[32768];proc scan'+scan+(other?'proc different'+scan:'')+
      'proc main(){return 0;}}')
    execFileSync('./slop',['build',src,'--target','wasm32','--io','--simd','--export','scan',
      ...(other ? ['--export','different'] : []),'-o',path])
    if (process.env.KERN_WABT) {
      execFileSync('wasm-validate',[path])
      const wat=execFileSync('wasm2wat',[path],{encoding:'utf8'})
      const caller=wat.split('(func (;0;)')[1].split('(func (;1;)')[0]
      const inline=slots<=112 && !twice && !other
      assert.equal(caller.includes('i8x16.sub'),inline)
      assert.equal((caller.match(/\bcall \d+/g) ?? []).length,inline?0:twice?2:1)
      assert.equal(wat.split('\n  (func ').filter(f=>f.includes('i8x16.sub')).length,1)
      const locals=caller.split('\n')[1].match(/\bi64\b/g) ?? []
      assert.equal(3+locals.length,slots+(inline?5:0))
      if (slots===112) assert.ok(caller.includes('local.set 127'))
    }
    const module=new WebAssembly.Module(readFileSync(path))
    const fresh=()=>new WebAssembly.Instance(module).exports
    const api=fresh()
    for (const name of other?['scan','different']:['scan']) {
      for (const n of [0n,16n,17n,32n,48n,64n,255n,256n,384n,513n,2047n,2048n,2049n,8064n,8065n,16128n,32767n]) {
        assert.equal(api[name](1n,n,0n),n*(twice?6n:3n))
        assert.equal(api[name](1n,n,255n),0n)
        checks+=2
      }
      for (const args of [[1n,32768n,0n],[1n,256n,256n],[1n,2n**32n+384n,0n],[-1n,256n,0n]]) {
        const instance=fresh()
        assert.throws(()=>instance[name](...args),WebAssembly.RuntimeError)
        assert.throws(()=>instance.scan(0n,256n,0n),WebAssembly.RuntimeError)
        checks+=2
      }
    }
  }
}

// A module has at most one SIMD helper for countbyte. A caller outside
// the long arm must keep that helper valid even for a zero length.
async function longCounts() {
  const cap=16384
  const loop=`proc scan(pos,n,key){
    var i=0;var hits=0;
    while i<1 {hits=countbyte(data,pos,n,key);i=i+1;}
    return hits;
  }`
  const other='proc any(pos,n,key){return countbyte(data,pos,n,key);}'
  for (const procs of [loop,loop+other,other+loop]) {
    const mixed=procs!==loop
    const src=dir+'/long.kn',path=dir+'/long.wasm'
    writeFileSync(src,`task {
      buf data[${cap}];
      ${procs}
      proc fill(){
        var i=0;
        while i<len(data){data[i]=bit(i*37+3,255);i=i+1;}
        return 0;
      }
      proc main(){return 0;}
    }`)
    execFileSync('./slop',['build',src,'--target','wasm32','--io','--simd','--export','scan',
      '--export','fill',...(mixed ? ['--export','any'] : []),'-o',path])
    if (process.env.KERN_WABT) {
      execFileSync('wasm-validate',[path])
      const wat=execFileSync('wasm2wat',[path],{encoding:'utf8'})
      const helpers=wat.split(/\n  \(func /).filter(f=>f.includes('i8x16.sub'))
      assert.equal(helpers.length,1)
      assert.equal(helpers[0].includes('i32.load8_u'),mixed)
      const threshold=helpers[0].match(/i32\.const (512|2048)\s+i32\.ge_u\s+if/)
      assert.equal(threshold?.[1],mixed?'512':'2048')
    }
    const module=new WebAssembly.Module(readFileSync(path))
    const fresh=()=>new WebAssembly.Instance(module).exports
    const api=fresh()
    const lengths=[0,1,15,16,17,63,112,127,...Array.from({length:513},(_,i)=>128+i),
      1023,1024,...Array.from({length:33},(_,i)=>2032+i),4096,8063,8064,8065,8079,8080,8191,8192,16127,16128,16129,16383,cap]
    for (const n of lengths) {
      const args=[BigInt(cap-n),BigInt(n),0n]
      assert.equal(api.scan(...args),BigInt(n))
      if (mixed) assert.equal(api.any(...args),BigInt(n))
      checks++
    }
    api.fill()
    for (const n of lengths) {
      // Count the final byte's key. There is one match per 256 bytes.
      const key=BigInt(((cap-1)*37+3)&255)
      const args=[BigInt(cap-n),BigInt(n),key]
      const expected=BigInt(Math.ceil(n/256))
      assert.equal(api.scan(...args),expected)
      if (mixed) assert.equal(api.any(...args),expected)
      checks++
    }
    for (const args of [[-1,128,0],[cap-127,128,0],[0,cap+1,0],[0,128,-1],[0,384,256],
      [1,cap,0],[cap-255,256,0],[0,2**32+255,0],[0,2**32+128,0],[0,-1,0],[0,-(1n<<63n),0],[1n<<62n,384,0]]) {
      assert.throws(()=>fresh().scan(...args.map(BigInt)),WebAssembly.RuntimeError)
      if (mixed) assert.throws(()=>fresh().any(...args.map(BigInt)),WebAssembly.RuntimeError)
      checks++
    }
  }
}

// A search can produce the start offset for either the inline count
// or its shared helper. A miss returns the end of the searched prefix.
async function afterRun() {
  const code=`task {
    buf data[544];buf mask[32];buf header[8];buf out[8];
    proc main(){
      if read(0,header,0,8)!=8 {return 1;}
      if read(0,data,0,len(data))!=len(data) {return 1;}
      mask[0]=1;
      let n=load32(header,0);
      let key=load32(header,4);
      var i=0;
      while i<1 {
        store64(out,0,bitcast_u64(countbyte(data,findrun(data,0,256,mask,2),n,key)));
        i=i+1;
      }
      write(1,out,0,8);
      return 0;
    }
  }`
  const packet=Buffer.alloc(552), data=packet.subarray(8)
  for (const simd of [false,true]) {
    const task=await build(code,simd)
    for (const pos of [0,1,15,16,31,127,128,239,254,255,256]) {
      data.fill(255)
      data.fill(0,pos,pos+2)
      const start=pos<255 ? pos : 256
      for (const n of [0,15,16,127,128,129,240,254,255,256,257,544-start,545-start]) {
        for (const key of [0,255,256]) {
          packet.writeUInt32LE(n,0)
          packet.writeUInt32LE(key,4)
          const got=task.run(packet,8)
          if (key>255 || start+n>data.length) {
            assert.deepEqual(got,{status:2,fault:true,output:new Uint8Array()})
          } else {
            const hits=data.subarray(start,start+n).filter(v=>v===key).length
            assert.deepEqual(got,{status:0,fault:false,output:bytes([hits])})
          }
          checks++
        }
      }
    }
  }
}

async function storeOrder() {
  for (const expr of [
    'countbyte(b,touch(),n,key)',
    'countbyte(b,start,n,touch())',
    'countbyte(b,start,n,key)+touch()',
    'load32(b,touch())',
    'touch()',
  ]) {
    for (const i of [1n,1n<<62n]) {
      const program=`task {buf b[256];buf out[4];
        proc touch(){b[0]=b[0]+1;return 0;}
        proc test(i){
          let start=bit(i,15);let n=16;let key=bit(i,255);
          var j=0;
          while j<1 {
            store32(out,i*4,${expr});
            j=j+1;
          }
          return n+start+key;
        }
        proc main(){
          if countbyte(b,0,16,0)!=16{return 1;}
          return test(${i});
        }
      }`
      const task=await build(program)
      const api=new WebAssembly.Instance(task.module).exports
      const before=new Uint8Array(api.memory.buffer).slice()
      assert.throws(()=>api.run(0n,0n),WebAssembly.RuntimeError,expr)
      // A trap discards stream output. Inspect the first private byte
      // directly to distinguish a skipped operand from an evaluated one.
      const after=new Uint8Array(api.memory.buffer)
      assert.equal(after[80]-before[80],i===1n?1:0,expr)
      checks++
    }
  }
}

try {
  await maskedFields()
  await boundedLengths()
  countSlots()
  await longCounts()
  await afterRun()
  await storeOrder()
  await narrowStores()
  await movingFields()
  await variableExpressions()
  await sizes()
  await expressions()
  console.log(checks,'fixed, moving and fallback counts checked')
} finally {
  rmSync(dir,{recursive:true,force:true})
}
