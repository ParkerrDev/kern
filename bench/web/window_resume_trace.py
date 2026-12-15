"""Measure rejected blocks and individual updates in separate copies."""
import json
from types import SimpleNamespace

from build import run
import transition_trace as trace
from window_span_trace import increment
import window_resume_runs as b

FIELDS = ("scans","progress","skipped","individual")


def instrument(source,width,dest):
    wat = run("wasm2wat",source)
    size = 64 if source.stem=="Prior" else 32

    def after(marker,extra):
        nonlocal wat
        wat = b.replace(wat,marker,marker+extra)

    after("                block  ;; label = @7\n",increment("scans")+"local.get 1 global.set $first\n")
    after("                    v128.store 1\n",increment("skipped",size//width)+
          "global.get $progress local.get 1 global.get $first i32.eq i32.add global.set $progress\n")
    after("            loop  ;; label = @5\n",increment("individual",4))
    for field in (*FIELDS,"first"):
        wat = wat[:-1]+'\n  (global $'+field+f' (export "{field}") (mut i32) (i32.const 0)))'
    path = dest.with_suffix(".wat")
    path.write_text(wat)
    run("wat2wasm",path,"-o",dest)


def driver():
    # The tracing helper consumes only the counters and expects the
    # two-field return value from the first study.
    return b.replace(b.driver(0),",pages:held.map(m => m.buffer.byteLength/65536)","")


def collect():
    builder = SimpleNamespace(HERE=b.HERE,KEYS=b.KEYS,driver=driver)
    return trace.collect(builder,instrument,FIELDS,check)


def check(results):
    if tuple(results)!=tuple(b.old.WIDTHS):
        raise ValueError("Missing trace width")
    for word,group in results.items():
        if tuple(group)!=b.KEYS:
            raise ValueError("Incomplete trace")
        for key,data in group.items():
            if tuple(data)!=trace.PROGRAMS:
                raise ValueError("Missing trace program")
            for name,counts in data.items():
                if len(counts)!=len(FIELDS) or any(type(n)!=int or n<0 for n in counts):
                    raise ValueError("Invalid counters")
                scans,progress,skipped,individual = counts
                block = (64 if name=="Prior" else 32)//b.old.WIDTHS[word]
                if (progress>scans or skipped%block or individual%4 or progress>skipped//block
                        or bool(progress)!=bool(skipped) or individual<4*scans
                        or skipped+individual>b.old.ROWS//4*4):
                    raise ValueError("Inconsistent row count")
                if (scans==0)!=(key in ("valid","edges","burst","invalid","pulse","above","intervals","short")):
                    raise ValueError("Unexpected scan count")


if __name__=="__main__":
    print(json.dumps(collect(),indent=2))
