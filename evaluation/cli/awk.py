"""Exercise all 18 public bawk categories with independently generated inputs."""
import os
from hashlib import sha256
from pathlib import Path
import subprocess

from evaluation.cli import fields, paired

ARCHIVE = Path("bench/cli-awk.json")
NAMES = paired.NAMES
# Operation choices and upstream examples are identified in the study notes.
STATS = """NR==1 {h=$5; k=$6; next}
{
    x=$5+0; y=$6; l=length($5); m=length(y)
    if (++n==1) {lo=hi=x; a=b=y; c=d=l; e=f=m}
    if (x<lo) lo=x
    if (x>hi) hi=x
    if (y<a) a=y
    if (y>b) b=y
    if (l<c) c=l
    if (l>d) d=l
    if (m<e) e=m
    if (m>f) f=m
    t=x-avg; avg+=t/n; q+=((n-1)/n)*(t*t); s+=x
}
END {
    print "field","sum","min","max","min_length","max_length","mean","stddev"
    print h,s,lo,hi,c,d,s/n,sqrt(q/(n-1))
    print k,"NA",a,b,e,f,"NA","NA"
}"""
PLOT = r'''BEGIN {
    w=600; h=300; y=-1.2; dx=(0.6+2.1)/w; dy=2.4/h
    for (r=0;r<h;r++) {
        x=-2.1
        for (c=0;c<w;c++) {
            a=b=0
            for (i=0;i<32;i++) {
                t=a; a=a*a-b*b+x; b=2*t*b+y
                if (a*a+b*b>4) break
            }
            printf "%s",substr(".-+*%#$@ ",1+int(i/4),1)
            x+=dx
        }
        print ""; y+=dy
    }
}'''
JOBS = {
    **{k: fields.JOBS[k] for k in ("sum", "first", "count", "mask", "literal", "project")},
    "printf": ("table", ["pad", "12", "1", "5"], r'{printf "%12s\t%12s\n",$1,$5}'),
    "freq": ("text", ["-d", " ", "-o", "\t", "freq"],
             "{for(i=1;i<=NF;i++) w[$i]++} END {for(k in w) print k,w[k]}"),
    "replace": fields.JOBS["replace"],
    "csv": ("csv", ["-d", ",", "sumgt", "3", "2", "400"], "$2>400 {s+=$3} END {print s}"),
    "sum2": ("sheet", ["sums", "2", "5"], "{a+=$2;b+=$5} END {print a,b}"),
    "filter": ("sheet", ["above", "4", "0.000024", "16", "0.3"], "$4>0.000024 && $16>0.3"),
    "select": ("sheet", ["pick", "1", "2", "8"], "{print $1,$2,$8}"),
    "groupby": ("sheet", ["mean", "6", "2"], "{s[$6]+=$2;n[$6]++} END {for(k in n) print k,s[k]/n[k]}"),
    "complex": ("sheet", ["blend", "1", "3", "5", "2000", "8", "GS"],
                '$8=="GS" {s+=(0.5*$1+0.5*($3>$5?$3:$5))/1000} END {print s}'),
    "stat": ("labeled", ["stats", "5", "6"], STATS),
    "loop": ("empty", [], "BEGIN {for(i=0;i<10000000;i++) {sum+=i*2} print sum}"),
    "mandel": ("empty", [], PLOT),
}
PROGRAMS = {"loop": "progression", "mandel": "mandelbrot"}


def commands():
    pairs = {}
    for key, (source, args, expr) in JOBS.items():
        fs = {"text": " ", "csv": ","}.get(source, "\t")
        flags = [] if source == "empty" else ["-F", fs, "-v", "OFS=\t"]
        pairs[key] = dict(stdin=source, SlopLang=["/" + PROGRAMS.get(key, "lfields"), *args],
                          Blood=["/bawk", *flags, expr])
    return pairs


def write_tables(work):
    size = fields.SIZES["table"]
    fields.make_input(work/"table", "table", size)
    with (work/"table").open("rb") as src, (work/"csv").open("xb") as dst:
        for block in iter(lambda: src.read(1048576), b""):
            dst.write(block.replace(b"\t", b","))
    with (work/"sheet").open("xb") as out:
        i = 0
        while out.tell() < size:
            code = ("GS", "TX", "NY", "AL", "GS", "OR", "MT")[i % 7]
            row = (f"{i%1789-921}\t{i*53%10037-5003}\t{i*67%9987-4567}\t0.{i*59%57:06}"
                   f"\t{i*17%7001-3500}\tregion-{i*41%233}\t{i}\t{code}\t91\t{i%27}\t32"
                   f"\tteam{i%6}\t2\t{i%150}\t{i%9}\t0.{i*71%1000:03}\n").encode()
            gap = size - out.tell() - len(row)
            if gap < 140:
                row = row.replace(b"\t91\t", b"\t" + b"0"*gap + b"91\t")
            out.write(row)
            i += 1
    with (work/"labeled").open("xb") as out, (work/"sheet").open("rb") as src:
        out.write(b"id\tvalue\tleft\trate\tpoints\tregion\tindex\tcode\ta\tb\tc\td\te\tf\tg\tshare\n")
        for block in iter(lambda: src.read(1048576), b""):
            out.write(block)
    with (work/"text").open("xb") as out:
        block = b"".join(b" ".join(f"term{(i*127+j*19)%4093}".encode() for j in range(12))
                         + b"\n" for i in range(4093))
        out.write(block * (size//len(block)))
        tail = block[:size % len(block)]
        if tail:
            out.write(tail[:-1] + b"\n")
    (work/"empty").touch(exist_ok=False)


def inputs(work):
    write_tables(work)
    files = {}
    for name in sorted({src for src, _, _ in JOBS.values()}):
        path = work/name
        with path.open("rb") as file:
            rows = sum(part.count(b"\n") for part in iter(lambda: file.read(1048576), b""))
        files[name] = dict(size=path.stat().st_size, rows=rows, sha256=paired.digest(path))
    fixture = {}
    for key, cmd in commands().items():
        with (work/cmd["stdin"]).open("rb") as file:
            out = subprocess.check_output(["gawk", *cmd["Blood"][1:]], stdin=file,
                                          env={"LC_ALL": "C", "PATH": os.defpath}, timeout=60)
        if key in ("count", "freq", "groupby"):
            out = b"\n".join(sorted(out[:-1].split(b"\n"))) + b"\n"
        fixture[key] = dict(count=out.count(b"\n"), sha256=sha256(out).hexdigest())
        if key in ("freq", "groupby"):
            fixture[key]["unordered"] = True
        print(key, fixture[key]["count"], "lines checked", flush=True)
    return files, fixture


class Matrix(paired.Study):
    def build(self, work, frozen):
        tools, pins, info = super().build(work, frozen)
        for name in PROGRAMS.values():
            path = frozen/"examples"/(name + ".pig")
            exe = work/name
            pins[path] = info["sources"][name] = paired.digest(path)
            subprocess.run([frozen/"slop", "build", path, *paired.FLAGS, "-o", exe], check=True)
            tools[name] = exe
            pins[exe] = paired.digest(exe)
            info["binaries"][name] = [pins[exe], exe.stat().st_size]
        return tools, pins, info


REVISION = "4a85525e5a9061c2be4cd4d5cc3afcd9ac04b0fc"
PINS = {
    "compiler_image": "3fa7b96fc0ea07682ecbfa9c0ed2aed7e2b4ddcf412471179eabb438fc03f45c",
    "sources": "a3b77ae6e27bd96907dc9ddc11d13f3a37888fa8d17f9c860bd8b39fc79673f4",
    "binaries": "48cab11ac045363fef6d20a5de38ede606fa2cf7776d845d1ff2dd7aa6f7ce76",
    "inputs": "4335fa38310ccdc761714092acb44ae38e9c903b16ee3cd95911afbb152899f9",
    "fixture": "27766c7a10b3a1a010f3cf257c138e25be2da1baf08ce0183035934b9f014364",
    "commands": "ad50833451bffe9c3454e73f33f4ca9af7b0ccebfff26c11699d18244ffce9c2"
}

study = Matrix(ARCHIVE, REVISION, PINS, "lfields", "bawk", JOBS, commands, inputs)
checked = study.checked
export = study.export

if __name__ == "__main__":
    study.run(__doc__)
