// Exercise the replacement proof and its fallback with a checked compiler
// and an independent integer model. Every attempted call is observed.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'

const prior = process.argv[2]
if (!prior) throw new Error('Pass the compiler from 33f447f')
const dir = mkdtempSync('build/balance-')
const max64 = (1n<<63n)-1n
let tasks = 0, calls = 0, faults = 0, closed = 0

function build(compiler, narrow) {
  const flags = ['readAt','choose','reset','edit'+(narrow ? ':i32' : ''),'value']
  const out = dir+'/case.wasm'
  execFileSync(compiler,['build',dir+'/case.kn','--target','wasm32','--io',
    ...flags.flatMap(name=>['--export',name]),'-o',out],{timeout:30000})
  return new WebAssembly.Module(readFileSync(out))
}

function source(n, limit, mode) {
  const storage = ['var pos;', 'var t;', `words cells[${n}];`]
  const order = mode%3
  const declarations = [...storage.slice(order),...storage.slice(0,order)]
  const guard = mode%2 ? `>=${limit+1n}u` : `>${limit}u`
  const update = mode===1 ? 'borrow var a=cells {t=t-a[pos]+x;a[pos]=x;}' :
    `t=t-cells[pos]+x;cells[${mode===4 ? '0' : 'pos'}]=x;`
  const reset = [
    't=0;', 'cells[0]=0;t=0;', 'borrow var a=cells {a[pos]=0;}t=0;',
    'cells[pos]=0;', 't=0;', 'cells[0]=0;if pos==0{return 0;}t=0;',
    'var i=0;while i<'+n+' {cells[i]=0;i=i+1;}t=0;',
    'borrow var v=t {v=9223372036854775807;}',
  ][mode]
  return `task {
    ${declarations.join(' ')}
    proc choose(i){if bitcast_u64(i)>=${n}u{return -1;}pos=i;return pos;}
    proc value(){return t;}
    proc readAt(i){return cells[i];}
    proc edit(x){if bitcast_u64(x)${guard}{return -1;}${update}return t;}
    proc reset(){${reset}return 0;}
    proc main(){return 0;}
  }`
}

function observe(api, name, arg) {
  try { return arg === undefined ? api[name]() : api[name](arg) }
  catch (error) {
    if (!(error instanceof WebAssembly.RuntimeError)) throw error
    return 'trap'
  }
}

function check(n, limit, mode, narrow) {
  const task = source(n,limit,mode)
  writeFileSync(dir+'/case.kn',task)
  const modules = [build(prior,narrow),build('./kern',narrow)]
  tasks++
  const cast = narrow ? Number : BigInt
  const max = narrow ? 2147483647n : max64
  const samples = [limit,limit,limit,0n,1n,limit-1n,-1n,max,limit<max ? limit+1n : 0n]
  for (const offset of [0,1,4,7]) {
    const apps = modules.map(m=>new WebAssembly.Instance(m).exports)
    const cells = Array(n).fill(0n)
    let t = 0n
    function call(name, arg, expected) {
      for (const app of apps) {
        assert.equal(observe(app,name,arg),expected,task+' '+name+' '+arg)
      }
      calls++
    }
    for (let k=0;k<48;k++) {
      const i = (offset+k)%n
      call('choose',BigInt(i),BigInt(i))
      if (k%7===3 || k%11===5) {
        call('reset',undefined,0n)
        if (mode===1 || mode===5) cells[0]=0n
        if (mode===2 || mode===3) cells[i]=0n
        if (mode===6) cells.fill(0n)
        if (mode!==3 && !(mode===5 && i===0)) t=mode===7 ? max64 : 0n
      }
      const x = samples[(k+offset)%samples.length]
      if (x<0n || x>limit) call('edit',cast(x),cast(-1))
      else {
        const difference = t-cells[i]
        t = difference+x
        if (difference < -max64-1n || difference>max64 || t < -max-1n || t>max) {
          call('edit',cast(x),'trap')
          faults++
          for (const [method,arg] of [['edit',cast(0)],['value'],['reset'],['choose',0n],['readAt',0n]]) {
            call(method,arg,'trap')
            closed++
          }
          break
        }
        cells[mode===4 ? 0 : i] = x
        call('edit',cast(x),cast(t))
      }
      call('value',undefined,t)
      call('readAt',BigInt(i),cells[i])
      call('readAt',0n,cells[0])
    }
  }
}

try {
  for (const narrow of [false,true]) for (const n of [1,2,3,7,64]) {
    const max = narrow ? 2147483647n : max64
    const bound = max/BigInt(n)
    for (const limit of new Set([31n,bound,bound<max ? bound+1n : max,max])) {
      for (let mode=0;mode<8;mode++) check(n,limit,mode,narrow)
    }
  }
  assert.ok(faults>0 && closed===5*faults)
  console.log(tasks,'tasks',calls,'calls',faults,'faults',closed,'retries after closure')
} finally {
  rmSync(dir,{recursive:true,force:true})
}
