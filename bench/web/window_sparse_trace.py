"""Count empty blocks, single updates and fallbacks outside the timed runs."""
import json
from types import SimpleNamespace

from build import run
import transition_trace as trace
from window_span_trace import increment
import window_sparse_runs as b

FIELDS = ("scans","empty","single","pairs","individual")


def instrument(source,width,dest):
    wat = run("wasm2wat",source)

    def after(marker,field,amount=1):
        nonlocal wat
        wat = b.replace(wat,marker,marker+increment(field,amount))

    after("                block  ;; label = @7\n","scans")
    if source.stem=="Prior":
        after("\n                    v128.store 1\n","empty")
    else:
        after("\n                        v128.store 1\n","empty")
        after("\n                    i32.ctz\n","single")
        after("\n                        local.set 16\n","pairs")
    after("            loop  ;; label = @5\n","individual",4)
    for field in FIELDS:
        wat = wat[:-1]+'\n  (global $'+field+f' (export "{field}") (mut i32) (i32.const 0)))'
    path = dest.with_suffix(".wat")
    path.write_text(wat)
    run("wat2wasm",path,"-o",dest)


def driver():
    return b.replace(b.driver(0),",pages:held.map(m => m.buffer.byteLength/65536)","")


def collect():
    builder = SimpleNamespace(HERE=b.HERE,KEYS=b.KEYS,driver=driver)
    return trace.collect(builder,instrument,FIELDS,check)


def check(results,rejected=None):
    if tuple(results)!=tuple(b.old.WIDTHS):
        raise ValueError("Missing trace width")
    for word,group in results.items():
        if tuple(group)!=b.KEYS:
            raise ValueError("Incomplete trace")
        block = 32//b.old.WIDTHS[word]
        for key,data in group.items():
            if tuple(data)!=trace.PROGRAMS:
                raise ValueError("Missing trace program")
            for name,counts in data.items():
                if len(counts)!=len(FIELDS) or any(type(n)!=int or n<0 for n in counts):
                    raise ValueError("Invalid counters")
                scans,empty,single,pairs,individual = counts
                if (pairs>scans or individual%4 or individual<4*scans or
                        (empty+single)*block+individual>b.old.ROWS//4*4 or
                        (scans==0 and empty+single+pairs) or (name=="Prior" and single+pairs)):
                    raise ValueError("Inconsistent row count")
                if rejected is not None:
                    bad = rejected[key]
                    if single+2*pairs>b.old.ROWS-bad or (empty+single)*block-single>bad:
                        raise ValueError("Inconsistent rejected or accepted count")
                if (scans==0)!=(key in ("valid","edges","burst","invalid","pulse","above","intervals","short")):
                    raise ValueError("Unexpected scan count")


if __name__=="__main__":
    print(json.dumps(collect(),indent=2))
