// Compare checked searches with a bytewise oracle on the same packets.
import assert from 'node:assert/strict'
import {execFileSync, spawnSync} from 'node:child_process'
import {mkdtempSync, readFileSync, rmSync, writeFileSync} from 'node:fs'
import {loadKernChunks} from '../docs/web/chunks.mjs'

const dir = mkdtempSync('build/skip-')
const size = 176
const source = dir+'/search.kn'
const main = `
  proc main(){
    var n=0;
    while true {
      let got=read(0,input,n,len(input)-n);
      if got==0 { return n; }
      n=n+got;
      if n==len(input) {
        if chunk(n)!=0 { return 1; }
        n=0;
      }
    }
    return 0;
  }`
function program(wasm) {
  return `task {
    buf input[${size}];
    buf out[8];
    var step;
    proc take(i){
      if step!=i { return -1; }
      step=step+8;
      return bitcast_i64(load64(input,i));
    }
    proc chunk(n){
      if n!=len(input) { return 1; }
      step=0;
      let at=findbyte(input,take(0),take(8),take(16),take(24));
      if step!=32 { return 1; }
      store64(out,0,bitcast_u64(at));
      write(1,out,0,8);
      return 0;
    }
    ${wasm?'proc main(){return 0;}':main}
  }`
}

function packet(data,args) {
  const buf=Buffer.from(data)
  args.forEach((v,i)=>buf.writeBigInt64LE(BigInt(v),8*i))
  return buf
}

const high=(1n<<63n)-1n
const invalid=[[-1,0,0,0],[size+1,0,0,0],[size,1,0,1],[0,-1,0,0],[0,0,256,0],
  [0,0,-1,0],[0,0,0,-1],[size,0,0,-1],[0,64,0,-1],[0,64,0,-(1n<<63n)],
  [2**32,1,0,2],[0,2**32,0,2],[0,8,2**32,0],[size-1,high,0,high]]
  .map(args=>packet(Buffer.alloc(size),args))
const packets=[],answers=[]
function query(data,start,n,c,skip) {
  const args=[start,n,c,skip]
  let remaining=BigInt(skip), at=start
  while (at<start+n) {
    if (data[at]===c && remaining--===0n) break
    at++
  }
  packets.push(packet(data,args))
  const result=Buffer.alloc(8)
  result.writeBigInt64LE(BigInt(at))
  answers.push(result)
}

for (const stride of [1,2,7,16,33,157]) {
  const data=Buffer.alloc(size)
  for (let at=32;at<size;at+=stride) data[at]=255
  for (let start=32;start<48;start++) {
    for (const n of [0,1,7,15,16,17,31,32,33,64,65,size-start]) {
      for (const skip of [0,1,2,7,15,16,17,Math.max(0,n-1),n,2**32,high]) {
        query(data,start,n,255,skip)
      }
      query(data,start,n,0,1)
      query(data,start,n,127,0)
    }
  }
}
query(Buffer.alloc(size),size,0,0,0)

function native() {
  writeFileSync(source,program(false))
  const input=Buffer.concat(packets), expected=Buffer.concat(answers)
  for (const arm of [false,true]) for (const optimize of [false,true]) {
    const exe=dir+'/search'
    execFileSync(arm?'./kern-cross':'./kern',['build',source,'--io','--no-solver',
      ...(optimize?['--opt']:[]),...(arm?['--target','aarch64']:[]),'-o',exe])
    const call=arm?['qemu-aarch64-static',[exe]]:[exe,[]]
    const actual=execFileSync(...call,{input,timeout:30000})
    assert.ok(actual.equals(expected))
    for (const bytes of invalid) {
      const trial=spawnSync(...call,{input:bytes,timeout:5000})
      assert.equal(trial.status,2)
      assert.equal(trial.stdout.length,0)
    }
  }
}

async function wasm() {
  writeFileSync(source,program(true))
  for (const vector of [false,true]) {
    const path=dir+'/search.wasm'
    execFileSync('./kern',['build',source,'--target','wasm32','--io','--stream','--chunks',
      ...(vector?['--simd']:[]),'-o',path])
    if (process.env.KERN_WABT) execFileSync('wasm-validate',[path])
    const task=await loadKernChunks(readFileSync(path))
    const session=task.open({outputLimit:8})
    for (const [i,bytes] of packets.entries()) {
      const result=session.push(bytes)
      assert.ok(!result.status && !result.fault && answers[i].equals(result.output),String(i))
    }
    assert.equal(session.finish().status,0)
    for (const bytes of invalid) {
      const trial=task.open({outputLimit:8})
      assert.deepEqual(trial.push(bytes),{status:2,fault:true,output:new Uint8Array()})
    }
  }
}

try {
  if (process.argv[2]==='wasm') await wasm()
  else native()
  console.log(packets.length+invalid.length,'findbyte skip checks per',process.argv[2]||'native','build')
} finally {
  rmSync(dir,{recursive:true,force:true})
}
