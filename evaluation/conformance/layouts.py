"""Integer object representation at the public Linux byte-stream boundary."""
import struct

from . import Execution, IO, TRAP, Witness, literal, paired, runtime, task


def records(seed):
    # Independent little-endian packer. Prefix and tail are bytes. Each
    # integer is naturally aligned, including in the second array slot.
    for width, kind, code in [(1, "u8", "B"), (1, "i8", "b"), (2, "u16", "H"),
                              (2, "i16", "h"), (4, "u32", "I"), (4, "i32", "i"),
                              (8, "u64", "Q"), (8, "i64", "q")]:
        signed = kind.startswith("i")
        raw, = literal(seed, kind, 1)
        hi = (1 << (width*8-int(signed))) - 1
        a = -(hi+1) if signed else hi
        b = raw & hi
        packer = struct.Struct(f"<B{width-1}x{code}B{width-1}x")
        data = packer.pack(7, a, 9) + packer.pack(2, b, 4)
        prefix = f"layout Row {{a:u8,v:{kind},b:u8}}\n"
        rhs = str(b) + ("u" if kind == "u64" else "")
        source = prefix + task(
            "let n=read(0,r,0,len(r)*Row.size); if n!=2*Row.size {return 1;} "
            "number(1,r[0].v); byte(1,10); number(1,r[1].v); byte(1,10); "
            f"borrow var m=r {{m[0].v={rhs};}} write(1,r,0,n); return 0;", "buf r:Row[2];")
        expected = packer.pack(7, b, 9) + data[packer.size:]
        answer = Execution(stdin=data.decode("latin1"), stdout=f"{a}\n{b}\n"+expected.decode("latin1"))
        wrong = "0" if kind == "u64" else "0u"
        yield paired("interchange/"+kind, source, [answer], source.replace(".v="+rhs, ".v="+wrong), "E12", IO)
        if width < 8:
            lo = -(hi+1) if signed else 0
            for name, good, bad in [("low", lo, lo-1), ("high", hi, hi+1)]:
                def store(v):
                    return prefix + task(f"r[0].v={v}; number(1,r[0].v); return 0;", "buf r:Row[1];")
                yield runtime(f"narrow/{kind}/{name}", store(good), Execution(stdout=str(good)), store(bad))

    outer = "layout Part {x:i16,read:u8}\nlayout P {a:u8,inner:Part,z:u64}\n"
    decl = "buf r:P[2];"
    cases = [
        ("nested", "number(1,P.offset(inner.read));", "4", "inner.read", "inner.unknown", "E27"),
        ("align", "number(1,P.align);", "8", "P.align", "P.packed", "E27"),
        ("stride", "number(1,P.size);", "16", "x:i16", "x:Part", "E26"),
        ("order", "number(1,P.offset(z));", "8", "z:u64", "z:Pointer", "E26"),
        ("borrow", "borrow m=r {number(1,m[0].inner.x);}", "0",
         "number(1,m[0].inner.x);", "m[0].inner.x=1;", "E97"),
        ("read", "borrow m=r {write(1,m,0,1);}", "\0",
         "write(1,m,0,1);", "let n=read(0,m,0,1);number(1,n);", "E97"),
        ("field", "number(1,r[1].inner.read);", "0", ".inner.read", ".inner", "E28"),
        ("byte-view", "number(1,len(r));", "2", "len(r)", "load64(r,0)", "E74"),
        ("extent", "number(1,len(r)*P.size);", "32", "P[2]", "P[33554432]", "E75"),
        ("unique", "number(1,P.offset(inner));", "2", "z:u64", "a:u64", "E15"),
    ]
    for name, stmt, out, old, new, code in cases:
        source = outer + task(stmt+"return 0;", decl if name not in ("nested", "align", "stride", "order", "unique") else "")
        yield paired(name, source, [Execution(stdout=out)], source.replace(old, new), code, IO)
    for name, stmt, result, old, new in [
        ("index", "number(1,r[0].a);", "0", "r[0]", "r[-1]"),
        ("index-store", "r[1].a=42; number(1,r[1].a);", "42", "r[1].a=", "r[2].a="),
        ("stream", "write(1,r,31,1);", "\0", "31,1", "31,2"),
        ("rhs", "r[1].inner.x=value();", ".", "r[1]", "r[2]"),
    ]:
        helper = "proc value(){byte(1,46);return 1;}" if name == "rhs" else ""
        source = outer + task(stmt+"return 0;", decl+helper)
        if name == "rhs":
            source = source.replace("return 0;", "return r[0].inner.x;")
            # The value's visible effect must precede a failed store.
            yield (name, Witness(source, IO, (Execution(stdout=result),)),
                   Witness(source.replace(old, new), IO, (Execution(status=2, stdout=".", stderr=TRAP),)))
        else:
            yield runtime(name, source, Execution(stdout=result), source.replace(old, new))


FAMILIES = {"foreign_layout": records}
