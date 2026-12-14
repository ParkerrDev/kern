"""Public lexical borrowing examples, checked against a small location evaluator."""
from evaluation.contract import require
from . import Execution, IO, literal, paired, task


def scenario(shape, events, value, delta):
    # Each binding denotes a location (here 0 or 1). Readers may coexist.
    # A writer suspends its parent. Check access against the live children
    # and ancestors, independent of native layout and compiler effect masks.
    decl, suffix = shape
    roots = {"source": 0, "other": 1}
    slots = dict(roots)
    children = {name: {} for name in roots}
    shared = set()
    stack, source, direct = [], [], []
    memory = [value, 1]
    output, fault = [], None
    for action, name in events:
        if action == "end":
            parent, local = stack.pop()
            del children[parent][local], children[local], slots[local]
            shared.discard(local)
            source.append("}")
            continue
        writing = action in ("exclusive", "update")
        if fault is None:
            if writing and name in shared:
                fault = "E97"
            elif "exclusive" in children[name].values() or (writing and children[name]):
                fault = "E96"
        loc = slots[name]
        if action in ("exclusive", "shared"):
            local = "v" + str(len(stack))
            prefix = "var " if writing else ""
            source.append(f"borrow {prefix}{local}={name} {{")
            stack.append((name, local))
            children[name][local] = action
            slots[local], children[local] = loc, {}
            if not writing:
                shared.add(local)
        else:
            for code, binding in ((source, name), (direct, ("source", "other")[loc])):
                target = binding + suffix
                if writing:
                    code.append(f"{target}={target}+{delta};")
                else:
                    code.append(f"number(1,{target});")
            if writing:
                memory[loc] += delta
            else:
                output.append(str(memory[loc]))
    require(not stack, "unclosed scope in reference program")
    def wrap(statements):
        return task(f"source{suffix}={value}; other{suffix}=1; " + " ".join(statements) +
                    f" number(1,source{suffix}); number(1,other{suffix}); return 0;",
                    decl.format("source") + decl.format("other"))
    return wrap(source), wrap(direct), "".join(output + list(map(str, memory))), fault


def aliasing(seed):
    # Each alternate changes access while keeping the location and data.
    shapes = [("buf {}[4];", "[3]"), ("words {}[2];", "[1]"), ("var {};", "")]
    patterns = [
        ("readers", "Ssource Rv0 Ssource Rv1 Rv0 . .", "Rv0 .", "Wsource ."),
        ("readonly", "Ssource Rv0 .", "Rv0", "Wv0"),
        ("upgrade", "Ssource Sv0 Rv1 . .", "Sv0", "Xv0"),
        ("suspended", "Xsource Wv0 Rv0 .", "Rv0", "Rsource"),
        ("nested-owner", "Xsource Xv0 Wv1 Rv1 . Wv0 .", "Rv1", "Rv0"),
        ("nested-reader", "Xsource Sv0 Rv1 Rv0 . Wv0 .", "Rv0", "Wv0"),
        ("sibling", "Xsource Wv0 Xother Wv1 . Wv0 .", "Xother", "Xsource"),
        ("shared-parent", "Ssource Rv0 Ssource Rv1 . Rsource .", "Ssource Rv1", "Xsource Rv1"),
        ("restore", "Xsource Wv0 . Xsource Rv0 .", "Wv0 .", "Wsource ."),
        ("unrelated", "Ssource Rv0 Xother Wv1 Rsource . .", "Rsource", "Rother"),
    ]
    actions = dict(S="shared", X="exclusive", R="read", W="update", **{".": "end"})
    def events(text):
        return [(actions[t[0]], t[1:]) for t in text.split()]
    for i, shape in enumerate(shapes):
        for raw, (label, good, old, new) in zip(literal(seed, f"alias/{i}", len(patterns)), patterns, strict=True):
            values = (1+raw % 100, 1+(raw//100) % 31)
            ok, bare, stdout, fault = scenario(shape, events(good), *values)
            bad, _, _, diagnostic = scenario(shape, events(good.replace(old, new, 1)), *values)
            require(fault is None and diagnostic, "alias control polarity")
            yield paired(f"borrow/{i}/{label}", ok, [Execution(stdout=stdout)], bad, diagnostic, IO, erased=bare)
        yield from calls(seed, i, shape)


def calls(seed, i, shape):
    decl, suffix = shape
    for depth in (1, 3, 9):
        value = 1 + literal(seed, f"calls/{i}/{depth}", 1)[0] % 100
        helper = f"proc step0(){{ source{suffix}=source{suffix}+1; return 0; }}"
        for k in range(1, depth):
            helper += f"proc step{k}(){{return step{k-1}();}}"
        prefix = f"source{suffix}={value}; "
        call = f"step{depth-1}();"
        def run(body):
            return task(prefix+body+f" number(1,source{suffix}); return 0;", decl.format("source")+helper)
        scope = f"borrow reader=source {{ number(1,reader{suffix}); "
        yield paired(f"borrow/{i}/call-{depth}", run(scope+"}"+call),
                     [Execution(stdout=f"{value}{value+1}")], run(scope+call+"}"), "E98", IO,
                     erased=run(f"number(1,source{suffix});"+call))


FAMILIES = {"aliasing": aliasing}
