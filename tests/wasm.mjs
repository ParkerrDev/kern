import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { mkdtempSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs'
import { createKernLibraryWorker, loadKernLibrary, supportsKernTaskBatches } from '../docs/web/library.mjs'
import { loadKern, supportsKernSIMD, supportsKernRelaxedSIMD } from '../docs/web/kern.mjs'

const dir = mkdtempSync('build/wasm-')
const target = ['--target', 'wasm32']
const lo = -(1n << 63n), hi = -lo - 1n
const edges = [lo, lo+1n, -100n, -1n, 0n, 1n, 2n, 3n, 4n, 99n, 100n, 101n, hi]
let checks = 0
function run(tool, args) {
  const p = spawnSync(tool, args, { encoding: 'utf8', timeout: 30000 })
  assert.equal(p.status, 0, `${tool} ${args.join(' ')}\n${p.error ?? p.stderr}`)
  return p.stdout
}
function program(text) {
  if (text.endsWith('.kn')) return text
  writeFileSync(dir + '/case.kn', text + '\n')
  return dir + '/case.kn'
}
function compile(file, args) {
  const path = dir + '/test.wasm'
  run('./kern', ['build', file, ...target, ...args, '-o', path])
  assert.equal(statSync(path).mode & 0o111, 0)
  const bytes = readFileSync(path)
  assert.ok(WebAssembly.validate(bytes))
  if (process.env.KERN_WABT) run('wasm-validate', [path])
  return bytes
}
async function build(file, args = []) {
  const kernel = await loadKern(compile(file, args))
  assert.deepEqual(WebAssembly.Module.imports(kernel.module), [])
  return kernel
}
async function compare(source, rows, args = []) {
  const file = program(source)
  const scalar = await build(file, args)
  assert.deepEqual(Object.keys(scalar.instance.exports), ['main'])
  const batch = await build(file, [...args, '--batch'])
  run('./kern', ['build', file, ...args, '-o', dir + '/native'])
  const expected = []
  for (const row of rows) {
    const result = BigInt(run(dir + '/native', row.map(String)))
    assert.equal(scalar.run(...row), result, `${source} ${row}`)
    assert.equal(batch.run(...row), result)
    expected.push(result)
    checks++
  }
  assert.deepEqual([...batch.map(BigInt64Array.from(rows.flat()), rows.length)], expected)
  return batch
}
function reject(source, code, args = target) {
  const path = dir + '/saved.wasm'
  writeFileSync(path, 'untouched')
  const p = spawnSync('./kern', ['--json', 'build', program(source), ...args, '-o', path],
                      { encoding: 'utf8', timeout: 30000 })
  assert.equal(p.status, 1, source)
  assert.equal(JSON.parse(p.stderr.trim().split('\n')[0]).code, code, p.stderr)
  assert.equal(readFileSync(path, 'utf8'), 'untouched')
}
function exportsFor(...names) {
  return names.flatMap(name => ['--export', name])
}
function rejectExport(source, code, flags) {
  const file = program(source)
  reject(file, code, flags)
  const check = spawnSync('./kern', ['--json', 'check', file, ...flags], {encoding:'utf8', timeout:30000})
  assert.equal(check.status, 1, flags.join(' '))
  assert.equal(JSON.parse(check.stderr.trim()).code, code, check.stderr)
}
// Only private state can use the maximum over all writes. Check the Wasm
// itself as well as results, including failures after a later assignment.
function privateRanges() {
  function make(source, names, guards) {
    const code = compile(program(source), ['--io',...exportsFor(...names)])
    if (process.env.KERN_WABT && guards !== undefined) {
      run('wasm2wat',[dir+'/test.wasm','-o',dir+'/test.wat'])
      const wat = readFileSync(dir+'/test.wat','utf8')
      assert.equal((wat.match(/i64\.ge_u/g) ?? []).length, guards)
    }
    const module = new WebAssembly.Module(code)
    return () => new WebAssembly.Instance(module).exports
  }
  const trap = WebAssembly.RuntimeError
  const body = statement => `task {
    var pos; buf data[64];
    proc peek(){return data[pos];}
    proc putAt(x){data[pos]=x;return data[pos];}
    proc nextpos(){return pos+1;}
    proc moveTo(x){${statement}return pos;}
    proc main(){pos=0;return 0;}
  }`
  const names = ['peek','putAt','nextpos','moveTo']
  const fresh = make(body('borrow var slot=pos {slot=bit(x,63);}'),names,0)
  const a = fresh()
  for (const x of [...edges,63n,64n,1n<<32n]) {
    assert.equal(a.moveTo(x),x&63n)
    assert.equal(a.putAt(255n),255n)
    assert.equal(a.nextpos(),(x&63n)+1n)
    assert.equal(a.peek(),255n)
  }
  assert.throws(()=>a.putAt(256n),trap)
  assert.throws(()=>a.peek(),trap)

  // A subsequent procedure can widen the bound. A masked subexpression
  // proves nothing about the final sum or a dynamic right operand.
  for (const [statement,x] of [
    ['borrow var slot=pos {slot=x;}',-1n],
    ['pos=bit(x,127);',64n],
    ['pos=bit(x,63)+1;',63n],
    ['pos=bit(x,32+32);',64n],
    ['pos=bit(x,4294967296);',1n<<32n],
    ['pos=bit(x,7);if x<0 {pos=64;}',-1n],
    ['pos=x;pos=bit(pos,127);',127n],
  ]) {
    const init = make(body(statement),names,3)
    for (const action of [b=>b.peek(),b=>b.putAt(42n)]) {
      const b = init()
      b.moveTo(x)
      assert.throws(()=>action(b),trap,statement)
      assert.throws(()=>b.moveTo(0n),trap)
    }
  }
  const over = make(body('pos=x;'),names,3)()
  over.moveTo(hi)
  assert.throws(()=>over.nextpos(),trap)
  const unsigned = make(`task {var v:u64;proc up(){return bitcast_i64(v+7u);}
    proc setValue(x){v=bitcast_u64(x);return 0;}proc main(){return 0;}}`,['up','setValue'])()
  unsigned.setValue(-8n)
  assert.equal(unsigned.up(),-1n)
  unsigned.setValue(-7n)
  assert.throws(()=>unsigned.up(),trap)

  // The index is evaluated before the RHS. Crossing a helper site cannot
  // erase a value check, skip a call or shift a later return.
  const interleaved = make(`task {words slots[4];var pos;buf b[16];
    proc tick(){pos=bit(pos+1,3);return countbyte(b,0,16,0);}
    proc store(){slots[pos]=tick();return slots[bit(pos+3,3)];}
    proc main(){return 0;}}`,['store'])()
  for (let i=0;i<10;i++) assert.equal(interleaved.store(),16n)
  const late = make(`task {words slots[4];var pos;
    proc change(){pos=0;return 7;}
    proc store(){slots[pos]=change();return slots[pos];}
    proc main(){pos=4;return 0;}}`,['store'],2)()
  assert.throws(()=>late.store(),trap)

  // The optional table holds 4096 spans. Remaining sites stay checked.
  const repeated = 'b[idx]=1;'.repeat(4097)
  const full = make(`task {var idx;buf b[4];proc fill(){${repeated}return b[idx];}
    proc main(){idx=3;return 0;}}`,['fill'],2)()
  assert.equal(full.fill(),1n)
  console.log('Private global bounds, later writes, masks and fallback guards passed')
}

// A guarded parameter and every write to an array must justify a
// one-sided overflow test. Unproved values keep the two-sided check.
function signedGuards() {
  let checked = 0
  function library(definition, names, expected) {
    const bytes = compile(program('task {' + definition + ' proc main(){return 0;}}'),
                          ['--io',...exportsFor(...names)])
    if (process.env.KERN_WABT) {
      run('wasm2wat',[dir+'/test.wasm','-o',dir+'/test.wat'])
      const wat = readFileSync(dir+'/test.wat','utf8')
      // Exclude library helpers such as countbyte, which uses XOR internally.
      const count = definition.match(/\bproc\s/g).length
      const bodies = wat.split('\n  (func (;').slice(1,count+1)
      assert.equal(bodies.length,count)
      assert.equal((bodies.join('\n').match(/i64\.xor/g) ?? []).length,expected,definition)
    }
    const module = new WebAssembly.Module(bytes)
    return () => new WebAssembly.Instance(module).exports
  }
  function compare(fresh, x, y, right) {
    for (const subtract of [false,true]) {
      const api = fresh()
      const math = subtract ? x-right : x+right
      if (api.set) api.set(y)
      const method = api[subtract ? 'less' : 'more']
      const fn = () => api.set ? method(x) : method(x,y)
      if (math < lo || math > hi) {
        assert.throws(fn,WebAssembly.RuntimeError)
        assert.throws(()=>api.more(0n,0n),WebAssembly.RuntimeError)
      } else {
        assert.equal(fn(),math)
      }
      checked++
    }
  }
  const names = ['more','less']
  const pair = (prefix, rhs) => `
    proc more(a,x){${prefix}return a + ${rhs};}
    proc less(a,x){${prefix}return a - ${rhs};}`
  for (const [prefix,rhs,guarded,normalize] of [
    ['if x<0 {return 0;}','x',true,x=>x<0n?null:x],
    ['if bitcast_u64(x)>65535u {return 0;}','x',true,x=>x<0n||x>65535n?null:x],
    ['if bitcast_u64(x)>=65536u {return 0;}','x',true,x=>x<0n||x>65535n?null:x],
    ['if x<0 {return 0;} else { }','x',false,x=>x<0n?null:x],
    ['if a<0 {return 0;} if x<0 {return 0;}','x',true,(x,a)=>a<0n||x<0n?null:x],
    ['if a==0 {if x<0 {return 0;}}','x',false,(x,a)=>a===0n&&x<0n?null:x],
    ['if x < -1 {return 0;}','x',false,x=>x< -1n?null:x],
    ['if bitcast_u64(x)>18446744073709551614u {return 0;}','x',false,x=>x===-1n?null:x],
    ['if x>0 {return 0;}','x',false,x=>x>0n?null:x],
    ['if x<0 {let flag=x; if flag==0 {return 0;}}','x',false,x=>x],
    ['','bit(x,65535)',true,x=>x&65535n],
    ['','bit(x,-1)',false,x=>x],
    ['','x',false,x=>x],
  ]) {
    const fresh = library(pair(prefix,rhs),names,guarded ? 0 : 4)
    for (const a of edges) for (const x of [...edges,65535n,65536n]) {
      const y = normalize(x,a)
      if (y !== null) compare(fresh,a,x,y)
      else assert.equal(fresh().more(a,x),0n)
    }
  }

  for (const [body,x,value] of [
    ['if x<0 {return 0;} data[0]=x;',1n,1n],
    ['borrow var slot=data {slot[0]=bit(x,7);}',9n,1n],
    ['data[0]=x;',-1n,-1n],
    ['borrow var slot=data {slot[0]=x;}',-1n,-1n],
    ['data[0]=0; if x<0 {data[0]=x;}',-1n,-1n],
    ['if bitcast_u64(x)>65535u {return 0;} data[0]=x-1;',0n,-1n],
    ['if x<0 {return 0;} data[0]=0-x;',1n,-1n],
  ]) {
    const fresh = library(`words data[1];
      proc more(a){return a+data[0];}
      proc less(a){return a-data[0];}
      proc set(x){${body}return 0;}`,[...names,'set'],value>=0n ? 0 : 4)
    for (const a of edges) compare(fresh,a,x,value)
  }
  // A whole shift or mask may justify the sign of either addend.
  // Parentheses preserve it. Subtraction, negation and a zero shift
  // can produce negative results, so exercise both overflow directions.
  const logical = (x,n) => BigInt.asUintN(64,x) >> n
  for (const [expr,positive,value] of [
    ['ushr(x,1)',true,x=>logical(x,1n)],
    ['(ushr(x,(63)))',true,x=>logical(x,63n)],
    ['bit(ushr(x,4),x)',true,x=>logical(x,4n)&x],
    ['bit(x,ushr(x,4))',true,x=>logical(x,4n)&x],
    ['bit(bit(ushr(x,11),x),-1)',true,x=>logical(x,11n)&x],
    ['ushr(x,0)',false,x=>x],
    ['ushr(x,1-1)',false,x=>x],
    ['ushr(x,bit(x,0))',false,x=>x],
    ['shr(x,1)',false,x=>x>>1n],
    ['(ushr(x,1)-1)',false,x=>logical(x,1n)-1n],
    ['(-ushr(x,1))',false,x=>-logical(x,1n)],
    ['bit(ushr(x,0),-1)',false,x=>x],
    ['bitcast_i64(ushr(bitcast_u64(x),0))',false,x=>x],
  ]) {
    const fresh = library(`proc left(a,x){return ${expr}+a;}
      proc right(a,x){return a+${expr};}`,['left','right'],positive ? 0 : 4)
    for (const a of edges) for (const x of edges) {
      const sum = a+value(x)
      for (const name of ['left','right']) {
        const api = fresh()
        if (sum<lo || sum>hi) {
          assert.throws(()=>api[name](a,x),WebAssembly.RuntimeError)
          assert.throws(()=>api.left(0n,0n),WebAssembly.RuntimeError)
        } else assert.equal(api[name](a,x),sum)
        checked++
      }
    }
  }
  const shifts = Array.from({length:63},(_,i)=>{
    const expr = i%2 ? `ushr(x,${i+1})+a` : `a+ushr(x,${i+1})`
    return `if k==${i+1} {return ${expr};}`
  })
  const shifted = library(`proc addshift(a,x,k){${shifts.join('')}return 0;}`,['addshift'],0)
  for (let k=1n;k<=63n;k++) {
    const a = hi-logical(-1n,k)
    const api = shifted()
    assert.equal(api.addshift(a,-1n,k),hi)
    assert.throws(()=>api.addshift(a+1n,-1n,k),WebAssembly.RuntimeError)
    checked+=2
  }
  const side = library(`var seen;buf out[4];
    proc take(){seen=seen+1;return seen;}
    proc order(){return ushr(take(),1)+take();}
    proc count(a){return a+countbyte(out,0,4,0);}
    proc readout(a){store32(out,0,4294967295);return load32(out,0)+a;}
    proc narrow(x){store32(out,0,ushr(x,1));return 0;}`,
    ['order','count','readout','narrow'],0)
  assert.equal(side().order(),2n)
  assert.equal(side().count(lo),lo+4n)
  assert.equal(side().readout(lo),lo+4294967295n)
  assert.throws(()=>side().count(hi-3n),WebAssembly.RuntimeError)
  assert.throws(()=>side().readout(hi-4294967294n),WebAssembly.RuntimeError)
  assert.throws(()=>side().narrow(-1n),WebAssembly.RuntimeError)
  for (const n of [-1,64]) {
    const api = library(`proc invalid(a,x){return ushr(x,${n})+a;}`,['invalid'],2)()
    assert.throws(()=>api.invalid(0n,1n),WebAssembly.RuntimeError)
  }

  // Once a general store is possible, guards in a different procedure
  // prove nothing about the same parameter number or the array.
  const later = library(`words values[1];
    proc seed(x){if x<0 {return 0;} values[0]=x; return 1;}
    proc adjust(x){return x+values[0];}
    proc change(x){borrow var alias=values {alias[0]=x;} return 1;}`,
    ['seed','adjust','change'],2)()
  later.seed(3n)
  assert.equal(later.adjust(4n),7n)
  later.change(-1n)
  assert.throws(()=>later.adjust(lo),WebAssembly.RuntimeError)
  assert.throws(()=>later.seed(1n),WebAssembly.RuntimeError)

  // Byte loads and masked global writes can never set bit 63. The
  // optional proof table may fill up with pending word-array checks.
  const mixed = library(`buf b[1];var m;
    proc step(x){m=bit(x,15);b[0]=1;return x-b[0]+m;}`,['step'],0)
  assert.equal(mixed().step(3n),5n)
  assert.throws(()=>mixed().step(lo),WebAssembly.RuntimeError)
  const full = library(`words w[1];
    proc run(x){var a=x;${'a=a+w[0];'.repeat(4097)}return a;}
    proc set(){w[0]=1;return 0;}`,['run','set'],2)()
  full.set()
  assert.equal(full.run(0n),4097n)
  assert.throws(()=>full.run(hi-4096n),WebAssembly.RuntimeError)
  console.log(checked,'checked signed add and subtract comparisons passed')
}

// A positive stride permits one check against the number of valid
// element positions. The i32 product must agree with exact arithmetic.
function scaledOffsets() {
  let checked=0
  function library(source,names,scaled) {
    const bytes=compile(program('task {'+source+' proc main(){return 0;}}'),['--io',...exportsFor(...names)])
    if (process.env.KERN_WABT && scaled!==undefined) {
      run('wasm2wat',[dir+'/test.wasm','-o',dir+'/offsets.wat'])
      const wat=readFileSync(dir+'/offsets.wat','utf8')
      assert.equal((wat.match(/i32\.mul/g) ?? []).length,scaled,source)
    }
    const module=new WebAssembly.Module(bytes)
    return ()=>new WebAssembly.Instance(module).exports
  }
  for (const width of [4,8]) for (const cap of [3,8,17,64]) {
    const op=width*8
    const store=width===4 ? 'v' : 'bitcast_u64(v)'
    function load(offset) {
      const raw=`load${op}(b,${offset})`
      return width===4 ? raw : `bitcast_i64(${raw})`
    }
    for (const stride of [2n,3n,4n,8n,17n,2147483647n,2147483648n]) {
      const offset=`i*${stride}`
      const fresh=library(`buf b[${cap}];
        proc putat(i,v){store${op}(b,${offset},${store});return ${load(offset)};}
        proc readat(i){return ${load(offset)};}
        proc literal(i){store${op}(b,${offset},${width===4?'42':'42u'});return 0;}`,
        ['putat','readat','literal'],stride>2147483647n ? 0 : 4)
      const first=BigInt(Math.ceil(Math.max(0,cap-width+1)/Number(stride)))
      for (const i of [lo,-1n,0n,first-1n,first,1n<<32n,hi/stride,hi/stride+1n,hi]) {
        const value=width===4 ? 4294967295n : -12345678n
        if (i<0n || i*stride+BigInt(width)>BigInt(cap)) {
          for (const name of ['putat','readat','literal']) {
            const api=fresh()
            assert.throws(()=>api[name](i,value),WebAssembly.RuntimeError)
            assert.throws(()=>api.readat(0n),WebAssembly.RuntimeError)
          }
        } else {
          const api=fresh()
          assert.equal(api.putat(i,value),value)
          assert.equal(api.readat(i),value)
          assert.equal(api.literal(i),0n)
          assert.equal(api.readat(i),42n)
        }
        checked++
      }
      if (cap>=4 && width===4) {
        for (const value of [-1n,4294967296n]) {
          assert.throws(()=>fresh().putat(0n,value),WebAssembly.RuntimeError)
        }
      }
    }
  }
  // This layout places the second offset at the former end of the
  // first multiplication. A consumed candidate must never fire twice.
  const pair=library(`buf b[64];
    proc pair(i,j){
      let a=load32(b,i*4);
      let p=0;let q=128;let r=0;
      return load32(b,j)+a+p+q+r;
    }`,['pair'],1)
  assert.equal(pair().pair(0n,0n),128n)
  assert.throws(()=>pair().pair(0n,61n),WebAssembly.RuntimeError)

  const step=library(`buf b[32];
    proc index(i){store32(b,i*3,0);return i+1;}
    proc other(i,j){store32(b,i*3,0);return j+1;}
    proc replace(i,j){var n=i;store32(b,n*3,0);n=j;return n+1;}
    proc joined(i,j){if j==0 {store32(b,i*3,0);}return i+1;}
    proc extra(i){store32(b,i*3+4,0);return 0;}`,
    ['index','other','replace','joined','extra'])
  assert.equal(step().index(9n),10n)
  assert.throws(()=>step().index(10n),WebAssembly.RuntimeError)
  assert.throws(()=>step().other(0n,hi),WebAssembly.RuntimeError)
  assert.throws(()=>step().replace(0n,hi),WebAssembly.RuntimeError)
  assert.throws(()=>step().joined(hi,1n),WebAssembly.RuntimeError)
  assert.throws(()=>step().extra(9n),WebAssembly.RuntimeError)
  const many=library(`buf b[4];proc many(i,j){
    ${'store32(b,i*4,5);'.repeat(4096)}
    store32(b,j*4,9);return load32(b,0);
  }`,['many'],4096)
  assert.equal(many().many(0n,0n),9n)
  assert.throws(()=>many().many(0n,1n),WebAssembly.RuntimeError)
  console.log(checked,'scaled word offsets checked at 32 and 64 bits')
}

function privateTotals() {
  function buildCase({size=3, limit=7n, extra='', suffix='', stored='x', index='i',
                      result='total', paired=true, fits=true, term='x', prefix='',
                      parameters='x', guard=`if bitcast_u64(x)>${limit}u{return -1;}`}) {
    const source = `task {var i;var total;var j;buf padding[192];words data[${size}];
      proc replace(${parameters}){
        ${guard}${prefix}
        total=total-data[i]+${term};data[${index}]=${stored};return ${result};}
      proc choose(k){if bitcast_u64(k)>=${size}u{return -1;}i=k;return i;}
      proc value(){return total;}
      ${extra}
      proc main(){return j+padding[0];}}`
    const names = ['value','replace'+suffix,'choose']
    if (extra) names.unshift('other')
    const bytes = compile(program(source),['--io',...exportsFor(...names)])
    if (process.env.KERN_WABT) {
      run('wasm2wat',[dir+'/test.wasm','-o',dir+'/test.wat'])
      const body = readFileSync(dir+'/test.wat','utf8').split('  (func (;1;)')[0]
      const moved = body.lastIndexOf('i64.store') < body.indexOf('i64.sub')
      assert.ok(body.includes('i64.store') && body.includes('i64.sub'))
      assert.equal(moved,paired,source)
      if (suffix) assert.equal(body.includes('i64.ne'),!fits,source)
    }
    return new WebAssembly.Instance(new WebAssembly.Module(bytes)).exports
  }

  // Reset can leave stale words. The sum may then go negative.
  const partial = 'proc other(){data[1]=0;total=0;return 0;}'
  for (const suffix of ['',':i32']) {
    const cast = suffix ? Number : BigInt
    const f = buildCase({extra:partial,suffix})
    assert.equal(f.choose(-1n),-1n)
    assert.equal(f.choose(3n),-1n)
    assert.equal(f.replace(cast(8)),cast(-1))
    assert.equal(f.replace(cast(7)),cast(7))
    assert.equal(f.other(),0n)
    assert.equal(f.replace(cast(0)),cast(-7))
    assert.equal(f.value(),-7n)
    const cells = [0,0,0]
    let total = -7
    for (let k=0;k<512;k++) {
      const i = (k*k+7*k+1)%3, x = (k*17)%8
      assert.equal(f.choose(BigInt(i)),BigInt(i))
      total += x-cells[i]
      cells[i] = x
      assert.equal(f.replace(cast(x)),cast(total))
    }

    const max = suffix ? 2147483647n : hi
    for (const over of [false,true]) {
      const limit = max/3n+BigInt(over)
      const g = buildCase({limit,suffix,paired:!over || !!suffix,fits:!over})
      for (let i=0n;i<3n;i++) {
        assert.equal(g.choose(i),i)
        if (i === 2n && over) {
          assert.throws(()=>g.replace(cast(limit)),WebAssembly.RuntimeError)
          assert.throws(()=>g.value(),WebAssembly.RuntimeError)
        } else assert.equal(g.replace(cast(limit)),cast(limit*(i+1n)))
      }
    }
  }

  // A full 128-bit product is needed even though each factor fits i64.
  const huge = buildCase({size:4,limit:1n<<62n,paired:false})
  huge.replace(1n<<62n)
  huge.choose(1n)
  assert.throws(()=>huge.replace(1n<<62n),WebAssembly.RuntimeError)
  for (const code of [
    'data[0]=0;return 0;',
    'borrow var alias=data {alias[0]=0;}return 0;',
    'data[0]=0;if x>0{return 0;}total=0;return 0;',
    'data[0]=0;if x<0{total=0;}return 0;',
    'borrow var alias=total {alias=9223372036854775807;}return 0;',
  ]) {
    const f = buildCase({size:1,limit:hi,paired:false,extra:`proc other(${code.includes('if x')?'x':''}){${code}}`})
    if (code.includes('alias=total')) f.other(1n)
    else { f.replace(hi); f.other(1n) }
    assert.throws(()=>f.replace(1n),WebAssembly.RuntimeError,code)
    assert.throws(()=>f.choose(0n),WebAssembly.RuntimeError)
  }
  buildCase({extra:'proc other(){data[1]=bit(value(),1);total=0;return 0;}',paired:false})
  buildCase({index:'j',paired:false})
  buildCase({parameters:'x,y',prefix:'if bitcast_u64(y)>7u{return -1;}',stored:'y',paired:false})
  buildCase({term:'bit(x,3)',paired:false})
  buildCase({prefix:'data[i]=0;',paired:false})
  buildCase({guard:'if x<0{return 0;}',paired:false})
  const params = Array.from({length:31},(_,i)=>'p'+i)
  buildCase({parameters:[...params,'x'].join(','),suffix:':i32',prefix:params.map(p=>'j='+p+';').join('')})
  const large = buildCase({suffix:':i32',result:'total+2147483648',fits:false})
  assert.throws(()=>large.replace(0),WebAssembly.RuntimeError)
  console.log('Private replacement sums, capacity boundaries and writer conflicts passed')
}

function leafEntries() {
  function methods(source, names) {
    const code = compile(program(source), ['--io',...exportsFor(...names)])
    const module = new WebAssembly.Module(code)
    return () => new WebAssembly.Instance(module).exports
  }
  function wat() {
    run('wasm2wat',[dir+'/test.wasm','-o',dir+'/test.wat'])
    return readFileSync(dir+'/test.wat','utf8')
  }
  for (const suffix of ['',':i32']) {
    methods('docs/web/rolling.kn',['reset','recent','push'].map(k=>k+suffix))
    if (!process.env.KERN_WABT) continue
    const push = wat().split('  (func (;1;)')[0]
    assert.doesNotMatch(push,/\bcall\b/)
    assert.equal(push.match(/global\.set 5/g)?.length,1)
    assert.equal(push.match(/unreachable/g)?.length,1)
    assert.match(push,/br_if 0[\s\S]+return\s+end\s+i32.const 1\s+global.set 5\s+unreachable/)
  }

  // Interleave cached and ordinary bodies, including a helper with an error slot.
  const source = `task {var n; words cells[4]; buf b[1];
    proc writeAt(i,x){n=x;cells[i]=x;return cells[i];}
    proc quotient(x){n=11;return 10/x;}
    proc inc(x){n=x+1;return n;}
    proc digit(x){b[0]=x;try let v=parse64(b,0,1) else {return 0-errno();}return v;}
    proc more(x){n=x+1;return n;}
    proc remainder(x){n=16;return 17%x;}
    proc small(x){if x<0{return -64;}return x;}
    proc larger(x){if x<0{return 64;}return x;}
    proc readback(){return n;}
    proc zero(){return 0;}
    proc main(){return 0;}}`
  const names = ['zero:i32','readback','larger:i32','small:i32','remainder:i32',
                 'more','digit','inc:i32','quotient','writeAt:i32']
  const fresh = methods(source,names)
  if (process.env.KERN_WABT) {
    const code = wat()
    assert.match(code,/global\.get 6\s+br_if 0/)
    const bodies = code.split('  (func (;').slice(1)
    assert.match(bodies[1],/global\.set 6[\s\S]*i64\.div_s/)
    assert.match(bodies[5],/i64\.rem_s/)
    const wrapper = code.match(/\(export "remainder" \(func (\d+)\)\)/)[1]
    assert.match(bodies[wrapper],/global\.set 6[\s\S]*call 5\b/)
  }
  const ok = fresh()
  assert.equal(ok.writeAt(3,-2147483648),-2147483648)
  assert.equal(ok.readback(),-2147483648n)
  assert.equal(ok.quotient(-2n),-5n)
  assert.equal(ok.remainder(4),1)
  assert.equal(ok.small(-1),-64)
  assert.equal(ok.larger(-1),64)
  assert.equal(ok.digit(65n),-22n)
  assert.equal(ok.digit(56n),8n)
  assert.equal(ok.zero(),0)
  for (const fault of [f=>f.writeAt(-1,1),f=>f.writeAt(4,1),f=>f.writeAt(2147483647,1),
       f=>f.inc(2147483647),f=>f.more(hi),f=>f.quotient(0n),f=>f.remainder(0),f=>f.digit(256n)]) {
    const f = fresh()
    assert.throws(()=>fault(f),WebAssembly.RuntimeError)
    for (const retry of [()=>f.writeAt(1,3),f.readback,()=>f.quotient(2n),()=>f.inc(1),
                         ()=>f.digit(48n),()=>f.small(-1),f.zero]) {
      assert.throws(retry,WebAssembly.RuntimeError)
    }
    assert.equal(fresh().readback(),0n)
  }

  // Exceed both the single body limit and the aggregate cache. A later
  // method can still fit after an earlier one took the ordinary adapter.
  const many = Array.from({length:129},(_,i)=>'rep'+i)
  const procs = many.map((name,i)=>`proc ${name}(x){var a=x;
    ${'a=bit(a,63);'.repeat(i ? 300 : 720)}return a;}`)
  const api = methods('task {'+procs.join('\n')+'proc main(){return 0;}}',
                      many.map(k=>k+':i32').reverse())()
  for (const k of many) assert.equal(api[k](-1),63)
  if (process.env.KERN_WABT) {
    const code = wat()
    assert.match(code,/\(export "rep1" \(func 1\)\)/)
    for (const i of [0,128]) assert.ok(!code.includes(`(export "rep${i}" (func ${i}))`))
  }
}

async function taskLibraries() {
  const args = (...names) => ['--io',...exportsFor(...names)]
  const load = (body, ...names) => loadKernLibrary(compile(program(body), args(...names)))
  const example = 'docs/web/rolling.kn'
  const flags = args('push','recent','reset')
  run('./kern',['check',example,...target,...flags])
  const bytes = compile(example,flags)
  assert.deepEqual(compile(example,flags),bytes)
  const app = await loadKernLibrary(bytes)
  assert.deepEqual(WebAssembly.Module.imports(app.module),[])
  assert.deepEqual(Object.keys(app.instance.exports),['push','recent','reset'])
  const push = app.bind('push',1), recent = app.bind('recent',1), reset = app.bind('reset',0)
  const other = await loadKernLibrary(app.module)
  assert.throws(() => app.bind('main',0),TypeError)
  assert.throws(() => app.bind('push',2),TypeError)
  assert.throws(() => push(),TypeError)
  assert.throws(() => push(1,2),TypeError)
  for (const bad of [undefined,null,NaN,'2',1.5,2**53,lo-1n,hi+1n]) {
    assert.throws(() => push(bad),RangeError)
  }
  const window = Array(64).fill(0n)
  for (let i=0;i<4096;i++) {
    const x = [lo,-1n,hi,65536n,65535n,0n][i%31] ?? BigInt(i*997%65536)
    if (x<0n || x>65535n) assert.equal(push(x),-1n)
    else {
      window.pop()
      window.unshift(x)
      assert.equal(push(x),window.reduce((a,b)=>a+b))
    }
    assert.equal(recent(i%64),window[i%64])
  }
  for (const age of [lo,-1n,64n,hi]) assert.equal(recent(age),-1n)
  assert.equal(other.bind('recent',1)(0),0n)
  assert.equal(other.bind('push',1)(8),8n)
  assert.equal(reset(),0n)
  for (let age=0;age<64;age++) assert.equal(recent(age),0n)
  assert.equal(other.bind('recent',1)(0),8n)

  // Both public and private calls can update globals through an alias.
  // The last storage slot falls outside the four reusable Wasm globals.
  const source = `list tags { 9 8 7 6 5 4 3 2 1 0 }
    task {
      var a; var b; var c; var d; var e; buf block[70000];
      proc note(x){borrow var slot=a {slot=x;} return a;}
      proc readout(){return a+b+c+d+e+block[69999];}
      proc add(x){return note(readout()+x);}
      proc get(n){return block[n];}
      proc after(x){return note(x)+1;}
      proc main(){b=2;c=4;d=8;e=16;block[69999]=tags[2];return note(0);}
    }`
  const publicNames = ['readout','add','note','get','after']
  const task = await load(source,...publicNames)
  const api = task.instance.exports
  assert.deepEqual(Object.keys(api),publicNames)
  assert.equal(api.readout(),37n)
  assert.equal(api.add(5n),42n)
  assert.equal(api.note(lo),lo)
  assert.equal(api.note(hi),hi)
  assert.throws(()=>api.add(0n),WebAssembly.RuntimeError)
  for (const name of publicNames) assert.throws(()=>api[name](0n),WebAssembly.RuntimeError)
  const fresh = (await loadKernLibrary(task.module)).instance.exports
  assert.equal(fresh.get(69999n),7n)
  assert.throws(()=>fresh.get(70000n),WebAssembly.RuntimeError)
  assert.throws(()=>fresh.readout(),WebAssembly.RuntimeError)
  // A successful internal call must never reopen a faulting caller.
  const nested = (await loadKernLibrary(task.module)).instance.exports
  assert.equal(nested.after(2n),3n)
  assert.throws(()=>nested.after(hi),WebAssembly.RuntimeError)
  assert.throws(()=>nested.note(0n),WebAssembly.RuntimeError)
  const floats = await load(`task {var sample:f64;var encoded:u64;
    proc save(x){sample=from_bits64(bitcast_u64(x));encoded=to_bits(sample);return bitcast_i64(encoded);}
    proc main(){return 0;}}`,'save')
  assert.equal(floats.bind('save',1)(0x7ff0000000000001n),0x7ff8000000000000n)
  for (const status of ['1','-1','1/f()']) {
    const init = `task {proc f(){return 0;}proc main(){return ${status};}}`
    await assert.rejects(load(init,'f'),WebAssembly.RuntimeError)
  }
  const parser = `task {buf b[128];var count;
    proc digit(x){b[0]=x;try let n=parse64(b,0,1) else {return 0-errno();}return n;}
    proc filter(){b[0]=10;b[1]=10;count=dropbefore(b,0,128,10,10);return count;}
    proc last(){return count;}
    proc main(){return 0;}}`
  for (const mode of [[],['--simd']]) {
    const code = compile(program(parser),[...args('filter','digit','last'),...mode])
    if (supportsKernTaskBatches()) {
      const bulk = await loadKernLibrary(compile(program(parser),
        [...args('filter','digit:i32','last'),...mode,'--batch']))
      assert.deepEqual([...bulk.bindMap('filter',0).map(new BigInt64Array(),2)],[127n,127n])
      assert.deepEqual([...bulk.bindMapI32('digit',1).map(Int32Array.of(65,57))],[-22,9])
      assert.equal(bulk.bind('last',0)(),127n)
    }
    const f = (await loadKernLibrary(code)).instance.exports
    assert.equal(f.filter(),127n)
    assert.equal(f.digit(65n),-22n)
    assert.equal(f.digit(57n),9n)
    assert.equal(f.last(),127n)
    assert.throws(()=>f.digit(256n),WebAssembly.RuntimeError)
    assert.throws(()=>f.last(),WebAssembly.RuntimeError)
  }
  const parameters = Array.from({length:32},(_,i)=>'x'+i)
  const wide = await load(`task {proc sum(${parameters}){return ${parameters.join('+')};}
    proc main(){return 0;}}`,'sum')
  assert.equal(wide.bind('sum',32)(...parameters.map((_,i)=>i)),496n)
  const names = Array.from({length:130},(_,i)=>'method'+i)
  const procs = names.map((name,i)=>`proc ${name}(){return ${i};}`).join('\n')
  const many = await load('task {'+procs+' proc main(){return method129()-129;}}',...names.slice().reverse())
  for (const [i,name] of names.entries()) assert.equal(many.bind(name,0)(),BigInt(i))

  if (supportsKernTaskBatches()) {
    const code = compile(program('task {'+procs+' proc main(){return method129()-129;}}'),
      ['--batch',...args(...names.slice().reverse())])
    const maps = await loadKernLibrary(code)
    for (const [i,name] of names.entries()) {
      assert.deepEqual([...maps.bindMap(name,0).prepareMap(2).run()],[BigInt(i),BigInt(i)])
    }
  }

  const valid = 'task {proc f(){return 0;}proc main(){return 0;}}'
  const named = [...target,...args('f')]
  for (const name of ['f','main','memory','map','render','missing']) {
    rejectExport(valid,'E08',[...named,...exportsFor(name)])
  }
  for (const option of ['--stream','--chunks','--simd','--raw']) {
    rejectExport(valid,'E08',[...named,option])
  }
  for (const member of ['var f;', 'buf f[8];','proc f(x:u64){return bitcast_i64(x);}',
      'proc f():u64{return 1u;}','proc f(x:f64):f64{return x;}']) {
    rejectExport('task {'+member+'proc main(){return 0;}}','E24',named)
  }
  for (const body of ['byte(1,65);','number(1,4);','number(1,4u);']) {
    rejectExport('task {proc f(){'+body+'return 0;}proc main(){return 0;}}','E70',named)
  }
  for (const body of ['return read(0,b,0,1);','write(1,b,0,1);return 0;']) {
    rejectExport('task {buf b[1];proc f(){'+body+'}proc main(){return 0;}}','E70',named)
  }
  rejectExport(valid.replace('proc main','proc unused(){return 0;}proc main'),'E16',named)
  console.log('Stateful Wasm exports, private storage, initializers and fault isolation passed')
}

async function carriedScalars() {
  if (!supportsKernTaskBatches()) return
  const source = `task {
    var sum; var marker; var step; var seen; words data[64];
    proc last(){return marker;}
    proc value(){return sum;}
    proc tick(){sum=sum+step;return sum;}
    proc pair(x,y){if x<0 {return -1;} sum=sum+x;marker=y;return sum;}
    proc putAt(i,x){seen=seen+1;data[i]=x;return seen;}
    proc slot(i){return data[i];}
    proc by(x){sum=sum+100/x;return sum;}
    proc nested(x){return tick()+x;}
    proc bump(){seen=seen+1;return seen;}
    proc main(){step=3;marker=77;return 0;}
  }`
  const names = ['pair:i32','putAt','slot','last','value','tick','by','nested','bump']
  const file = program(source)
  const flags = ['--io','--batch',...exportsFor(...names)]
  const code = compile(file,flags)
  assert.deepEqual(compile(file,flags),code)
  if (process.env.KERN_WABT) {
    const wat = run('wasm2wat',[dir+'/test.wasm'])
    const bodies = wat.split(/(?=^  \(func )/m)
    for (const name of names.map(s=>s.split(':')[0])) {
      const id = wat.split('(export "map.'+name+'" (func ')[1].split(')')[0]
      const fn = bodies.find(b=>b.startsWith('  (func (;'+id+';)'))
      const cached = ['pair','putAt','bump'].includes(name)
      assert.equal(!fn.includes('call '),cached,name)
      if (cached) {
        const loop = fn.slice(fn.indexOf('    loop '),fn.lastIndexOf('      br_if '))
        assert.ok(loop.length>0)
        assert.doesNotMatch(loop,/global\.(get|set)/)
      }
    }
  }
  const lib = await loadKernLibrary(code)
  const map = lib.bindMapI32('pair',2)
  // A write-only field still retains its value if all rows reject.
  assert.deepEqual([...map.map(Int32Array.of(-3,4,-2,5))],[-1,-1])
  const api = lib.instance.exports
  assert.equal(api.last(),77n)
  assert.deepEqual([...map.map(Int32Array.of(2,3,4,5,-1,9))],[2,6,-1])
  assert.equal(api.last(),5n)
  assert.equal(api.tick(),9n)
  assert.deepEqual([...lib.bindMap('bump',0).prepareMap(3).run()],[1n,2n,3n])
  assert.equal(api.putAt(0n,4n),4n)
  const put = lib.bindMap('putAt',2)
  assert.deepEqual([...put.map(BigInt64Array.of(0n,hi,1n,lo))],[5n,6n])
  assert.equal(api.slot(0n),hi)
  assert.equal(api.slot(1n),lo)
  const trap = WebAssembly.RuntimeError
  const partial = put.prepareMap(3)
  partial.input.set([2n,7n,64n,8n,3n,9n])
  assert.throws(()=>partial.run(),trap)
  assert.deepEqual([...partial.input],[7n,7n,64n,8n,3n,9n])
  assert.throws(()=>api.value(),trap)
  assert.throws(()=>map.prepareMap(0).run(),trap)
  const second = await loadKernLibrary(lib.module)
  const narrow = second.bindMapI32('pair',2).prepareMap(3)
  narrow.input.set([6,8,2147483647,3,9,10])
  assert.throws(()=>narrow.run(),trap)
  assert.deepEqual([...narrow.input],[6,8,2147483647,3,9,10])
  assert.throws(()=>second.instance.exports.last(),trap)
  console.log('Batch scalar caching, write-only state, fallback calls and faults passed')
}

function checkGroupedFaults(module, Type, cast) {
  const trap = WebAssembly.RuntimeError
  const max = Type === Int32Array ? 2147483647 : hi
  for (let n=1;n<=12;n++) {
    for (let position=0;position<n;position++) {
      const api = new WebAssembly.Instance(module).exports
      const rows = new Type(api.memory.buffer,0,n+1).fill(cast(1))
      rows[position] = max
      const expected = rows.slice()
      for (let i=0;i<position;i++) expected[i] = cast(i+3)
      assert.throws(()=>api['map.add'](n),trap)
      assert.deepEqual(rows,expected)
      assert.throws(()=>api.value(),trap)
      assert.throws(()=>api['map.add'](0),trap)
    }
  }
  for (const n of [-1,65536/Type.BYTES_PER_ELEMENT+1]) {
    const api = new WebAssembly.Instance(module).exports
    const view = new Type(api.memory.buffer).fill(cast(5))
    assert.throws(()=>api['map.add'](n),trap)
    assert.ok(view.every(x=>x===cast(5)))
    assert.throws(()=>api.value(),trap)
  }
}

async function groupedWorker(module, narrow) {
  const Type = narrow ? Int32Array : BigInt64Array
  const cast = narrow ? Number : BigInt
  const task = await createKernLibraryWorker(module)
  const second = await createKernLibraryWorker(module)
  try {
    const add = (narrow ? task.bindMapI32 : task.bindMap)('add',1)
    const value = task.bind('value',0)
    const pair = task.bind('pair',2)
    const other = second.bind('value',0)
    assert.equal(task.module,module)
    const count = 131075
    const input = new Type(count).fill(cast(1))
    const saved = add.map(input)
    input.fill(cast(0))
    const observed = value(), after = pair(3,4)
    assert.ok((await saved).every((x,i)=>x===cast(i+3)))
    assert.equal(await observed,BigInt(count+2))
    assert.equal(await after,BigInt(count+9))
    assert.equal(await other(),2n)
    const limit = narrow ? 2147483647 : hi
    input[count-1] = limit
    const fault = add.mapTransferred(input)
    assert.equal(input.byteLength,0)
    const closed = value()
    await Promise.all([fault,closed,add.map(new Type())].map(p=>assert.rejects(p,WebAssembly.RuntimeError)))
    assert.equal(await other(),2n)
    const stopped = new Error('cancel batch')
    const queued = [other(),other()]
    second.close(stopped)
    const untouched = Type.of(cast(5))
    const next = (narrow ? second.bindMapI32 : second.bindMap)('add',1)
    queued.push(next.mapTransferred(untouched))
    await Promise.all(queued.map(p=>assert.rejects(p,e=>e===stopped)))
    assert.equal(untouched[0],cast(5))
  } finally {
    task.close()
    second.close()
  }
}

// Non-mask bounds exercise groups where the OR fails but every row passes.
// A failed precheck must still respect each individual return and fault.
function guardedBatches() {
  if (!supportsKernTaskBatches()) return
  for (const narrow of [true,false]) {
    const Type = narrow ? Int32Array : BigInt64Array
    const cast = narrow ? Number : BigInt
    const max = narrow ? 2147483647n : hi
    const min = narrow ? -2147483648n : lo
    const page = 65536/Type.BYTES_PER_ELEMENT
    for (const split of [false,true]) {
      const flags = ['--io','--batch','--opt',...exportsFor(narrow?'add:i32':'add','value')]
      if (split) flags.push('--preserve-input')
      const name = split ? 'map-out.add' : 'map.add'
      function task(test,start,guarded) {
        const file = program(`task {
          var s;
          proc add(x){if ${test}{return -7;}s=s+x;return s;}
          proc value(){return s;}
          proc main(){s=${start};return 0;}
        }`)
        const module = new WebAssembly.Module(compile(file,flags))
        if (process.env.KERN_WABT) {
          const wat = run('wasm2wat',[dir+'/test.wasm'])
          const id = wat.split('(export "'+name+'" (func ')[1].split(')')[0]
          const body = wat.split('  (func (;'+id+';)')[1].split('  (func ')[0]
          assert.equal(body.match(/i(?:32|64)\.or\b/g)?.length??0,guarded?3:0)
        }
        return module
      }
      task('x>1000',0,false)
      task('bitcast_u64(x)<1001u',0,false)
      task('bitcast_u64(s)>1000u',0,false)
      const limit = page/(split?2:1)
      for (const test of ['bitcast_u64(x)>1000u','bitcast_u64(x)>=1001u']) {
        const module = task(test,2,true)
        const api = new WebAssembly.Instance(module).exports
        const fixture = [512,511,1000,0,-1,1,1,1,min,2,2,2,max,3,3,3,1001,4,4,4,1,2,3,4]
        let sum = 2
        for (const n of [0,1,2,3,4,8,15,16,17,23,24,25,limit-3,limit-2,limit-1,limit]) {
          const view = new Type(api.memory.buffer).fill(cast(-44))
          for (let i=0;i<n;i++) view[i] = cast(fixture[i%fixture.length])
          const expected = view.slice()
          for (let i=0;i<n;i++) {
            const x = view[i]
            expected[(split?n:0)+i] = cast(x<0 || x>1000 ? -7 : sum+=Number(x))
          }
          api[name](n)
          assert.deepEqual(view,expected)
          assert.equal(api.value(),BigInt(sum))
        }
        const before = new Type(api.memory.buffer).slice()
        assert.throws(()=>api[name](limit+1),WebAssembly.RuntimeError)
        assert.deepEqual(new Type(api.memory.buffer),before)
        assert.throws(()=>api[name](0),WebAssembly.RuntimeError)
      }
      const fault = task('bitcast_u64(x)>1000u',max-3n,true)
      const n = 19
      for (const mixed of [true,false]) for (let pos=0;pos<n;pos++) {
        const api = new WebAssembly.Instance(fault).exports
        const view = new Type(api.memory.buffer,0,2*n+1).fill(cast(-99))
        for (let i=0;i<n;i++) view[i] = cast(i===pos ? 4 : mixed && i%4===0 ? -1 : 0)
        const expected = view.slice()
        for (let i=0;i<pos;i++) expected[(split?n:0)+i] = cast(view[i]<0 ? -7 : max-3n)
        assert.throws(()=>api[name](n),WebAssembly.RuntimeError)
        assert.deepEqual(view,expected)
        assert.throws(()=>api.value(),WebAssembly.RuntimeError)
      }
    }
  }
  console.log('Grouped unsigned guards, checked fallback, exact-page tails and trapped prefixes passed')
}

function windowBatches() {
  if (!supportsKernTaskBatches()) return
  for (const simd of supportsKernSIMD() ? [false,true] : [false]) {
    windowCases(simd)
  }
  console.log('Conditional window updates, vector rejections, stale cells and cursor bounds passed')
}

function windowCases(simd) {
  for (const narrow of [true,false]) for (const split of [false,true]) {
    const Type = narrow ? Int32Array : BigInt64Array
    const cast = narrow ? Number : BigInt
    const top = narrow ? 2147483647 : hi, bottom = narrow ? -2147483648 : lo
    const opts = ['--io','--batch','--opt',...exportsFor('at','pos',narrow?'feed:i32':'feed','value','clear')]
    const method = split ? 'map-out.feed' : 'map.feed'
    if (split) opts.push('--preserve-input')
    if (simd && !split) {
      const exports = exportsFor(narrow?'push:i32':'push',narrow?'recent:i32':'recent',narrow?'reset:i32':'reset')
      reject('docs/web/rolling.kn','E08',[...target,'--io','--batch','--simd',...exports])
    }
    function rejectVector(file) {
      reject(file,'E08',[...target,...opts,'--simd'])
    }
    function buildWindow(size,{mask=size-1,guard='>=1001u',advance='i+1',extra='',reject=-7,fast=true}={}) {
      const file = program(`task {
        var sum;
        words data[${size}];
        var i;
        proc feed(x){
          if bitcast_u64(x)${guard}{return ${reject};}
          sum=sum-data[i]+x;
          data[i]=x;
          i=bit(${advance},${mask});
          return sum;
        }
        proc at(k){return data[k];}
        proc pos(){return i;}
        proc value(){return sum;}
        proc clear(){${extra}sum=0;return 0;}
        proc main(){return 0;}
      }`)
      if (simd && !fast) rejectVector(file)
      const module = new WebAssembly.Module(compile(file,simd && fast ? [...opts,'--simd'] : opts))
      if (process.env.KERN_WABT) {
        const wat = run('wasm2wat',[dir+'/test.wasm'])
        const id = wat.split('(export "'+method+'" (func ')[1].split(')')[0]
        const fn = wat.split('  (func (;'+id+';)')[1].split('  (func ')[0]
        const selects = (fn.match(/\bselect\b/g)??[]).length
        if (!fast) assert.ok(selects<=1)
        else {
          const limit = BigInt(guard.match(/\d+/)[0])-BigInt(guard.startsWith('>='))
          const exact = simd && (limit&(limit+1n))===0n
          const vectors = exact ? (narrow?2:4) : simd?2:0
          assert.equal(selects,exact?14:simd?11:10)
          assert.equal(fn.split('v128.load 1').length-1,vectors)
          assert.equal(fn.split('v128.store 1').length-1,exact?4*vectors:vectors)
          assert.equal(fn.split('v128.any_true').length-1,Number(simd && !exact))
          assert.equal(fn.split('i64x2.eq').length-1,narrow?0:vectors)
          const packed = exact && !narrow
          assert.equal(fn.split('i32x4.bitmask').length-1,exact?2:0)
          assert.equal(fn.split('i64x2.bitmask').length-1,0)
          assert.equal(fn.split('i8x16.shuffle').length-1,packed?2:0)
          assert.equal(fn.split('i64x2.shr_u').length-1,packed?4:0)
          assert.equal(fn.split('v128.const').length-1,packed?16:0)
          assert.equal(fn.split('i32.ctz').length-1,exact?3:0)
          assert.equal(fn.split('i32.clz').length-1,Number(exact))
          assert.equal(fn.split('i32x4.min_u').length-1,Number(simd && !exact && narrow))
          assert.equal(fn.split('i64.shr_u').length-1,narrow?3:2) // Includes the i32 lookahead.
          const accept = guard.startsWith('>=') ? 'i64.lt_u' : 'i64.le_u'
          assert.equal(fn.split(accept).length-1,4)
          assert.match(fn,/i32\.const 3\s+i32\.shr_u\s+i64\.extend_i32_u/)
          assert.equal(fn.split('i64.load 1').length-1,narrow?4:13+5*Number(exact))
          assert.equal(fn.split('i64.store 1').length-1,narrow?6:17+5*Number(exact))
          if (narrow) assert.equal(fn.split('i32.load 1').length-1,9+5*Number(exact))
        }
      }
      return new WebAssembly.Instance(module).exports
    }

    const limit = 65536/Type.BYTES_PER_ELEMENT/(split?2:1)
    for (const size of [1,2,4,64,256,512]) {
      const api = buildWindow(size,{guard:size>4?'>1000u':'>=1001u'})
      const cells = Array(size).fill(0)
      let index = 0, sum = 0
      for (const n of [0,1,2,3,4,8,11,12,13,15,16,17,18,19,20,255,256,257,259,260,511,512,513,
                       1023,1024,1025,1026,1027,1028,2047,2048,2049,limit-1,limit]) {
        // The first two ORs fail with no invalid rows. The second
        // miss reaches row 16 and the next one reaches row 1024.
        // Cross that boundary with valid inputs, then reject a run.
        const view = new Type(api.memory.buffer).fill(cast(-33))
        const edge = [511,512,0,9,512,511,1000,0,-1,50,top,1001,bottom,0,2,3]
        for (let j=0;j<n;j++) {
          const p = j%2048
          view[j] = cast(n===17 || p>=1056 && p<1088 ? -1 :
            p>=1008 && p<1056 ? 1 : edge[p%edge.length])
        }
        const expected = view.slice()
        for (let j=0;j<n;j++) {
          const x = view[j]
          if (x>=0 && x<=1000) {
            sum += Number(x)-cells[index]
            cells[index] = Number(x)
            index = (index+1)%size
          }
          expected[(split?n:0)+j] = cast(x<0 || x>1000 ? -7 : sum)
        }
        api[method](n)
        assert.deepEqual(view,expected)
        assert.equal(api.value(),BigInt(sum))
        assert.equal(api.pos(),BigInt(index))
        for (let j=0;j<size;j++) assert.equal(api.at(BigInt(j)),BigInt(cells[j]))
        if (n===255) {
          api.clear() // Leave stale cells in the window.
          sum = 0
        }
      }
      const before = new Type(api.memory.buffer).slice()
      assert.throws(()=>api[method](limit+1),WebAssembly.RuntimeError)
      assert.deepEqual(new Type(api.memory.buffer),before)
      assert.throws(()=>api.value(),WebAssembly.RuntimeError)
    }

    // Alternate bursts and clean stretches with a nonzero incoming cursor.
    // At 256, a pair of mixed groups can go directly to the 2048 boundary.
    // Move the pair across the deadline and exercise each truncated tail.
    for (const delay of [0,2040,2044,2048,2052]) {
      const api = buildWindow(64,{guard:'>65535u',reject:-1})
      const cells = Array(64).fill(0)
      let slot = 0, total = 0
      for (const n of [3,255,257,2047,2049,2305,4094,4095,4096,limit]) {
        const view = new Type(api.memory.buffer).fill(cast(-33))
        const p = 256+delay
        for (let i=0;i<n;i++) {
          const mixed = i<20 || (i>=p && i<p+20) || (i>=3072 && i<3120)
          view[i] = cast(mixed && i%4===0 ? 65536 : (i*37+slot)%65536)
        }
        const expected = view.slice()
        for (let i=0;i<n;i++) {
          const x = Number(view[i])
          if (x<=65535) {
            total += x-cells[slot]
            cells[slot] = x
            slot = (slot+1)%64
          }
          expected[(split?n:0)+i] = cast(x>65535 ? -1 : total)
        }
        api[method](n)
        assert.deepEqual(view,expected)
        assert.equal(api.value(),BigInt(total))
        assert.equal(api.pos(),BigInt(slot))
        for (let i=0;i<64;i++) assert.equal(api.at(BigInt(i)),BigInt(cells[i]))
      }
    }

    // A final valid or rejected group must publish the byte cursor
    // before the scalar tail, even if the group could skip the usual join.
    for (const endRejected of [false,true]) {
      const api = buildWindow(64,{guard:'>65535u',reject:-1})
      const inputs = endRejected ? [1,2,3,4,-1,-1,-1,-1,5] : [1,2,3,4,5]
      const n = inputs.length
      const view = new Type(api.memory.buffer).fill(cast(-33))
      view.set(inputs.map(cast))
      const expected = view.slice()
      expected.set((endRejected ? [1,3,6,10,-1,-1,-1,-1,15] : [1,3,6,10,15]).map(cast),split?n:0)
      api[method](n)
      assert.deepEqual(view,expected)
      assert.equal(api.pos(),5n)
      assert.equal(api.value(),15n)
      for (let j=0;j<64;j++) assert.equal(api.at(BigInt(j)),BigInt(j<5?j+1:0))
    }

    // Check mask generation at zero, signed LEB boundaries and the top
    // signed i32 input. A value just over the limit may still fit the mask.
    if (simd) for (const k of [0,1,62,63,64,8191,8192,2147483647]) {
      const guard = k===8191 ? '>=8192u' : '>'+k+'u'
      const api = buildWindow(1,{guard})
      const view = new Type(api.memory.buffer).fill(cast(-33))
      const n = 515
      const expected = view.slice()
      let last = 0
      for (let i=0;i<n;i++) {
        const x = i%97===45 ? k : i%97===46 ? k+1 : i%2 ? bottom : top
        view[i] = expected[i] = cast(x)
      }
      for (let i=0;i<n;i++) {
        const x = Number(view[i])
        expected[(split?n:0)+i] = cast(x<0 || x>k ? -7 : last=x)
      }
      api[method](n)
      assert.deepEqual(view,expected)
      assert.equal(api.value(),BigInt(last))
      assert.equal(api.at(0n),BigInt(last))
    }

    // Each bit of the combined mask must address the same row for
    // in-place and split batches, even across calls and tiny windows.
    if (simd) for (const size of [1,2,64]) {
      const options = {guard:'>=65536u',reject:63}
      const api = buildWindow(size,options), scalar = buildWindow(size,options)
      const lanes = 8
      for (let hits=1;hits<=3;hits++) for (let lane=0;lane<lanes;lane++) {
        const view = new Type(api.memory.buffer).fill(cast(-33))
        const n = 2048+lanes+lane%4
        for (let i=0;i<n;i++) {
          const selected = (i+lanes-lane)%lanes<hits
          view[i] = cast(i>=32 && selected ? (i*13)&65535 : i%2 ? bottom : 65536)
        }
        const expected = view.slice()
        for (let i=0;i<n;i++) expected[(split?n:0)+i] = scalar.feed(view[i])
        api[method](n)
        assert.deepEqual(view,expected)
        assert.equal(api.pos(),scalar.pos())
        assert.equal(api.value(),scalar.value())
        for (let i=0;i<size;i++) assert.equal(api.at(BigInt(i)),scalar.at(BigInt(i)))
      }
    }

    // Test all 28 ordered pairs, eight singles, the empty block and
    // six adjacent triples and every fallback mask. Vary the tail and distance since
    // the last match. A one-cell window must read the first replacement
    // before committing the second, even when the cursor wraps.
    if (simd) for (const size of [1,2,64]) {
      const options = {guard:'>65535u',reject:-41}
      const api = buildWindow(size,options), scalar = buildWindow(size,options)
      for (let mask=0;mask<256;mask++) {
        const view = new Type(api.memory.buffer).fill(cast(-17))
        const start = mask&1 ? 16 : 256
        const n = start+32+(mask%16)
        for (let i=0;i<n;i++) {
          const bit = i-start
          const hit = bit>=0 && bit<8 && (mask>>bit&1)
          view[i] = cast(hit ? 65535-bit : i===start+23 ? mask : 2**(16+i%15))
        }
        const expected = view.slice()
        for (let i=0;i<n;i++) expected[(split?n:0)+i] = scalar.feed(view[i])
        api[method](n)
        assert.deepEqual(view,expected)
        assert.equal(api.pos(),scalar.pos())
        assert.equal(api.value(),scalar.value())
        for (let j=0;j<size;j++) assert.equal(api.at(BigInt(j)),scalar.at(BigInt(j)))
      }
    }

    // Put a three-reading run in each possible position in the last
    // complete vector block. The three public writes use saved inputs.
    // Check all bytes after the tail and both ends of the signed LEB range.
    if (simd) for (const reject of [-64,-1,0,1,63]) {
      const options = {guard:'>255u',reject}
      const api = buildWindow(2,options), scalar = buildWindow(2,options)
      for (let first=0;first<6;first++) for (let tail=0;tail<8;tail++) {
        const n = limit-8+tail
        const view = new Type(api.memory.buffer).fill(cast(-33))
        for (let i=0;i<n;i++) {
          const lane = i-(limit-16)-first
          view[i] = cast(lane>=0 && lane<3 ? 255-lane : 2**(8+i%23))
        }
        const expected = view.slice()
        for (let i=0;i<n;i++) expected[(split?n:0)+i] = scalar.feed(view[i])
        api[method](n)
        assert.deepEqual(view,expected)
        assert.equal(api.value(),scalar.value())
        assert.equal(api.pos(),scalar.pos())
        for (const j of [0n,1n]) assert.equal(api.at(j),scalar.at(j))
      }
    }

    // Each i64 fill must sign-extend its exact one-byte payload.
    if (simd && !narrow) for (let reject=-64;reject<64;reject++) {
      const api = buildWindow(1,{guard:'>=1u',reject})
      const view = new Type(api.memory.buffer).fill(-97n)
      const n = 64
      for (let i=0;i<n;i++) view[i] = 1n<<BigInt(i%63)
      view.fill(0n,26,29)
      const expected = view.slice()
      expected.fill(BigInt(reject),split?n:0,split?2*n:n)
      expected.fill(0n,(split?n:0)+26,(split?n:0)+29)
      api[method](n)
      assert.deepEqual(view,expected)
      assert.equal(api.value(),0n)
      assert.equal(api.at(0n),0n)
    }

    // Cross the signed i32 boundary and finish at the largest positive
    // nine-byte signed LEB bound. The two accepted words still sum to
    // at most 2^63 - 2. Keep the high bits intact in the host oracle.
    if (simd && !narrow) for (const bits of [32n,47n,62n]) {
      const firstInvalid = 1n<<bits
      const options = {guard:'>'+(firstInvalid-1n)+'u',reject:-64}
      const api = buildWindow(2,options), scalar = buildWindow(2,options)
      for (let tail=0;tail<8;tail++) {
        const n = limit-tail
        const view = new Type(api.memory.buffer).fill(-13n)
        for (let i=0;i<n;i++) {
          const k = i%40
          view[i] = k===16 || k===23 ? firstInvalid-BigInt(k) : i%2 ? lo : firstInvalid
        }
        const expected = view.slice()
        for (let i=0;i<n;i++) expected[(split?n:0)+i] = scalar.feed(view[i])
        api[method](n)
        assert.deepEqual(view,expected)
        assert.equal(api.value(),scalar.value())
        assert.equal(api.pos(),scalar.pos())
        for (const j of [0n,1n]) assert.equal(api.at(j),scalar.at(j))
      }
    }

    // With a 64-row window the largest i32-safe threshold is 2^25 - 1.
    // The next value can overflow on the last addition. Keep the checked
    // result path and the exact output prefix even in a split buffer.
    if (simd && narrow) for (const k of [33554432,2147483647]) {
      const checked = buildWindow(64,{guard:'>'+k+'u',reject:-41,fast:false})
      const input = new Type(checked.memory.buffer).fill(33554432)
      const expected = input.slice()
      for (let i=0;i<63;i++) expected[(split?64:0)+i] = (i+1)*33554432
      assert.throws(()=>checked[method](64),WebAssembly.RuntimeError)
      assert.deepEqual(input,expected)
    }

    // Replay the same irregular runs across guard masks, tails and
    // successive calls. Compare every byte with the single-row method.
    const thresholds = [0,9,61,65,1000,8191,32768,65535,131071,1048575,33554431]
    if (!narrow) thresholds.push(2147483647)
    if (simd) for (const k of thresholds) {
      const options = {guard:'>'+k+'u',reject:-41}
      const api = buildWindow(64,options), scalar = buildWindow(64,options)
      let seed = 0x12151234
      function random() {
        seed ^= seed<<13
        seed ^= seed>>>17
        seed ^= seed<<5
        return seed>>>0
      }
      const periods = [2,510,63,1024,11,4097]
      for (let trial=0;trial<45;trial++) {
        const n = trial<8 ? limit-trial : random()%limit+1
        const view = new Type(api.memory.buffer).fill(cast(-37))
        const period = periods[trial%periods.length]
        for (let i=0;i<n;i++) {
          const x = random()
          view[i] = cast(x%period===0 ? x%(k+1) :
            [k+1,2**(8+x%23),bottom,top,-1,k+25,2**(16+x%15)][x%7])
        }
        const expected = view.slice()
        for (let i=0;i<n;i++) expected[(split?n:0)+i] = scalar.feed(view[i])
        api[method](n)
        assert.deepEqual(view,expected)
        assert.equal(api.pos(),scalar.pos())
        assert.equal(api.value(),scalar.value())
        for (let i=0n;i<64n;i++) assert.equal(api.at(i),scalar.at(i))
      }
    }

    // Disjoint high bits defeat the packed AND. A valid lane anywhere in
    // the second vector block must stop rejection before any of its stores.
    if (simd) for (const reject of [-64,-1,0,1,63]) {
      const make = () => buildWindow(8,{reject,guard:reject<0?'>1000u':'>=1001u'})
      const api = make(), scalar = make()
      const lanes = 32/Type.BYTES_PER_ELEMENT
      const edge = 16+2*lanes
      for (const n of [edge-1,edge,edge+1,limit-1,limit]) {
        for (let lane=-1;lane<lanes;lane++) {
          const view = new Type(api.memory.buffer).fill(cast(-33))
          for (let j=0;j<n;j++) view[j] = cast(j%2 ? bottom : 1024)
          const start = n===limit ? n-lanes : edge-lanes
          if (lane>=0) view[start+lane] = cast(1000-lane)
          if (n===edge+1) view[n-1] = cast(1001)
          const expected = view.slice()
          for (let i=0;i<n;i++) expected[(split?n:0)+i] = scalar.feed(view[i])
          api[method](n)
          assert.deepEqual(view,expected)
          assert.equal(api.pos(),scalar.pos())
          assert.equal(api.value(),scalar.value())
          for (let j=0n;j<8n;j++) assert.equal(api.at(j),scalar.at(j))
        }
      }
    }

    // Let a vector run cross the proposed 256 or 2048 row end.
    // A mixed block must resume at exactly the first unconsumed row.
    if (simd) {
      const api = buildWindow(64), scalar = buildWindow(64)
      const lanes = 32/Type.BYTES_PER_ELEMENT
      for (const end of [256,2048,limit-lanes]) {
        for (const count of [0,1,lanes-1,lanes]) {
          const n = Math.min(limit,end+3*lanes+3)
          const view = new Type(api.memory.buffer).fill(cast(-33))
          for (let i=0;i<n;i++) {
            const near = i>=end-count && i<end+lanes-count
            view[i] = cast(near ? i%1001 : i%2 ? bottom : 1024)
          }
          const expected = view.slice()
          for (let i=0;i<n;i++) expected[(split?n:0)+i] = scalar.feed(view[i])
          api[method](n)
          assert.deepEqual(view,expected)
          assert.equal(api.pos(),scalar.pos())
          assert.equal(api.value(),scalar.value())
          for (let i=0n;i<64n;i++) assert.equal(api.at(i),scalar.at(i))
        }
      }
    }

    // Exercise both halves of every packed load. One valid reading
    // anywhere in the lookahead has to stop the run before that group.
    for (const reject of [-64,-1,0,1,63]) {
      const api = buildWindow(8,{reject,guard:reject<0?'>1000u':'>=1001u'})
      const lanes = 32/Type.BYTES_PER_ELEMENT
      const history = Array(8).fill(0)
      let next = 0
      for (const n of [4+lanes-1,4+lanes,4+lanes+1,4+2*lanes+3,limit]) {
        for (let lane=-1;lane<lanes;lane++) {
          const view = new Type(api.memory.buffer).fill(cast(4095))
          // One valid group aligns the last lookahead with the page end.
          if (n===limit) view.fill(cast(1000),0,4)
          const pos = (n===limit?n-lanes:4)+lane
          if (lane>=0 && pos<n) view[pos] = cast(10+lane)
          const expected = view.slice()
          for (let i=0;i<n;i++) {
            let result = reject
            if (view[i]<=1000) {
              history[next] = Number(view[i])
              next = (next+1)%8
              result = history.reduce((a,b)=>a+b)
            }
            expected[(split?n:0)+i] = cast(result)
          }
          api[method](n)
          assert.deepEqual(view,expected)
          assert.equal(api.pos(),BigInt(next))
          assert.equal(api.value(),BigInt(history.reduce((a,b)=>a+b)))
          for (let j=0;j<8;j++) assert.equal(api.at(BigInt(j)),BigInt(history[j]))
        }
      }
    }

    if (narrow) {
      // The word sum is safe but successive i32 results can overflow.
      // Preserve the result check and the exact completed prefix.
      const api = buildWindow(16,{guard:'>4294967295u',fast:false})
      const view = new Type(api.memory.buffer,0,16).fill(1)
      view[0] = top
      const expected = view.slice()
      expected[split?8:0] = top
      assert.throws(()=>api[method](8),WebAssembly.RuntimeError)
      assert.deepEqual(view,expected)
      assert.throws(()=>api.pos(),WebAssembly.RuntimeError)
    } else {
      // Keep the full comparison literal and selected cell above 32 bits.
      const high = 1n<<48n
      const n = 2051
      const api = buildWindow(16,{guard:'>=281474976710656u'})
      const scalar = buildWindow(16,{guard:'>=281474976710656u'})
      const input = new Type(api.memory.buffer).fill(-33n)
      for (let j=0;j<n;j++) input[j] = j%7===0 ? high : high-1n-BigInt(j)
      const expected = input.slice()
      for (let j=0;j<n;j++) expected[(split?n:0)+j] = scalar.feed(input[j])
      api[method](n)
      assert.deepEqual(input,expected)
      assert.equal(api.pos(),scalar.pos())
      assert.equal(api.value(),scalar.value())
      for (let j=0n;j<16n;j++) assert.equal(api.at(j),scalar.at(j))
    }

    buildWindow(8,{mask:5,fast:false})
    buildWindow(8,{advance:'i+2',fast:false})
    buildWindow(8,{mask:3,extra:'i=6;',fast:false})
    const faulty = buildWindow(8,{extra:'i=9999999;',fast:false})
    faulty.clear()
    const view = new Type(faulty.memory.buffer,0,34).fill(cast(-1))
    faulty[method](16)
    assert.equal(faulty.pos(),9999999n)
    view.fill(cast(-1))
    view[13] = cast(1)
    const expected = view.slice()
    expected.fill(cast(-7),split?16:0,(split?16:0)+13)
    assert.throws(()=>faulty[method](16),WebAssembly.RuntimeError)
    assert.deepEqual(view,expected)
    assert.throws(()=>faulty.value(),WebAssembly.RuntimeError)
  }
}

async function groupedBatches() {
  const source = `task {
    var s;
    proc add(x){if x<0{return -1;}s=s+x;return s;}
    proc pair(x,y){s=s+x+y;return s;}
    proc value(){return s;}
    proc main(){s=2;return 0;}
  }`
  const flags = ['--io','--batch']
  const ordinary = [...flags,...exportsFor('pair','value')]
  const fallback = program(source.replace('s=2;', 's=add(2);'))
  assert.deepEqual(compile(fallback,ordinary),compile(fallback,[...ordinary,'--opt']))
  const file = program(source)
  rejectExport(file,'E08',[...target,'--io','--opt',...exportsFor('add')])
  for (const narrow of [false,true]) {
    const args = [...ordinary,...exportsFor(narrow?'add:i32':'add')]
    run('./kern',['check',file,...target,...args,'--opt'])
    const base = compile(file,args), code = compile(file,[...args,'--opt'])
    assert.ok(code.length>base.length)
    assert.deepEqual(compile(file,['--opt',...args]),code)
    if (process.env.KERN_WABT) {
      const wat = run('wasm2wat',[dir+'/test.wasm'])
      const id = wat.split('(export "map.add" (func ')[1].split(')')[0]
      const body = wat.split('  (func (;'+id+';)')[1].split('  (func ')[0]
      assert.equal(body.match(/\bloop\b/g)?.length,2)
      assert.equal(body.match(/i(?:32|64)\.store 1\b/g)?.length,5)
    }
    if (!supportsKernTaskBatches()) continue
    const apps = await Promise.all([base,code].map(b=>loadKernLibrary(b)))
    const Type = narrow ? Int32Array : BigInt64Array
    const cast = narrow ? Number : BigInt
    const page = 65536/Type.BYTES_PER_ELEMENT
    const counts = [...Array.from({length:18},(_,i)=>i),page-1,page,page+1,2*page+2,8*page+3]
    let total = 2
    for (const n of counts) {
      const input = Type.from({length:n},(_,i)=>cast(i%9===2 ? -1 : i%37))
      const expected = input.map(x=>cast(x<0 ? -1 : total+=Number(x)))
      for (const app of apps) {
        const batch = (narrow ? app.bindMapI32 : app.bindMap)('add',1)
        assert.deepEqual(batch.map(input),expected)
        assert.equal(app.instance.exports.value(),BigInt(total))
        assert.equal(app.instance.exports.pair(1n,2n),BigInt(total+3))
      }
      total += 3
    }
    checkGroupedFaults(apps[1].module,Type,cast)
    await groupedWorker(apps[1].module,narrow)
  }
  console.log('Grouped and single-row task batches matched with all tail lengths')
}

async function namedBatches() {
  const trap = WebAssembly.RuntimeError
  const flags = ['--batch',...exportsFor('rgba','luma:i32','mix')]
  run('./kern',['check','docs/web/colors.kn',...target,...flags])
  const colors = await loadKernLibrary(compile('docs/web/colors.kn',flags))
  const gray = colors.bindMapI32('luma',3)
  assert.equal(colors.instance.exports.main,undefined)
  assert.deepEqual([...gray.map(Int32Array.of(255,0,0,0,255,0))],[77,149])
  assert.deepEqual([...colors.bindMap('rgba',4).map(BigInt64Array.of(0n,0n,0n,255n))],[0xff000000n])
  assert.throws(()=>gray.map(Int32Array.of(1,2)),TypeError)
  assert.throws(()=>colors.instance.exports['map.luma'](5462),trap)
  assert.equal(gray.map(new Int32Array(3*5461)).length,5461)
  const plain = await loadKernLibrary(compile('docs/web/colors.kn',flags.slice(1)))
  assert.throws(()=>plain.bindMap('mix',3),TypeError)

  if (!supportsKernTaskBatches()) {
    console.log('No multi-memory, skipping batched tasks')
    return
  }
  const args = ['--io','--batch',...exportsFor('push:i32','recent','reset:i32')]
  const file = 'docs/web/rolling.kn'
  run('./kern',['check',file,...target,...args])
  const lib = await loadKernLibrary(compile(file,args))
  const api = lib.instance.exports
  assert.deepEqual(WebAssembly.Module.imports(lib.module),[])
  assert.deepEqual(Object.keys(api),['memory','push','recent','reset','map.push','map.recent','map.reset'])
  assert.throws(()=>lib.bind('map.push',1),TypeError)
  assert.throws(()=>lib.bindMap('push',1),TypeError)
  assert.throws(()=>lib.bindMapI32('recent',1),TypeError)
  assert.throws(()=>lib.bindMapI32('push',2),TypeError)
  const push = lib.bindMapI32('push',1), recent = lib.bindMap('recent',1)
  for (const count of [-1,0.25,NaN,Infinity,2**29,2**32]) {
    assert.throws(()=>push.prepareMap(count),RangeError)
  }
  for (const input of [null,[9],Uint32Array.of(9),BigInt64Array.of(9n)]) {
    assert.throws(()=>push.map(input),TypeError)
  }
  assert.throws(()=>push.map(Int32Array.of(9),2),TypeError)
  const saved = push.map(Int32Array.of(7,8,-1,65536,9))
  assert.deepEqual([...saved],[7,15,-1,-1,24])
  const borrowed = push.prepareMap(16384)
  borrowed.input.fill(1)
  assert.equal(borrowed.run().at(-1),64)
  const ages = recent.prepareMap(8193)
  assert.throws(()=>borrowed.run(),/grew/)
  ages.input.fill(63n)
  assert.ok(ages.run().every(x=>x===1n))
  new Uint8Array(api.memory.buffer).fill(255)
  assert.equal(api.push(5),68)
  assert.deepEqual([...recent.map(BigInt64Array.of(0n,1n,63n,64n))],[5n,1n,1n,-1n])
  assert.deepEqual([...saved],[7,15,-1,-1,24])
  assert.deepEqual([...lib.bindMapI32('reset',0).map(new Int32Array(),3)],[0,0,0])
  assert.equal(api.recent(0n),0n)

  for (const [key,n] of [['push',-1],['push',16385],['recent',8193],['reset',16385]]) {
    const app = new WebAssembly.Instance(lib.module).exports
    const words = new Int32Array(app.memory.buffer)
    words.fill(18)
    assert.throws(()=>app['map.'+key](n),trap)
    assert.ok(words.every(x=>x===18))
    assert.throws(()=>app.reset(),trap)
    assert.throws(()=>app['map.push'](0),trap)
  }
  const source = `list tags { 9 8 7 6 5 4 3 2 1 0 }
    task {var value;buf b[70000];
      proc bump(x){value=x+1;return value;}
      proc sum(x,y){return bump(x)+y;}
      proc index(n){return b[n];}
      proc divide(n){return value/n;}
      proc main(){b[69999]=tags[2];return bump(-1);}}`
  const code = compile(program(source),['--io','--batch',...exportsFor('sum','bump:i32','index','divide')])
  const mod = new WebAssembly.Module(code)
  for (const [name,bad] of [['sum',[hi,1n]],['index',[70000n]],['divide',[0n]]]) {
    const task = await loadKernLibrary(mod)
    const ok = task.bindMap('sum',2)
    assert.deepEqual([...ok.map(BigInt64Array.of(2147483647n,0n,5n,6n))],[2147483648n,12n])
    assert.equal(task.bind('index',1)(69999),7n)
    assert.throws(()=>task.bindMap(name,bad.length).map(BigInt64Array.from(bad)),trap)
    assert.throws(()=>ok.prepareMap(0).run(),trap)
    assert.throws(()=>task.bindI32('bump',1)(1),trap)
  }
  await arrayFaults(mod)
  const fresh = await loadKernLibrary(mod)
  const rows = fresh.bindMapI32('bump',1).prepareMap(3)
  rows.input.set([2,2147483647,5])
  assert.throws(()=>rows.run(),trap)
  assert.deepEqual([...rows.input],[3,2147483647,5])
  assert.throws(()=>fresh.instance.exports.index(0n),trap)
  assert.throws(()=>rows.run(),trap)
  console.log('Named Wasm batches, private memory, growth and fault closure passed')
}

async function arrayFaults(mod) {
  const trap = WebAssembly.RuntimeError
  const app = await loadKernLibrary(mod)
  const bump = app.bindMapI32('bump',1)
  const input = Int32Array.of(4,2147483647,6)
  const detached = new Int32Array(3)
  structuredClone(detached.buffer,{transfer:[detached.buffer]})
  for (const invalid of [null,[],new Int32Array(2),new Uint32Array(3),detached,bump.prepareMap(3).input]) {
    assert.throws(()=>bump.mapInto(input,invalid),TypeError)
  }
  assert.throws(()=>bump.mapInto(new Int32Array(),detached),TypeError)
  assert.equal(app.bind('divide',1)(1),0n)
  assert.throws(()=>bump.mapInto(input,input),trap)
  assert.deepEqual([...input],[4,2147483647,6])
  assert.throws(()=>bump.mapInto(new Int32Array(),new Int32Array()),trap)

  const count = 131075
  const late = await loadKernLibrary(mod)
  const values = new Int32Array(count).fill(3)
  values[count-1] = 2147483647
  const tiled = late.bindMapI32('bump',1)
  assert.throws(()=>tiled.map(values),trap)
  assert.equal(late.instance.exports.memory.buffer.byteLength,131072)
  assert.throws(()=>tiled.map(new Int32Array()),trap)
  assert.equal(values[0],3)
  const wide = await loadKernLibrary(mod)
  const results = new BigInt64Array(count).fill(123n)
  const words = new BigInt64Array(count*2).fill(5n)
  words[words.length-2] = hi
  assert.throws(()=>wide.bindMap('sum',2).mapInto(words,results),trap)
  assert.ok(results.every(x=>x===123n))
  assert.throws(()=>wide.instance.exports.index(0n),trap)
}

async function numberExports() {
  const names = exportsFor('id:i32','zero:i32','full','above:i32','below:i32')
  const pure = program('fn id(x) = x fn zero() = 0 fn full(x) = id(x) ' +
    'fn above() = 2147483648 fn below() = -2147483649 fn main(x,y) = max(x,y)')
  run('./kern',['check',pure,...target,...names])
  for (const options of [[],['--batch'],['--batch','--simd']]) {
    const lib = await loadKernLibrary(compile(pure,[...options,...names]))
    const id = lib.bindI32('id',1)
    for (const x of [-2147483648,-1,0,1,2147483647]) assert.equal(id(x),x)
    for (const x of [-2147483649,2147483648,2**32,1.5,NaN,Infinity,'1',null,1n]) {
      assert.throws(()=>id(x),RangeError)
    }
    assert.throws(()=>id(),TypeError)
    assert.throws(()=>id(1,2),TypeError)
    assert.throws(()=>lib.bindI32('id',0),TypeError)
    assert.throws(()=>lib.bind('zero',0),TypeError)
    assert.throws(()=>lib.bindI32('full',1),TypeError)
    assert.throws(()=>lib.bindI32('main',2),TypeError)
    assert.throws(()=>lib.bindI32('zero',0)(0),TypeError)
    assert.equal(lib.bindI32('zero',0)(),0)
    for (const name of ['above','below']) assert.throws(lib.bindI32(name,0),WebAssembly.RuntimeError)
    assert.equal(lib.bind('full',1)(hi),hi)
    if (options.length) {
      assert.deepEqual([...lib.bindMap('main',2).map(BigInt64Array.of(3n,5n))],[5n])
      const kernel = await loadKern(lib.module)
      assert.deepEqual([...kernel.map(BigInt64Array.of(lo,hi,0n,-1n))],[hi,0n])
    }
  }

  // All 66 scalar signatures in one module, followed by map and render.
  const fns = ['fn main(x,y) = max(x,y)'], exports = []
  for (let n=0;n<=32;n++) {
    const args = Array.from({length:n},(_,i)=>'a'+i)
    const expr = args.reduce((body,x)=>`max(${body},${x})`,'-2147483648')
    for (const prefix of ['wide','small']) {
      fns.push(`fn ${prefix}${n}(${args}) = ${expr}`)
      exports.push(prefix+n+(prefix === 'wide' ? '' : ':i32'))
    }
  }
  const all = await loadKernLibrary(compile(program(fns.join('\n')),
    ['--no-solver','--batch','--simd',...exportsFor(...exports)]))
  for (let n=0;n<=32;n++) {
    const values = Array.from({length:n},(_,i)=>i-32)
    const narrow = all.bindI32('small'+n,n)
    const wide = all.bind('wide'+n,n)
    assert.equal(BigInt(narrow(...values)),wide(...values))
    for (const [fn, rows, Type] of [[narrow,all.bindMapI32('small'+n,n),Int32Array],
                                    [wide,all.bindMap('wide'+n,n),BigInt64Array]]) {
      const cast = Type === Int32Array ? Number : BigInt
      const cases = [values,...values.map((_,i)=>values.map((x,j)=>i===j ? 1000+i : x))]
      const input = Type.from(cases.flat(),cast)
      assert.deepEqual([...rows.map(input,cases.length)],cases.map(row=>fn(...row)))
      assert.deepEqual([...input],cases.flat().map(cast))
    }
    for (let i=0;i<n;i++) {
      const one = values.slice()
      one[i] = 2147483647
      assert.equal(narrow(...one),2147483647)
      assert.equal(wide(...one),2147483647n)
    }
  }
  const state = program(`task {var value;
    proc add(x){value=x+1;return value;}
    proc call(){return add(2147483647)-1;}
    proc readback(){return value;}
    proc main(){return 0;}}`)
  const flags = ['--io',...exportsFor('call:i32','add:i32','readback')]
  const app = await loadKernLibrary(compile(state,flags))
  const add = app.bindI32('add',1), call = app.bindI32('call',0), read = app.bind('readback',0)
  assert.equal(call(),2147483647)
  assert.throws(()=>add(2**32),RangeError)
  assert.equal(read(),2147483648n)
  assert.equal(add(-2147483648),-2147483647)
  assert.throws(()=>add(2147483647),WebAssembly.RuntimeError)
  for (const fn of [call,read,()=>add(0)]) assert.throws(fn,WebAssembly.RuntimeError)
  assert.equal((await loadKernLibrary(app.module)).bind('readback',0)(),0n)
  const params = Array.from({length:32},(_,i)=>'x'+i)
  const file = program(`task {proc sum(${params}){return ${params.join('+')};}proc main(){return 0;}}`)
  const sum = (await loadKernLibrary(compile(file,['--io',...exportsFor('sum:i32')]))).bindI32('sum',32)
  assert.throws(()=>sum(...params),RangeError)
  assert.equal(sum(...params.map((_,i)=>i)),496)
  if (supportsKernTaskBatches()) {
    const flags = ['--io','--batch',...exportsFor('sum:i32')]
    const many = await loadKernLibrary(compile(file,flags))
    const block = many.bindMapI32('sum',32).prepareMap(512)
    block.input.set(Int32Array.from({length:16384},(_,i)=>i))
    const results = block.run()
    assert.ok(results.every((x,i)=>x===i*1024+496))
    assert.throws(()=>many.instance.exports['map.sum'](513),WebAssembly.RuntimeError)
    assert.throws(()=>block.run(),WebAssembly.RuntimeError)
  }

  for (const name of ['id','id:i32','main:i32','memory:i32','map:i32','render:i32','id:u32','id:i32:i32',':i32']) {
    rejectExport('fn id(x) = x','E08',[...target,...exportsFor('id:i32',name)])
  }
  rejectExport('fn octet(x:u8) = x','E24',[...target,...exportsFor('octet:i32')])
  rejectExport('task {proc f(x:u64){return bitcast_i64(x);}proc main(){return 0;}}',
               'E24',[...target,'--io',...exportsFor('f:i32')])
}

// Separate output must begin after the entire input, including tails. Check
// every byte before and after the result for two calls with the same rows.
async function checkSeparateMaps(file, options, cases) {
  const ordinary = await loadKernLibrary(compile(file,options))
  const separate = await loadKernLibrary(compile(file,[...options,'--preserve-input']))
  const api = separate.instance.exports
  for (const [name,n,Type,kind] of cases) {
    const normal = ordinary['bindMap'+kind](name,n)
    const bound = separate['bindMap'+kind](name,n)
    assert.equal(normal.preservesInput,false)
    assert.equal(bound.preservesInput,true)
    assert.equal(api['map.'+name],undefined)
    assert.throws(()=>separate.bind('map-out.'+name,1),TypeError)
    const width = Type.BYTES_PER_ELEMENT
    const max = Math.floor(65536/(width*(n+1)))
    for (const count of [0,1,2,3,4,5,7,8,15,16,17,31,32,33,max-1,max]) {
      const block = bound.prepareMap(count)
      const mem = new Uint8Array(api.memory.buffer)
      mem.fill(0xa5)
      const start = block.input.byteLength
      for (let i=0;i<start;i++) mem[i] = (i*193+(i>>>4))&255
      const expected = normal.map(block.input,count)
      const snapshot = mem.slice()
      snapshot.set(new Uint8Array(expected.buffer,expected.byteOffset,expected.byteLength),start)
      for (let pass=0;pass<2;pass++) {
        const out = block.run()
        assert.equal(out.byteOffset,start)
        assert.equal(out.length,count)
        assert.equal(Buffer.compare(mem,snapshot),0,name+' at '+count)
      }
    }
    for (const bad of [-1,max+1]) {
      const raw = new WebAssembly.Instance(separate.module).exports
      const region = new Uint8Array(raw.memory.buffer).fill(0x5a)
      assert.throws(()=>raw['map-out.'+name](bad),WebAssembly.RuntimeError)
      assert.ok(region.every(x=>x===0x5a))
      if (options.includes('--io')) assert.throws(()=>raw['map-out.'+name](0),WebAssembly.RuntimeError)
      else raw['map-out.'+name](0)
    }
  }
}

async function separateBatches() {
  const flags = ['--batch','--preserve-input']
  const file = program('fn main(x,y) = bxor(x,y)')
  rejectExport(file,'E08',[...target,'--preserve-input'])
  rejectExport(file,'E08',flags)
  const a = BigInt64Array.of(3n,4n,7n,2n,11n,-1n)
  for (const mode of [[],['--simd']]) {
    const shader = await build(file,[...flags,...mode])
    const lib = await loadKernLibrary(shader.module)
    assert.ok(shader.preservesInput && lib.bindMap('main',2).preservesInput)
    const block = shader.prepareMap(3)
    block.input.set(a)
    assert.deepEqual([...block.run()],[7n,5n,-12n])
    assert.deepEqual(block.input,a)
    block.input[1]=1n
    assert.deepEqual([...block.run()],[2n,5n,-12n])
    const api = shader.instance.exports
    assert.throws(()=>api['map-out'](2731),WebAssembly.RuntimeError)
    assert.throws(()=>shader.prepareMap(Math.floor(32767*65536/24)+1),/memory limit/)
    // Starting with a full page as input forces growth before output fits.
    const rows = new BigInt64Array(api.memory.buffer,0,8192-2).fill(-1n)
    const output = shader.map(rows)
    assert.equal(rows.buffer.byteLength,0)
    assert.equal(output.length,4095)
    assert.ok(output.every(x=>x===0n))
    assert.throws(()=>block.run(),/grew/)
    const more = new BigInt64Array(api.memory.buffer).fill(7n)
    const out = new BigInt64Array(more.length/2)
    shader.mapInto(more,out)
    assert.ok(out.every(x=>x===0n))
    assert.equal(more.buffer.byteLength,0)
    const overlap = a.slice()
    shader.mapInto(overlap,overlap.subarray(2,5))
    assert.deepEqual([...overlap],[3n,4n,7n,5n,-12n,-1n])
    assert.throws(()=>shader.mapInto(a,shader.prepareMap(3).input.subarray(0,3)),TypeError)
    assert.deepEqual([...shader.render(1,1)],[0,0,0,0])
  }
  for (const mode of [[],['--simd']]) {
    const opts = ['--batch','--no-solver',...mode]
    await checkSeparateMaps('docs/web/filters.kn',
      [...opts,...exportsFor('clip:u8','lower:u8','middle:u8','intensity:u8','ascending:i32','median64')],
      [['clip',1,Uint8Array,'U8'],['lower',2,Uint8Array,'U8'],['middle',3,Uint8Array,'U8'],
       ['intensity',3,Uint8Array,'U8'],['ascending',3,Int32Array,'I32'],['median64',3,BigInt64Array,'']])
  }
  if (supportsKernTaskBatches()) await separateState(flags)
  console.log('Separate output, repeated calls, guards, scratch growth and state passed')
}

async function separateState(flags) {
  const file = program(`task {
    var total;
    proc add(x){total=total+x;return total;}
    proc pair(x,y){total=total+x+y;return total;}
    proc next(){total=total+1;return total;}
    proc main(){total=2;return 0;}
  }`)
  const args = ['--io',...flags,'--opt',...exportsFor('add:i32','pair','next')]
  const lib = await loadKernLibrary(compile(file,args))
  const block = lib.bindMapI32('add',1).prepareMap(7)
  block.input.fill(1)
  assert.deepEqual([...block.run()],[3,4,5,6,7,8,9])
  assert.deepEqual([...block.run()],[10,11,12,13,14,15,16])
  assert.ok(block.input.every(x=>x===1))
  const pair = lib.bindMap('pair',2).prepareMap(3)
  pair.input.set([1n,2n,3n,4n,5n,6n])
  assert.deepEqual([...pair.run()],[19n,26n,37n])
  assert.deepEqual([...pair.input],[1n,2n,3n,4n,5n,6n])
  assert.deepEqual([...lib.bindMap('next',0).prepareMap(3).run()],[38n,39n,40n])
  const trap = lib.bindMapI32('add',1).prepareMap(5)
  trap.input.set([2,3,2147483647,4,1])
  assert.throws(()=>trap.run(),WebAssembly.RuntimeError)
  assert.deepEqual([...trap.input],[2,3,2147483647,4,1])
  assert.deepEqual([...new Int32Array(trap.input.buffer,20,2)],[42,45])
  assert.throws(()=>lib.bindMap('next',0).prepareMap(0).run(),WebAssembly.RuntimeError)
  const job = await createKernLibraryWorker(lib.module)
  try {
    const input = new Int32Array(131075).fill(1)
    const out = await job.bindMapI32('add',1).mapTransferred(input)
    assert.equal(input.byteLength,0)
    assert.equal(out.length,131075)
    assert.ok(out.every((x,i)=>x===i+3))
  } finally { job.close() }
}

async function wideFloatMaps(sort,Type) {
  const widths = Array.from({length:30},(_,i)=>i+3)
  const cases = widths.map(n=>['mix'+n,n])
  cases.push(['ratio',32],['third',3],['fourth',4],['reverseOrder',31],['cross',8],['partial',11])
  cases.sort((a,b)=>a[1]-b[1])
  const source = cases.map(([name,n])=>{
    const args = Array.from({length:n},(_,i)=>'x'+i)
    // First uses can name the last field in a group, and several groups
    // can be live together. A trailing field must not mark its neighbors.
    const expr = name==='reverseOrder' ? args.slice().reverse().join('-')+'+x30/x1'
      : name==='cross' ? '(x7-x1)/(x5+x0)-x6*x2+x4/x3-x7'
      : name==='partial' ? 'x10*x9-x8/x2+x5-x0+x6+x3+x7+x1+x4-x10'
      : name==='ratio' ? 'x31/('+args.slice(0,31).join('+')+')'
      : name==='third' ? '-x2/(x0+x1)' : name==='fourth' ? 'x3+x1-x0/x2'
      : args.slice(1).reduce((s,x,i)=>'('+s+(i%2?'+':'-')+x+')',args[0])
    return 'proc '+name+'('+args.map(x=>x+':'+sort)+'):'+sort+'{return '+expr+';}'
  })
  const file = program('task {'+source.join('\n')+'proc main(){return 0;}}')
  const options = ['--io','--batch',...exportsFor(...cases.map(([k])=>k+':'+sort))]
  await checkSeparateMaps(file,[...options,'--simd'],cases.map(([key,n])=>[key,n,Type,sort.toUpperCase()]))
  const base = await loadKernLibrary(compile(file,options))
  const fast = await loadKernLibrary(compile(file,[...options,'--simd']))
  if (process.env.KERN_WABT) {
    const dump = run('wasm-objdump',['-d',dir+'/test.wasm'])
    assert.equal((dump.match(/v128\.store /g) ?? []).length,cases.length)
    for (const [,index] of dump.matchAll(/v128\.(?:load\w*|store) \d+ (\d+) /g)) assert.equal(index,'1')
    const lanes = 16/Type.BYTES_PER_ELEMENT
    const groups = cases.reduce((sum,[,n])=>sum+(n>=5?Math.floor(n/lanes):0),0)
    const short = sort==='f32' ? 2*(5+8) : 0
    assert.equal((dump.match(/i8x16\.shuffle/g) ?? []).length,groups*(lanes===4?8:2)+short)
  }
  for (const [key,n] of cases) {
    const scalar = base.instance.exports, vector = fast.instance.exports
    const width = Type.BYTES_PER_ELEMENT
    // A multiple of n pages ends on a complete group of either precision.
    for (const api of [scalar,vector]) {
      const mem = api.memory
      const pages = mem.buffer.byteLength/65536
      mem.grow(Math.ceil(pages/n)*n-pages)
    }
    const limit = vector.memory.buffer.byteLength/(n*width)
    let seed = n+17
    const input = new Uint8Array(vector.memory.buffer.byteLength).map(()=>{
      seed = (Math.imul(seed,1664525)+1013904223)>>>0
      return seed>>>24
    })
    new Type(input.buffer).set([-0,0,-1,NaN,Infinity,-Infinity,2**-149,Number.MIN_VALUE,1,2,3,4])
    for (const count of [0,1,2,3,4,5,7,8,9,limit-1,limit]) {
      const a = new Uint8Array(scalar.memory.buffer), b = new Uint8Array(vector.memory.buffer)
      a.set(input)
      b.set(input)
      scalar['map.'+key](count)
      vector['map.'+key](count)
      assert.equal(Buffer.compare(a,b),0,sort+' '+key+' rows '+count)
      assert.equal(Buffer.compare(b.subarray(count*width),input.subarray(count*width)),0)
    }
    const fresh = new WebAssembly.Instance(fast.module).exports
    const buf = new Uint8Array(fresh.memory.buffer)
    buf.fill(0x5a)
    assert.throws(()=>fresh['map.'+key](Math.floor(buf.length/(n*width))+1),WebAssembly.RuntimeError)
    assert.ok(buf.every(v=>v===0x5a))
    assert.throws(()=>fresh['map.'+key](0),WebAssembly.RuntimeError)
  }
}

async function vectorExports() {
  const flags = [...target,'--io','--batch','--simd',...exportsFor('work:f64')]
  for (const body of [
    'proc work(x:f64):f64{return f64(i64(x));}',
    'proc work(x:f64,y:f64,z:f64):f64{if x<y {return z;}return x;}',
    'var saved:f64;proc work(x:f64):f64{saved=x;return saved;}',
    'proc work(x:f64):f64{return -x;}proc main(){return i64(work(f64(0)));}',
  ]) {
    const init = body.includes('proc main') ? '' : 'proc main(){return 0;}'
    rejectExport('task {'+body+init+'}', 'E08', flags)
  }
  if (!supportsKernTaskBatches() || !supportsKernSIMD()) return
  for (const [width,Type,Bits] of [[32,Float32Array,Uint32Array],[64,Float64Array,BigUint64Array]]) {
    const sort = 'f'+width
    await wideFloatMaps(sort,Type)
    const text = `task {
      proc root(x:${sort}):${sort}{return -sqrt(x);}
      proc pair(x:${sort},y:${sort}):${sort}{return (x-y)*(x+y)/y;}
      proc keepFirst(x:${sort},y:${sort}):${sort}{if x<y {return x;}return y;}
      proc bad(x:${sort}):${sort}{return ${sort}(i64(x));}
      proc main(){return 0;}
    }`
    const options = ['--io','--batch',...exportsFor(...['root','pair','keepFirst','bad'].map(k=>k+':'+sort))]
    const file = program(text)
    const base = await loadKernLibrary(compile(file,options))
    const fast = await loadKernLibrary(compile(file,[...options,'--simd','--opt']))
    if (process.env.KERN_WABT) {
      const wat = run('wasm2wat',[dir+'/test.wasm'])
      assert.ok(wat.includes(sort+(width===32 ? 'x4' : 'x2')+'.sqrt'))
      assert.equal((wat.match(/v128\.store/g) ?? []).length,2)
    }
    const method = 'bindMapF'+width
    for (const [name,n] of [['root',1],['pair',2],['keepFirst',2]]) {
      const scalar = base[method](name,n), vector = fast[method](name,n)
      const cap = 65536/Type.BYTES_PER_ELEMENT/n
      const input = new Type(cap*n)
      const bits = new Uint32Array(input.buffer)
      let seed = 0xab7823
      for (let i=0;i<bits.length;i++) {
        seed ^= seed<<13
        seed ^= seed>>>17
        seed ^= seed<<5
        bits[i] = seed
      }
      input.set([-0,0,NaN,Infinity,-Infinity,Number.MIN_VALUE,2**-149,-1,1,2,3,5])
      for (const count of [0,1,2,3,4,5,6,7,8,9,31,32,33,cap-1,cap]) {
        const rows = input.subarray(0,n*count)
        assert.deepEqual(new Bits(vector.map(rows).buffer),new Bits(scalar.map(rows).buffer))
      }
    }
    const api = fast.instance.exports
    const mem = new Uint8Array(api.memory.buffer)
    mem.fill(0xa5)
    assert.throws(()=>api['map.pair'](mem.length/(2*Type.BYTES_PER_ELEMENT)+1),WebAssembly.RuntimeError)
    assert.ok(mem.every(v=>v===0xa5))
    for (const call of [()=>api.root(4),()=>api['map.root'](0),()=>api['map.pair'](4)]) {
      assert.throws(call,WebAssembly.RuntimeError)
    }
    const fresh = new WebAssembly.Instance(fast.module).exports
    assert.throws(()=>fresh.bad(0.5),WebAssembly.RuntimeError)
    assert.throws(()=>fresh['map.pair'](4),WebAssembly.RuntimeError)
  }
  console.log('Floating-point SIMD rows matched scalar bits for both widths, tails and full pages')
}

async function floatingExports() {
  const source = program(`task {
    var saved:f32;
    proc record(x:f32):f32{saved=x;return saved;}
    proc last():f32{return saved;}
    proc asbits(){return bitcast_i64(to_bits(saved));}
    proc same(x:f64):f64{return x;}
    proc exact(x:f64):f64{return f64(i64(x));}
    proc scale(x:f32,y:f32):f32{return record(x*y);}
    proc root(x:f64):f64{return sqrt(x);}
    proc ticks(){return 7;}
    proc main(){saved=f32(3);return 0;}
  }`)
  const opts = ['--io',...exportsFor('record:f32','last:f32','asbits','same:f64','exact:f64',
    'scale:f32','root:f64','ticks:i32')]
  run('./kern',['check',source,...target,...opts])
  const trap = WebAssembly.RuntimeError
  for (const flags of [[],...(supportsKernTaskBatches() ? [['--batch'],['--batch','--opt']] : [])]) {
    const app = await loadKernLibrary(compile(source,[...opts,...flags]))
    const record = app.bindF32('record',1), last = app.bindF32('last',0), same = app.bindF64('same',1)
    assert.equal(last(),3)
    assert.equal(app.bindI32('ticks',0)(),7)
    assert.equal(app.bindF32('scale',2)(0.1,3),Math.fround(Math.fround(0.1)*3))
    assert.equal(last(),Math.fround(Math.fround(0.1)*3))
    for (const bad of [1n,'1',null,undefined,true,{},new Number(1)]) {
      assert.throws(()=>record(bad),TypeError)
      assert.throws(()=>same(bad),TypeError)
    }
    assert.throws(()=>same(),TypeError)
    assert.throws(()=>last(0),TypeError)
    for (const bind of [app.bind,app.bindI32,app.bindF64]) assert.throws(()=>bind('record',1),TypeError)
    assert.throws(()=>app.bindF32('same',1),TypeError)
    assert.throws(()=>app.bindF32('record',0),TypeError)
    for (const x of [0,-0,1/3,2**-149,Number.MIN_VALUE,Number.MAX_VALUE,Infinity,-Infinity,NaN]) {
      assert.equal(record(x),Math.fround(x))
      assert.equal(last(),Math.fround(x))
      assert.equal(same(x),x)
    }
    assert.equal(app.bind('asbits',0)(),0x7fc00000n)
    const worker = await createKernLibraryWorker(app.module)
    try {
      assert.throws(()=>worker.bindI32('record',1),TypeError)
      assert.equal(await worker.bindF32('record',1)(0.1),Math.fround(0.1))
      await assert.rejects(worker.bindF64('same',1)(1n),TypeError)
      assert.equal(await worker.bindF64('same',1)(-0),-0)
      if (flags.length) {
        const scale = worker.bindMapF32('scale',2)
        const input = Float32Array.of(3,4,-0,5)
        await assert.rejects(scale.mapTransferred(new Int32Array(input.buffer)),TypeError)
        const output = await scale.mapTransferred(input)
        assert.equal(input.byteLength,0)
        assert.deepEqual(output,Float32Array.of(12,-0))
        assert.equal(await worker.bindF32('last',0)(),-0)
        const root = worker.bindMapF64('root',1)
        assert.deepEqual(await root.map(Float64Array.of(-1,9,-0)),Float64Array.of(NaN,3,-0))
      }
      await assert.rejects(worker.bindF64('exact',1)(0.25),trap)
      await assert.rejects(worker.bindF32('last',0)(),trap)
    } finally { worker.close() }
    if (!flags.length) {
      assert.throws(()=>app.bindMapF64('root',1),TypeError)
      assert.throws(()=>app.bindF64('exact',1)(NaN),trap)
    } else {
      const single = app.bindMapF32('record',1)
      assert.throws(()=>single.map(Int32Array.of(0)),TypeError)
      assert.throws(()=>app.bindMapF32('same',1),TypeError)
      const singleBits = Uint32Array.of(0xff812345,0x80000000,1,0xff800000)
      const out = single.map(new Float32Array(singleBits.buffer))
      assert.deepEqual(new Uint32Array(out.buffer),Uint32Array.of(0x7fc00000,0x80000000,1,0xff800000))
      const block = app.bindMapF64('same',1).prepareMap(2)
      new BigUint64Array(block.input.buffer,0,2).set([0xfff0000000000001n,1n])
      assert.deepEqual(new BigUint64Array(block.run().buffer,0,2),BigUint64Array.of(0x7ff8000000000000n,1n))
      const dest = Float64Array.of(9,9)
      assert.throws(()=>app.bindMapF64('exact',1).mapInto(Float64Array.of(1,0.5),dest),trap)
      assert.deepEqual(dest,Float64Array.of(9,9))
      assert.throws(()=>block.run(),trap)
      assert.throws(()=>app.instance.exports['map.record'](0),trap)
    }
    for (const call of [last,()=>same(0),app.bind('asbits',0),app.bindI32('ticks',0)]) assert.throws(call,trap)
  }

  // All 132 scalar signatures plus 33 byte methods reusing i32 signatures.
  const members = [], names = [], cases = []
  for (const [prefix,kind,Type] of [['wide','',BigInt64Array],['small','I32',Int32Array],['byte','U8',Uint8Array],
      ['single','F32',Float32Array],['double','F64',Float64Array]]) {
    const sort = kind.startsWith('F') ? ':' + kind.toLowerCase() : ''
    for (let n=0;n<=32;n++) {
      const name = prefix+n, args = Array.from({length:n},(_,i)=>'x'+i)
      const expr = (kind==='U8' && n ? 'bit('+args.join('+')+',255)' : args.join('+')) || (sort ? sort.slice(1)+'(0)' : '0')
      members.push('proc '+name+'('+args.map(x=>x+sort)+')'+sort+'{return '+expr+';}')
      names.push(name+(kind ? ':'+kind.toLowerCase() : ''))
      cases.push({name,kind,Type,n})
    }
  }
  const full = program('task {'+members.join('\n')+'proc main(){return 0;}}')
  const batch = supportsKernTaskBatches()
  const all = await loadKernLibrary(compile(full,['--io',...(batch ? ['--batch'] : []),...exportsFor(...names)]))
  for (const {name,kind,Type,n} of cases) {
    const cast = kind ? Number : BigInt
    const values = Type.from({length:n},(_,i)=>cast(i+1))
    const expected = cast(kind==='U8' ? (n*(n+1)/2)&255 : n*(n+1)/2)
    assert.equal(all['bind'+kind](name,n)(...values),expected)
    if (batch) assert.deepEqual([...all['bindMap'+kind](name,n).map(values,1)],[expected])
  }

  for (const [type,member] of [['f32','proc f(x:f32):f64{return f64(x);}'],
      ['f64','proc f(x:f32):f64{return f64(x);}'],['f64','proc f(x,y:f64):f64{return f64(x)+y;}'],
      ['f32','proc f(x){return x;}'],['u8','proc f(x:f32):f32{return x;}'],['i32','proc f(x:f32):f32{return x;}']]) {
    rejectExport('task {'+member+'proc main(){return 0;}}','E24',[...target,'--io',...exportsFor('f:'+type)])
  }
  rejectExport('fn f(x) = x','E24',[...target,...exportsFor('f:f32')])
  console.log('Floating-point exports, all scalar signatures, canonical NaNs and fault isolation passed')
}

// Both forms of a median, all operand orders and all six choices of
// a,b,c. A similar tree with one wrong leaf or operator must stay intact.
function pairMedians() {
  const variants = ['median(a,b,c)']
  for (const [x,y,z] of ['abc','acb','bac','bca','cab','cba']) {
    for (const [lo,hi] of [['min','max'],['max','min']]) {
      for (let mask=0;mask<16;mask++) {
        const op = (name,a,b,bit)=>name+'('+(mask&bit?[b,a]:[a,b]).join(',')+')'
        variants.push(op(hi,op(lo,x,y,1),op(lo,op(hi,x,y,2),z,4),8))
      }
    }
  }
  const valid = variants.length
  variants.push('max(min(a,b),min(max(a,c),b))','bxor(max(min(a,b),min(max(a,b),a)),bit(c,0))',
    'max(min(a,b),min(min(a,b),c))','max(min(a,b),max(max(a,b),c))',
    'min(min(a,b),min(max(a,b),c))','max(min(a,b),min(max(a,a),c))',
    'max(min(a,a),min(max(b,b),c))','max(min(a,5),min(max(a,b),c))',
    'max(min(a,b),min(max(a,b),bnot(c)))','max(min(a,b),min(max(a,b),c))/2')
  const names = variants.map((_,i)=>'tri'+i)
  const file = program(variants.map((expr,i)=>'fn '+names[i]+'(a,b,c) = '+expr).join('\n'))
  const flags = ['--batch','--no-solver',...exportsFor(...names)]
  const plain = new WebAssembly.Instance(new WebAssembly.Module(compile(file,flags))).exports
  const fast = new WebAssembly.Instance(new WebAssembly.Module(compile(file,[...flags,'--simd']))).exports
  const wat = process.env.KERN_WABT ? run('wasm2wat',[dir+'/test.wasm']) : ''
  const bodies = wat.split('\n  (func (;')
  const set = [lo,lo+1n,-1n,0n,1n,hi-1n,hi]
  const rows = set.flatMap(x=>set.flatMap(y=>set.map(z=>[x,y,z])))
  const expected = rows.map(row=>[...row].sort((x,y)=>x<y?-1:x>y?1:0)[1])
  fast.memory.grow(1)
  const data = new BigInt64Array(fast.memory.buffer,0,rows.length*3+1)
  const original = BigInt64Array.from([...rows.flat(),-77n])
  for (const [i,name] of names.entries()) {
    if (wat) {
      const idx = Number(wat.match(new RegExp('export "map[.]'+name+'" [(]func (\\d+)'))[1])
      const body = bodies[idx+1].split('\n  (memory')[0]
      assert.equal((body.match(/i8x16[.]shuffle/g)??[]).length,i<valid?3:0,variants[i])
    }
    const correct = rows.map(row=>plain[name](...row))
    if (i<valid) assert.deepEqual(correct,expected)
    data.set(original)
    fast['map.'+name](rows.length)
    assert.deepEqual([...data.subarray(0,rows.length)],correct,variants[i])
    assert.deepEqual(data.subarray(rows.length),original.subarray(rows.length))
  }
  console.log(variants.length*rows.length,'paired median and near-miss rows checked')
}

// Each weight follows its column across permutations and both clamp
// orders. A square and a doubled input share leaves but differ in opcode.
function channelDots() {
  const forms = []
  for (const [x,y,z] of ['abc','acb','bac','bca','cab','cba']) {
    for (let mask=0;mask<8;mask++) {
      const bound = v=>mask&1 ? 'max(0,min('+v+',255))' : 'min(255,max(0,'+v+'))'
      const a = bound(x)+'*32767', b = '(-32768)*'+bound(y), c = bound(z)+(mask&2?'*2':'')
      forms.push(mask&4 ? '('+a+'+'+b+')+('+c+'+(-32768))' : c+'+('+b+'+'+a+')')
    }
  }
  const a = 'clamp(a,0,255)', b = 'clamp(b,0,255)', c = 'clamp(c,0,255)'
  const total = a+'*9+'+b+'*11+'+c+'*3'
  for (const d of [2,16,256,4096]) forms.push('('+total+'+32767)/'+d)
  const valid = forms.length
  forms.push(total+'+32768',total+'+(-32769)',a+'*32768+'+b+'+'+c,
    a+'*(-32769)+'+b+'+'+c,'clamp(a,0,254)+'+b+'+'+c,'clamp(a,-1,255)+'+b+'+'+c,
    'min(255,a)+'+b+'+'+c,'{ let x='+a+'; x*x+'+b+'+'+c+' }',
    total+'+'+a,a+'+'+b+'+'+c+'+'+a+'+'+b,a+'+'+b+'-'+c,
    'max(0,min(255,bit(a,127)))+'+b+'+'+c)
  const names = forms.map((_,i)=>'blend'+i)
  const file = program(forms.map((expr,i)=>'fn '+names[i]+'(a,b,c) = '+expr).join('\n'))
  const flags = ['--batch',...exportsFor(...names.map(n=>n+':i32'))]
  const plain = new WebAssembly.Instance(new WebAssembly.Module(compile(file,flags))).exports
  const packed = new WebAssembly.Instance(new WebAssembly.Module(compile(file,[...flags,'--simd']))).exports
  const wat = process.env.KERN_WABT ? run('wasm2wat',[dir+'/test.wasm']) : ''
  const bodies = wat.split('\n  (func (;')
  const set = [-2147483648,-32769,-32768,-1,0,1,2,128,254,255,256,32767,32768,2147483647]
  const rows = set.flatMap(x=>set.flatMap(y=>set.map(z=>[x,y,z])))
  packed.memory.grow(3-packed.memory.buffer.byteLength/65536)
  const data = new Int32Array(packed.memory.buffer)
  const source = Int32Array.from(data,(_,i)=>rows[Math.floor(i/3)%rows.length][i%3])
  const n = data.length/3
  for (const [i,name] of names.entries()) {
    if (wat) {
      const idx = Number(wat.match(new RegExp('export "map[.]'+name+'" [(]func (\\d+)'))[1])
      const body = bodies[idx+1].split('\n  (memory')[0]
      assert.equal((body.match(/i32x4[.]dot_i16x8_s/g)??[]).length,i<valid?2:0,forms[i])
    }
    const expected = source.slice()
    for (let j=0;j<n;j++) expected[j] = plain[name](source[3*j],source[3*j+1],source[3*j+2])
    data.set(source)
    packed['map.'+name](n)
    assert.deepEqual(data,expected,forms[i])
    assert.throws(()=>packed['map.'+name](n+1),WebAssembly.RuntimeError)
    assert.deepEqual(data,expected,forms[i])
  }
  console.log(forms.length*n,'weighted channel and near-miss results checked')
}

// Three pages end exactly on a four-triple group. A read past the
// final field traps here even if the extra bytes would be discarded.
function packedTriples() {
  const names = ['abc','bca','cab']
  const functions = names.map(name=>{
    const [x,y,z] = name
    return 'fn '+name+'(a,b,c) = bit('+x+',255)+bit('+y+',255)*256+bit('+z+',255)*65536'
  })
  // Proof-only arguments occupy words in the row, but need no loads.
  functions.push('fn third(a,b,c) = { prove a==a; prove b==b; c }',
                 'fn outer(a,b,c) = { prove b==b; max(a,c) }')
  names.push('third','outer')
  const file = program(functions.join('\n'))
  const flags = ['--batch','--simd',...exportsFor(...names.map(k=>k+':i32'))]
  const api = new WebAssembly.Instance(new WebAssembly.Module(compile(file,flags))).exports
  if (process.env.KERN_WABT) {
    const wat = run('wasm2wat',[dir+'/test.wasm'])
    assert.equal((wat.match(/v128[.]load /g)??[]).length,24)
    assert.equal((wat.match(/i8x16[.]shuffle/g)??[]).length,12)
  }
  api.memory.grow(3-api.memory.buffer.byteLength/65536)
  const data = new Int32Array(api.memory.buffer)
  const capacity = data.length/3
  const source = Int32Array.from(data,(_,i)=>Math.imul(0x9e3779b9,i) ^ (i>>>5))
  let rows = 0
  for (const [j,name] of names.entries()) {
    const call = api['map.'+name]
    for (const size of [0,1,2,3,4,5,5459,5460,5461,5462,10922,10923,capacity-3,capacity-2,capacity-1,capacity]) {
      data.set(source)
      const expected = source.slice()
      for (let i=0;i<size;i++) {
        const get = k=>source[3*i+(j+k)%3]&255
        if (name==='third') expected[i] = source[3*i+2]
        else if (name==='outer') expected[i] = Math.max(source[3*i],source[3*i+2])
        else expected[i] = get(0)|(get(1)<<8)|(get(2)<<16)
      }
      call(size)
      assert.deepEqual(data,expected,name+' count '+size)
      rows += size
    }
    data.set(source)
    assert.throws(()=>call(capacity+1),WebAssembly.RuntimeError)
    assert.deepEqual(data,source)
  }
  console.log(rows,'four-row triple results and complete suffixes checked')
}

function integerMaps() {
  const fields = Array.from({length:32},(_,i)=>'x'+i)
  const file = program(readFileSync('docs/web/filters.kn','utf8') + [
    'fn last('+fields+') = '+fields.reduce((a,b)=>'min('+a+','+b+')'),
    'fn wide(x) = if x<0 { 2147483648 } else { x/2 }',
    'fn exact(x) = x',
    'fn div7(x) = x/7',
    'fn zero() = 42',
    'fn high(x) = bit(x,4294967295)',
    'fn signed(x) = x/16',
    'fn mask(a,b,c) = bit(bor(a,b),c)',
  ].join('\n'))
  const arities = {clip:1, lower:2, middle:3, ascending:3, choose:3, intensity:3,
                   median64:3, choose64:3, last:32, exact:1, div7:1, signed:1, mask:3}
  const big = name => name.endsWith('64') || name==='div7' || name==='signed'
  const names = Object.keys(arities).map(k=>big(k)?k:k+':i32')
  const args = ['--batch','--no-solver',...exportsFor('wide:i32','zero',...names,'high:i32')]
  const scalar = new WebAssembly.Instance(new WebAssembly.Module(compile(file,args))).exports
  const packed = new WebAssembly.Instance(new WebAssembly.Module(compile(file,[...args,'--simd']))).exports
  if (process.env.KERN_WABT) {
    const wat = run('wasm2wat',[dir+'/test.wasm'])
    const bodies = wat.split('\n  (func (;')
    for (const name of [...Object.keys(arities),'wide','high','zero']) {
      const index = wat.match(new RegExp('export "map[.]'+name+'" [(]func (\\d+)'))[1]
      const body = bodies[Number(index)+1].split('\n  (memory')[0]
      assert.equal(body.includes('v128.store'),!['wide','high','zero','div7'].includes(name),name)
      if (name==='intensity') {
        assert.equal((body.match(/v128[.]load /g)??[]).length,3)
        assert.equal((body.match(/i32x4[.]dot_i16x8_s/g)??[]).length,2)
        assert.doesNotMatch(body.split('loop ')[1],/splat/)
      } else if (arities[name]===3 && !big(name)) {
        assert.equal((body.match(/v128[.]load /g)??[]).length,6,name)
        assert.equal((body.match(/i8x16[.]shuffle 0 1 2 3 12 13 14 15 16 17 18 19 28 29 30 31/g)??[]).length,3,name)
        assert.doesNotMatch(body,/load32_lane/)
      }
      if (name==='last') assert.match(body,/load32_lane/)
    }
  }
  for (const [name,arity] of Object.entries(arities)) {
    const Type = big(name)? BigInt64Array : Int32Array
    const limits = big(name)? edges : [-2147483648,-2147483647,-1,0,1,99,100,101,254,255,256,2147483647]
    const f = packed['map.'+name]
    const target = new Type(packed.memory.buffer)
    const capacity = Math.floor(target.length/arity)
    for (const n of [...Array.from({length:22},(_,i)=>i),capacity]) {
      const sample = target.subarray(0,Math.min(target.length,n*arity+4))
      for (let i=0;i<sample.length;i++) sample[i] = limits[(7*i+Math.floor(i/3)+n)%limits.length]
      const expected = sample.slice()
      for (let i=0;i<n;i++) expected[i] = scalar[name](...sample.subarray(i*arity,(i+1)*arity))
      f(n)
      assert.deepEqual(sample,expected,name+' rows '+n)
    }
    const before = target.slice()
    for (const size of [-1,capacity+1]) {
      assert.throws(()=>f(size),WebAssembly.RuntimeError)
      assert.deepEqual(target,before)
    }
  }
  for (const api of [scalar,packed]) {
    const words = new Int32Array(api.memory.buffer,0,8)
    words.set([6,8,10,12,14,-1,16,18])
    assert.throws(()=>api['map.wide'](8),WebAssembly.RuntimeError)
    assert.deepEqual([...words],[3,4,5,6,7,-1,16,18])
    assert.throws(()=>api['map.high'](8),WebAssembly.RuntimeError)
    api['map.zero'](3)
    assert.deepEqual([...new BigInt64Array(api.memory.buffer,0,3)],[42n,42n,42n])
  }
  // A named map can share a module with the original renderer and map.
  const mixed = program('fn neg(x) = min(x,0) fn main(x,y) = max(x,y)')
  const both = new WebAssembly.Instance(new WebAssembly.Module(
    compile(mixed,['--batch','--simd',...exportsFor('neg:i32')]))).exports
  const view = new Int32Array(both.memory.buffer,0,5)
  view.set([10,-3,19,-2147483648,7])
  both['map.neg'](5)
  assert.deepEqual([...view],[0,-3,0,-2147483648,0])
  both.render(5,1)
  assert.deepEqual([...view],[0,1,2,3,4])

  // Exercise multi-byte adapter indices and a backwards export order.
  const many = Array.from({length:132},(_,i)=>'m'+i)
  const source = program(many.map((name,i)=>'fn '+name+'(x) = min(x,'+i+')').join('\n'))
  const flags = exportsFor(...many.reverse().map(name=>name+':i32'))
  const api = new WebAssembly.Instance(new WebAssembly.Module(
    compile(source,['--no-solver','--batch','--simd',...flags]))).exports
  const row = new Int32Array(api.memory.buffer,0,5)
  for (const name of many) {
    row.fill(1000)
    api['map.'+name](row.length)
    assert.ok(row.every(x=>x===Number(name.slice(1))))
  }
}

async function libraries() {
  pairMedians()
  channelDots()
  packedTriples()
  integerMaps()
  await numberExports()
  await floatingExports()
  await vectorExports()
  const flags = exportsFor('mix','luma','rgba')
  const file = 'docs/web/colors.kn'
  run('./kern', ['check', file, ...flags, ...target])
  const laws = dir + '/library.laws.kn'
  writeFileSync(laws, 'law red() = rgba(255,0,0,0) == 255')
  const bytes = compile(file, [...flags, '--laws', laws])
  const colors = await loadKernLibrary(bytes)
  assert.deepEqual(WebAssembly.Module.imports(colors.module), [])
  assert.deepEqual(Object.keys(colors.instance.exports), ['mix','luma','rgba'])
  assert.deepEqual(compile(file, flags), bytes)
  const mix = colors.bind('mix',3)
  const rgba = colors.bind('rgba',4)
  const luma = colors.bind('luma',3)
  const byte = n => n < 0n ? 0n : n > 255n ? 255n : n
  const test = [...edges,127n,128n,254n,255n,256n]
  for (const x of test) for (const y of test) for (const z of test) {
    const [r,g,b] = [x,y,z].map(byte)
    assert.equal(rgba(x,y,z,255), 0xff000000n | (b<<16n) | (g<<8n) | r)
    assert.equal(luma(x,y,z), (77n*r+150n*g+29n*b+128n)>>8n)
    assert.equal(mix(x,y,z), BigInt(Math.round(Number(r) + Number(b)*Number(g-r)/255)))
  }
  for (const name of ['channel','missing','constructor','toString','__proto__']) {
    assert.throws(() => colors.bind(name,1), TypeError)
  }
  assert.throws(() => colors.bind('mix',2), TypeError)
  assert.throws(() => mix(0,1), TypeError)
  assert.throws(() => mix(0,1,2,3), TypeError)
  for (const bad of [1.5,'2',NaN,2**53,lo-1n,hi+1n]) assert.throws(() => mix(0,1,bad),RangeError)
  await assert.rejects(loadKern(bytes), /main/)
  await assert.rejects(loadKernLibrary(compile('bench/web/count.kn',['--io','--stream'])),TypeError)

  // Exercise multi-byte lengths, counts and indices, and JS object property names.
  const names = Array.from({length:130}, (_,i) => 'f' + i)
  names.push('v_' + 'x'.repeat(1022), 'then', 'constructor', '__proto__')
  const many = program(names.map((name,i) => 'fn ' + name + '() = ' + i).join('\n'))
  const lib = await loadKernLibrary(compile(many, [...exportsFor(...names.slice().reverse()), '--no-solver']))
  assert.deepEqual(Object.keys(lib.instance.exports),names.slice().reverse())
  for (const [i,name] of names.entries()) assert.equal(lib.bind(name,0)(),BigInt(i))
  const narrow = await loadKernLibrary(compile(many,[...exportsFor(...names.map(s=>s+':i32')), '--no-solver']))
  for (const [i,name] of names.entries()) assert.equal(narrow.bindI32(name,0)(),i)
  rejectExport(many,'E08',[...target,...exportsFor(...names, 'f129')])

  const combined = program('fn id(x) = x fn main(x,y) = max(x,y)')
  for (const batch of [[],['--batch'],['--batch','--simd']]) {
    const kernel = await build(combined,[...batch,...exportsFor('id')])
    const extra = await loadKernLibrary(kernel.module)
    assert.equal(extra.bind('id',1)(lo),lo)
    assert.equal(extra.bind('main',2)(lo,hi),hi)
    if (batch.length) {
      assert.deepEqual([...kernel.map(BigInt64Array.of(3n,4n,hi,lo,0n,0n))],[4n,hi,0n])
      for (const name of ['map','render','memory']) assert.throws(() => extra.bind(name,1),TypeError)
    }
  }
  const restricted = program([
    'fn limited(x) req x != 0 = 1/x', 'fn boolArg(x:bool) = int(x)', 'fn boolResult(x):bool = x == 0',
    'fn octet(x:u8) = x', 'fn small(x:i32) = x', 'enum Side { Left, Right }',
    'fn side(x:Side) = int(x == Side.Left)', 'fn which():Side = Side.Left',
    'def word(x) = x', 'law reflexive(x) = x == x', 'list items { 1 2 }', 'fn ok(x) = x',
  ].join('\n'))
  for (const name of ['limited','boolArg','boolResult','octet','small','side','which','word','reflexive','items']) {
    rejectExport(restricted,'E24',[...target,...exportsFor('ok',name)])
  }
  for (const name of ['main','map','render','memory','missing','v_ok','ok','']) {
    rejectExport(restricted,'E08',[...target,...exportsFor('ok',name)])
  }
  const named = [...target,...exportsFor('ok')]
  rejectExport('fn ok(x) = x fn main(x) = x/7','E08',[...named,'--batch','--simd'])
  rejectExport('fn ok() = 4','E08',[...named,'--batch','--simd'])
  rejectExport('fn ok(x) = x/7','E08',[...named,'--batch','--simd'])
  rejectExport('fn ok(x) = bit(x,4294967295)','E08',[...target,...exportsFor('ok:i32'),'--batch','--simd'])
  rejectExport(restricted,'E08',exportsFor('ok'))
  rejectExport(restricted,'E08',[...named,'--io','--stream'])
  rejectExport(restricted,'E08',[...named,'--spec','examples/specs/clamp.kn'])
  rejectExport('fn ok(x) = x+1','E30',named)
  rejectExport('fn ok(x) = 1/x','E31',named)
  const wrong = 'fn ok(x) = x law wrong(x) = ok(x) != x'
  rejectExport(wrong,'E47',[...named,'--no-solver'])
  rejectExport(wrong,'E34',named)
  for (const command of ['smt','symbols','assumptions']) {
    const p = spawnSync('./kern',['--json',command,file,...target,...flags],{encoding:'utf8',timeout:30000})
    assert.equal(p.status,1)
    assert.equal(JSON.parse(p.stderr).code,'E08')
  }
  console.log('Named exports matched',test.length**3,'color inputs and',names.length,'zero-argument functions')
}
function limitedWorker() {
  const file = program('fn main(x,d)=if !(d==0 || d==-1) {x/d} else {7}')
  compile(file, ['--no-solver'])
  const input = `import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { createKernLibraryWorker } from './docs/web/library.mjs'
let worker
process.once('worker', w => { worker = w })
const app = await createKernLibraryWorker(readFileSync(process.argv[2]))
try {
  assert.equal(worker.resourceLimits.maxOldGenerationSizeMb, 256)
  const divide = app.bind('main', 2)
  assert.equal(await divide(-(1n << 63n), -1n), 7n)
  assert.equal(await divide(10n, 0n), 7n)
  assert.equal(await divide(10n, -2n), -5n)
} finally { app.close() }
`
  for (const flags of [['--max-old-space-size=256', '--input-type=module'],
                       ['--max_old_space_size=256', '--input-type', 'module']]) {
    const p = spawnSync(process.execPath, [...flags, '-', dir + '/test.wasm'],
      { input, encoding: 'utf8', timeout: 30000 })
    assert.equal(p.status, 0, p.error?.message ?? p.stderr)
  }
}

async function language() {
  limitedWorker()
  const one = edges.map(x => [x])
  // Compare complete modules, so immediate bytes cannot masquerade as opcodes.
  for (const [op, result] of [['/', 1], ['%', 0], ['-', 0]]) {
    const guarded = expr => 'fn main(x)=if x!=0 {' + expr + '} else {7}'
    const source = guarded('x'+op+'x')
    assert.deepEqual(compile(program(source), ['--no-solver']),
                     compile(program(guarded(result)), ['--no-solver']))
    await compare(source, one, ['--no-solver'])
    const alias = expr => 'fn main(x)={let y=x; if x!=0 {'+expr+'} else {y-x}}'
    assert.deepEqual(compile(program(alias('x'+op+'y')), ['--no-solver']),
                     compile(program(alias(result)), ['--no-solver']))
    await compare(alias('x'+op+'y'), one, ['--no-solver'])
    if (op !== '-') reject('fn main(x)=x'+op+'x', 'E31')
  }
  await compare('fn main(x)={let a=clamp(x,-3037000499,3037000499); if a!=0 {100/(a*a)} else {0}}',
                one, ['--no-solver'])
  const product = 'fn main(x,y)={let a=clamp(x,-100,100); let b=clamp(y,-100,100); '
  for (const op of ['/', '%']) {
    await compare(product + 'if a!=0 && b!=0 && a!= -1 && b!= -1 {'+lo+op+'(a*b)} else {0}}',
                  edges.flatMap(x => edges.map(y => [x,y])), ['--no-solver'])
    await compare(product + 'if a!=0 && b!=0 && a!=-1 && b!=1 {'+lo+op+'(-(a*b))} else {0}}',
                  edges.flatMap(x => edges.map(y => [x,y])), ['--no-solver'])
    reject(product + 'if a!=0 && b!=0 && a!=-1 {'+lo+op+'(-(a*b))} else {0}}', 'E30')
    reject(product + 'if a!=0 {100'+op+'(a*b)} else {0}}', 'E31')
    reject(product + 'if a!=0 && b!=0 {'+lo+op+'(a*b)} else {0}}', 'E30')
  }
  await compare(product + 'if a!=b {100/(a-b)} else {0}}',
                edges.flatMap(x => edges.map(y => [x,y])), ['--no-solver'])
  reject(product + 'if a!=b {0} else {100/(a-b)}}', 'E31')
  await compare('fn byte(x)=clamp(x,0,255) fn pack(x,y)=byte(x)+256*byte(y) ' +
                'fn main(x,y)=65536*pack(x,y)+pack(y,x)',
                [[lo,hi],[hi,lo],[255n,255n],[0n,0n]], ['--no-solver'])
  reject('fn f(x)=x/2 fn main(x)=f(x)*3', 'E30')
  const blockDivision = 'list v{0 ' + '-2 4 '.repeat(47) + '0} ' +
    'fn a(i)=v[clamp(i,0,80)] fn b(i)=v[clamp(i,0,81)] fn c(i)=v[clamp(i,0,95)] ' +
    'fn main(i)=-9223372036854775808/v[clamp(i,1,94)]'
  await compare(blockDivision, Array.from({length:96}, (_,i) => [BigInt(i)]), ['--no-solver'])
  reject(blockDivision.replace('1,94', '1,95'), 'E31')
  await compare('fn main(x,y)=if x<=0 && y<=0 && y>=-9223372036854775808-x {y+x} else {0}',
                [[lo,0n],[lo,-1n],[lo+1n,-1n],[hi,lo],[0n,lo]], ['--no-solver'])
  await compare('list v{0 -2 3 0} fn main(i)=-9223372036854775808/v[clamp(i,1,2)]',
                [[lo],[0n],[1n],[2n],[hi]], ['--no-solver'])
  reject('list v{0 -2 3 0} fn main(i)=100/v[clamp(i,1,3)]', 'E31')
  const gap = 'fn main(x,y,z)={let a=clamp(x,-100,100); let b=clamp(y,-100,100); let c=clamp(z,-100,100); '
  await compare(gap + 'if a<b<c {'+lo+'/(a-c)} else {0}}',
                [[-1n,0n,1n],[lo,0n,hi],[1n,0n,1n],[0n,0n,0n]], ['--no-solver'])
  await compare(gap + 'if a==b && b!=c {100/(a-c-0)} else {0}}',
                [[-1n,-1n,1n],[hi,hi,lo],[1n,0n,1n],[0n,0n,0n]], ['--no-solver'])
  await compare('fn main(x)={let a=clamp(x,-10,10); if a!=1 && a!=0 {'+lo+'/(a-1)} else {0}}',
                [[lo],[-1n],[0n],[1n],[2n],[hi]], ['--no-solver'])
  reject(gap + 'if a<=b && b!=c {100/(a-c)} else {0}}', 'E31')
  reject(gap + 'if a!=b && b!=c {100/(a-c)} else {0}}', 'E31')
  reject(gap + 'if a<b<=c {'+lo+'/(a-c)} else {0}}', 'E30')
  reject('fn main(x,y)=if x>y {x-y} else {0}', 'E30')
  await compare('fn main(x,y)=clamp(x,-5,5)-clamp(y,-5,5)', [[2n,3n],[-2n,3n]])
  await compare('fn main(x,y)=if y>0 {x/y} else {0}', [[10n,2n],[7n,0n],[lo,1n]])
  await compare('fn main(x,y)=if y>0 {x%y} else {0}', [[11n,3n],[7n,0n],[lo,1n]])
  reject('fn main(x)={let y=x+1; y-y}', 'E30')
  for (const name of ['array','packet','prices','rates','profile','totals','odd','clamp']) {
    await compare(`examples/${name}.kn`, one)
  }
  for (const source of ['examples/array.kn', 'examples/odd.kn',
      'fn main(x) = if x<0 || x>=4 {0} else {let a=[1,4,9,16]; a[x]}',
      'fn main(x) = if 0<=x<4 {x/2} else {x%8}',
      'fn main(x) = int(0<x<10/x)',
      'fn main(x) = {let y=x; if x!=0 {x/y+y%x} else {x-y}}',
      'fn main(x) = {let a=[2,4,8]; int(x<0 || x>=3 || a[x]==4)}',
      'fn main(x) = int(x!=-9223372036854775808 && -x>=0)',
      'fn main(x) = if x==-9223372036854775808 {0} else {-x}']) {
    await compare(source, one, ['--no-solver'])
  }
  const divisors = [lo,-7n,-2n,-1n,0n,1n,2n,hi]
  for (const op of ['/', '%']) {
    await compare(`fn main(x,d)=if !(d==0 || d==-1) {x${op}d} else {7}`,
        divisors.flatMap(x => divisors.map(d => [x,d])), ['--no-solver'])
    await compare(`fn main(d)=10${op}(if d==0 {1} else {d})`, one, ['--no-solver'])
  }
  await compare('examples/sum.kn', [[]])
  await compare('examples/shipment.kn', [0n,1n,2n].flatMap(a => [[a,0n],[a,1n]]))
  await compare('fn main(x) = x / 7', one)
  await compare('fn main(x) = x % -7', one)
  await compare('fn main(x) = if x == -9223372036854775808 { 0 } else { -x }', one)
  await compare('fn main(x) = int(!(x == 0) && (x == -1 || 100 / x != 0))', one)
  await compare('fn main(x) = { prove x==x; watch x<=x; int(-1<x<=1) }', one)
  await compare('list xs { -9223372036854775808 9223372036854775807 } fn main(x) = if x>0 {xs[0]} else {xs[1]}', one)
  await compare('fn main(x) = clamp(x,-64,64)', one)
  await compare('fn main(a,b,c) = median(a,b,c)', edges.flatMap(a => [[a,hi,lo],[0n,a,100n],[hi,hi,a]]))
  for (const name of ['mask','vote-bits']) {
    await compare(`examples/${name}.kn`, edges.map(x => [x,hi,-3n]),
                  ['--spec',`examples/specs/${name}.kn`,'--order','--no-solver'])
  }
  const spec = ['--spec','examples/specs/clamp.kn','--order','--no-solver']
  await compare('bench/clamp.kn', one, spec)
  await compare('examples/clamp.kn', one, ['--laws','examples/laws.kn'])
  const rows = Array.from({length: 256}, (_,i) => BigInt(i))
  await compare(`list xs { ${rows.join(' ')} } fn main(i) = if 0<=i<256 {xs[i]} else {-1}`,
                [[0n],[127n],[128n],[255n],[256n],[hi]])
  const args = Array.from({length:32}, (_,i) => 'n' + i)
  await compare(`fn main(${args}) = ${args.reduce((a,b) => 'max(' + a + ',' + b + ')')}`,
                [rows.slice(0,32), rows.slice(-32).reverse()])
  const chain = Array.from({length: 150}, (_,i) => `fn f${i}(x) = ${i ? 'f'+(i-1)+'(x)' : 'x'}`)
  await compare(chain.join('\n') + '\nfn main(x) = f149(x)', [[lo],[hi]])
  for (const n of [lo,hi,-8193n,-8192n,-65n,-64n,63n,64n,8191n,8192n]) {
    assert.equal((await build(program('fn main() = '+n))).run(), n)
  }
  reject('fn main(x) = min(max(x,0),99)', 'E47', [...target,...spec])
  reject('fn main(x) = x + 1','E30')
  reject('fn main(x) = 1/x','E31')
  reject('fn main(x) = { let a=[0]; a[x] }','E20')
  reject('fn main() = { keep a=1; a }','E08')
  reject('fn main(x) = asm.checked(x) "neg rax"','E08')
  reject('fn main(x) = x','E08',['--batch'])
  for (const flag of ['--raw','--io','--net','--workers','--parallel','--module','--map','--opt']) {
    reject('fn main(x) = x', 'E08', [...target,flag])
  }
}
async function integration() {
  const cap = await build('bench/clamp.kn')
  assert.equal(cap.run(105),100n)
  assert.throws(() => cap.run())
  assert.throws(() => cap.run(0,0))
  for (const x of [lo-1n,hi+1n,2**53,1.5,'5']) assert.throws(() => cap.run(x))
  assert.throws(() => cap.map(new BigInt64Array()))
  const file = 'docs/web/ripples.kn'
  const app = await build(file, ['--batch'])
  const bytes = readFileSync(dir + '/test.wasm')
  assert.deepEqual(bytes,readFileSync('docs/web/ripples.wasm'))
  for (const type of ['application/wasm','application/octet-stream']) {
    const kernel = await loadKern(new Response(bytes, {headers:{'Content-Type': type}}))
    assert.equal(kernel.run(0,1,2,3,4),app.run(0,1,2,3,4))
  }
  await assert.rejects(loadKern(new Response('', {status:404})))
  const { memory, map, render } = app.instance.exports
  const m = new Uint8Array(memory.buffer).fill(19)
  for (const count of [1639,-1]) assert.throws(() => map(count), WebAssembly.RuntimeError)
  for (const dims of [[1,16385],[-1,1],[65536,65536]]) {
    assert.throws(() => render(...dims,0n,0n,0n), WebAssembly.RuntimeError)
  }
  map(0)
  render(0,-1,0n,0n,0n)
  assert.ok(m.every(n => n === 19))
  assert.throws(() => app.map(new BigInt64Array(4)))
  assert.throws(() => app.render(-1,1,0,0,0))
  assert.throws(() => app.render(1e9,1e9,0,0,0))
  assert.throws(() => cap.prepareRender(1,1),TypeError)
  for (const dims of [[0,1],[1,0],[-1,1],[1n,1],[3.5,1],[1,NaN],[65536,65536]]) {
    assert.throws(() => app.prepareRender(...dims),RangeError)
  }
  const ready = app.prepareRender(31,8)
  assert.deepEqual([ready.width,ready.height,ready.pixels.length],[31,8,31*8*4])
  assert.ok(m.every(n => n === 19))
  for (const args of [[0,1],[0,0,2**53],[0,1,hi+1n],[0.5,1,2],[0,0,0,0]]) {
    assert.throws(() => ready.run(...args))
    assert.ok(m.every(n => n === 19))
  }
  assert.equal(ready.run(3n,4,5),ready.pixels)
  assert.ok(m.subarray(ready.pixels.length).every(n => n === 19))
  const retained = ready.pixels.slice()
  assert.equal(ready.run(63,54,17),ready.pixels)
  assert.notDeepEqual(ready.pixels,retained)
  assert.deepEqual(app.render(31,8,3,4,5),retained)
  const rows = BigInt64Array.from({length: 20000}, (_,i) => BigInt(i % 217))
  const got = app.map(rows)
  const before = new Uint8Array(memory.buffer).slice()
  assert.throws(() => ready.run(3,4,5),/prepareRender again/)
  assert.deepEqual(new Uint8Array(memory.buffer),before)
  assert.deepEqual(app.prepareRender(31,8).run(3,4,5),retained)
  const frame = app.render(353,202,3,4,5)
  for (let i=0; i<got.length; i++) {
    assert.equal(got[i],app.run(...rows.subarray(i*5,i*5+5)))
  }
  const view = new DataView(frame.buffer)
  for (let i=0; i<353*202; i++) {
    assert.equal(BigInt(view.getUint32(i*4,true)),app.run(i%353,Math.floor(i/353),3,4,5))
  }
  const other = await loadKern(app.module)
  assert.notEqual(other.instance.exports.memory.buffer,memory.buffer)
  console.log(`${checks} native comparisons, ${got.length} batch rows and ${frame.length/4} pixels passed`)
}

// Generate nested, total expressions. Each node keeps an independent
// BigInt evaluator so the native optimizer cannot be its own oracle.
async function generated() {
  let state = 319714
  const pick = n => {
    state = (Math.imul(1664525, state) + 1013904223) >>> 0
    return (state >>> 8) % n
  }
  const choices = [
    ['min', (a,b) => a < b ? a : b],
    ['max', (a,b) => a > b ? a : b],
    ['bit', (a,b) => a & b],
    ['bor', (a,b) => a | b],
    ['bxor', (a,b) => a ^ b],
  ]
  function tree(depth) {
    if (depth === 0) {
      const i = pick(4)
      const n = edges[pick(edges.length)]
      return i === 3 ? [String(n), () => n] : ['abc'[i], row => row[i]]
    }
    const [x, left] = tree(depth-1)
    const [y, right] = tree(depth-1)
    const op = pick(8)
    if (op < choices.length) {
      const [name, fn] = choices[op]
      return [`${name}(${x},${y})`, row => fn(left(row), right(row))]
    }
    if (op === 5) return [`median(${x},${y},a)`, row =>
      [left(row),right(row),row[0]].sort((a,b) => a < b ? -1 : a > b ? 1 : 0)[1]]
    if (op === 6) return [`if a <= b && b < c { ${x} } else { ${y} }`,
      row => row[0] <= row[1] && row[1] < row[2] ? left(row) : right(row)]
    return [`int(${x} < ${y} || b >= a)`, row =>
      BigInt(left(row) < right(row) || row[1] >= row[0])]
  }
  for (let i=0; i<64; i++) {
    const [body, expected] = tree(3)
    const used = ['a','b','c'].filter(name => body.split(/[^a-z]/).includes(name))
    const kernel = await build(program(`fn main(${used}) = ${body}`), ['--no-solver'])
    for (let j=0; j<64; j++) {
      const row = Array.from({length:3}, () => edges[pick(edges.length)])
      assert.equal(kernel.run(...used.map(name => row['abc'.indexOf(name)])), expected(row), `${body} with ${row}`)
    }
  }
  console.log('4096 generated expression checks passed')
}

async function boundaries() {
  const zero = await build('bench/web/zero.kn', ['--no-solver'])
  assert.equal(zero.run(), 0n)
  const binary = readFileSync(dir + '/test.wasm')
  assert.equal(binary.length, 37)
  if (process.env.KERN_WABT) {
    run('wat2wasm', ['bench/web/zero.wat', '-o', dir + '/reference.wasm'])
    assert.deepEqual(binary, readFileSync(dir + '/reference.wasm'))
  }
  const file = 'bench/clamp.kn'
  const policy = dir + '/policy.json'
  const manifest = run('./kern', ['assumptions', file, ...target])
  assert.equal(JSON.parse(manifest).target, 'wasm32')
  writeFileSync(policy, manifest)
  run('./kern', ['check', file, ...target, '--policy', policy])
  reject(file, 'E99', ['--policy', policy])
  const args = ['build', file, ...target, '--batch', '--no-solver', '-o', dir + '/again.wasm']
  run('./kern', args)
  const first = readFileSync(dir + '/again.wasm')
  run('./kern', args)
  assert.deepEqual(readFileSync(dir + '/again.wasm'), first)
  const one = edges.map(x => [x])
  await compare('fn main(x) = x%32', one, ['--no-solver'])
  await compare('fn main(x) = x/512', one, ['--no-solver'])
  await compare('fn main(x) = { let y=clamp(x,-100,100); y*y%32 }', one, ['--no-solver'])
  await compare('fn main(x) = { let y=clamp(x,-100,100); y*y/512 }', one, ['--no-solver'])
  await compare('fn main(x) = int(x==0 || 100/x>=0)', one, ['--no-solver'])
  reject('fn main(x) = x*x','E30')
  reject('fn main(x) = x/-1','E30')
  reject('fn main(x) = x%-1','E30')
  reject('fn main(x) = { let y=clamp(x,-3037000500,0); y*y }','E30')
  const source = 'fn main(a,b,c) = bor(bit(a,b),bit(c,bnot(a)))'
  await compare(source, edges.map(x => [x,hi,-1n]))
}


async function preparedBatches() {
  const scalar = await build('bench/median.kn', ['--batch'])
  const simd = await build('bench/median.kn', ['--batch','--simd'])
  const options = { scalar: scalar.module, simd: simd.module }
  assert.ok(supportsKernSIMD())
  const kernel = await loadKern(options)
  assert.equal(kernel.module, simd.module)
  const validate = WebAssembly.validate
  try {
    WebAssembly.validate = () => false
    assert.equal((await loadKern(options)).module, scalar.module)
  } finally {
    WebAssembly.validate = validate
  }
  await assert.rejects(loadKern({...options, simd: new Uint8Array()}), WebAssembly.CompileError)
  for (const n of [-1,1.5,2**31,2**53]) assert.throws(() => kernel.prepareMap(n), RangeError)
  assert.equal(kernel.prepareMap(0).run().length, 0)
  const batch = kernel.prepareMap(3)
  const original = BigInt64Array.of(0n,9n,6n,hi,lo,-1n,3n,2n,1n)
  const saved = kernel.map(original)
  batch.input.set(original)
  const out = batch.run()
  assert.equal(out.buffer, batch.input.buffer)
  assert.deepEqual(out, BigInt64Array.of(6n,-1n,2n))
  batch.input.fill(5n)
  assert.equal(batch.run(), out)
  assert.deepEqual([...out], [5n,5n,5n])
  assert.deepEqual([...saved], [6n,-1n,2n])
  kernel.prepareMap(9000)
  assert.throws(() => batch.run(), /prepareMap/)
  const fixed = await build(program('fn main() = 42'), ['--batch'])
  assert.deepEqual([...fixed.prepareMap(3).run()], [42n,42n,42n])
  assert.ok(fixed.map(new BigInt64Array(),65537).every(x=>x===42n))
  assert.throws(()=>fixed.map(new BigInt64Array(),2**28),RangeError)
  assert.deepEqual([...fixed.mapInto(new BigInt64Array(),new BigInt64Array(2))],[42n,42n])
  await ownedResults(simd.module)
}

async function ownedResults(module) {
  const app = await loadKern(module)
  const count = 30001
  const backing = new BigInt64Array(count*3+2).fill(-1n)
  const rows = backing.subarray(1,-1)
  const expected = BigInt64Array.from({length:count},(_,i)=>BigInt(i))
  for (let i=0;i<count;i++) rows.set([hi,expected[i],lo],3*i)
  const saved = app.map(rows)
  assert.deepEqual(saved,expected)
  assert.equal(app.instance.exports.memory.buffer.byteLength,131072)
  assert.throws(()=>app.map(rows.subarray(1)),TypeError)
  const overlap = backing.subarray(5,count+5)
  assert.equal(app.mapInto(rows,overlap),overlap)
  assert.deepEqual(overlap,expected)
  assert.equal(backing[4],hi)
  assert.equal(backing[count+5],lo)
  const prepared = app.prepareMap(count)
  prepared.input.fill(-7n)
  assert.ok(app.map(prepared.input).every(x=>x===-7n))
  assert.throws(()=>app.mapInto(rows,prepared.input.subarray(0,count)),/scratch/)
  const shared = new BigInt64Array(new SharedArrayBuffer(24))
  shared.set([2n,0n,1n])
  assert.deepEqual([...app.map(shared)],[1n])
  assert.deepEqual(saved,expected)
}

async function scheduledValues() {
  const one = edges.map(x => [x])
  await compare('fn main(x) = { let u = clamp(x,-99,99); let v = u*u; max(u,v)-min(u,v) }', one)
  await compare('fn main(x) = { let u = clamp(x,0,127)+1024; u+bit(u-31,31) }', one)
  await compare('fn main(x) = { let u = clamp(x,0,127)+1024; bit(u-31,31) }', one)
  await compare('fn main(x) = { let u = clamp(x,0,127)+1024; bit(u-31,1025) }', one)
  await compare(`fn main(x) = { let u=bxor(x,${hi}); bor(bit(u,${lo}),bit(x,${hi})) }`, one)
  const direct = 'fn main(x) = bnot(bxor(x,500001))'
  const aliases = 'fn main(x) = { let u=bxor(x,500001); let v=u; bnot(v) }'
  await build(program(direct))
  const plain = readFileSync(dir + '/test.wasm')
  await build(program(aliases))
  assert.deepEqual(readFileSync(dir + '/test.wasm'), plain)

  // These references overlap, so the pass must abandon the rewrite
  // without corrupting the original body when it runs out of slots.
  const names = Array.from({length:68}, (_,i) => 'u'+i)
  const defs = names.map((name,i) => `let ${name}=bxor(x,${i});`).join('\n')
  const fold = op => names.reduce((a,b) => `${op}(${a},${b})`)
  await compare(`fn main(x) = { ${defs} bxor(${fold('bor')},${fold('bit')}) }`, one)
}

async function constantQuotients() {
  let rows = 0
  for (const d of [1n,2n,3n,7n,11n,31n,257n,768n,65537n,2147483647n,hi]) {
    const max = 65535n
    const input = BigInt64Array.from({length:Number(max)+2}, (_,i) => BigInt(i)-1n)
    const source = program(`fn main(x) = clamp(x,0,${max})/${d}`)
    const kernel = await build(source,['--batch'])
    const actual = kernel.map(input)
    for (let i=0; i<actual.length; i++) {
      assert.equal(actual[i], (input[i]<0n ? 0n : input[i])/d)
    }
    rows += actual.length
    assert.equal(kernel.run(hi),max/d)
    const wide = await build(program(`fn main(x) = max(0,x)/${d}`))
    for (const n of [...edges, d-1n, d, hi-hi%d, hi-hi%d-1n]) {
      assert.equal(wide.run(n), (n<0n ? 0n : n)/d)
    }
  }
  for (const d of [6n,10n,28n,768n,65538n,3n<<50n]) {
    const file = program(`fn main(x) = clamp(x,0,2147483647)/${d}`)
    const simd = await build(file,['--batch','--simd'])
    const inputs = BigInt64Array.from([...edges,d-1n,d,d+1n,2147483646n,2147483647n])
    const actual = simd.map(inputs)
    for (const [i,x] of inputs.entries()) {
      const expected = (x < 0n ? 0n : x > 2147483647n ? 2147483647n : x)/d
      assert.equal(actual[i],expected)
      assert.equal(simd.run(x),expected)
    }
    rows += inputs.length
  }
  console.log(`${rows} bounded quotients matched BigInt`)
}

async function signedArithmetic() {
  let rows = 0
  const random = Array.from({length:257}, (_,i) => BigInt.asIntN(64, BigInt(i)*6364136223846793005n))
  async function test(expr, expected, extra = [], simd = true) {
    const source = program('fn main(x) = ' + expr)
    const input = BigInt64Array.from([...edges, ...extra, ...random])
    const answers = input.map(expected)
    for (const flags of simd ? [[], ['--simd']] : [[]]) {
      const kernel = await build(source,['--batch', ...flags])
      assert.deepEqual(kernel.map(input), answers, expr)
      for (let i=0; i<input.length; i++) assert.equal(kernel.run(input[i]), answers[i], expr)
      rows += input.length*2
    }
  }
  for (let k=0n; k<=62n; k++) {
    const d = 1n<<k
    const around = [-d-1n,-d,-d+1n,d-1n,d,d+1n,hi-hi%d,lo+d,lo+d+1n]
    await test('x / '+d, x => x/d, around)
    await test('x % '+d, x => x%d, around)
  }
  await test('bxor(x % 32, (x / 128) % 16)', x => (x%32n)^((x/128n)%16n))
  await test('x % 33', x => x%33n, [], false)
  for (const h of [1n,63n,64n,100n,8192n,hi]) {
    await test(`clamp(x,0,${h})`, x => x<0n ? 0n : x<h ? x : h, [h-1n,h])
  }
  await test('min(max(x,0),-3)', () => -3n)
  await test('min(max(x,-1),100)', x => x< -1n ? -1n : x<100n ? x : 100n)
  await test('{ let y=max(x,0); min(y,100)-y }', x => x>100n ? 100n-x : 0n)
  console.log(`${rows} signed division, remainder and clamp results matched BigInt`)
}

async function vectorFrames() {
  let pixels = 0
  const deep = length => Array.from({length}, (_,i) =>
    `let v${i}=bnot(${i ? 'v'+(i-1) : 'x'});`).join('\n')
  for (const [source, packed] of [
    ['docs/web/ripples.kn', true], ['bench/median.kn', true], ['examples/mask.kn', true],
    ['bench/between.kn', true],
    ['fn main(x,y,u) = bxor(x,bit(y,u))', true],
    ['fn main(x,y,u) = bxor(x,bit(bxor(y,u),4294967295)/2)', true],
    ['fn main(x,y) = x+0*y', true], ['fn main(x,y) = y+0*x', true],
    ['fn main(x,y,u) = bxor(2*max(clamp(x,0,1023),0),bxor(u,y))', true],
    ['fn main(x,y,u) = { let n=clamp(x,0,1023); n*n+clamp(u,-999,999)*clamp(y,0,1023) }', true],
    ['fn main(x,y,u) = int(!(x == y) && y>=u)', true],
    ['fn main(x,y,u) = bxor(min(max(0,u),x),y)', true],
    ['fn main(x,y,u) = min(bor(x,4294967296),max(u,y))', false],
    ['fn main(x,y,u) = max(clamp(x,0,1023)+clamp(u,0,2147483647),y)', false],
    ['fn main(x,y,u) = bxor(max(0,u)/4294967296,bxor(x,y))', true],
    ['fn main(x,y,u) = bxor(max(0,bor(u,4294967296))/4294967296,bxor(x,y))', false],
    ['fn main(x,y,u) = bxor(x,bxor(y,u)/2)', false],
    [`fn main(x,y) = { ${deep(180)} bxor(v179,y) }`, true],
    [`fn main(x,y) = { ${deep(260)} bxor(v259,y) }`, false],
  ]) {
    const file = program(source)
    const scalar = await build(file,['--batch'])
    const vector = await build(file,['--batch','--simd'])
    if (source === 'docs/web/ripples.kn') {
      assert.deepEqual(readFileSync(dir+'/test.wasm'),readFileSync('docs/web/ripples-simd.wasm'))
    }
    if (process.env.KERN_WABT) {
      const wat = run('wasm2wat',[dir+'/test.wasm'])
      const render = wat.slice(wat.lastIndexOf('(func (;'))
      assert.equal(render.includes('v128.store'), packed, source)
      if (source === 'docs/web/ripples.kn') {
        assert.match(render, /i32x4\.min_s/)
        assert.match(render, /i32x4\.shr_u/)
      }
    }
    const { memory, render } = vector.instance.exports
    const dest = new Uint32Array(memory.buffer)
    const guard = 0xdeadbeef
    dest.fill(guard)
    const args = Array(vector.arity-2).fill(0n)
    render(0,-1,...args)
    render(-1,0,...args)
    for (const dims of [[5,3277],[16385,1],[-1,1],[65536,65536]]) {
      assert.throws(() => render(...dims,...args), WebAssembly.RuntimeError)
    }
    assert.ok(dest.every(v => v === guard))
    const bounds = [-2147483649n,-2147483648n,-5n,0n,31n,2147483647n,2147483648n,lo,hi]
    for (const u of args.length ? bounds : [0n]) {
      if (args.length) args[0] = u
      for (const width of [1,2,3,4,5,6,7,8,9,31,32,33,1025]) {
        const height = 3
        const end = width*height
        dest.fill(guard,0,end+1)
        render(width,height,...args)
        assert.equal(dest[end],guard)
        for (let i=0;i<end;i++) {
          const expected = scalar.run(i%width,Math.floor(i/width),...args)
          assert.equal(dest[i],Number(BigInt.asUintN(32,expected)), `${file} ${u} pixel ${i}`)
        }
        pixels += end
      }
    }
    render(128,128,...args)
    assert.equal(dest.at(-1),Number(BigInt.asUintN(32,scalar.run(127,127,...args))))
  }
  console.log(`${pixels} packed and fallback pixels matched the scalar function`)
}

// A repeated row can include a scalar tail, a copied suffix or the former
// scratch row. A varying input, including an unbounded test, prevents reuse.
async function repeatedRows() {
  const programs = [
    ['fn main(x,y,t) = bxor(x,bxor(min(6,y),t))',true],
    ['fn main(x,y,t) = bxor(min(x,11),bxor(min(y,7),t))',true],
    ['fn main(x,y,t) = bxor(x,bxor(min(max(y,0),8),t))',true],
    ['fn main(x,y,t) = bxor(x,bxor(min(y,-1),t))',true],
    ['fn main(x,y,t) = bxor(x,min(y,clamp(t,-4,17)))',true],
    ['fn main(x,y,t) = bxor(min(y,bit(x,15)),t)',true],
    ['fn main(x,y,t) = bxor(x,bxor(min(y,1),bxor(min(y,32),t)))',true],
    ['fn main(x,y,t) = bxor(x,bxor(min(y,bit(min(y,37),7)),t))',true],
    ['fn main(x,y,t) = bxor(x,bxor(min(y,bit(y,7)),t))',false],
    ['fn main(x,y,t) = bxor(min(y,3),bxor(y,bxor(x,t)))',false],
    ['fn main(x,y,t) = bxor(int(y==t),bxor(min(y,7),x))',false],
    ['fn main(x,y,t) = bxor(min(y,t),x)',false],
    ['fn main(x,y,t) = { let a=clamp(x,0,95); let b=clamp(y,0,8); bxor(t,(a*a+b*b)/7) }',true],
    ['docs/web/ripples.kn',true],
  ]
  let checked = 0, traps = 0
  for (const [source,copies] of programs) {
    const file = program(source)
    const scalar = await build(file,['--batch'])
    const ripple = source === 'docs/web/ripples.kn'
    const modes = ripple && supportsKernRelaxedSIMD() ? ['--simd','--relaxed-simd'] : ['--simd']
    for (const mode of modes) {
      const kernel = await build(file,['--batch',mode])
      if (process.env.KERN_WABT) {
        const wat = run('wasm2wat',[dir+'/test.wasm'])
        const render = wat.slice(wat.lastIndexOf('(func (;'))
        assert.equal(render.match(/memory\.copy/g)?.length ?? 0,Number(copies),source)
      }
      const {memory,render} = kernel.instance.exports
      memory.grow(ripple ? 15 : 1)
      const dest = new Uint32Array(memory.buffer)
      const guard = 0x97265c18
      const sizes = [[1,65],[2,87],[3,98],[4,8192],[5,31],[6,33],[7,257],[8,4096],
                     [17,8],[1025,11],[2048,16],[1027,27]]
      for (const h of [1,2,3,6,7,8,9,10,15,16,17,18,19,31,32,33,34,35,63,64,65,66,67,129])
        sizes.push([19,h])
      if (ripple) sizes.push([13,1023],[13,1024],[13,1025],[64,4096],[23,8191],[4,65536])
      for (const t of [13n,-4n,2147483648n,lo]) {
        const args = ripple ? [t,211n,27n] : [t]
        for (const [w,h] of sizes) {
          dest.fill(guard)
          render(w,h,...args)
          assert.ok(dest.subarray(w*h).every(v=>v===guard))
          assert.deepEqual(new Uint8ClampedArray(memory.buffer,0,4*w*h),
                           scalar.render(w,h,...args),source+' '+w+' × '+h+' '+t)
          checked += w*h
        }
        dest.fill(guard)
        assert.throws(()=>render(4,dest.length/4+1,...args), WebAssembly.RuntimeError)
        assert.ok(dest.every(v=>v===guard))
        traps++
      }
    }
  }
  console.log(`${checked} pixels matched across repeated and varying rows, ${traps} oversized frames trapped`)
}


async function constantSpans() {
  const programs = [
    ['fn main(x,y,t) = bxor(min(x,6),bxor(y,t))',8,true],
    ['fn main(x,y,t) = bxor(min(7,x),bxor(y,t))',8,false],
    ['fn main(x,y,t) = bxor(min(x,7),bxor(y,t))',8,false],
    ['fn main(x,y,t) = bxor(min(8,x),bxor(y,t))',12],
    ['fn main(x,y,t) = bxor(min(x,clamp(t,-2,17)),y)',20],
    ['fn main(x,y,t) = bxor(min(x,-2),bxor(y,t))',4],
    ['fn main(x,y,t) = bxor(bxor(min(x,1),min(x,26)),bxor(y,t))',28],
    ['fn main(x,y,t) = bxor(min(x,bit(x,7)),bxor(y,t))',0],
    ['fn main(x,y,t) = bxor(bxor(min(x,3),x),bxor(y,t))',0],
    ['fn main(x,y,t) = bxor(int(x==t),bxor(min(x,7),y))',0],
    ['fn main(x,y,t) = bxor(min(x,t),y)',0],
    ['docs/web/ripples.kn',1024],
  ]
  let pixels = 0
  for (const [source,limit,keepClamp] of programs) {
    const file = program(source)
    const scalar = await build(file,['--batch'])
    const vector = await build(file,['--batch','--simd'])
    if (process.env.KERN_WABT) {
      const wat = run('wasm2wat',[dir+'/test.wasm'])
      const body = wat.slice(wat.lastIndexOf('(func (;'))
      assert.equal(body.includes('i32x4.extract_lane 3'),limit>0,source)
      if (keepClamp!==undefined) assert.equal(body.includes('i32x4.min_s'),keepClamp,source)
      assert.equal(body.includes('v128.store32_lane'),limit>0,source)
      if (limit) assert.ok(body.includes(`i32.const ${limit+1}\n`),source)
    }
    const {memory,render} = vector.instance.exports
    const dest = new Uint32Array(memory.buffer)
    const guard = 0x97265c18
    const start = limit || 8
    const widths = [1,3,4,5,127,1025,2048,...Array.from({length:40},(_,i)=>start+i-1)]
    // Test an exact page and all residues with both direct and cached rows.
    const sizes = widths.map(w=>[w,w%2 ? 7 : 8])
    if (limit) {
      for (const h of [7,8]) {
        for (let extra=1;extra<=16;extra++) sizes.push([limit+extra,h])
      }
      sizes.push([16384,1],[2048,8],[2047,8])
    }
    for (const t of [-2147483648n,-1n,0n,17n,2147483647n,1n<<40n]) {
      const args = vector.arity===5 ? [t,13n,27n] : [t]
      for (const [w,h] of sizes) {
        dest.fill(guard)
        render(w,h,...args)
        assert.ok(dest.subarray(w*h).every(v=>v===guard))
        assert.deepEqual(new Uint8ClampedArray(memory.buffer,0,4*w*h),
                         scalar.render(w,h,...args), `${source} ${w}x${h} ${t}`)
        pixels += w*h
      }
    }
  }
  console.log(`${pixels} pixels matched across constant spans and varying suffixes`)
}

// Keep the scalar program as an independent oracle for the cache, the
// direct rows at the bottom, narrow tails and wide uniform fallback.
async function quotientFrames() {
  const head = 'fn main(x,y,u) = { let t=clamp(u,-2147483648,2147483647); ' +
    'let a=clamp(x,0,95); let b=clamp(y,0,95); let c=a*a+7; let r=b*b; '
  // Expected cache loads, multiplies left in the cached loop, total vector left shifts.
  const cases = [
    ['(c+r)/5',1,0,0], ['(r+c)/7',1,0,0], ['(c+r)/30',1,0,2],
    ['(c+r)/1001',1,0,0], ['(c+r)/512',1,0,0],
    ['bit((c+r)/768-t,31)',1,0,3], ['bit((c+r)/768-b,31)',1,0,3],
    ['bit((c+r)/768+t,4194303)',1,0,3], ['bit((c+r)/768-t,4194304)',1,0,2],
    ['bxor((c+r)/768,r)',1,0,2],
    ['let q=(c+r)/768; bxor(q,bit(q-t,31))',1,0,2],
    ['let q=(c+r)/768-t; bxor(q,bit(q,31))',1,0,2],
    ['bit((c+r)/768-t,31)+bit(((a+1)*(a+1)+r)/12+t,31)',2,0,6],
    // A shared column or sum, negative summand or inexact reciprocal must stay intact.
    ['bxor((c+r)/768,c)',1,1,0], ['let s=c+r; bxor(s/768,s)',1,1,0],
    ['((c-8)+(r+1))/768',1,1,0], ['((c+r)*37)/256',1,1,0],
    ['let h=max(0,c); bxor((h+r)/768,c)',0,0,0],
  ]
  let pixels = 0
  for (const [expr,loads,multiplies,shifts] of cases) {
    const at = expr.lastIndexOf(';')+1
    const file = program(head+expr.slice(0,at)+' bxor('+expr.slice(at)+',t) }')
    const scalar = await build(file,['--batch'])
    const vector = await build(file,['--batch','--simd'])
    if (process.env.KERN_WABT) {
      const wat = run('wasm2wat',[dir+'/test.wasm'])
      const body = wat.slice(wat.lastIndexOf('(func (;'))
      assert.equal(body.match(/v128\.load\b/g)?.length ?? 0,loads,expr)
      const loop = loads ? body.slice(body.indexOf('v128.load')).split('v128.store')[0] : ''
      assert.equal(loop.match(/i32x4\.mul/g)?.length ?? 0,multiplies,expr)
      assert.equal(body.match(/i32x4\.shl/g)?.length ?? 0,shifts,expr)
    }
    const { memory, render } = vector.instance.exports
    const words = new Uint32Array(memory.buffer)
    for (const [width,height] of [[3,9],[4,7],[4,8],[93,103],[94,104],[95,105],[113,117]]) {
      for (const t of [-2147483648n,-1023n,0n,31n,2147483647n,1n<<40n]) {
        words.fill(0x754132ab)
        render(width,height,t)
        const count = width*height
        assert.ok(words.subarray(count).every(v=>v===0x754132ab),expr)
        assert.deepEqual(new Uint8ClampedArray(memory.buffer,0,count*4),
                         scalar.render(width,height,t), `${expr} ${width}x${height} ${t}`)
        pixels += count
      }
    }
  }
  console.log(`${pixels} pixels matched across cached quotients, shared inputs and offset bounds`)
}

async function relaxedChoices() {
  const file = 'docs/web/ripples.kn'
  const opts = [...target, '--batch', '--relaxed-simd']
  run('./slop', ['check', file, ...opts])
  reject(file,'E08',['--relaxed-simd'])
  reject(file,'E08',[...target,'--relaxed-simd'])
  reject(file,'E08',['--batch','--relaxed-simd'])
  for (const flag of ['--simd','--relaxed-simd']) reject(file,'E00',[...opts,flag])
  reject(file,'E00',[...target,'--batch','--simd','--relaxed-simd'])
  const scalar = await build(file,['--batch'])
  const vector = await build(file,['--batch','--simd'])
  const choices = {scalar:scalar.module, simd:vector.module, relaxed:'no-fetch'}
  await assert.rejects(loadKern({relaxed:scalar.module}),TypeError)
  await assert.rejects(loadKern({scalar:scalar.module,relaxed:vector.module}),TypeError)
  const validate = WebAssembly.validate
  const fetcher = globalThis.fetch
  const requests = []
  try {
    globalThis.fetch = async url => {
      requests.push(url)
      return new Response('', {status:404})
    }
    WebAssembly.validate = () => false
    assert.equal((await loadKern(choices)).module,scalar.module)
    WebAssembly.validate = bytes => !bytes.includes(128) && validate(bytes)
    assert.ok(supportsKernSIMD() && !supportsKernRelaxedSIMD())
    assert.equal((await loadKern(choices)).module,vector.module)
    assert.deepEqual(requests,[])
    WebAssembly.validate = () => true
    await assert.rejects(loadKern(choices),/404/)
    assert.deepEqual(requests,['no-fetch'])
    await assert.rejects(loadKern({...choices,relaxed:new Uint8Array()}),WebAssembly.CompileError)
  } finally {
    WebAssembly.validate = validate
    globalThis.fetch = fetcher
  }
  if (!supportsKernRelaxedSIMD()) return
  const relaxed = await build(file,['--batch','--relaxed-simd'])
  const fast = await loadKern({...choices,relaxed:relaxed.module})
  assert.equal(fast.module,relaxed.module)
  for (let i=0;i<32;i++) {
    const args = [521,17,i*31,i*11,i]
    assert.deepEqual(fast.render(...args),scalar.render(...args))
  }
  const {memory,render} = fast.instance.exports
  const bytes = new Uint8Array(memory.buffer)
  bytes.fill(173)
  assert.throws(()=>render(-1,-1,1n,2n,3n),WebAssembly.RuntimeError)
  assert.ok(bytes.every(n=>n===173))
}

// Exercise the general table rule independently of the demo's constants.
// Only the packed path may use the final row as a single combined cache.
async function pairedFrames() {
  function pair({d=16,e=32,p=32,q=p,r=4,s=r,l=2,h=1,extra='0',reverse=false,far=false,
                 long=false,color,limit=95,row,offset='phase'}={}) {
    const terms = [l===1 ? 'i' : l+'*i',h===1 ? 'j' : h+'*j']
    if (reverse) terms.reverse()
    let sum = terms.join('+')
    if (long) {
      for (let n=1;n<=9;n++) sum = `bxor(${sum},bit(b,${n}))`
    }
    const y = row ?? (far ? '(b*b+1000000000)' : 'b*b')
    return `fn main(x,y,t) = { let a=clamp(x,0,${limit}); let b=clamp(y,0,95); ` +
      'let phase=clamp(t,-2147483648,2147483647); ' +
      `let u=bit((a*a+${y})/${d}+${offset},${p-1}); ` +
      `let v=bit(((a+7)*(a+7)+(b+3)*(b+3))/${e},${q-1}); ` +
      `let i=max(0,${r}-min(u,${p}-u)); let j=max(0,${s}-min(${q}-v,v)); ` +
      (color ? `let z=${sum}; ${color} }` : `bxor(${sum},${extra}) }`)
  }
  const rowSum = n => '(' + Array(n).fill('b').join('+') + ')'
  const cases = [
    // Only the cached dot consumes these rows. Arithmetic wraps in
    // the low word, with the shift count and both offsets preserved.
    [{offset:'bit(bxor(b,phase),127)',broadcast:true},true],
    [{offset:'bit(bor(b,phase),511)',broadcast:true},true],
    [{row:'max(b,0)*max(b,0)',broadcast:true},true],
    [{row:'b*b/4',broadcast:true},true],
    [{d:768,e:12,reverse:true,broadcast:true},true],
    // Bounds disagree, the bound varies, or the final color needs b.
    [{row:'min(b,31)',broadcast:false},true],
    [{row:'min(b,clamp(t,0,95))',broadcast:false},true],
    [{row:'max(0,b-7)',broadcast:false},true],
    [{color:'bxor(z,b)',broadcast:false},true,true],
    // Four other operations leave room for twenty additions.
    [{row:rowSum(21),broadcast:true},true], [{row:rowSum(22),broadcast:false},true],
    [{},true], [{l:1,h:3,reverse:true},true], [{r:8,p:16},true],
    [{r:1,p:4,d:2,e:4},true], [{r:7,p:256,d:128,e:2,l:32767},true],
    [{r:3,p:64,d:512,e:128,far:true},true],
    [{d:768,e:12,r:5},true], [{d:32,e:768,reverse:true},true],
    [{long:true},true,false],
    // A direct store, both operand orders, and the seven-step limit.
    [{color:'z'},true,true], [{color:'min(7,z)*37+91'},true,true,true],
    // Factor the slope and bias only when the scaled sum fits i16.
    [{color:'91+37*min(z,7)'},true,true,true],
    [{color:'min(7,z)*859671+4278979851',limit:91},true,true,true],
    [{color:'min(8,z)*(-858)+(-95122)'},true,true,true],
    [{l:8190,color:'min(8,z)*32767+(-32767)'},true,true,true],
    [{l:8191,color:'min(8,z)*32767+(-32767)'},true,true],
    [{l:4094,color:'min(8,z)*65534+91'},true,true,true],
    [{l:4095,color:'min(8,z)*65534+91'},true,true],
    // The bias may need the final square-root candidate. Only the
    // low 32 bits of the constants reach the output pixel.
    [{color:'min(8,z)*32767+(-1072497001)'},true,true,true],
    [{color:'min(8,z)*4294967333+4294967387'},true,true,true],
    [{color:'min(8,z)*65537+11'},true,true],
    [{color:'min(8,z)*37+65537'},true,true],
    [{color:'min(8,z)*37+(-2147483648)'},true,true],
    [{color:'min(8,z)*(-2147483648)+4'},true,true],
    [{color:'min(8,z)*57+b'},true,true],
    [{color:'min(b,z)*37+91'},true,true],
    // The suffix reads the last single vector for a 92-pixel prefix.
    [{color:'b+max(1,z)*7',limit:91},true,true],
    [{color:'bit(bxor(bor(max(1,min(z,9))*3+5,b),7),255)'},true,true],
    // Ordered subtraction, doubling and shared uses still need locals.
    [{color:'b-z'},true,false], [{color:'z*2'},true,false],
    [{color:'bxor(min(z,8),z+1)'},true,false],
    // Signed distance permits different radii and peaks wider than half a period.
    [{r:9},true], [{r:5,p:8},true], [{p:30},false], [{q:16},false],
    [{r:4,s:3},true], [{r:2,s:13,reverse:true},true], [{p:512},true], [{h:32768},false],
    [{r:7,s:3,l:2,h:5,color:'min(z,19)*65534+91'},true,true,true],
    [{r:1,s:32767,l:1,color:'min(z,19)*65534+91'},true,true],
    [{r:32767,s:32767,l:32767,h:32767},true],
    [{r:32768},false], [{s:32768},false], [{p:65536,d:2,e:2},false],
    [{p:32768,d:2,e:2,r:16384,s:20000,far:true},true],
    [{p:16384,d:4,e:2,r:8192,s:8191,reverse:true},true],
    [{p:512,d:256,e:2,r:20},false],
    [{d:2048},true], [{e:2048},true], [{d:2048,e:2048,far:true},true],
    [{r:1,p:2,d:32768,e:32768},false], [{r:1,p:4,d:16384,e:16384},true], [{r:8,p:256,d:256,e:256,far:true},true],
    [{d:4096},false], [{e:4096},false], [{extra:'u'},false],
    [{extra:'j'},false], [{extra:'v'},false], [{extra:'i'},false],
  ]
  let checked = 0
  for (const [options,packed,stack,palette=false] of cases) {
    const source = pair(options)
    const file = program(source)
    const scalar = await build(file,['--batch'])
    const modes = supportsKernRelaxedSIMD() ? ['--simd','--relaxed-simd'] : ['--simd']
    for (const mode of modes) {
      const vector = await build(file,['--batch',mode])
      const {p=32,r=4,s=r} = options
      const relaxed = mode === '--relaxed-simd' && packed && p<=32 && 2*r<=p && r===s && r<=8
      if (process.env.KERN_WABT) {
        const wat = run('wasm2wat',[dir+'/test.wasm'])
        const body = wat.slice(wat.lastIndexOf('(func (;'))
        assert.equal(body.includes('i8x16.swizzle'),false,source)
        assert.equal(body.includes('i16x8.abs'),packed && !relaxed,source)
        assert.equal(body.includes('i8x16.relaxed_swizzle'),relaxed,source)
        assert.equal(body.includes('i32x4.dot_i16x8_s'),packed,source)
        if (options.broadcast !== undefined) {
          assert.equal(/i32\.or\s+i32x4\.splat/.test(body),options.broadcast,source)
        }
        if (packed) {
          const offsets = [...body.matchAll(/v128\.load\b(?: offset=(\d+))?/g)].map(m=>Number(m[1] ?? 0))
          assert.deepEqual(offsets,options.long ? [0] : [0,16,32,48,0],source)
          const dots = body.match(/i32x4\.dot_i16x8_s/g) ?? []
          const caps = body.match(/i16x8\.min_s/g) ?? []
          assert.equal(dots.length, offsets.length*(palette ? 2 : 1),source)
          assert.equal(caps.length, palette ? offsets.length : 0,source)
          if (stack !== undefined) {
            const stores = [...body.matchAll(/i32x4\.dot_i16x8_s([\s\S]*?)v128\.store/g)]
            assert.equal(stores.length,offsets.length,source)
            assert.ok(stores.every(m=>m[1].includes('local.set') === !stack),source)
            if (stack) {
              const saved = stores.map(m=>m[1].includes('local.tee'))
              assert.deepEqual(saved,[false,false,false,true,true],source)
            }
          }
          const shift = 16 - Math.log2(options.p ?? 32)
          const lookup = ['i16x8.add', 'i32.const '+shift,
                          relaxed && p<32 ? 'i16x8.shr_u' : 'i16x8.shr_s',
                          ...(relaxed ? ['i8x16.relaxed_swizzle'] : ['i16x8.abs','i16x8.sub_sat_u'])]
          assert.equal(body.trim().split(/\s+/).join(' ').split(lookup.join(' ')).length-1,
                       offsets.length,source)
        }
      }
      const {memory,render} = vector.instance.exports
      const words = new Uint32Array(memory.buffer)
      for (const [width,height] of [[4,8],[6,8],[7,9],[15,8],[16,8],[19,9],[20,8],[25,8],[30,8],
                                    [31,9],[32,8],[33,9],[93,101],[107,115],[16,7],[119,8]]) {
        for (const t of [-2147483648n,-1n,0n,7n,2147483647n,1n<<40n]) {
          const count = width*height
          words.fill(0x8123abcd)
          render(width,height,t)
          assert.ok(words.subarray(count).every(x=>x===0x8123abcd),source)
          assert.deepEqual(new Uint8ClampedArray(memory.buffer,0,count*4),
                           scalar.render(width,height,t),`${source} ${width}x${height} ${t}`)
          checked += count
        }
      }
    }
  }
  console.log(`${checked} pixels matched across paired lookups, signed weights and carry boundaries`)
}

// At the largest supported period, the first two rows exercise every
// 16-bit sum. The odd stride permutes each half and y flips the high bit.
async function distanceFrames() {
  const width = 32768, height = 8
  let checked = 0
  for (let n=1; n<=15; n++) {
    const p = 2**n
    const source = `fn main(x,y,t) = {
      let a=clamp(x,0,32767);
      let b=clamp(y,0,1)*32768+clamp(t,0,1);
      let c=32767-a;
      let u=bit((a*3+17+b)/2,${p-1});
      let v=bit((c*3+17+b)/2,${p-1});
      let i=max(0,32767-min(u,${p}-u));
      let j=max(0,16383-min(${p}-v,v));
      32767*i+32766*j }`
    const file = program(source)
    const scalar = await build(file,['--batch'])
    const vector = await build(file,['--batch','--simd'])
    if (process.env.KERN_WABT) {
      const wat = run('wasm2wat',[dir+'/test.wasm'])
      // At period two the distance is the index itself.
      assert.equal(wat.includes('i16x8.abs'),n>1,source)
      assert.ok(wat.includes('i16x8.sub_sat_u'),source)
      assert.ok(!wat.includes('swizzle'),source)
    }
    const actual = vector.render(width,height,0n)
    const expected = scalar.render(width,height,0n)
    assert.deepEqual(actual,expected,source)
    checked += width*height
  }
  console.log(`${checked} pixels matched across 15 signed index widths`)
}

async function columnFrames() {
  const head = 'fn main(x,y,t) = { let a=clamp(x,0,65535); let b=clamp(y,0,65535); '
  const offset = 'let n=(a*a+b)/512+clamp(t,-2147483648,2147483647); '
  const cases = [
    ['docs/web/ripples.kn',1,true,true],
    [head+'bxor(a*a+1,bxor(b,t)) }',1,false,false],
    [head+'bxor(bxor(a*a+1,b),bxor((a+1)*(a+1),bxor(b,t))) }',2,false,false],
    [head.replace('x,0,65535','x,0,95')+'bxor(bxor(a*a+1,b),bxor((a+1)*(a+1),bxor(b,t))) }',2,false,false],
    [head+'let s=a*a+1; bxor(bxor(a,y),bxor(b+s,bxor(b+s+1,bxor(t,b+(s+1))))) }',0,false,false],
    [head+'bxor(max(0,a-b),t) }',0,false,true],
    [head+'bxor(max(b-a,0),t) }',0,false,true],
    [head+'let s=a-b; bxor(s,bxor(max(0,s),t)) }',0,false,false],
    [head+'bxor(max(0,a-(b+1)),t) }',0,false,false],
    [head+'bxor(max(0,(a-1)-b),t) }',0,false,false],
    [head+offset+'bit(n,31) }',0,true,false],
    [head+offset+'bit(n,8388608) }',0,false,false],
    [head+offset+'bxor(bit(n,31),n) }',0,false,false],
  ]
  let pixels = 0
  for (const [source,columns,bias,saturate] of cases) {
    const file = program(source)
    const scalar = await build(file,['--batch'])
    const vector = await build(file,['--batch','--simd'])
    if (process.env.KERN_WABT) {
      const wat = run('wasm2wat',[dir+'/test.wasm'])
      const body = wat.slice(wat.lastIndexOf('(func (;'))
      const loads = source === 'docs/web/ripples.kn' ? 5 : columns
      assert.equal(body.match(/v128\.load\b/g)?.length ?? 0,loads,source)
      if (columns) {
        const end = vector.arity + 3
        assert.ok(body.split(/\s+/).join(' ').includes(
          `local.get ${end} i32.const ${32768/columns} i32.le_u`),source)
      }
      assert.equal(body.includes('i32x4.shl'),bias,source)
      assert.equal(body.includes('i16x8.sub_sat_u'),saturate,source)
    }
    const { memory, render } = vector.instance.exports
    memory.grow(columns ? 19 : 2)
    const words = new Uint32Array(memory.buffer)
    const poison = 0x71358bac
    const shapes = [[3,8],[4,7],[4,8],[5,8],[6,9],[7,10],[32,8],[9,65],[13,17]]
    if (columns) {
      const limit = 32768/columns
      if (columns===2) shapes.push([32771,8])
      shapes.push([2047,8],[2048,8],[2049,8],[4095,9],[4096,8],[4097,9],
                  [limit-1,8],[limit,8],[limit+1,9],[limit+3,8],[limit+4,8],[limit,words.length/limit])
    }
    for (const [width,height] of shapes) {
      for (const t of [-2147483648n,-1n,53n,2147483647n,1n<<32n]) {
        const args = vector.arity === 5 ? [t,347n,1023n] : [t]
        const end = width*height
        words.fill(poison)
        render(width,height,...args)
        assert.ok(words.subarray(end).every(v=>v===poison))
        assert.deepEqual(new Uint8ClampedArray(memory.buffer,0,end*4),
                         scalar.render(width,height,...args), `${source} ${width}x${height} ${t}`)
        pixels += end
      }
    }
    words.fill(poison)
    assert.throws(()=>render(1024,words.length/1024+1,...Array(vector.arity-2).fill(1n)),WebAssembly.RuntimeError)
    assert.ok(words.every(v=>v===poison))
  }
  console.log(`${pixels} pixels matched across column cache, mask and saturation boundaries`)
}

async function vectorBatches() {
  const args = [...target, '--batch', '--simd']
  let rows = 0
  const deep = Array.from({length:132}, (_,i) =>
    `let x${i}=bnot(${i ? 'x'+(i-1) : 'a'});`).join('\n')
  for (const source of [
    'bench/clamp.kn', 'bench/median.kn', 'bench/between.kn',
    'examples/mask.kn', 'examples/vote-bits.kn',
    'docs/web/ripples.kn',
    'fn main(x) = clamp(x,0,65535)/7',
    'fn main(x) = max(x,0)/4611686018427387904',
    'fn main(a,b,c) = median(a,b,c)',
    'fn main(a,b,c) = int(a != b || b > c)',
    'fn main(a,b,c) = int(!(a==c) && a>=b)',
    'fn main(a,b,c) = min(bxor(a,b),max(c,9223372036854775807))',
    'fn main(x) = { let n=clamp(x,-100,100); n*n+100-n }',
    'fn main(a) = -clamp(a,-9223372036854775807,9223372036854775807)',
    `fn main(a) = { ${deep} x131 }`,
  ]) {
    const file = program(source)
    run('./kern', ['check', file, ...args])
    const vector = await build(file, ['--batch','--simd'])
    for (const count of [0,1,2,3,4,31,8193]) {
      const input = BigInt64Array.from({length: count*vector.arity},
        (_,i) => i%5 ? edges[i%edges.length] : BigInt(i*13371))
      const values = vector.map(input)
      for (let i=0; i<count; i++) {
        const start = i*vector.arity
        assert.equal(values[i],vector.run(...input.subarray(start,start+vector.arity)), `${file} row ${i}`)
      }
      rows += count
    }
  }
  for (const source of ['fn main() = 0', 'fn main(x) = x/7',
                        'fn main(x) = if x>=0 {1} else {x}', 'examples/sum.kn']) {
    reject(source,'E08',args)
    const check = spawnSync('./kern', ['check', program(source), ...args], {encoding:'utf8'})
    assert.equal(check.status,1)
    assert.match(check.stderr,/E08/)
  }
  reject('fn main(x) = x', 'E08', [...target, '--simd'])
  console.log(`${rows} SIMD rows matched scalar output`)
}

// Every byte pair, including the boundary between 127 and 128. A
// comparison feeds both a numeric result and a conditional choice.
// Inject one bit into each input byte. Vary the field that can pass
// that bit to expose both wrong lane indices and crossed columns.
function bytePermutation() {
  const fields = ['x','y','z']
  const source = fields.map((x,i)=>'fn field'+i+'(x,y,z) = bxor('+x+',bit('+
      fields[(i+1)%3]+','+fields[(i+2)%3]+'))')
  // A balanced expression reaches multi-byte local indices without
  // exceeding the front end's nesting limit. Each input occurs 44 times.
  function tree(start,count) {
    if (count===1) return fields[start%3]
    const left = count>>>1
    return 'bxor('+tree(start,left)+','+tree(start+left,count-left)+')'
  }
  source.push('fn chain(x,y,z) = bxor(x,'+tree(0,132)+')')
  const methods = ['field0','field1','field2','chain']
  const flags = ['--no-solver','--batch','--simd',...exportsFor(...methods.map(k=>k+':u8'))]
  const bytes = compile(program(source.join('\n')),flags)
  const api = new WebAssembly.Instance(new WebAssembly.Module(bytes)).exports
  if (process.env.KERN_WABT) {
    const wat = run('wasm2wat',[dir+'/test.wasm'])
    assert.equal((wat.match(/i8x16[.]swizzle/g)??[]).length,3*methods.length)
    assert.match(wat,/local[.]get 1[3-9][0-9]\s+i8x16[.]swizzle/)
  }
  const input = new Uint8Array(api.memory.buffer,0,3*35)
  for (const [index,name] of methods.entries()) {
    const column = index%3
    for (let i=0;i<input.length;i++) {
      for (let mask=1;mask<=128;mask*=2) {
        input.fill(0)
        input[i] = mask
        const expected = input.slice()
        expected.fill(0,0,35)
        if (i%3===column) expected[Math.floor(i/3)] = mask
        api['map.'+name](35)
        assert.deepEqual(input,expected)
      }
    }
  }
  console.log('All input bits reached the correct byte fields across groups and tails')
}

async function bytePredicates() {
  const ops = {eq:'==', ne:'!=', lt:'<', gt:'>', le:'<=', ge:'>='}
  const names = [], source = []
  function add(name,params,expr) {
    source.push('fn '+name+'('+params+') = '+expr)
    names.push(name+':u8')
  }
  for (const [name,op] of Object.entries(ops)) {
    add('test'+name,'x,y','if x'+op+'y { 1 } else { 0 }')
    add('pick'+name,'x,y','if x'+op+'y { 179 } else { 62 }')
  }
  add('iszero','x','if x==0 { 1 } else { 0 }')
  add('range','x,y,z','if x<=y && y<=z { 1 } else { 0 }')
  add('either','x,y,z','if x<y || y>z { 1 } else { 0 }')
  add('diff','x,y','if clamp(x,0,255)-clamp(y,0,255)<0 { 1 } else { 0 }')
  add('larger','x,y','if x>y { 256 } else { 0 }')
  const file = program(source.join('\n'))
  const flags = ['--batch',...exportsFor(...names)]
  const scalar = await loadKernLibrary(compile(file,flags))
  const simd = await loadKernLibrary(compile(file,[...flags,'--simd']))
  if (process.env.KERN_WABT) {
    const wat = run('wasm2wat',[dir+'/test.wasm'])
    const bodies = wat.split('\n  (func (;')
    const body = name=>bodies[1+Number(wat.match(new RegExp('export "map[.]'+name+'" [(]func (\\d+)'))[1])]
    assert.equal((body('range').match(/i8x16[.]le_u/g)??[]).length,2)
    assert.match(body('either'),/v128.or/)
    assert.doesNotMatch(body('diff'),/i8x16[.]lt_u/)
    assert.doesNotMatch(body('larger'),/v128/)
    for (const name of Object.keys(ops)) assert.match(body('test'+name),/v128.store align=1/)
  }
  for (const decl of names.slice(0,-1)) {
    const key = decl.split(':')[0]
    const n = scalar.instance.exports[key].length
    const input = new Uint8Array(n*65539)
    for (let i=0;i<65539;i++) {
      input[n*i] = i>>>8
      if (n>=2) input[n*i+1] = i
      if (n===3) input[n*i+2] = 127*i+(i>>>9)
    }
    const expected = scalar.bindMapU8(key,n).map(input)
    assert.deepEqual(simd.bindMapU8(key,n).map(input),expected,key)
  }
  const batch = simd.bindMapU8('larger',2).prepareMap(32)
  batch.input.fill(1)
  batch.input[34]=2
  assert.throws(()=>batch.run(),WebAssembly.RuntimeError)
  assert.ok(batch.input.subarray(0,17).every(x=>x===0))
  assert.equal(batch.input[17],1)
  console.log('Byte comparisons, conditional masks, full pair domain and checked tails passed')
}

async function byteMaps() {
  const trap = WebAssembly.RuntimeError
  const fields = Array.from({length:32},(_,i)=>'x'+i)
  const file = program([readFileSync('docs/web/filters.kn','utf8'),
    'fn last('+fields+') = '+fields.reduce((a,b)=>'bxor('+a+','+b+')'),
    'fn inc(x) = clamp(x,0,1000)+1', 'fn down(x) = max(x,0)-1', 'fn wide(x) = clamp(x,0,255)+4294967296',
    'fn internal(x) = inc(x)-1', 'fn fixed() = 253', 'fn signed(x) = max(x,-100)-1',
    'fn bound(x) = min(255,min(255,x)+1)', 'fn mix(x,y) = (clamp(x,0,255)+clamp(y,0,255))/2',
    'fn high(x,y,z) = bit(bor(x,y),z)',
    'fn edge(x,y,z) = (clamp(x,0,255)+2*clamp(y,0,255)+254*clamp(z,0,255))/256',
    'fn varied(x,y,z) = (5*clamp(z,0,255)+3*clamp(y,0,255)+4+8*clamp(x,0,255))/16',
    'fn wider(x,y,z) = (4*clamp(x,0,255)+254*clamp(y,0,255)+254*clamp(z,0,255)+256)/512',
    'fn overflow(x,y,z) = (clamp(x,0,255)+2*clamp(y,0,255)+254*clamp(z,0,255)+1)/256',
  ].join('\n'))
  const arities = {clip:1,lower:2,middle:3,ascending:3,choose:3,intensity:3,
                   last:32,bound:1,mix:2,high:3,edge:3,varied:3,wider:3}
  const bytes = [...Object.keys(arities),'fixed','inc','down','wide','internal','overflow']
  const flags = ['--batch',...exportsFor(...bytes.map(n=>n+':u8'),'signed:i32','median64')]
  const scalar = await loadKernLibrary(compile(file,flags))
  const simd = await loadKernLibrary(compile(file,[...flags,'--simd']))
  if (process.env.KERN_WABT) {
    const wat = run('wasm2wat',[dir+'/test.wasm'])
    const bodies = wat.split('\n  (func (;')
    function body(name) {
      const index = wat.match(new RegExp('export "map[.]'+name+'" [(]func (\\d+)'))[1]
      return bodies[Number(index)+1].split('\n  (memory')[0]
    }
    assert.match(body('lower'),/i8x16.min_u/)
    assert.match(body('middle'),/i8x16.max_u/)
    assert.match(body('choose'),/v128.xor/)
    for (const name of ['intensity','edge','varied']) {
      const fn = body(name)
      assert.equal(fn.match(/i32x4\.dot_i16x8_s/g)?.length,8,name)
      assert.equal(fn.match(/i8x16\.swizzle/g)?.length,8,name)
      assert.equal(fn.match(/i16x8\.narrow_i32x4_u/g)?.length,2,name)
      assert.match(fn,/v128\.load offset=32 align=1/)
      assert.match(fn,/i8x16\.narrow_i16x8_u/)
    }
    assert.equal(body('wider').match(/i32x4\.dot_i16x8_s/g)?.length,2)
    assert.doesNotMatch(body('overflow'),/v128/)
    assert.match(body('last'),/v128.store32_lane/)
    for (const name of ['inc','down','wide']) assert.doesNotMatch(body(name),/v128/)
  }
  for (const lib of [scalar,simd]) {
    const api = lib.instance.exports
    const clip = lib.bindU8('clip',1)
    assert.equal(lib.bindI32('signed',1)(-4),-5)
    assert.equal(lib.bind('median64',3)(12,11,13),12n)
    assert.throws(()=>lib.bindI32('clip',1),TypeError)
    assert.throws(()=>lib.bindMapU8('signed',1),TypeError)
    for (const x of [-1,256,2**32,NaN,Infinity,4.5,2n]) assert.throws(()=>clip(x),RangeError)
    for (const x of [-1,256,2**31]) {
      assert.throws(()=>api.clip(x),trap)
      assert.throws(()=>api.middle(0,x,1),trap)
      assert.throws(()=>api.last(...Array(31).fill(0),x),trap)
    }
    assert.throws(()=>api.wide(0),trap)
    assert.throws(()=>api.down(0),trap)
    assert.throws(()=>api.inc(255),trap)
    assert.equal(api.internal(255),255)
    assert.deepEqual(lib.bindMapU8('fixed',0).map(new Uint8Array(),3),Uint8Array.of(253,253,253))
    const map = lib.bindMapU8('lower',2)
    for (const Type of [Int32Array,Int8Array,Uint8ClampedArray]) assert.throws(()=>map.map(new Type(2)),TypeError)
    assert.throws(()=>map.map(new Uint8Array(3)),TypeError)
    const overlap = Uint8Array.of(25,100,8,7)
    map.mapInto(overlap,overlap.subarray(2))
    assert.deepEqual(overlap,Uint8Array.of(25,100,25,7))
    const out = Uint8Array.of(5,6,7,8)
    assert.throws(()=>lib.bindMapU8('inc',1).mapInto(Uint8Array.of(1,2,255,4),out),trap)
    assert.deepEqual(out,Uint8Array.of(5,6,7,8))
    assert.deepEqual(new Uint8Array(api.memory.buffer,0,4),Uint8Array.of(2,3,255,4))
    api.memory.grow(2)
    const all = new Uint8Array(api.memory.buffer)
    let state = 12345
    all.fill(255,0,48)
    api['map.edge'](16)
    assert.deepEqual(all.slice(0,16),new Uint8Array(16).fill(255))
    all.fill(255,0,48)
    assert.throws(()=>api['map.overflow'](16),trap)
    assert.deepEqual(all.slice(0,48),new Uint8Array(48).fill(255))
    const inputs = all.map(()=>((state=(Math.imul(state,1664525)+1013904223)>>>0)>>>24))
    for (const [name,n] of Object.entries(arities)) {
      const run = api['map.'+name], limit = all.length/n
      assert.ok(Number.isInteger(limit))
      for (const rows of [0,1,3,4,5,15,16,17,31,32,33,limit]) {
        all.set(inputs)
        const expected = inputs.slice()
        for (let i=0;i<rows;i++) expected[i]=scalar.instance.exports[name](...inputs.subarray(i*n,i*n+n))
        run(rows)
        assert.equal(Buffer.compare(all,expected),0,name+' rows '+rows)
      }
      all.set(inputs)
      for (const count of [limit+1,-1]) assert.throws(()=>run(count),trap)
      assert.equal(Buffer.compare(all,inputs),0,name)
    }
  }
  const job = await createKernLibraryWorker(simd.module)
  try {
    const map = job.bindMapU8('choose',3)
    const source = Uint8Array.from({length:3*200003},(_,i)=>i*167+(i>>>10))
    const ref = simd.bindMapU8('choose',3).map(source)
    await assert.rejects(job.bindU8('inc',1)(256),RangeError)
    await assert.rejects(map.mapTransferred(source.subarray(3)),TypeError)
    assert.deepEqual(await map.map(source),ref)
    assert.deepEqual(await map.mapTransferred(source),ref)
    assert.equal(source.byteLength,0)
  } finally { job.close() }

  const task = program('task { var v; proc add(x) { v=v+x; return v; } proc get() { return v; } '+
    'proc more(x) { return add(x)+256; } proc main() { return 0; } }')
  const args = ['--io',...exportsFor('add:u8','more','get:i32')]
  const stateful = await loadKernLibrary(compile(task,args))
  assert.equal(stateful.bind('more',1)(300),556n)
  assert.equal(stateful.bindI32('get',0)(),300)
  for (const x of [256,-1,10]) {
    const app = await loadKernLibrary(stateful.module)
    assert.throws(()=>app.bindU8('add',1)(256),RangeError)
    assert.equal(app.bindU8('add',1)(250),250)
    assert.throws(()=>app.instance.exports.add(x),trap)
    assert.throws(app.bindI32('get',0),trap)
  }
  if (supportsKernTaskBatches()) {
    const app = await loadKernLibrary(compile(task,[...args,'--batch']))
    const part = app.bindMapU8('add',1).prepareMap(4)
    part.input.set([2,3,251,7])
    assert.throws(()=>part.run(),trap)
    assert.deepEqual(part.input,Uint8Array.of(2,5,251,7))
    assert.throws(()=>app.instance.exports['map.add'](0),trap)
    assert.throws(app.bindI32('get',0),trap)
  }
  rejectExport('fn narrow(x:u8) = x','E24',[...target,...exportsFor('narrow:u8')])
  rejectExport('fn same(x) = x','E08',[...target,...exportsFor('same:u8','same:i32')])
  rejectExport('fn same(x) = x','E08',[...target,...exportsFor('same:u80')])
  console.log('Checked byte exports, packed lanes, worker transfers and task faults passed')
}

try {
  await separateBatches()
  bytePermutation()
  await bytePredicates()
  await byteMaps()
  privateRanges()
  signedGuards()
  scaledOffsets()
  leafEntries()
  privateTotals()
  await taskLibraries()
  await namedBatches()
  await carriedScalars()
  await groupedBatches()
  guardedBatches()
  windowBatches()
  await libraries()
  await vectorBatches()
  await vectorFrames()
  await columnFrames()
  await quotientFrames()
  await relaxedChoices()
  await pairedFrames()
  await distanceFrames()
  await constantSpans()
  await repeatedRows()
  await language()
  await boundaries()
  await preparedBatches()
  await scheduledValues()
  await constantQuotients()
  await signedArithmetic()
  await generated()
  await integration()
} finally {
  rmSync(dir, { recursive: true, force: true })
}
