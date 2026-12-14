"""Frozen problem definitions. The optimizer only receives observations and a proof verdict."""

from itertools import product

from synthesis import data as kn

# Each expression has a separate Python reference. The compiler checks the full spec.
TRAIN = (
    (3, "min(x*y,z)", lambda x, y, z: min(x*y, z)),
    (3, "max(x,y)+z", lambda x, y, z: max(x, y)+z),
    (3, "x*y+z", lambda x, y, z: x*y+z),
    (3, "max(x+y,z)", lambda x, y, z: max(x+y, z)),
    (2, "max(x-y,y-x)", lambda x, y: abs(x-y)),
    (1, "x*x", lambda x: x**2),
    (1, "-x", lambda x: -x),
)
TRANSFER = (
    (3, "max(x*y,z)", lambda x, y, z: max(x*y, z)),
    (3, "min(x,y)-z", lambda x, y, z: min(x, y)-z),
    (3, "min(x,y)*z", lambda x, y, z: min(x, y)*z),
    (2, "(x+y)*(x+y)", lambda x, y: (x+y)**2),
    (2, "min(-x,-y)", lambda x, y: -max(x, y)),
    (2, "max(max(x,y),-max(x,y))", lambda x, y: abs(max(x, y))),
    (3, "min(x-y,z)", lambda x, y, z: min(x-y, z)),
    (2, "max(x,x*y)", lambda x, y: max(x, x*y)),
)
DEVELOP = (18331, 18332)
TEST = (29311, 29312, 29313, 29314)


def spec(task):
    width, expression, _ = task
    names = "xyz"[:width]
    condition = " && ".join(f"-1000000<={x}<=1000000" for x in names)
    return (f"spec({','.join(names)}) = out==if {condition} {{\n"
            f"  clamp({expression},-1000000,1000000)\n}} else {{ 0 }}\n")


def examples(task, values=(-7, -2, 1, 6)):
    width, _, fn = task
    return [(*a, max(-1000000, min(1000000, fn(*a))) if max(map(abs, a)) <= 1000000 else 0)
            for a in product(values, repeat=width)]


def reserved(task):
    width = task[0]
    rows = examples(task, (-1000000, 0, 1000000)) + examples(task, (-19, 11))
    rows.extend([(x,)*width + (0,) for x in (-2**63, 2**63-1)])
    kn.require(not {r[:-1] for r in rows} & {r[:-1] for r in examples(task)}, "sample overlap")
    return rows

# A second, separately reported suite. No changes to search or selection after transfer.
CONFIRM = (
    (3, "min(x-z,y)", lambda x, y, z: min(x-z, y)),
    (3, "max(x+z,y)", lambda x, y, z: max(x+z, y)),
    (3, "x-z*y", lambda x, y, z: x-z*y),
    (3, "if y>0 { z } else { x }", lambda x, y, z: z if y > 0 else x),
    (2, "max(-x,-y)", lambda x, y: -min(x, y)),
    (2, "min(x,y)*min(x,y)", lambda x, y: min(x, y)**2),
    (2, "max(x*y,-(x*y))", lambda x, y: abs(x*y)),
    (2, "x*x+y*y", lambda x, y: x**2+y**2),
)
REPEAT = (41321, 41322, 41323, 41324)
