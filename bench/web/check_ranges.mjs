// Compare every observation against a second compiler, including the
// behavior of an instance after an arithmetic or bounds trap.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'

const prior = process.argv[2]
if (!prior) throw new Error('Pass a reference compiler built at 6934ee7')
const seeds = [0n,1n,2n,6n,7n,8n,15n,255n,256n,-1n,-7n,
  -2147483649n,-2147483648n,2147483647n,2147483648n,2n**32n,2n**62n,2n**63n-2n,2n**63n-1n,-(2n**63n)]
const exprs = ['x','x+0','x-0','x*1','bit(x,7)','bit(x,7)+0','bit(x,7)+1','bit(x,7)+x',
  'bit(x,7)-1','bit(x,3+4)','bit(x,3+5)','bit(x,7+0)','bit(x,8+0)','bit(x,5*2)','bit(x,8*1)',
  'bit(x,0+x)','bit(x,7)+bit(x,3)','bit(x+1,7)','bit(x,bit(x,7))','bit(x,bit(x,15))',
  'bit(x,4294967296)','bit(x,-1)','bit(bit(x,7),31)','bit(bit(x,31),7)','bit(x,7)*1',
  'bit(x,7)*2','bit(x,7)-x','bit(x,7)/2','bit(x,7)%2','x%8','x/8','bitcast_i64(bxor(bitcast_u64(x),7u))',
  '0-bit(x,7)','bitcast_i64(bit(bitcast_u64(x),7u))','bitcast_i64(bit(bitcast_u64(x),9223372036854775808u))',
  'bitcast_i64(bit(bitcast_u64(x),18446744073709551615u))','bitcast_i64(bitcast_u64(x))',
  'bit(x,9223372036854775807)','bit(x,63)+9223372036854775807','x+9223372036854775807']
const names = ['fetch','place','step','sum','moveTo','masked']

const masks = process.argv.includes('--all-widths') ?
  Array.from({length:1<<names.length},(_,i)=>i) : [0,21,42,63]

function compile(compiler, dir, narrow = new Set()) {
  const output = dir + '/case.wasm'
  execFileSync(compiler, ['build',dir+'/case.kn','--target','wasm32','--io',
    ...names.flatMap(name=>['--export',narrow.has(name) ? name+':i32' : name]),'-o',output], {timeout:30000})
  return new WebAssembly.Module(readFileSync(output))
}

function evaluate(module, x, name, narrow, reference) {
  const api = new WebAssembly.Instance(module).exports, steps = []
  let sealed = false
  function call(method, arg) {
    if (sealed) {
      steps.push('trap')
      return
    }
    const small = narrow.has(method)
    // Select a valid input for this signature before calling either module.
    const input = small && arg !== undefined ? BigInt.asIntN(32,arg) : arg
    try {
      const result = arg === undefined ? api[method]() :
        api[method](small && !reference ? Number(input) : input)
      if (reference && small) {
        // The reference predates Number exports. Only the oracle simulates
        // narrowing. Always call the actual module again after a fault.
        sealed = result < -2147483648n || result > 2147483647n
        steps.push(sealed ? 'trap' : Number(result))
      } else steps.push(result)
    } catch (error) {
      if (!(error instanceof WebAssembly.RuntimeError)) throw error
      sealed = reference
      steps.push('trap')
    }
  }
  call('moveTo',x)
  call(name,x)
  call('moveTo',0n)
  call('fetch')
  return steps
}

function fixture(form, padding) {
  const pads = Array.from({length:padding}, (_,i)=>'pad'+i)
  return `task {
    ${pads.map(p=>'var '+p+';').join('')}
    var v; words a0[8];
    proc fetch(){return a0[v];}
    proc place(x){a0[v]=x;return a0[v];}
    proc step(){return v+1;}
    proc sum(){return v+9223372036854775807;}
    proc moveTo(x){${form.statement}return v;}
    proc masked(x){return a0[${form.expr}];}
    proc main(){return 0${pads.map(p=>'+'+p).join('')};}
  }`
}

const dir = mkdtempSync('build/ranges-')
let comparisons = 0, programs = 0
try {
  for (const [j,expr] of exprs.entries()) {
    for (const [i,statement] of [
      'v='+expr+';',
      'borrow var a=v {a='+expr+';}',
      'if x>0 {v='+expr+';} else {v=bit(x,7);}',
      'v=7;if x!=0 {v='+expr+';}',
    ].entries()) {
      // Exercise every reusable global and the linear memory fallback.
      const program = fixture({expr,statement}, (j+i)%5)
      writeFileSync(dir+'/case.kn',program)
      const before = compile(prior,dir)
      programs++
      for (const mask of masks) {
        const narrow = new Set(names.filter((_,index)=>mask & (1<<index)))
        const after = compile('./kern',dir,narrow)
        for (const x of seeds) for (const name of names) {
          assert.deepEqual(evaluate(after,x,name,narrow,false),evaluate(before,x,name,narrow,true),
                           program+' '+name+' '+x+' Number exports '+[...narrow])
          comparisons++
        }
      }
    }
  }
  console.log(programs,'programs',masks.length,'width combinations',comparisons,'compared traces')
} finally {
  rmSync(dir,{recursive:true,force:true})
}
