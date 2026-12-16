"""Checked byte comparisons and signed or modular word reductions on both targets."""
from pathlib import Path
import json
import subprocess
import shutil
import tempfile

from arm_templates import template_blocks
from call_registers import TARGETS, replay_model
from wide_scan import check as wide_checks
from loop_registers import ROOT, execute, require

PROGRAM = """task {
  buf a[65];
  buf b[65];
  proc at(i) { number(1,i); return i; }
  proc main() {
    if argc()==2 {
      copybytes(a,0,b,0,0);
      number(1,cmpbytes(a,0,b,0,0));
      number(1,sadbytes(a,0,b,0,0));
      number(1,sum64(a,0,0));
      number(1,wrap_sum64(a,0,0));
      number(1,parse64(a,0,1));
      number(1,parse64s(a,0,b,0,0,10));
      number(1,findbyte(a,0,0,1));
      number(1,findbyte(a,0,0,1,1));
      radix64(b,0,a,0,8,4);
    }
    store64(a,1,18446744073709551541u);
    borrow x=a {
      try let z=sum64(x,at(1),at(64)) else { return errno(); }
      number(1,z); byte(1,10);
      number(1,cmpbytes(x,at(0),x,at(1),at(64))); byte(1,10);
      number(1,sadbytes(x,at(0),x,at(1),at(64))); byte(1,10);
      number(1,wrap_sum64(x,1,64)); byte(1,10);
    }
    store64(a,1,9223372036854775808u);
    number(1,sum64(a,1,64)); byte(1,10);
    store64(a,9,18446744073709551615u);
    store64(a,17,1u);
    try let n=sum64(a,1,64) else { number(1,errno()); return 0; }
    number(1,n); return 9;
  }
}"""
EXPECTED = b"164-75\n0164-1\n0164510\n18446744073709551541\n-9223372036854775808\n75"
FIELDS = """layout Item { sum64:i64, cmpbytes:u8, wrap_sum64:u64 }
task {
  buf row:Item[1];
  buf a[8];
  proc main(){
    row[0].sum64=-5;
    row[0].wrap_sum64=8u;
    row[0].cmpbytes=7;
    number(1,row[0].sum64);
    number(1,row[0].wrap_sum64);
    number(1,row[0].cmpbytes);
    borrow x=a { number(1,cmpbytes(a,0,x,0,8)); }
    return 0;
  }
}
"""
ENTRY = {
    "x86_64": """.intel_syntax noprefix
_start:
    call check
    mov edi,eax
    mov eax,60
    syscall
protect:
    mov eax,10
    syscall
    ret
copy_impl:
    mov r10,[rsp+8]
    lea r11,[rip+copy_hint]
    jmp block8
.global copy_plain
copy_plain:
    mov r10,[rsp+8]
    xor r11d,r11d
    jmp block8
sort_words:
    mov r10,[rsp+8]
    mov r11,[rsp+16]
    jmp block6
scan_impl:
    jmp block5
skip_impl:
    jmp block9
sad_impl:
    mov r10,[rsp+8]
    call block7
    jmp status
.global sample_lane
sample_lane:
    push rdi
    mov r10,rsi
    mov r11,rcx
    mov rcx,rdx
    mov r8,rsi
    xor edx,edx
    xor r9d,r9d
    call block0
    pop rsi
    test al,al
    jz .Lequal
    lea eax,[rdi+rcx]
    sub eax,esi
    ret
.Lequal:
    mov rax,-1
    ret
compare_impl:
    mov r10,[rsp+8]
    mov r11,[rsp+16]
    call block0
    jmp status
checked:
    call block1
    jmp status
modular:
    call block2
    jmp status
decimal:
    call block3
    jmp status
fields:
    mov r10,[rsp+8]
    mov r11,[rsp+16]
    call block4
status:
    movsxd rdx,edx
    ret
""",
    "aarch64": """
_start:
    bl check
    mov x8,#93
    svc #0
protect:
    mov x8,#226
    svc #0
    ret
copy_impl:
    b block8
sort_words:
    b block6
scan_impl:
    b block5
skip_impl:
    b block9
sad_impl:
    mov x16,x30
    bl block7
    b status
compare_impl:
    mov x16,x30
    bl block0
    b status
checked:
    mov x16,x30
    bl block1
    b status
modular:
    mov x16,x30
    bl block2
    b status
decimal:
    mov x16,x30
    bl block3
    b status
fields:
    mov x16,x30
    bl block4
status:
    sxtw x1,w1
    ret x16
""",
}


def search_limit(raw,old,new):
    def compare(limit):
        return b"\x48\x81\xf9"+(limit-192).to_bytes(4,"little")
    require(raw.count(compare(old))==1,"search limit missing")
    return raw.replace(compare(old),compare(new))


def protected(work,arch,runner,images,single=False,private=False,short=False):
    arm = arch=="aarch64"
    names = ("cmpbytes","sum64","wrap_sum64","parse64","parse64s","findbyte","radix64","sadbytes","copybytes","find_skip")
    if arm:
        blocks = template_blocks(work,["T"+name.upper() for name in names])
    else:
        code = (ROOT/"native/task/runtime.s").read_text()
    clang = ["clang","--target="+arch+"-linux-gnu","-c"]
    entry = ".text\n.global _start, protect, compare_impl, checked, modular, decimal, fields, scan_impl, skip_impl, sort_words, sad_impl, copy_impl\n"+ENTRY[arch]

    def run(*args):
        subprocess.run(args,cwd=work,timeout=30,check=True)

    for i,name in enumerate(names):
        if arm:
            raw = blocks["T"+name.upper()]
            (work/f"{i}.bin").write_bytes(raw)
        else:
            block = code.split("tx_"+name+":")[1].split("tx_"+name+"_end:")[0]
            header = ".intel_syntax noprefix\n"
            if name in ("findbyte","cmpbytes","wrap_sum64","find_skip"):
                header += code[code.index(".macro tx_byte_range"):code.index("tx_findbyte:")]
            if name in ("sum64","wrap_sum64","copybytes"):
                macro = ".macro copy_spans" if name == "copybytes" else ".macro tx_word_slice"
                header += macro+code.split(macro)[1].split(".endm")[0]+".endm\n"
            (work/"slice.s").write_text(header+".text\n"+block+"\n")
            flags = ["--defsym","TX_SINGLE_SEARCH=1"] if single else []
            if private:
                flags += ["--defsym","TX_PRIVATE_CACHE=1"]
            if short:
                flags += ["--defsym","TX_SHORT_TASK=1"]
            run("as","--64",*flags,"slice.s","-o","slice.o")
            run("llvm-objcopy","-O","binary","-j",".text","slice.o",f"{i}.bin")
            raw = (work/f"{i}.bin").read_bytes()
            if name=="findbyte" and short and not single:
                raw = search_limit(raw,8192,32769)
                (work/f"{i}.bin").write_bytes(raw)
        require(len(raw)>40 and all(blob.count(raw)==1 for blob in images),(arch,name,"helper identity"))
        entry += f'block{i}:\n.incbin "{i}.bin"\n'
    (work/"entry.s").write_text(entry)
    def guard(limit):
        run(*clang,"entry.s","-o","entry.o")
        flags = ["-DTX_SHORT_TASK"] if short else []
        run(*clang,*flags,f"-DSCAN_LIMIT={limit}","-ffreestanding","-fno-stack-protector",
            "-O2","-Wall","-Wextra","-Werror",ROOT/"tests/slices.c","-o","check.o")
        run("ld.lld","-static","-z","noexecstack","entry.o","check.o","-o","guard")
        run(*runner,"./guard")
        if not arm:
            scan_profiles(work)

    if short and not single:
        # The mixed template has four calls. Link the two shorter
        # bounds as well. search_paths checks all three against Slop.
        path = work/"5.bin"
        four = path.read_bytes()
        for limit in (65537,43691,32769):
            path.write_bytes(search_limit(four,32769,limit))
            guard(limit)
    else:
        guard(131073 if single else 8192)


def scan_profiles(work):
    # Replay the identical embedded code with and without usable vector
    # state. Also require the expected feature probes on each executed path.
    emulator = shutil.which("qemu-x86_64-static") or "qemu-x86_64"
    for cpu,xcr,wide in (("qemu64,avx=off",False,False),("max,avx2=off",True,False),("max",True,True)):
        trace = work/"instructions.log"
        subprocess.run([emulator,"-cpu",cpu,"-d","in_asm","-D",trace,"./guard"],
                       cwd=work,check=True,timeout=45)
        text = trace.read_text().lower()
        # Without an integrated disassembler QEMU prints a translated
        # block as consecutive OBJD-T hex lines, sometimes mid-instruction.
        blocks = ["".join(line[7:].strip() for line in block.splitlines() if line.startswith("objd-t:"))
                  for block in text.split("in: ")]
        for op,encoding,expected in (("cpuid","0fa2",True),("xgetbv","0f01d0",xcr),
                                     ("vptest","c4e27d17ed",xcr),
                                     ("vpmovmskb","c5fdd7d5",wide),
                                     ("vpand","c5fddbe1",wide),
                                     ("vpaddq","c5fdd407",wide),
                                     ("vmovdqa","c4c17d7f00",xcr),("vzeroupper","c5f877",xcr)):
            present = op in text or any(bytes.fromhex(encoding) in bytes.fromhex(b) for b in blocks)
            require(present==expected,(cpu,op,expected))
    print("x86_64 baseline, AVX without AVX2 and AVX2 scan, comparison, modular sum and copy paths passed",flush=True)


def compile_task(work,arch,code,opt,error=None):
    source = work/"test.kn"
    source.write_text(code)
    compiler = ROOT/"kern-cross"
    result = work/"program"
    cmd = [compiler,"build",source,"--io","--no-solver","--target",arch,"-o",result]
    if opt:
        cmd.append("--opt")
    out = subprocess.run(cmd,timeout=15,capture_output=True)
    if error:
        require(out.returncode==1 and b": "+error+b" " in out.stderr,(code,out.stderr))
    else:
        require(out.returncode==0,(code,out.stderr))
    return result


def copy_sites(work,opt):
    # The pool pointer and stream continuation must never share the hint.
    job = "proc job(i,n){return i+n;}"
    task = """task {buf a[65536];buf b[65536];JOB
      proc main(){
        a[0]=51; a[65535]=91;
        copybytes(b,0,a,0,65536);
        if b[0]!=51 || b[65535]!=91 {return 3;}
        a[65535]=56;
        copybytes(b,0,a,0,65536);
        if b[65535]!=56 {return 4;}
        GROUP
        return 0;
      }}"""
    for flag in ("", "--workers", "--stream"):
        if opt and flag=="--stream":  # Stream builds exclude --opt.
            continue
        workers = flag=="--workers"
        code = task.replace("JOB",job if workers else "").replace(
            "GROUP","if false {return workers(1,job);}" if workers else "")
        source,exe = work/"copy.kn",work/"copy.bin"
        source.write_text(code)
        cmd = [ROOT/"kern-cross","build",source,"--io","--no-solver","-o",exe]
        if flag:
            cmd.append(flag)
        if opt:
            cmd.append("--opt")
        subprocess.run(cmd,timeout=10,check=True)
        expected = b"\x45\x31\xdb" if flag else b"\x4d\x89\xfb"
        require(exe.read_bytes().count(expected+b"\xe8")==2, ("copy hint",opt,flag))
        if flag!="--stream":
            execute([exe],[],b"")


def search_paths(work,shared,private,single,short,both):
    # All templates have already run against the protected pages.
    # Distinguish early exits from paths reaching either loop back edge.
    emit = "findbyte(a,0,len(a),255)"
    chain = "proc f(){return "+emit+";} proc g(){return f();}"
    cases = [
        (chain,"return g()+g()+g()+g()+g();",5),
        (chain,"return g()+g()+g()+g();",4),
        (chain,"return g()+g()+g();",3),
        ("","return "+emit+";",1),
        ("","return "+emit+"+"+emit+";",2),
        (chain,"return g();",1),
        (chain,"return g()+g();",2),
        (chain,"return g()+f();",2),
        (chain+"proc h(){return f();}","return h()+g();",2),
        (chain,"var i=0; while i<4 {i=i+g();} return i;",None),
        (chain,"var i=0; while g()>i {i=i+1;} return i;",None),
        (chain,"var i=0; while i<4 {let n=g(); if i==1 {return n;} i=i+1;} return i;",None),
        (chain,"var i=0; while i<4 {if i==1 {let n=g(); return n;} i=i+1;} return i;",1),
        (chain,"var i=1; while i>0 {if i==1 {return i;} else {i=i+g();}} return i;",None),
        (chain,"var i=0; while i<4 {if i==1 {var j=0; while j<4 {j=j+g();} return j;} i=i+1;} return i;",None),
        (chain,"let n=g(); var i=0; while i<2 {i=i+1;} return n+i;",1),
    ]
    limits = {1:both,2:search_limit(short[0],32769,65537),
              3:search_limit(short[0],32769,43691),4:short[0]}
    scans = (shared[0],private[0],single,*limits.values())
    comparisons = (shared[1],private[1],short[1])
    require(len(set(scans))==7 and len(set(comparisons))==3,"missing specialization")
    for procs,body,count in cases:
        code = "task {buf a[131073];"+procs+" proc main(){"+body+"}}"
        for opt in (False,True):
            blob = compile_task(work,"x86_64",code,opt).read_bytes()
            wanted = limits.get(count,private[0])
            require([b for b in scans if b in blob]==[wanted if opt else shared[0]],
                    (body,opt,"scan selection"))
    rows = subprocess.check_output([ROOT/"slop-cross","symbols",work/"test.kn","--io","--no-solver"],timeout=10)
    procedures = {r["name"] for r in map(json.loads,rows.splitlines()) if r["kind"]=="proc"}
    require(procedures=={"main","f","g"},"search metadata changed symbol kind")
    cmp = "cmpbytes(a,0,a,0,len(a))"
    pair = "proc p(){return "+cmp+";} proc q(){return p()+p();}"
    for body,count in (
            ("return q()+p();",3), ("return q()+q();",4),
            ("return q()+q()+p();",5),
            ("var i=0; while i<2 {i=i+q()+1;} return i;",None),
            ("var i=0; while q()>i {i=i+1;} return i;",None),
            ("var i=0; while i<2 {if i==1 {return q();} i=i+1;} return i;",2)):
        code = "task {buf a[4096];"+pair+"proc main(){let n="+emit+";"+body.replace("return ","return n+")+"}}"
        blob = compile_task(work,"x86_64",code,True).read_bytes()
        # The scan occurs once, including when comparisons can repeat.
        bounded = count is not None and count<=4
        short_task = bounded and count<4
        require((both if short_task else single) in blob and
                (short[1] if short_task else private[1]) in blob,(body,"mixed dispatch"))
        code = "task {buf a[4096];"+pair+"proc main(){"+body+"}}"
        blob = compile_task(work,"x86_64",code,True).read_bytes()
        require((short[1] if bounded else private[1]) in blob,(body,"comparison bound"))
    expr = emit+"+"+cmp
    job = "proc job(i,n){return "+expr+"+i+n;}"
    workers = job+"proc main(){return workers(1,job);}"
    main = "proc main(){return "+expr+";}"
    source,exe = work/"shared.kn",work/"shared"
    for flag,body in (("--workers",workers),("--net",main)):
        header = "task net" if flag=="--net" else "task"
        source.write_text(header+" {buf a[8192];"+body+"}")
        subprocess.run([ROOT/"slop-cross","build",source,"--io",flag,"--opt","--no-solver",
                        "-o",exe],timeout=10,check=True)
        blob = exe.read_bytes()
        require(all(blob.count(b)==1 for b in shared),(flag,"missing synchronized helpers"))
        require(all(b not in blob for b in (*private,single,*short,both)),(flag,"private helper escaped"))
    # Stream code must use the synchronized helpers. It still rejects
    # the optimizing profile and calls with restricted nested effects.
    for op,helper in ((emit,shared[0]),(cmp,shared[1]),(expr,None)):
        code = "task {buf a[8192];proc main(){return "+op+";}}"
        source.write_text(code)
        cmd = [ROOT/"slop-cross","build",source,"--io","--stream","--no-solver","-o",exe]
        subprocess.run(cmd,timeout=10,check=True)
        blob = exe.read_bytes()
        require(blob.startswith(b"KSM1"),("missing stream header",op))
        require(all(blob.count(b)==int(helper is None or b==helper) for b in shared),
                ("stream synchronized helpers",op))
        require(all(b not in blob for b in (*private,single,*limits.values(),short[1])),
                ("private stream helper",op))
        for invalid,extra in ((code,["--opt"]),(code.replace("a,0,","a,argc(),"),[])):
            source.write_text(invalid)
            result = subprocess.run([*cmd,*extra],timeout=10,capture_output=True)
            require(result.returncode==1 and b"E70" in result.stderr and exe.read_bytes()==blob,
                    ("rejected stream",op,extra))


def input_layout(work,opt):
    def run(source,capacity,data=b""):
        exe = compile_task(work,"x86_64",source,opt)
        blob = exe.read_bytes()
        entry = int.from_bytes(blob[24:32],"little")
        size = int.from_bytes(blob[entry-16:entry-12],"little")
        require(size==capacity,("input layout",size,capacity,source))
        out = subprocess.run([exe],input=data,capture_output=True,timeout=10)
        require((out.returncode,out.stdout,out.stderr)==(0,b"",b""),(out,source))

    # Adjacent globals and the last byte remain addressable. At the cap
    # the optional padding must never displace a working dispatch slot.
    limit = 1<<29
    for n in (65535,65536,65537,limit-4098,limit-4097,limit-4096,limit-9,limit-8):
        code = f"""task {{
          buf data[{n}];
          proc main() {{
            if read(0,data,{n-1},1)!=1 {{return 1;}}
            if data[{n-1}]!=89 {{return 2;}}
            if findbyte(data,{n-2},2,89)!={n-1} {{return 3;}}
            return 0;
          }}
        }}"""
        start = 4096 if opt and 65536<=n<limit-4096 else 8
        run(code,min(limit,start+n+1),b"Y")

    # Comments, strings and a name ending in read are not calls. Only
    # the first eligible read may shift the suffix of the symbol table.
    source = """task {
      buf other[65536]; buf small[3]; buf incoming[65537]; var x; buf last[65536];
      proc before() { return incoming[0]; }
      proc main() {
        # read(0,other,0,1)
        // read(0,other,0,1)
        let thread=0;
        if is(other,0,"read(0,other,0,1)") {return 1;}
        if read(0,small,0,1)!=1 {return 2;}
        x=101;
        if read( thread, # a descriptor
                 incoming,0,1)!=1 {return 3;}
        if read(0,last,65535,1)!=1 {return 4;}
        if small[0]!=65 || before()!=66 || x!=101 || last[65535]!=67 {return 5;}
        return 0;
      }
    }"""
    run(source,3*65536+(4096 if opt else 16)+16,b"ABC")
    for call,extra in (("read(thread+0,incoming,0,1)",4096),("read(thread,other,0,1)",4120)):
        code = source.replace("read( thread, # a descriptor\n                 incoming,0,1)",call)
        if "other" in call:
            code = code.replace("before()!=66","before()!=0 || other[0]!=66")
        run(code,3*65536+(extra if opt else 32),b"ABC")


def dispatch_layout(work,opt):
    for size in (4093,536870903,536870904):
        for order in ("cmp", "scan", "compare_first", "scan_first"):
            cache_sites(work,opt,size,order)


def cache_sites(work,opt,size,order):
    compare = f"""
        if cmpbytes(a,1,a,0,1024)!=0 {{return 4;}}
        if cmpbytes(a,{size-1024},a,0,1024)!=1 {{return 5;}}"""
    scan = f"""
        if findbyte(a,0,1024,1)!=1024 {{return 1;}}
        if findbyte(a,{size-1024},1024,83)!={size-1} {{return 2;}}"""
    calls = {"cmp":compare, "scan":scan, "compare_first":compare+scan, "scan_first":scan+compare}

    source = f"""task {{
      buf a[{size}];
      proc main() {{
        a[{size-1}]=83;
        {calls[order]}
        if a[{size-1}]!=83 {{return 3;}}
        return 0;
      }}
    }}"""
    exe = compile_task(work,"x86_64",source,opt)
    execute([exe],[],b"")
    blob = exe.read_bytes()
    entry = int.from_bytes(blob[24:32],"little")
    capacity = int.from_bytes(blob[entry-16:entry-12],"little")
    require(capacity==min(536870912,size+9),("private byte",size,capacity))
    load = b"\x4d\x8d\x8f"+(size+8).to_bytes(4,"little") if size+8<536870912 else b"\x45\x31\xc9"
    if order!="cmp":
        require(blob.count(load+b"\xe8")==2,("two scan sites",size))
    compare_load = b"\x4d\x8d\x9f"+(size+8).to_bytes(4,"little") if size+8<536870912 else b"\x45\x31\xdb"
    if order!="scan":
        require(blob.count(compare_load+b"\xe8")==2,("two comparison sites",size))


def checks(work,arch,runner):
    images = []
    for opt in (False,True):
        if arch=="x86_64":
            input_layout(work,opt)
            dispatch_layout(work,opt)
            copy_sites(work,opt)
        path = compile_task(work,arch,PROGRAM,opt)
        execute([path],runner,EXPECTED)
        images.append(path.read_bytes())
        execute([compile_task(work,arch,FIELDS,opt)],runner,b"-5870")
        for code in (
            "task {words a[16];proc main(){number(1,sadbytes(a,0,a,0,8));return 0;}}",
            "task {words a[16];proc main(){number(1,sum64(a,0,8));return 0;}}",
            "layout Item {tag:u8} task {buf a:Item[8];proc main(){number(1,wrap_sum64(a,0,8));return 0;}}"):
            compile_task(work,arch,code,opt,b"E74")
        for body in ("number(1,cmpbytes(a,17,b,0,0));","number(1,cmpbytes(a,1,b,9,8));",
                     "number(1,sadbytes(a,-1,b,0,0));","number(1,sadbytes(a,1,b,0,16));",
                     "number(1,sadbytes(a,0,b,16,1));","number(1,sadbytes(a,0,b,0,-1));",
                     "number(1,wrap_sum64(a,0,15));","number(1,sum64(a,-1,8));",
                     "try let n=sum64(a,0,7) else {return 0;} number(1,n);",
                     "try let n=sum64(a,16,8) else {return 0;} number(1,n);",
                     "store64(a,0,9223372036854775807u); store64(a,8,1u); number(1,sum64(a,0,16));"):
            code = "task {buf a[16];buf b[16];proc main(){b[0]=0;if b[0]!=0 {return 9;}"+body+"return 0;}}"
            execute([compile_task(work,arch,code,opt)],runner,None)
        for error,body in (
            (b"E78","let n=sum64(a,0,8);number(1,n);number(1,errno());"),
            (b"E78","try sum64(a,0,16) else {return 1;}"),
            (b"E78","try let n=wrap_sum64(a,0,8) else {return 1;} number(1,n);"),
            (b"E78","try let n=sum64(a,0,8) else {number(1,1);} number(1,n);"),
            (b"E10","number(1,sum64(a,0u,8));"),
            (b"E10","number(1,sum64(a,true,8));"),
            (b"E10","number(1,sadbytes(a,0,a,0,8u));"),
            (b"E96","borrow var w=a { w[0]=1; number(1,sadbytes(w,0,a,0,8)); }"),
            (b"E10","number(1,cmpbytes(a,0,a,1==2,8));"),
            (b"E10","number(1,cmpbytes(a,0,a,0,8u));"),
            (b"E12","number(1,wrap_sum64(a,0,8)+1);"),
            (b"E12","number(1,sum64(a,0,8)+1u);"),
            (b"E12","number(1,cmpbytes(a,0,a,0,8)+1u);"),
            (b"E03","number(1,sum64(1,0,8));"),
            (b"E03","number(1,cmpbytes(a,0,0,0,8));"),
            (b"E96","borrow var w=a { w[0]=1; number(1,sum64(a,0,8)); }"),
            (b"E96","borrow var w=a { w[0]=1; number(1,cmpbytes(w,0,a,0,8)); }")):
            code = "task {buf a[16];proc main(){"+body+"return 0;}}"
            compile_task(work,arch,code,opt,error)
    if arch=="x86_64":
        require(len(images)==2,"missing scan profile")
        protected(work,arch,runner,images[:1])
        shared = tuple((work/f"{i}.bin").read_bytes() for i in (5,0))
        extra = "number(1,findbyte(a,0,0,1));"
        def variants(scan_count,cmp_count):
            site = "number(1,cmpbytes(a,0,b,0,0));"
            code = PROGRAM.replace(extra,extra*scan_count).replace(site,site*cmp_count)
            blob = compile_task(work,arch,code,True).read_bytes()
            protected(work,arch,runner,[blob],single=scan_count==1,private=True,
                      short=scan_count+cmp_count+1<=4)
            return tuple((work/f"{i}.bin").read_bytes() for i in (5,0))
        private = variants(3,1)
        single = variants(1,3)[0]
        short = variants(2,1)
        protected(work,arch,runner,images[1:],single=True,private=True,short=True)
        search_paths(work,shared,private,single,short,(work/"5.bin").read_bytes())
    else:
        protected(work,arch,runner,images)
    print(arch,"slice types, errors, status, evaluation order and protected pages passed",flush=True)


def examples(work, arch, runner):
    source = ROOT/"examples/slice_bounds.kn"
    laws = source.with_suffix(".laws.kn")
    dest = work/"bounds"
    options = ["--strict","--laws",laws,"--target",arch]
    compiler = ROOT/"kern-cross"
    subprocess.run([compiler,"build",source,*options,"-o",dest],timeout=20,check=True)
    high = 2**63-1
    for cap,pos,size in [(0,0,0),(8,0,8),(2,-1,3),(8,8,0),(7,8,0),(high,high,1),
                         (high,high-4,4),(-1,0,0),(high,0,-high-1),(high,0,high)]:
        out = subprocess.check_output([*runner,dest,str(cap),str(pos),str(size)],timeout=10)
        want = pos+size if 0<=pos<=cap and 0<=size<=cap-pos else -1
        require(out==f"{want}\n".encode(),(arch,pos,size,out))
    for old,new,reason in (("n > cap - start","n >= cap - start",b"E34"),
                           ("n < 0","n == -1",b"E33")):
        bad = work/"bad.kn"
        text = source.read_text()
        require(text.count(old)==1,"changed mutation site")
        bad.write_text(text.replace(old,new))
        check = subprocess.run([compiler,"check",bad,*options],capture_output=True,timeout=15)
        require(check.returncode>0 and reason in check.stderr,(arch,new,check.stderr))
    task = (ROOT/"examples/sum64.kn").read_text()
    overflow = b"".join((x%(1<<64)).to_bytes(8,"little") for x in (high,1,-1))
    for opt in (False,True):
        exe = compile_task(work,arch,task,opt)
        for args,data,code,output,error in (
            ([],b"",0,b"0\n",b""),([],bytes(65536),0,b"0\n",b""),
            ([],b"!",2,b"",b"incomplete word\n"),([],bytes(65537),2,b"",b"too many words\n"),
            ([],overflow,3,b"",b"signed sum overflow\n"),
            (["wrap"],overflow,0,f"{high}\n".encode(),b""),
            (["wrap"],bytes([255])*8,0,b"18446744073709551615\n",b""),
            (["bad"],b"",2,b"",b"expected wrap\n")):
            check = subprocess.run([*runner,exe,*args],input=data,capture_output=True,timeout=15)
            require((check.returncode,check.stdout,check.stderr)==(code,output,error),
                    (arch,args,len(data),check.returncode,check.stderr))
    print(arch,"strict slice bounds, two rejected mutations and streaming sums passed",flush=True)


def test_slices(work):
    replay_model(work, "ByteRun", {
        "": "shorten",
        "propext, Quot.sound": "extend skip delimiter",
        "propext, Classical.choice, Quot.sound": "bitmap",
    })
    replay_model(work, "FieldScan", {
        "propext": "tally lanes armLane",
        "propext, Quot.sound": "scalar overlap overlapWidth split discard found limit group armPair fitsMask clearNibble popGap armRank armGroup miss earlier later operands requiredColumns orderedTests",
        "propext, Classical.choice, Quot.sound": "bounds compactBound",
    })
    wide_checks(work)
    for arch,runner in TARGETS:
        checks(work,arch,runner)
        examples(work,arch,runner)


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        test_slices(Path(tmp))
