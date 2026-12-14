"""Compare visual field traces, strict moves and native reflow to actual Rune."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
from struct import iter_unpack, pack, unpack
from subprocess import run
from tempfile import TemporaryDirectory

from rune.font.fixture import bank, inter
from rune.harness import ROOT, TARGETS, programs
from rune.visual.cases import HERE, FROZEN, SAMPLES, events, tables, verify_rust

UNSUPPORTED = {10,11,12,13,21,22,23,30}


def execute(cmd, request):
    result = run(cmd,input=request,capture_output=True,timeout=90)
    assert result.returncode == 0 and not result.stderr, (len(result.stdout),result.stderr)
    return result.stdout


def reject(cmd, request, message):
    result = run(cmd,input=request,capture_output=True,timeout=10)
    assert result.returncode == 2 and not result.stdout and message in result.stderr, (
        request[:60],message,len(result.stdout),result.stderr)


def raw_layouts():
    text = (HERE/"reference.kn").read_text()
    values = [list(map(int,block.split("{")[1].split())) for block in text.split("}")[:-1]]
    assert tables(values) == text
    for (sample,width,mode),(lines,atoms,*fields) in zip(SAMPLES,values,strict=True):
        assert len(fields) == 2*(lines+atoms)
        # Rune lays out one placeholder byte for empty text.
        if not sample:
            assert fields == [1,0] and lines == 1 and atoms == 0
            fields[0] = 0
        yield sample,width,mode,fields[:2*lines],fields[2*lines:],events(sample)


def replay(cmd, version, cases, fresh):
    request = bytearray()
    for text,_,_,lines,atoms,(count,body,_) in cases:
        raw = text.encode()
        request.extend(pack("<5i",len(raw),len(atoms)//2,len(lines)//2,version,count)+raw)
        request.extend(pack(f"<{len(atoms)+len(lines)}i",*atoms,*lines)+body)
    actual = execute(cmd,request)
    if fresh is not None:
        assert actual == fresh, "fresh visual replay differs"
    assert sha256(actual).hexdigest() == FROZEN[version], (version,sha256(actual).hexdigest())
    return actual


def native(cmd, fonts, version, cases, expected):
    request = bytearray(fonts)
    reference = bytearray()
    pos = 0
    for i,(text,width,mode,_,_,(count,body,steps)) in enumerate(cases):
        raw = text.encode()
        header = pack("<iiifiiiiii",0,3,400,16,0,len(raw),width*16384,mode,version,count)
        stop = pos+48*steps
        if i in UNSUPPORTED:
            reject(cmd,fonts+header+raw+body,b"unsupported shaping")
        else:
            request.extend(header+raw+body)
            reference.extend(expected[pos:stop])
        pos = stop
    assert len(expected) == pos
    got = execute(cmd,request)
    assert got == reference, (version,len(got),len(reference))
    return len(got)//48


def bits(x):
    return unpack("<i",pack("<f",x))[0]


def packet(raw,atoms,lines,anchor=0,focus=0,side=0,steps=((5,0),),version=17):
    header = pack("<5i",len(raw),len(atoms),len(lines),version,1)
    geometry = b"".join(pack("<ii",*v) for v in (*atoms,*lines))
    trace = pack("<4i",anchor,focus,side,len(steps))
    return header+raw+geometry+trace+b"".join(pack("<ii",*step) for step in steps)


def controls(cmd):
    def run_trace(*args,**kwargs):
        return list(iter_unpack("<12i",execute(cmd,packet(*args,**kwargs))))

    # Same soft byte, opposite affinity and a different next Home.
    for version,land in ((17,0),(18,2)):
        first,last = run_trace(b"abcd",[(j,bits(1)) for j in range(1,5)],[(2,0),(4,0)],
                               steps=((5,0),(4,0)),version=version)
        assert first[:5] == (2,2,int(version==17),-1,int(version==18))
        assert last[:4] == (land,land,0,-1)
    # An exact midpoint chooses the leading edge. A longer line recovers
    # the retained x after an intervening narrow line with another origin.
    for width,hit in ((4,2),(4.125,3)):
        one,two,three = run_trace(b"ab\nx\ncd",[(1,bits(width)),(2,bits(1)),(3,0),
                                  (4,bits(4)),(5,0),(6,bits(2)),(7,bits(4))],
                                  [(3,0),(5,bits(2)),(7,0)],1,1,steps=((3,0),(3,1),(4,0)))
        assert one[:6] == (hit+1,hit+1,0,bits(width),1,bits(2 if hit==2 else 6)),one
        assert two[:4] == (hit+1,6 if width==4 else 7,0,bits(width)),two
        assert three[:4] == (5,5,0,-1)
    # A hit on the starting byte must make progress to the document edge.
    state, = run_trace(b"xy",[(1,bits(3)),(2,bits(1))],[(1,0),(2,bits(5))],1,1,
                       steps=((2,0),))
    assert state[:4] == (0,0,0,bits(5))
    end = 65536
    breaks = [(i+1,0) for i in range(end)]
    state, = run_trace(b"\n"*end,breaks,breaks+[(end,0)],end,end,steps=((2,0),))
    assert state[:6] == (end-1,end-1,0,0,end-1,0)
    assert state[-3:] == (end,0,0)
    long = run_trace(b"a"*end,[(i+1,bits(1)) for i in range(end)],[(end,0)],
                     steps=((5,0),)*64)
    assert len(long)==64 and long[-1][:6] == (end,end,0,-1,0,bits(end))
    # A terminal newline owns a separate empty row, including at x=0.
    empty, = run_trace(b"\n",[(1,0)],[(1,0),(1,0)],steps=((3,0),))
    assert empty[:6] == (1,1,0,0,1,0)


def negatives(cmd):
    def unit(**kw):
        return packet(b"a",[(1,bits(1))],[(1,0)],**kw)

    base = unit()
    bad = [
        (base[:9],b"header"),(base[:20],b"text"),(base[:25],b"clusters"),
        (base[:31],b"lines"),(base[:40],b"trace"),(base[:-1],b"keys"),
        (unit(anchor=-1),b"outside"),(unit(focus=2),b"outside"),
        (unit(side=2),b"state"),(unit(version=16),b"header"),
        (unit(steps=()),b"length"),(unit(steps=((4,0),)*65),b"length"),
        (unit(steps=((6,0),)),b"key"),(unit(steps=((3,4),)),b"key"),
        (unit(steps=((0,10),)),b"motion"),
        (packet(b"\xff",[(1,0)],[(1,0)]),b"utf8"),
        (packet("é".encode(),[(2,0)],[(2,0)],focus=1),b"scalar"),
        (packet("é".encode(),[(1,0),(2,0)],[(2,0)]),b"scalar"),
        (packet(b"a",[(0,0)],[(1,0)]),b"atom end"),
        (packet(b"a",[(1,-1)],[(1,0)]),b"pixel"),
        (packet(b"a",[(1,bits(float("nan")))],[(1,0)]),b"pixel"),
        (packet(b"a",[(1,0)],[(1,bits(float("inf")))]),b"pixel"),
        (packet(b"a",[(1,bits(4))],[(1,bits(16777216))]),b"too wide"),
        (packet(b"a",[],[(1,0)]),b"short visual atoms"),
        (packet(b"ab",[(2,0)],[(1,0),(2,0)]),b"atom end"),
        (packet(b"ab",[(1,0)],[(1,0)]),b"incomplete"),
        (packet(b"ab",[(1,0),(2,0)],[(0,0),(2,0)]),b"empty"),
        (packet(b"\r\n",[(1,0),(2,0)],[(1,0),(2,0)]),b"newline"),
        (packet(b"x\n",[(2,0)],[(2,0)]),b"newline"),
        (packet(b"\n",[(1,0)],[(1,0)]),b"incomplete"),
        (packet(b"\na",[(1,0),(2,0)],[(2,0)]),b"hard break"),
        (packet(b"\n",[(1,1)],[(1,0),(1,0)]),b"hard break"),
    ]
    for size,atoms,lines,version,traces in (
            (-1,0,1,17,1),(65537,0,1,17,1),(1,2,1,18,1),(1,1,0,17,1),
            (1,0,2,17,1),(1,0,1,17,0),(1,0,1,18,65537)):
        bad.append((pack("<5i",size,atoms,lines,version,traces)+b"x",b"invalid"))
    for raw,reason in bad:
        reject(cmd,raw,reason)
    result = run(cmd,input=base*4097,capture_output=True,timeout=30)
    assert result.returncode == 2 and len(result.stdout) == 4096*48 and b"limit" in result.stderr
    return len(bad)+1


def mutations(tmp,arch):
    code = (HERE/"rules.kn").read_text()+(HERE/"main.kn").read_text()
    for old,new in (("hard==0","hard==1"),("version==17","version==18"),
                    ("extend==1","extend==0"),("found==1","found==0")):
        assert code.count(old) == 1
        source = tmp/"mutated.kn"
        source.write_text(code.replace(old,new))
        result = run([ROOT/"kern-cross","--json","build",source,"--target",arch,
                      "--strict","--laws",HERE/"rules.laws.kn","-o",tmp/"mutated"],
                     capture_output=True,timeout=30)
        assert result.returncode and b"E34" in result.stdout+result.stderr, (old,result)


def build(tmp,arch,runner,name):
    binary = tmp/f"{name}.{arch}"
    run([ROOT/"kern-cross","build",HERE/f"{name}.kn","--target",arch,
         "--io","--include",HERE.parent,"-o",binary],check=True,timeout=60)
    return [*runner,binary]


def main():
    if not __debug__:
        raise SystemExit("checks require assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--rust17",type=Path)
    parser.add_argument("--rust18",type=Path)
    args = parser.parse_args()
    fresh = {}
    for version,exe in ((17,args.rust17),(18,args.rust18)):
        if exe:
            fresh[version] = verify_rust(exe,version)
            print(version,"fresh Rune navigation matches",flush=True)
    for program in programs(HERE/"rules.kn"):
        program.check("visual", [((0,4,4,1,0),1),((0,4,4,1,1),0),((0,4,4,2,0),-1)])
    run([ROOT/"kern-cross","check",HERE/"reference.kn"],check=True,timeout=30)
    cases = list(raw_layouts())
    fonts = bank(inter(Path(os.environ["RUNE_ROOT"]))) if "RUNE_ROOT" in os.environ else None
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        for arch,runner in TARGETS:
            mutations(tmp,arch)
            cmd = build(tmp,arch,runner,"visual")
            measured = build(tmp,arch,runner,"native")
            controls(cmd)
            print(arch,"8 controls,",negatives(cmd),"rejections, 4 mutations",flush=True)
            for version in (17,18):
                data = replay(cmd,version,cases,fresh.get(version))
                print(arch,version,len(data)//48,"visual transitions",flush=True)
                if fonts:
                    steps = native(measured,fonts,version,cases,data)
                    print(arch,version,steps,"native font transitions,",
                          len(UNSUPPORTED),"shaping rejections",flush=True)


if __name__ == "__main__":
    main()
