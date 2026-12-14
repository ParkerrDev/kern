// Differential checks through the public step ABI, including overlapping
// slices and partial vectors whose next physical byte is a tempting match.
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {mkdtempSync, readFileSync, rmSync, writeFileSync} from 'node:fs'
import {loadKernChunks} from '../docs/web/chunks.mjs'

const dir = mkdtempSync('build/findbytes-')
const size = 512
const source = `task {
  buf input[${size}];
  buf out[8];
  proc chunk(n) {
    if n!=len(input) { return 1; }
    let at=findbytes(input,bitcast_i64(load64(input,0)),bitcast_i64(load64(input,8)),
                     input,bitcast_i64(load64(input,16)),bitcast_i64(load64(input,24)));
    store64(out,0,bitcast_u64(at));
    write(1,out,0,8);
    return 0;
  }
  proc main(){return 0;}
}`

async function compile(simd) {
  const file = dir+'/match.kn', path=dir+'/match.wasm'
  writeFileSync(file,source)
  execFileSync('./kern',['build',file,'--target','wasm32','--io','--stream','--chunks',
    ...(simd?['--simd']:[]),'-o',path])
  if (process.env.KERN_WABT) {
    execFileSync('wasm-validate',[path])
    const wat=execFileSync('wasm2wat',[path],{encoding:'utf8'})
    assert.equal(wat.includes('i8x16.bitmask'),simd)
    assert.equal(wat.match(/v128\.load offset=1\b/g)?.length ?? 0,simd ? 4 : 0)
    assert.ok(wat.includes('i32.load16_u'))
  }
  return loadKernChunks(readFileSync(path))
}

async function suite() {
  const tasks=[await compile(false),await compile(true)]
  const sessions=tasks.map(task=>task.open({outputLimit:8}))
  const data=Buffer.alloc(size)
  let checks=0
  function query(start,n,offset,width) {
    const args=[start,n,offset,width]
    args.forEach((v,i)=>data.writeBigInt64LE(BigInt(v),8*i))
    const at=data.subarray(start,start+n).indexOf(data.subarray(offset,offset+width))
    const expected=BigInt(start+(at<0?n:at))
    for (const session of sessions) {
      const {status,fault,output}=session.push(data)
      assert.ok(!status && !fault && output.length===8)
      assert.equal(new DataView(output.buffer,output.byteOffset).getBigInt64(0,true),expected,String(args))
      checks++
    }
  }
  for (let align=0;align<16;align++) {
    const start=32+align
    for (const width of [0,1,2,3,4,8,15,16,17,31,32,33,63,65]) {
      const key=size-width
      for (const extra of [-1,0,1,14,15,16,17,30,31,32,47,48,63,64,127]) {
        const n=Math.max(0,width+extra)
        data.fill(42)
        // When the width exceeds two, every candidate has the right
        // endpoints. The first correct interior can be in any group.
        if (width) data[key+Math.floor(width/2)]=255
        query(start,n,key,width)
        data.copy(data,start+Math.max(0,extra),key)
        query(start,n,key,width)
        query(start,n,start+Math.max(0,extra),width)
        data.fill(42)
        query(start,n,key,width)
      }
    }
  }
  for (let lane=0;lane<16;lane++) {
    for (let width=1;width<=64;width++) {
      const start=size-96, key=64+lane
      data.fill(0)
      for (let j=0;j<width;j++) data[key+j]=(j*73+37)&255
      data.copy(data,start+16+lane,key,key+width)
      query(start,96,key,width)
      query(start,16+lane+width-1,key,width)
      data.copy(data,start+lane,key,key+width)
      query(start,96,key,width)
    }
  }
  // Every position in three groups of 64 starts, and the first tail.
  // The slice ends at the physical buffer boundary. An earlier match
  // must win even if another mask or the scalar tail would also match.
  const key=32
  for (let align=0;align<16;align++) {
    const start=256+align, n=size-start
    for (let at=0;at<=208;at++) {
      data.fill(13)
      data[key+1]=10
      data[start+at+1]=10
      data[size-1]=10
      query(start,n,key,2)
      query(start,at+2,key,2)
      query(start,at+1,key,2)
    }
    for (const count of [63,64,65,79,80,127,128,129,191,192,193]) {
      data.fill(255)
      data[key+1]=0
      query(start,count+1,key,2)
      data[start+count]=0
      query(start,count+1,key,2)
      query(start,count+1,start+count-1,2)
    }
  }
  query(size,0,size,0)
  for (const session of sessions) assert.equal(session.finish().status,0)
  for (const args of [[-1,0,0,0],[size+1,0,0,0],[size,1,0,0],[0,-1,0,0],
      [0,0,size+1,0],[0,0,size,1],[0,1,-1,2],[0,0,0,-1],
      [0,2**32,0,1],[2**32,5,0,1],[0,0,0,2**32+1],[0,0,2**32,0]]) {
    args.forEach((v,i)=>data.writeBigInt64LE(BigInt(v),8*i))
    for (const task of tasks) {
      const session=task.open({outputLimit:8})
      assert.deepEqual(session.push(data),{status:2,fault:true,output:new Uint8Array()},String(args))
      assert.throws(()=>session.finish(),/closed/)
      checks++
    }
  }
  console.log(checks,'pattern search and rejection checks passed')
}

try {
  await suite()
} finally {
  rmSync(dir,{recursive:true,force:true})
}
