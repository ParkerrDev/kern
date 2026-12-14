"""Static specialization. Settings are bounded integer data, never source fragments."""

if __package__:
    from . import data as kn
    from .encoding import ARITY
else:
    import data as kn
    from encoding import ARITY


def packed_arity():
    source = kn.vector("operands", ARITY)
    result = kn.materialize(source, """
    var i=0;
    var packed=0;
    while i<len(operands) {
      let n=operands[i];
      if n<0 || n>3 { fail("invalid operand count"); }
      packed=packed+shl(n,2*i);
      i=i+1;
    }
    number(1,packed); byte(1,10);
    """)
    packed, = result[0]
    kn.require(tuple((packed >> (2*i)) & 3 for i in range(16)) == ARITY, "bad opcode packing")
    return packed


def change(source, old, new):
    kn.require(source.count(old) == 1, "engine specialization site changed")
    return source.replace(old, new)


def specialize(source, bits):
    kn.require(0 <= bits <= 15, "invalid engine flags")
    if bits & 1:
        start = source.index("  proc arity(")
        end = source.index("  proc normalized(", start)
        source = change(source, source[start:end], f"""  proc arity(op) {{
    if op<0 || op>=16 {{ return 2; }}
    return bit(shr({packed_arity()},op*2),3);
  }}

""")
    if bits & 2:
        source = change(source, "words offset[8];", "words offset[8];\n  words bases[8];")
        source = change(source, "width=field(1,8);\n    rows=field(1,4096);", """width=field(1,8);
    rows=field(1,4096);
    var k=0;
    while k<8 { bases[k]=(k%width)*rows; k=k+1; }""")
        source = change(source, "offset[i]=(i%width)*rows;", "offset[i]=bases[i];")
    if bits & 4:
        # Every opcode is mutually exclusive. Skip remaining tests after the loop.
        start = source.index("    if op==1 {", source.index("  proc execute("))
        end = source.index("    return 0;\n  }", start)
        body = source[start:end]
        kn.require(body.count("\n    if op==") == 11, "opcode dispatch changed")
        source = change(source, body, body.replace("}\n    if op==", "  return 0; }\n    if op=="))
    if bits & 8:
        # Specialize for absolute loss and reject any other packet at the boundary.
        start = source.index("      if metric==1")
        end = source.index("      total=total+delta;", start)
        source = change(source, source[start:end], "")
        source = change(source, "  var metric;\n", "")
        source = change(source, "    metric=field(0,3);", "    field(0,0);")
        start = source.index("# The driver may replace")
        source = source[:start]+source[source.index("task {", start):]
    return source


def schedule(source, policy):
    # Numbers are denominators for the existing sampling probabilities.
    parent, immigrant, cross, multi, warm = policy
    kn.require(all(type(v) is int and 2 <= v <= 64 for v in policy[:4]), "invalid policy")
    kn.require(warm in (0, 1, 2), "invalid warmup")
    if warm:
        source = change(source, "  proc breed() {", """  proc breed() {
    if mode==0 && attempts<=16*width*width {
      let index=attempts-1;
      let op=index%16;
      let a=(index/16)%width;
      let b=(index/16)/width;
      code[0]=normalized(op*4096+64*a+8*b);
      if op==1 { code[0]=4352+a-b; }
      lengthNow=1;
      fresh=fresh+1;
      return 0;
    }""")
    if warm==2:
        source = change(source, "let reg=1+draw(7);", """let reg=1+draw(7);
    if lengthNow<limit && draw(2)==0 {
      let x=draw(width);
      var op=2+draw(6);
      if draw(3)==0 { op=8+draw(8); }
      code[lengthNow]=normalized(op*4096+8*x);
      lengthNow=lengthNow+1;
      return 0;
    }""")
    for old, new in (
        ("let choice=draw(4);", f"let choice=draw({parent});"),
        ("attempts%8==1", f"attempts%{immigrant}==1"),
        ("draw(4)==0 { return crossover", f"draw({cross})==0 {{ return crossover"),
        ("draw(6)==0 { mutate();", f"draw({multi})==0 {{ mutate();"),
    ):
        source = change(source, old, new)
    return source


def apply(source, path):
    data = kn.load(kn.read(path))
    kn.require(set(data) == {"policy"}, "expected list policy")
    values = data["policy"]
    kn.require(isinstance(values, tuple) and len(values) == 6, "expected six settings")
    return schedule(specialize(source.decode("ascii"), values[0]), values[1:]).encode("ascii")
