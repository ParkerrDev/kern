"""Count skipped blocks, conditional writes and adjacent triples outside timing."""
import json
from types import SimpleNamespace

from build import run
import transition_trace as trace
from window_span_trace import increment
import window_triples_runs as b

FIELDS = ("scans","skips","idle","single","pairs","triples","individual","three","more")


def instrument(source,width,dest):
    wat = run("wasm2wat",source)

    def after(marker,extra):
        nonlocal wat
        wat = b.replace(wat,marker,marker+extra)

    after("                block  ;; label = @7\n",increment("scans"))
    after("\n                        v128.store 1\n                        local.get 1\n",increment("skips"))
    after("\n                    i32.popcnt\n                    i32.const 2\n                    i32.gt_u\n",
          "local.get 11 i32.popcnt i32.const 3 i32.eq if\n"+increment("three")+"end\n"+
          "local.get 11 i32.popcnt i32.const 3 i32.gt_u if\n"+increment("more")+"end\n")
    indent = " "*20
    if source.stem=="Slop":
        after("br_if 2 (;@7;)\n",increment("triples"))
        indent += "  "
    after("\n"+indent+"i32.ctz\n"+indent+"i32.const 7\n",
          "local.get 11 i32.eqz if\n"+increment("idle")+"end\n"+
          "local.get 11 i32.popcnt i32.const 1 i32.eq if\n"+increment("single")+"end\n")
    after("\n"+indent+"  i32.clz\n",increment("pairs"))
    after("            loop  ;; label = @5\n",increment("individual",4))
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
        for key,data in group.items():
            if tuple(data)!=trace.PROGRAMS:
                raise ValueError("Missing trace program")
            for name,counts in data.items():
                if len(counts)!=len(FIELDS) or any(type(n)!=int or n<0 for n in counts):
                    raise ValueError("Invalid counters")
                scans,skips,idle,single,pairs,triples,individual,three,more = counts
                total = (skips+idle+single+pairs+triples)*8
                if (triples>three or three-triples+more>scans or individual%4
                        or individual<4*scans or total+individual>b.old.ROWS//4*4
                        or (not scans and total) or (name=="Prior" and triples)
                        or (idle and not single+pairs+triples)):
                    raise ValueError("Inconsistent row count")
                if rejected is not None:
                    bad = rejected[key]
                    good = single+2*pairs+3*triples
                    if good>b.old.ROWS-bad or total-good>bad:
                        raise ValueError("Inconsistent rejected or accepted count")
                if (scans==0)!=(key in ("valid","edges","burst","invalid","pulse","above","intervals","short")):
                    raise ValueError("Unexpected scan count")


if __name__=="__main__":
    print(json.dumps(collect(),indent=2))
