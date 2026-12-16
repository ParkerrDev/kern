"""Exercise the optional object backend against the reference stream machine."""
from pathlib import Path
import ctypes as c
import platform
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TARGET = platform.machine()
AOT = ROOT/'native/aot'


def run(*cmd):
    subprocess.run(cmd, cwd=ROOT, check=True)


def link(folder):
    source = folder/'case.mlang'
    module = folder/'module.ksm'
    run('./metallang-cross','build',source,'--stream','--io','--target',TARGET,'--no-solver','-o',module)
    data = module.read_bytes()
    _, _, size, entry = struct.unpack_from('<4I',data)
    run('cc','-fPIC','-shared',f'-DKERN_STORAGE={size}',f'-DKERN_BYTES={len(data)}',
        f'-DKERN_ENTRY={entry}',f'-Wa,-I{folder},-Isrc','native/stream/bridge.S','-o',folder/'ref.so')
    run(sys.executable,'-B',AOT/'build.py',source,'--target',TARGET,'-o',folder/'base.o')
    options = []
    if TARGET == 'x86_64':
        run(sys.executable,'-B',AOT/'build.py',source,'--target','x86_64-avx2','-o',folder/'wide.o')
        options = ['-DMETALLANG_AVX2',folder/'wide.o']
    # Link a visible test shim. Shipped task symbols are hidden.
    (folder/'test.c').write_text("""
extern const unsigned metallang_storage;
extern int metallang_stream(void *);
unsigned size(void) { return metallang_storage; }
int invoke(void *p) { return metallang_stream(p); }
""")
    run('cc','-O3','-fPIC','-shared',AOT/'guard.c',folder/'base.o',*options,
        folder/'test.c','-lm','-o',folder/'fast.so')
    lib = c.CDLL(str(folder/'fast.so'))
    return ((c.CDLL(str(folder/'ref.so')).kern_stream,size), (lib.invoke,lib.size()))


def execute(engine, cases):
    fn, size = engine
    memory = (c.c_uint64*((size+7)//8))()
    for op, value, capacity in cases:
        input_bytes = c.create_string_buffer(struct.pack('<II',op,value))
        output = c.create_string_buffer(512)
        memory[4:10] = c.addressof(input_bytes),8,0,c.addressof(output),capacity,0
        status = fn(memory)
        yield status, memory[6], output.raw[:memory[9]]


PROGRAM = """task {
  buf input[8]; buf out[512]; words a:f32[128]; var calls;
  proc nextval() { calls=calls+1; return calls; }
  proc pair(a1,a2) { return a1*10+a2; }
  proc main() {
    if read(0,input,0,8)!=8 { return 2; }
    let op=load32(input,0);
    let n=load32(input,4);
    if op==1 { store32(out,0,pair(nextval(),nextval())); }
    if op==2 { store32(out,0,i64(sqrt(f32(n)))); }
    if op==3 { store32(out,n,n); }
    if op==4 { store32(out,0,shl(n,62)); }
    if op==5 { store32(out,0,n*9223372036854775807); }
    if op==6 { store32(out,0,i64(to_bits(-from_bits32(u64(n))))); }
    if op==7 { store32(out,0,n/(n-3)); }
    if op==8 && n>0 && nextval()>0 { store32(out,1,calls); }
    if op==9 {
      var i=0;
      if n>128 { return 2; }
      // @vectorize
      while i<n { a[i]=sqrt(f32(i)+0.125f32); i=i+1; }
      i=0;
      while i<n { store32(out,4*i,i64(to_bits(a[i]))); i=i+1; }
    }
    write(1,out,0,512);
    return 0;
  }
}"""


def main():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder/'case.mlang').write_text(PROGRAM)
        reference, fast = link(folder)
        cases = [(1,0,512),(1,0,512),(8,0,512),(8,1,512),(2,4,512)]
        cases += [(6,v,512) for v in (0,1,0x80000000,0xff800000,0x7fa12345)]
        cases += [(9,n,512) for n in (0,1,3,4,7,8,9,127,128)]
        expected = list(execute(reference,cases))
        assert all(status==0 for status,_,_ in expected)
        assert list(execute(fast,cases)) == expected
        for bad in [(2,2,512),(3,509,512),(4,4,512),(5,2,512),(7,3,512),(9,8,511)]:
            for engine in (reference,fast):
                assert next(execute(engine,[bad]))[0] == 2, bad
        print(f'{len(cases)} stateful stream comparisons and 6 fault controls passed')


if __name__ == '__main__':
    main()
