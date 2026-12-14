"""Independent exact-integer evaluators. Division truncates toward zero."""
from . import Execution, IO, MAX, MIN, TRAP, Witness, literal, number, paired, runtime, task


def bounds(seed):
    for width in (1, 3, 7, 31, 256):
        values = literal(seed, "indices", width)
        pre = f"fn main(x)={{let a={values}; if "
        post = " {a[x]} else {0}}"
        for kind, ok, bad in [
            ("lower", "x>=0 && x<len(a)", "x>=-1 && x<len(a)"),
            ("upper", "x<len(a) && x>=0", "x<=len(a) && x>=0"),
        ]:
            runs = [number(values[x] if 0 <= x < width else 0, x) for x in (-1, 0, width-1, width)]
            yield paired(f"proof/{kind}/length-{width}", pre+ok+post, runs, pre+bad+post, "E20")
        for storage, index, invalid in [("buf", width-1, width), ("words", 0, -1)]:
            def program(at):
                return task(f"a[{at}]=23; number(1,a[{at}]); return 0;", f"{storage} a[{width}];")
            yield runtime(f"store/{storage}/length-{width}", program(index), Execution(stdout="23"), program(invalid))
    yield from call_bounds(seed)


def call_bounds(seed):
    """Each RHS emits a byte before the store can check its destination."""
    for width in (2, 3, 31, 4095, 4096, 65537):
        for kind in ("buf", "words"):
            value = abs(literal(seed, f"call-store/{kind}/{width}", 1)[0]) % 200
            declarations = f"""{kind} large[{width+1}]; {kind} small[{width}];
              proc stamp(v){{ byte(1,46); return v; }}
              proc copy(index){{
                let i=index; var j=0; var total=0;
                while j<2 {{
                  large[i]=stamp({value}+j);
                  small[i]=stamp(large[i]+1);
                  total=total+small[i];
                  j=j+1;
                }}
                return total;
              }}"""

            def witness(index):
                source = task(f"number(1,copy({index})); return 0;", declarations)
                output = ""
                total = 0
                for offset in range(2):
                    for capacity, stored in ((width+1, value+offset), (width, value+offset+1)):
                        output += "."
                        if not 0 <= index < capacity:
                            trap = Execution(stdout=output, status=2, stderr=TRAP)
                            return Witness(source, IO, (trap,))
                    total += stored
                return Witness(source, IO, (Execution(stdout=output+str(total)),))

            for side, index, bad in (("lower", 0, -1), ("upper", width-1, width)):
                yield f"call-store/{kind}/{side}/{width}", witness(index), witness(bad)


def overflow(seed):
    for k in (1, 2, 255, 65537, 2147483647):
        for op, boundary, relation, wrong, sign in [
            ("+", MAX-k, "<=", MAX-k+1, 1), ("-", MIN+k, ">=", MIN+k-1, -1)
        ]:
            def source(n):
                return f"fn main(x)=if x{relation}{n} {{x{op}{k}}} else {{0}}"
            yield paired(f"signed/{op}/{k}", source(boundary),
                         [number(boundary+sign*k, boundary), number(0, wrong), number(sign*k, 0)],
                         source(wrong), "E30")
        scale = k+1
        top = MAX // scale
        expr = f"fn main(x)=if x>=0 && x<={top} {{x*{scale}}} else {{0}}"
        yield paired(f"product/{scale}", expr, [number(top*scale, top), number(0, top+1)],
                     expr.replace(str(top), str(top+1)), "E30")
        def subtract(x):
            return task(f"let v={x}; number(1,v-{k}); return 0;")
        yield runtime(f"dynamic-sub/{k}", subtract(MIN+k), Execution(stdout=str(MIN)), subtract(MIN+k-1))


def div(a, b):
    q = abs(a) // abs(b)
    signed = q if (a < 0) == (b < 0) else -q
    return signed, a - b*signed


def division(seed):
    for index, op in enumerate(("/", "%")):
        for numerator in (-371, -1, 1, 42, MAX):
            expr = f"{numerator}{op}d"
            ok = "fn main(d)=if d!=0 {" + expr + "} else {0}"
            runs = [number(div(numerator, d)[index] if d else 0, d) for d in (-23, -1, 0, 1, 23)]
            yield paired(f"nonzero/{op}/{numerator}", ok, runs, "fn main(d)=" + expr, "E31")
        for x, divisor, bad in [(MIN, -3, -1), (MIN, 5, 0), (-63, 8, 0), (0, -7, 0), (MAX, -2, 0)]:
            def source(d):
                return task(f"let x={x}; number(1,x{op}{d}); return 0;")
            yield runtime(f"dynamic/{op}/{x}/{divisor}", source(divisor),
                          Execution(stdout=str(div(x, divisor)[index])), source(bad))

    for index, op in enumerate(("/", "%")):
        # Keep x dynamic, leave the divisor visible to both backends. A
        # zero or MIN/-1 fault must precede the first observable output.
        operands = (
            (MIN, 1), (-9, 2), (MIN+5, -4), (MAX, -64), (-129, 64),
            (MIN+1, 1 << 30), (-2147483649, -(1 << 31)), (MAX, 1 << 31),
            (MIN+3, 1 << 32), (-17, -(1 << 62)), (MIN, MIN), (MAX, MIN),
            ((1 << 64)-1, 1), ((1 << 63)+1, 2), ((1 << 64)-2, 1 << 32),
            ((1 << 64)-1, 1 << 63),
        )
        for n, (x, d) in enumerate(operands):
            suffix = "u" if x > MAX else ""
            def call(denom):
                name = f"part{n}"
                sig = "(v:u64):u64" if suffix else "(v)"
                proc = f"proc {name}{sig} {{ return v{op}{denom}{suffix}; }}"
                return task(f"number(1,{name}({x}{suffix})); return 0;", proc)
            fault = -1 if x == MIN else 0
            yield runtime(f"power/{op}/{n}", call(d), Execution(stdout=str(div(x, d)[index])), call(fault))


def shifts(seed):
    def program(op, value, count):
        return task(f"let x={value}; let n={count}; number(1,{op}(x,n)); return 0;")

    # Mathematical integers and Euclidean division, independent of CPU
    # count masking, sign flags and the candidate's overflow test.
    for op in ("shl", "shr", "ushr"):
        values = [MIN, -1, -7, *literal(seed, op, 2), MAX]
        counts = (0, 62 if op == "shl" else 63, 1, 7, 31, 0)
        for x, n, invalid in zip(values, counts, (MIN,-1,64,65,-65,MAX), strict=True):
            if op == "shl":
                expected = x * 2**n
            else:
                unsigned = x + 2**64 if op == "ushr" and n and x < 0 else x
                expected = unsigned // 2**n
            yield runtime(f"{op}/count/{invalid}", program(op,x,n), Execution(stdout=str(expected)),
                          program(op,x,invalid))
    for n in (1,32,63):
        for edge, value, delta in [("lower",MIN // 2**n,-1), ("upper",MAX // 2**n,1)]:
            yield runtime(f"shl/{edge}/{n}", program("shl",value,n),
                          Execution(stdout=str(value * 2**n)), program("shl",value+delta,n))


def casts(seed):
    for kind, low, high in (("u8", 0, 255), ("i32", -(2**31), 2**31-1)):
        for good, bad in [(low, low-1), (low+1, MIN), (high-1, MAX), (high, high+1), (high//2, high*2)]:
            def source(n):
                return f"fn accept(x:{kind})=x fn main()=accept({n})"
            yield paired(f"refinement/{kind}/{bad}", source(good), [number(good)], source(bad), "E32")
    for good, bad in [(0, -1), (1, 256), (127, MIN), (128, 257), (255, MAX)]:
        for operation in ("store", "emit"):
            def source(x):
                if operation == "store":
                    return task(f"b[0]={x}; number(1,b[0]); return 0;", "buf b[1];")
                return task(f"byte(1,{x}); return 0;")
            output = str(good) if operation == "store" else chr(good)
            yield runtime(f"byte-{operation}/{bad}", source(good), Execution(stdout=output), source(bad))


FAMILIES = dict(bounds=bounds, overflow=overflow, division=division, casts=casts, shifts=shifts)
