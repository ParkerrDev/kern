"""Run real helpers, reject false laws and check both orientations on both task backends."""
from hashlib import sha256
import json
from pathlib import Path
import random
import struct
import subprocess
import tempfile

from call_registers import replay_model, TARGETS
from evaluation.distance import reuse
from evaluation.distance.inputs import expected
from session import request, session
from word_distance import cases, check, ROOT

MODULE = ROOT/"evaluation/distance/oriented.kn"
SOURCE = MODULE.read_text()
KERN = ROOT/"kern-cross"
MUTANTS = (
    ("a<b ||","a>b ||","E35"),
    ("&& i<j)","&& i>j)","E34"),
    ("m+63","m+64","E33"),
    ("j*(j-1)/2+i","j*(j-1)/2+i+1","E33"),
    ("i!=j && (a","(a","E35"),
    ("j*(j-1)/2+i } else { i*(i-1)/2+j", "j*(j-1)/2 } else { i*(i-1)/2","E35"),
)


def need(test, message):
    if not test:
        raise AssertionError(message)


def check_rules(work):
    replay_model(work,"PairDistance",{"":"reverse_script reverse_distance same_result "
                                         "min_script empty_cost min_bounds step exists_minimum "
                                         "script_limit stored_distance exclusive complete "
                                         "cheapest twice columns offset monotone below bounded separate injective"})
    prefix = work/"dispatch.kn"
    prefix.write_text(SOURCE.split("task {")[0])
    manifest = json.loads(subprocess.check_output([KERN,"assumptions",prefix],timeout=15))
    need(manifest["source"]==prefix.read_text() and not manifest["foreign"], "helper input")
    names = ["unique","self_pair","expensive","ties","symmetric","valid_slot","collision"]
    need([x["name"] for x in manifest["declarations"]]==names,"helper inventory")
    need(all(not x["closure"] and not x["direct"] for x in manifest["declarations"]),"assumptions")
    script = subprocess.check_output([KERN,"smt",prefix],timeout=10)
    # Replay both earlier solver scripts. Range analysis now discharges seven
    # additional overflow guards for stripes and the two pair_slot branches.
    old = (MODULE.parent/"history/dispatch.smt2").read_bytes()
    histories = [
        (old, reuse.PLAN["queries"], (5,29,33),
         "7f12372c0bb1998b21eac1166d8bb716ec2ea8fa4d3921a035157268f0d7e7f3"),
        ((MODULE.parent/"history/dispatch-30.smt2").read_bytes(), 30, (3,23,27),
         "9c5275f873ac50b4f480d9a744657939b466377302784ad2588cee20c483eda4"),
        (script, 23, (2,16,20),
         "90235f3acf647eb47a0f4a892673cf85dd5f2a4b333b61e76da0cb5352cca7b3"),
    ]
    for data, count, witnesses, pin in histories:
        need(sha256(data).hexdigest()==pin,"review solver script")
        need(data.count(b"(check-sat)")==count,"changed proof obligations")
        (work/"proof.smt2").write_bytes(data)
        answers = subprocess.check_output([ROOT/".venv/bin/z3","-smt2",work/"proof.smt2"],timeout=10)
        verdicts = [b"sat" if i in witnesses else b"unsat" for i in range(1,count+1)]
        need(answers.split()==verdicts,("solver replay",answers))
    print(len(names),"laws and",histories[-1][1],"current solver checks")


def fail_closed(work):
    file = work/"test.kn"
    app = work/"checked"
    args = ("test.kn","--io","--opt")
    with session(KERN,work) as proc:
        file.write_text(SOURCE)
        need(request(proc,"check",*args)=="miss","first check must verify")
        need(request(proc,"build",*args,"-o","checked")=="hit","identical proof must reuse")
        good = app.read_bytes()
        for left,right,code in MUTANTS:
            need(SOURCE.count(left)==1,left)
            file.write_text(SOURCE.replace(left,right))
            request(proc,"build",*args,"-o","checked",error=code)
            need(app.read_bytes()==good, "failed build replaced artifact")
            file.write_text(SOURCE)
            need(request(proc,"check",*args)=="miss", "invalidated proof survived")
        request(proc,"check",*args,"--no-solver",error="E47")
    print(len(MUTANTS),"rejected mutations, previous bytes preserved and cache cleared")


def length_grid(work,arch,prefix):
    # Exercise the actual helper calls and signed cost products in machine
    # code. Emit both decisions so a dropped or duplicated pair cannot pass.
    source = work/"lengths.kn"
    source.write_text(SOURCE.split("task {")[0]+"""task {
  buf counts:Distance[1025];
  buf row[1025];
  proc main() {
    if pair_slot(127,126)!=8127 || pair_slot(0,0)!=-1 { return 1; }
    if stripes(-1)!=-1 || stripes(1025)!=-1 { return 2; }
    var m=0;
    while m<len(counts) {
      counts[m].value=stripes(m);
      m=m+1;
    }
    m=0;
    while m<len(counts) {
      var n=0;
      while n<len(counts) {
        let a=counts[m].value*n;
        let b=counts[n].value*m;
        row[n]=0;
        if owns(0,1,a,b) { row[n]=1; }
        if owns(1,0,b,a) { row[n]=row[n]+2; }
        n=n+1;
      }
      write(1,row,0,len(row));
      m=m+1;
    }
    return 0;
  }
}
""")
    dest = work/"lengths"
    subprocess.run([KERN,"build",source,"--target",arch,"--io","--opt","-o",dest],check=True,timeout=15)
    grid = subprocess.check_output([*prefix,dest],timeout=30)
    counts = [len(range(0,size,64)) for size in range(1025)]
    need(len(grid)==len(counts)**2,(arch,"dispatch grid size"))
    for m,left in enumerate(counts):
        row = bytes(1 if left*n<=right*m else 2 for n,right in enumerate(counts))
        start = m*len(counts)
        need(grid[start:start+len(counts)]==row,(arch,"wrong decisions for length",m))
    print(arch,len(grid),"ordered length combinations, both decisions checked")


def trace(work,arch,prefix):
    # Observe every scheduled pair, including the packed location and cost.
    # This catches missing pairs even when an unwritten zero would be correct.
    code = SOURCE.replace("let width=arg(j+1,text);", """byte(1,i);byte(1,j);
          number(1,pair_slot(i,j));byte(1,10);
          number(1,blocks[i]*n);byte(1,10);
          let width=arg(j+1,text);""")
    source = work/"trace.kn"
    source.write_text(code)
    dest = work/"trace"
    subprocess.run([KERN,"build",source,"--target",arch,"--io","--opt","-o",dest],check=True,timeout=15)
    rng = random.Random(57139)
    sizes = [0,0,1,63,64,65,127,128,129,1023,1024] + [rng.randrange(131) for _ in range(117)]
    words = [bytes([i+1])*n for i,n in enumerate(sizes)]
    records = bytearray()
    slots = set()
    for i,m in enumerate(sizes):
        for j,n in enumerate(sizes):
            a,b = len(range(0,m,64))*n,len(range(0,n,64))*m
            if (a,i)<(b,j):
                first,last = sorted((i,j))
                position = sum(range(last))+first
                slots.add(position)
                records.extend(bytes((i,j))+f"{position}\n{a}\n".encode())
    need(slots==set(range(8128)),"pair capacity")
    output = subprocess.check_output([*prefix,dest,*words],timeout=30)
    need(output==records+expected(words),(arch,"wrong dispatch or answer"))
    print(arch,len(slots),"unique pairs, orientations, costs and slots")


def builds(work,arch,prefix):
    programs,lines = [],[]
    for mode in ("fast","opt"):
        flags = ["--opt"] if mode=="opt" else []
        dest = work/(arch+mode)
        args = [KERN,"build",MODULE,"--io","--target",arch,*flags]
        subprocess.run([*args,"--map","-o",dest],timeout=15,check=True)
        subprocess.run([*args,"-o",work/"plain"],timeout=15,check=True)
        need(dest.read_bytes()==(work/"plain").read_bytes(),"map changed program")
        data = dest.with_suffix(".kmap").read_bytes()
        rows = list(struct.iter_unpack("<QQ",data[48:-8]))
        need(rows and all(a<b for (a,_),(b,_) in zip(rows,rows[1:])),"nonmonotone offsets")
        lines.append([line for _,line in rows])
        programs.append([*prefix,dest])
    need(lines[0]==lines[1],"profile changed source lines")
    print(arch,"fast and optimized bytes",*[row[-1].stat().st_size for row in programs])
    return programs


def run(work):
    check_rules(work)
    fail_closed(work)
    commands = []
    for arch,prefix in TARGETS:
        commands.extend(builds(work,arch,prefix))
        length_grid(work,arch,prefix)
        trace(work,arch,prefix)
    c = work/"oriented-c"
    subprocess.run(["clang","-O3","-Wall","-Wextra","-Werror",MODULE.with_suffix(".c"),"-o",c],check=True)
    commands.extend([[c],[ROOT/"bench/rust/target/release/oriented"]])
    pairs = sum(check(commands,words) for words in cases())
    for command in commands:
        for bad in (["a","b","a"*1025],["w"]*129):
            result = subprocess.run([*command,*bad],capture_output=True,timeout=10)
            need(result.returncode>0 and not result.stdout,(command,"invalid input"))
        for words in ([],["abc"]):
            need(not subprocess.check_output([*command,*words],timeout=10), "unexpected pair")
    print(len(commands),"programs,",pairs,"distances per program and four input limits")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as directory:
        run(Path(directory))
