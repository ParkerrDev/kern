// Compare entire buffers, including the untouched prefix, boundary byte
// immediately after the slice and the exact extent of zero filling.
import assert from 'node:assert/strict'
import {spawnSync} from 'node:child_process'
import {mkdtempSync, readFileSync, rmSync, writeFileSync} from 'node:fs'
import {loadKernChunks} from '../docs/web/chunks.mjs'

const dir = mkdtempSync('build/dropbefore-')
const file = 'tests/dropbefore.kn', target = ['--target','wasm32','--io','--stream','--chunks']
const packet = Buffer.alloc(288), inputs = [], answers = []
let checks = 0
function run(cmd,args,input,expected=0) {
  const result = spawnSync(cmd,args,{input,timeout:30000,maxBuffer:8<<20})
  assert.equal(result.status,expected,String(result.error ?? result.stderr))
  return result
}
function args(start,n,x,y) {
  for (const [i,value] of [start,n,x,y].entries()) packet.writeBigInt64LE(BigInt(value),8*i)
}
async function build(simd) {
  const path = dir + '/probe.wasm'
  run('./kern',['build',file,...target,...(simd?['--simd']:[]),'-o',path])
  if (process.env.KERN_WABT) {
    run('wasm-validate',[path])
    const wat = run('wasm2wat',[path]).stdout.toString()
    assert.equal(wat.includes('i8x16.swizzle'),simd)
  }
  const task = await loadKernChunks(readFileSync(path))
  if (simd) {
    // A task list and all 256 shuffle controls share a passive segment.
    const {memory,outputOffset,step} = new WebAssembly.Instance(task.module).exports
    assert.equal(step(0n,0n),0n)
    const controls = new Uint8Array(memory.buffer,outputOffset.value-2048,2048)
    for (let mask=0; mask<256; mask++) {
      const keep = [0,1,2,3,4,5,6,7].filter(i=>!(mask & (1<<i)))
      assert.deepEqual([...controls.subarray(8*mask,8*mask+keep.length)],keep)
    }
  }
  return task
}

function validate(tasks) {
  const sessions = tasks.map(app=>app.open({outputLimit:packet.length}))
  function check(start,n,x,y,save=false) {
    args(start,n,x,y)
    const expected = Buffer.from(packet)
    let pos = start
    for (let i=start; i<start+n; i++) {
      if (packet[i] !== x || i+1 === start+n || packet[i+1] !== y) expected[pos++] = packet[i]
    }
    expected.fill(0,pos,start+n)
    expected.writeBigInt64LE(BigInt(pos-start))
    for (const session of sessions) {
      const result = session.push(packet)
      assert.ok(!result.status && !result.fault && expected.equals(result.output),String([start,n,x,y,checks]))
      checks++
    }
    if (save) {
      inputs.push(Buffer.from(packet))
      answers.push(expected)
    }
  }
  // All binary words of 16 lanes, each with an adjacent successor.
  // Equal keys exercise overlapping drops and an entirely empty group.
  for (let bits=0; bits<65536; bits++) {
    for (let i=0; i<16; i++) packet[32+i] = (bits>>i)&1
    packet[48] = 1
    check(32,17,1,1)
    check(32,17,0,1)
  }
  for (let align=0; align<16; align++) {
    const start = 32+align
    for (const n of [0,1,2,7,8,9,15,16,17,18,31,32,33,63,64,65,66,127,128,129,packet.length-start]) {
      for (const [x,y] of [[0,255],[255,0],[13,10],[139,139]]) {
        packet.fill(51)
        for (let i=0; i<n; i++) packet[start+i] = i%3 ? x : y
        if (n) packet[start+n-1] = x
        if (start+n < packet.length) packet[start+n] = y
        check(start,n,x,y,true)
      }
    }
  }
  for (let k=0; k<256; k++) {
    packet.fill(12)
    const j=32+(k%192)
    packet[j]=k
    packet[j+1]=255-k
    check(32,256,k,255-k,true)
  }
  check(packet.length,0,255,255,true)
  for (const session of sessions) assert.equal(session.finish().status,0)
}

function failures(tasks) {
  const invalid = []
  for (const bad of [-1n,1n<<32n,1n<<62n,-(1n<<63n)]) {
    invalid.push([bad,0,0,1],[32,bad,0,1],[32,0,bad,0],[32,0,1,bad])
  }
  invalid.push([289,0,1,1],[288,1,1,1],[32,257,1,1],[32,17,256,0],[32,17,0,256])
  for (const row of invalid) {
    packet.fill(0)
    args(...row)
    for (const task of tasks) {
      const result = task.open({outputLimit:packet.length}).push(packet)
      assert.ok(result.fault && result.status===2 && !result.output.length,String(row))
      // Inspect the failed instance directly to catch partial writes.
      const {memory,inputOffset,step} = new WebAssembly.Instance(task.module).exports
      memory.grow(1)
      const data = new Uint8Array(memory.buffer,inputOffset.value,packet.length)
      data.set(packet)
      assert.throws(()=>step(BigInt(packet.length),288n),WebAssembly.RuntimeError)
      assert.ok(packet.equals(data))
    }
  }
  const readonly = dir+'/readonly.kn'
  writeFileSync(readonly,readFileSync(file,'utf8').replace('borrow var w','borrow w'))
  for (const flags of [['--io'],target]) {
    const r = run('./kern',['--json','check',readonly,...flags],null,1)
    assert.equal(JSON.parse(r.stderr).code,'E97')
  }
  const large = dir+'/large.kn'
  writeFileSync(large,'task {buf b[536870000];proc main(){return dropbefore(b,0,0,0,0);}}')
  const flags = ['--target','wasm32','--io','--stream']
  run('./kern',['check',large,...flags])
  const r = run('./kern',['--json','check',large,...flags,'--simd'],null,1)
  assert.equal(JSON.parse(r.stderr).code,'E01')
  return invalid
}

function native(invalid) {
  const programs = [['./kern',[],[]],['./kern',['--opt'],[]]]
  if (process.env.KERN_ARM) programs.push(['./kern-cross',['--target','aarch64'],['qemu-aarch64-static']])
  for (const [tool,flags,prefix] of programs) {
    const path=dir+'/native'
    run(tool,['build',file,'--io',...flags,'-o',path])
    const [cmd,...argv]=[...prefix,path]
    const bytes=run(cmd,argv,Buffer.concat(inputs)).stdout
    assert.ok(bytes.equals(Buffer.concat(answers)),String(flags))
    for (const row of invalid) {
      args(...row)
      assert.equal(run(cmd,argv,packet,2).stdout.length,0)
    }
  }
  console.log(checks,'Wasm compactions,',inputs.length,'native cases per build,',invalid.length,'invalid slices or keys')
}

try {
  const tasks = [await build(false),await build(true)]
  validate(tasks)
  native(failures(tasks))
} finally {
  rmSync(dir,{recursive:true,force:true})
}
