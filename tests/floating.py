"""Differential scalar tests with rational references and raw bits on both targets."""
from itertools import product
import json
from pathlib import Path
import random
import struct
import subprocess
import tempfile

from evaluation.numeric.oracle import Binary
from unsigned import build, fail, require, ROOT

OPS = ("==","!=","<",">","<=",">=")


def source(width):
    other = 96-width
    comparisons = "\n".join(f"if x{op}y {{ flags=flags+{1<<i}; }}" for i,op in enumerate(OPS))
    expressions = ["x+y","x-y","x*y","x/y","-x","sqrt(x)",f"f{other}(x)",
                   f"f{width}(a)",f"f{width}(i64(shr(a,1)))", "x", "x*y+x"]
    writes = "\n".join(f"store64(result,{8*i},to_bits({expr}));" for i,expr in enumerate(expressions))
    return f"""task {{
      buf pairdata[16]; buf result[96];
      words values:f{width}[2]; var saved:f{width};
      proc classify(x:f{width},y:f{width}) {{
        var flags=0;
        {comparisons}
        if isfinite(x) {{ flags=flags+64; }}
        if isnan(x) {{ flags=flags+128; }}
        return flags;
      }}
      proc select(x:f{width}):f{width} {{
        return match true {{false:-x,true:x}};
      }}
      proc main() {{
        var n=read(0,pairdata,0,16);
        while n>0 {{
          if n!=16 {{ return 1; }}
          let a=load64(pairdata,0);
          values[1]=from_bits{width}(a);
          saved=from_bits{width}(load64(pairdata,8));
          let x=select(values[1]); let y=saved;
          {writes}
          store64(result,88,u64(classify(x,y)));
          write(1,result,0,len(result));
          n=read(0,pairdata,0,16);
        }}
        return 0;
      }}
    }}"""


def root(b, x):
    # Compare the square of the midpoint with the exact radicand.
    # The square root of a positive finite input is normal.
    if x in (0,b.sign,b.inf):
        return x
    if x > b.inf:
        return b.nan
    target = b.finite(x)
    exponent = (target.numerator.bit_length()-target.denominator.bit_length())//2
    lo = (exponent+b.bias)*b.unit
    hi = lo+b.unit
    for _ in range(b.p):
        mid = (lo+hi)//2
        if b.finite(mid)**2 <= target:
            lo = mid
        else:
            hi = mid
    square = ((b.finite(lo)+b.finite(hi))/2)**2
    return hi if target>square or (target==square and lo%2) else lo


def convert(src, dst, x):
    mag = x % src.sign
    if mag > src.inf:
        return dst.nan
    if mag == src.inf:
        return dst.inf + (dst.sign if x & src.sign else 0)
    return dst.encode(src.finite(x), x == src.sign)


def oracle(b, other, a, c):
    nan = a % b.sign > b.inf
    flags = 64*(a % b.sign < b.inf) + 128*nan
    if nan or c % b.sign > b.inf:
        flags += 2
    else:
        x, y = (b.sign-i if i>=b.sign else i for i in (a,c))
        flags += sum(int(v)<<i for i,v in enumerate((x==y,x!=y,x<y,x>y,x<=y,x>=y)))
    mul = b.operation("mul",a,c)
    return (b.operation("add",a,c), b.operation("add",a,c^b.sign), mul,
            b.operation("div",a,c), b.nan if nan else a^b.sign, root(b,a), convert(b,other,a),
            b.encode(a), b.encode(a>>1), b.nan if nan else a, b.operation("add",mul,a), flags)


def examples(width):
    rng = random.Random(164192+width)
    b, other = Binary(width), Binary(96-width)
    edge = (0,1,b.unit-1,b.unit,b.unit+1,b.unit*b.bias-1,b.unit*b.bias,b.unit*b.bias+1,
            b.inf-1,b.inf,b.inf+1,b.nan,b.sign-1)
    patterns = [i+s for i in edge for s in (0,b.sign)]
    pairs = list(product(patterns,repeat=2))
    pairs.extend((rng.getrandbits(width),rng.getrandbits(width)) for _ in range(3072))
    # Exact ties and both neighbours at large unsigned integer inputs.
    for exp in range(b.p+1,width):
        for low in (0,1,2,3):
            mid = (1<<exp)+((2*low+1)<<(exp-b.p-1))
            pairs.extend((mid+i,1) for i in (-1,0,1))
    packets, replies = bytearray(), bytearray()
    for a,c in pairs:
        packets.extend(struct.pack("<QQ",a,c))
        replies.extend(struct.pack("<12Q",*oracle(b,other,a,c)))
    return packets, replies


def verify(work, arch, runner, width, records):
    command = [*runner,build(work,arch,source(width))]
    symbols = subprocess.check_output([ROOT/"kern-cross","symbols",work/"probe.kn","--io","--target",arch])
    types = {s["name"]:s["type"] for s in map(json.loads,symbols.splitlines())}
    require(all(types[k] == f"f{width}" for k in ("select","values","saved","x","y")),types)
    request, answer = records
    with tempfile.TemporaryFile() as data:
        data.write(request)
        data.seek(0)
        proc = subprocess.run(command,stdin=data,capture_output=True,timeout=30)
    require((proc.returncode,proc.stderr,len(proc.stdout))==(0,b"",len(answer)),(arch,width,proc.returncode,proc.stderr))
    if answer!=proc.stdout:
        i = next(i for i,(a,b) in enumerate(zip(answer,proc.stdout)) if a!=b)
        off = i//96*16
        raise AssertionError((arch,width,i//96,i//8%12,request[off:off+16].hex(),
                              answer[i//8*8:i//8*8+8].hex(),proc.stdout[i//8*8:i//8*8+8].hex()))
    print(arch,width,len(request)//16,"pairs, 12 results each")


def wide_casts(work, arch, runner):
    # f32 bit patterns do not exercise the upper half of a u64. Target
    # exact ties and neighbours across the entire integer input range.
    single, double = Binary(32), Binary(64)
    rng = random.Random(179311)
    words = {0, 1, (1<<64)-1, *(rng.getrandbits(64) for _ in range(1024))}
    for fmt in (single, double):
        for exponent in range(fmt.p+1, 64):
            step = 1 << (exponent-fmt.p)
            for fraction in (0, 1, 2, 3, fmt.unit-2, fmt.unit-1):
                mid = (1<<exponent) + fraction*step + step//2
                words.update(x for x in (mid-1, mid, mid+1) if x < 1<<64)
    source = """task {
      buf packet[8]; buf out[40];
      proc main() {
        var n=read(0,packet,0,8);
        while n!=0 {
          if n!=8 { return 1; }
          let u=load64(packet,0);
          let s=-1-i64(shr(u,1));
          store64(out,0,to_bits(f32(u)));
          store64(out,8,to_bits(f64(u)));
          store64(out,16,to_bits(f32(s)));
          store64(out,24,to_bits(f64(s)));
          store64(out,32,to_bits(f32(f64(u))));
          write(1,out,0,40);
          n=read(0,packet,0,8);
        }
        return 0;
      }
    }"""
    inputs = sorted(words)
    with tempfile.TemporaryFile() as data:
        data.write(b"".join(struct.pack("<Q", x) for x in inputs))
        data.seek(0)
        proc = subprocess.run([*runner,build(work,arch,source)],stdin=data,capture_output=True,timeout=30)
    require((proc.returncode,proc.stderr,len(proc.stdout))==(0,b"",len(words)*40), (arch,proc.stderr))
    differences = 0
    for u, actual in zip(inputs,struct.iter_unpack("<5Q",proc.stdout),strict=True):
        s = -1-(u>>1)
        direct = single.encode(u)
        twice = convert(double,single,double.encode(u))
        expected = (direct,double.encode(u),single.encode(s),double.encode(s),twice)
        require(actual==expected,(arch,u,s,actual,expected))
        differences += direct!=twice
    require(differences>0,"no double-rounding witness")
    print(arch,len(inputs),"integers, 5 conversions each,",differences,"double-rounding differences")


def limits(work,arch,runner):
    for expr in ("from_bits32(4294967296u)", "f64(1)/f64(2)", "f32(1)/f32(0)",
                 "f64(0)/f64(0)", "f32(9223372036854775808u)", "f64(9223372036854775808u)",
                 "-f64(9223372036854779904u)", "from_bits32(1u)", "from_bits64(1u)"):
        code = "task {proc main(){number(1,i64("+expr+"));return 0;}}"
        fail([*runner,build(work,arch,code)])
    for bad, diagnostic in (
        ("f32(0)+f64(0)","E12"), ("f64(0)==0","E12"), ("f32(3)%f32(2)","E91"),
        ("from_bits64(1)","E12"), ("to_bits(1u)","E12"), ("f32(true)","E92"),
        ("u64(f32(1))","E92"), ("sqrt(1)","E12"), ("isnan(false)","E12"),
        ("match true {true:f32(1),false:f64(2)}","E12"), ("shl(f32(1),0)","E10")):
        build(work,arch,"task {proc main(){let a="+bad+";return 0;}}",diagnostic)
    code = """task {proc main(){
      number(1,i64(f32(-9223372036854775808))); byte(1,10);
      number(1,i64(f64(-9223372036854775808))); byte(1,10);
      number(1,i64(-f32(0))); byte(1,10);
      number(1,i64(f64(9223372036854774784))); byte(1,10);
      return 0;
    }}"""
    result = subprocess.check_output([*runner,build(work,arch,code)])
    require(result==b"-9223372036854775808\n"*2+b"0\n9223372036854774784\n",result)


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        cases = {bits:examples(bits) for bits in (32,64)}
        for arch,runner in (("x86_64",[]),("aarch64",["qemu-aarch64-static"])):
            for width,records in cases.items():
                verify(Path(tmp),arch,runner,width,records)
            wide_casts(Path(tmp),arch,runner)
            limits(Path(tmp),arch,runner)
