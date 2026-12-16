"""Matched fixed-width stream tasks. All inputs and outputs are little-endian uint32."""
from dataclasses import dataclass
import random
import struct
import subprocess

ROWS = 8192


@dataclass(frozen=True)
class Case:
    name: str
    width: int
    expr: str
    oracle: object
    bindings: tuple = ()


def middle(v):
    return sorted(v)[len(v) // 2]


def median(a, b, c):
    return middle((a, b, c))


CASES = (
    Case("minimum", 2, "min(a,b)", min),
    Case("maximum", 2, "max(a,b)", max),
    Case("median3", 3, "median(a,b,c)", middle),
    Case("ceiling", 3, "min(a,max(b,c))", lambda v: min(v[0], max(v[1:]))),
    Case("maximin", 4, "max(min(a,b),min(c,d))", lambda v: max(min(v[:2]), min(v[2:]))),
    Case("minimax", 4, "min(max(a,b),max(c,d))", lambda v: min(max(v[:2]), max(v[2:]))),
    Case("runner_up", 4, "max(min(x,y),max(min(a,b),min(c,d)))", lambda v: sorted(v)[-2],
         (("x", "max(a,b)"), ("y", "max(c,d)"))),
    Case("median5", 5, "median(e,max(min(a,b),min(c,d)),min(max(a,b),max(c,d)))", middle),
    Case("lower_consensus", 6, "min(median(a,b,c),median(d,e,f))",
         lambda v: min(middle(v[:3]), middle(v[3:]))),
    Case("median7", 7, "median(g,max(min(x,y),min(u,v)),min(max(x,y),max(u,v)))", middle,
         (("x", "max(min(min(a,b),c),min(min(d,e),f))"), ("y", "min(max(max(a,b),c),max(max(d,e),f))"),
          ("u", "median(a,b,c)"), ("v", "median(d,e,f)"))),
    Case("peak_floor", 8, "max(max(min(a,b),min(c,d)),max(min(e,f),min(g,h)))",
         lambda v: max(min(v[i:i+2]) for i in range(0, 8, 2))),
    Case("interval", 8, "min(max(a,min(b,c)),max(median(d,e,f),min(g,h)))",
         lambda v: min(max(v[0], min(v[1:3])), max(middle(v[3:6]), min(v[6:])))),
)


def inputs(case, blocks, seed):
    rng = random.Random(seed)
    edges = (0, 1, 0x7fffffff, 0x80000000, 0xfffffffe, 0xffffffff)
    data, answer = bytearray(), bytearray()
    for i in range(ROWS * blocks):
        row = tuple(rng.choice(edges) for _ in range(case.width)) if i % 13 == 0 else tuple(
            rng.getrandbits(32) for _ in range(case.width))
        if i < 1 << case.width:
            row = tuple(0xffffffff if i >> k & 1 else 0 for k in range(case.width))
        data.extend(struct.pack(f"<{case.width}I", *row))
        answer.extend(struct.pack("<I", case.oracle(row)))
    return bytes(data), bytes(answer)


def metal(case, rows=ROWS):
    names = ",".join("abcdefgh"[:case.width])
    body = "".join(f"  let {k} = {v};\n" for k, v in case.bindings)
    expr = "{\n" + body + "  " + case.expr + "\n}" if body else case.expr
    args = ["load32(input,p)"] + [f"load32(input,p+{4*i})" for i in range(1, case.width)]
    return f"""fn select({names}) = {expr}

task {{
  buf input[{4*case.width*rows}];
  buf output[{4*rows}];

  proc main() {{
    while true {{
      var used = 0;
      while used < len(input) {{
        let n = read(0,input,used,len(input)-used);
        if n == 0 {{
          if used == 0 {{ return 0; }}
          return 1;
        }}
        used = used+n;
      }}
      var i = 0;
      while i < {rows} {{
        let p = {4*case.width}*i;
        let value = select({', '.join(args)});
        store32(output,4*i,value);
        i = i+1;
      }}
      write(1,output,0,len(output));
    }}
    return 0;
  }}
}}
"""


def c_source(case):
    names = "abcdefgh"[:case.width]
    args = ", ".join(f"uint32_t {name}" for name in names)
    body = "".join(f"uint32_t {k}={v};" for k, v in case.bindings)
    helpers = ""
    for name, op in (("min", "<"), ("max", ">")):
        if name in case.expr + body or "median" in case.expr + body:
            helpers += f"static uint32_t {name}(uint32_t a,uint32_t b){{return a{op}b?a:b;}}\n"
    if "median" in case.expr + body:
        helpers += "static uint32_t median(uint32_t a,uint32_t b,uint32_t c){return max(min(a,b),min(max(a,b),c));}\n"
    loads = ",".join(f"le32toh(input[i][{i}])" for i in range(case.width))
    return f"""#include <endian.h>
#include <stdint.h>
#include <unistd.h>
{helpers}
static uint32_t choose({args}){{{body}return {case.expr};}}
static uint32_t input[{ROWS}][{case.width}], output[{ROWS}];
int main(void){{
 for(;;){{
 size_t used=0;
 while(used<sizeof input){{
 ssize_t n=read(0,(char*)input+used,sizeof input-used);
 if(n<=0)return n<0||used!=0;
 used+=n;
 }}
 for(size_t i=0;i<{ROWS};i++) output[i]=htole32(choose({loads}));
 for(size_t sent=0;sent<sizeof output;){{
 ssize_t n=write(1,(char*)output+sent,sizeof output-sent);
 if(n<=0)return 1;
 sent+=n;
 }}
 }}
}}
"""


def go_source(case):
    names = ",".join("abcdefgh"[:case.width])
    body = "".join(f"{k}:={v}\n" for k, v in case.bindings)
    helper = ""
    if "median" in body + case.expr:
        helper = "func median(a,b,c uint32) uint32 {return max(min(a,b),min(max(a,b),c))}"
    loads = ",".join(f"binary.LittleEndian.Uint32(input[p+{4*i}:])" for i in range(case.width))
    return f"""package main
import ("encoding/binary"; "io"; "os")
{helper}
func choose({names} uint32) uint32 {{
{body}return {case.expr}
}}
var input [{4*ROWS*case.width}]byte
var output [{4*ROWS}]byte
func main(){{
 for {{
 _,err:=io.ReadFull(os.Stdin,input[:])
 if err==io.EOF {{return}}
 if err!=nil {{os.Exit(1)}}
 for i:=0;i<{ROWS};i++ {{
 p:={4*case.width}*i
 binary.LittleEndian.PutUint32(output[4*i:],choose({loads}))
 }}
 if _,err:=os.Stdout.Write(output[:]);err!=nil {{os.Exit(1)}}
 }}
}}
"""


def write_sources(case, folder):
    folder.mkdir(exist_ok=True, parents=True)
    for ext, text, formatter in (("metl", metal(case), None), ("c", c_source(case), "clang-format"),
                                 ("go", go_source(case), "gofmt")):
        if formatter:
            text = subprocess.check_output([formatter], input=text, text=True, timeout=10)
        (folder / ("program." + ext)).write_text(text)
