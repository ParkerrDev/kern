"""Count the chosen spans in instrumented copies outside the timing runs."""
import json
from build import run
import transition_trace as previous
import window_span_runs as b

FIELDS = ("short","initial","prior","extended","individual")


def increment(field,amount=1):
    return f"global.get ${field} i32.const {amount} i32.add global.set ${field}\n"


def instrument(source,width,dest):
    wat = run("wasm2wat",source)
    def after(marker,code):
        nonlocal wat
        wat = b.p.replace(wat,marker,marker+code)
    after(f"i32.const {16*width-1}\n",increment("short"))
    after("            loop  ;; label = @5\n",increment("individual",4))
    if source.stem=="Prior":
        after(f"i32.const {1024*width-1}\n",increment("prior"))
    else:
        # At this select the chosen mask is on top. Local 12 is dead
        # until the new limit is assigned. Leave the mask on the stack.
        after("                i32.lt_u\n                select\n",
              f"local.tee 12 local.get 12 i32.const {2048*width-1} i32.eq if\n"
              +increment("extended")+"else\n"+increment("initial")+"end\n")
    for field in FIELDS:
        wat = wat[:-1]+f'\n  (global ${field} (export "{field}") (mut i32) (i32.const 0)))'
    path = dest.with_suffix(".wat")
    path.write_text(wat)
    run("wat2wasm",path,"-o",dest)


def collect():
    return previous.collect(b,instrument,FIELDS,check)


def check(results):
    if tuple(results)!=tuple(b.old.WIDTHS) or results["i32"]!=results["i64"]:
        raise ValueError("Different retry paths across widths")
    for group in results.values():
        if tuple(group)!=b.KEYS:
            raise ValueError("Incomplete retry inputs")
        for key,data in group.items():
            if tuple(data)!=previous.PROGRAMS:
                raise ValueError("Missing retry counters")
            for name,counts in data.items():
                if len(counts)!=len(FIELDS) or any(type(n)!=int or n<0 for n in counts):
                    raise ValueError("Invalid counters")
                short,initial,prior,recent,rows = counts
                if (initial or recent) and (name=="Prior" or not initial):
                    raise ValueError("Unexpected new span")
                if prior and name!="Prior":
                    raise ValueError("Unexpected previous span")
                if (rows%4 or rows>b.old.ROWS or initial+prior>short or
                        4*(2*short+prior+initial+2*recent)>rows):
                    raise ValueError("Inconsistent span lengths")
                if (rows==0)!=(key in ("valid","invalid","burst","above")):
                    raise ValueError("Unexpected individual checks")


if __name__=="__main__":
    print(json.dumps(collect(),indent=2))
