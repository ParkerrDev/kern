"""Independent exact-integer evaluators. Division truncates toward zero."""
from . import Execution, MAX, MIN, literal, number, paired, runtime, task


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


FAMILIES = dict(bounds=bounds, overflow=overflow, division=division, casts=casts)
