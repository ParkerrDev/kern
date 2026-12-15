"""Exercise short encodings against the direct and frame-only backends."""
from pathlib import Path
import operator
import struct
import subprocess
import tempfile

from evaluation.conformance.arithmetic import div
import literal_masks
from call_registers import TARGETS, replay_model
from loop_registers import HIGH, LOW, ROOT, TRAP, compile_pair, execute, require


def compare(work, arch, source, expected, prefix=b""):
    images = compile_pair(work, arch, source, profiles=True)
    runner = dict(TARGETS)[arch]
    if prefix:
        for path in images:
            result = subprocess.run([*runner, path], capture_output=True, timeout=10)
            require((result.returncode, result.stdout, result.stderr) == (2, prefix, TRAP), result)
    else:
        execute(images, runner, expected)
    return images[0].read_bytes(), images[-1].read_bytes()


def options(work):
    path = work/"program.kn"
    path.write_text("task { proc main(){ return 0; } }")
    for flags in (["--opt"], ["--opt", "--io", "--opt"]):
        result = subprocess.run([ROOT/"kern", "build", path, *flags, "-o", work/"bad"],
                                capture_output=True, timeout=5)
        require(result.returncode != 0 and not (work/"bad").exists(), result)


def scalar_globals(work, arch):
    # The task prefix takes eight bytes. The pad ends just before the
    # last aligned disp8 and the first disp32. A call changes both.
    src = """task {
      var a;
      buf gap[103];
      var b;
      var c;
      proc update(x) { b=b+x; c=c-1; return b+c; }
      proc main() {
        a=41; b=-2; c=9;
        gap[102]=123;
        number(1,b+update(a));
        number(1,b); number(1,c); number(1,gap[102]);
        return 0;
      }
    }"""
    plain,opt = compare(work,arch,src,b"45398123")
    compare(work,arch,"task {var g; proc main(){g=9223372036854775807;"
            "byte(1,97);g=g+1;return 0;}}",None,b"a")
    if arch!="x86_64":
        return
    # Input alignment moves the scalar after the buffer to a new page.
    aligned = """task {buf incoming[65536]; var marker:u64;
      proc main(){
        marker=18446744073709551615u;
        number(1,read(0,incoming,0,1));
        number(1,bitcast_i64(marker));
        return 0;
      }
    }"""
    before,after = compare(work,arch,aligned,b"0-1")
    for op in (0x8b,0x89):
        direct = bytes((0x49,op,0x87))+struct.pack("<I",4096+65536)
        require(direct in after and direct not in before,(op,"aligned scalar"))
    # Check the maximal offset without allocating the 512 MiB mapping.
    large = """task {buf pad[536870896]; var x;
                     proc main(){x=pad[0]; number(1,x);return 0;}}"""
    last = compile_pair(work,arch,large,profiles=True)
    for off in (8,120,128,536870904):
        wide = struct.pack("<I",off)
        before,after = (plain,opt) if off<256 else (last[0].read_bytes(),last[-1].read_bytes())
        for op in (0x8b,0x89):
            indirect = b"\x49\x8d\x97"+wide+bytes((0x48,op,0x02))
            direct = bytes((0x49,op,0x47,off)) if off<128 else bytes((0x49,op,0x87))+wide
            require(indirect in before and indirect not in after,(off,op,"indirect"))
            require(direct in after and direct not in before,(off,op,"direct"))


def immediates(work, arch):
    for n in (-129, -128, -1, 0, 1, 127, 128):
        body = f"number(1,x+{n}); number(1,x-{n}); number(1,x*{n}); if x<{n} {{byte(1,46);}}"
        src = ("task {proc f(x){" + body + "return 0;} proc main(){f(-25);f(33);return 0;}}")
        answer = "".join(f"{x+n}{x-n}{x*n}" + ("." if x<n else "") for x in (-25,33))
        plain, opt = compare(work, arch, src, answer.encode())
        if arch == "x86_64" and -128 <= n <= 127:
            for opcode in ("4883c0", "4883e8", "486bc0", "4883f8"):
                pattern = bytes.fromhex(opcode) + bytes([n & 255])
                require(pattern in opt and pattern not in plain, (n, opcode))
    for x, expr in ((HIGH, "+1"), (LOW, "+-128"), (LOW, "-127"), (LOW, "*-1"), (HIGH,"*127")):
        src = f"task {{proc f(x){{return x{expr};}} proc main(){{number(1,f({x}));return 0;}}}}"
        compare(work, arch, src, None)


def masked_shift(work, arch):
    if arch != "x86_64":
        return
    literal_masks.check(work)
    for mask in (-2147483649, -2147483648, -1, 1, 2147483647, 2147483648):
        for shift in ("shr", "ushr"):
            for n in (0, 31, 63, 64):
                x = -50
                src = (f"task {{proc f(x){{var a=x; while true{{return bit(a,{mask})+{shift}(a,{n});}}"
                       f"return 0;}} proc main(){{number(1,f({x}));return 0;}}}}")
                right = (x if shift == "shr" or n == 0 else x % 2**64) >> n
                answer = (x & mask) + right
                valid = n < 64 and LOW <= answer <= HIGH
                plain, opt = compare(work, arch, src, str(answer).encode() if valid else None)
                if mask == 2147483647 and n == 31:
                    code = "f9" if shift == "shr" else "e9"
                    pattern = bytes.fromhex("25 ff ff ff 7f 4c 89 c1 48 c1 " + code + " 1f 48 01 c8 0f 80")
                    require(pattern in opt and pattern not in plain and
                            b"\x48"+pattern not in opt, shift)
    src = (f"task {{proc f(x){{var a=x; while true{{return bit(a,1)+shr(a,0);}}"
           f"return 0;}} proc main(){{number(1,f({HIGH}));return 0;}}}}")
    compare(work, arch, src, None)


def indices(work, arch):
    for base, byte, i in ((LOW,255,0), (HIGH,1,0), (HIGH,255,0), (-256,255,0),
                          (-255,255,0), (-254,255,0), (0,2,0), (1,0,0), (0,1,1)):
        index = base+byte
        src = f"""task {{ words w[2]; buf b[1];
          MARK
          proc f(x,y){{let j=y; let a=x; BODY return 0;}}
          proc main(){{b[0]={byte}; w[0]=40;w[1]=41;return f({base},{i});}}
        }}"""
        valid = 0 <= index < 2 and not i
        read = "number(1,w[a+b[j]]);"
        compare(work, arch, src.replace("BODY", read).replace("MARK", ""), str(40+index).encode() if valid else None)
        # Index arithmetic precedes mark. A destination bounds failure follows it.
        src = src.replace("MARK", "proc mark(){byte(1,46);return 9;}")
        body = "w[a+b[j]]=mark();"+read
        compare(work, arch, src.replace("BODY", body), b".9" if valid else None,
                b"." if not i and index <= HIGH and not valid else b"")
    for idx, value in ((0,0), (1,-2147483648), (2,2147483647), (1,2147483648), (3,0), (-1,1)):
        src = f"""task {{words a[3]; proc f(x){{var i=x;var j=0;
          while j<1 {{a[i]={value}; i=a[i];j=j+1;}}return i;}}
          proc main(){{number(1,f({idx}));return 0;}}}}"""
        compare(work, arch, src, str(value).encode() if 0 <= idx < 3 else None)


def encodings(work, arch):
    src = """task { words a[2]; buf b[2];
      proc f(x,y){
        var j=y; var i=x; var k=0;
        while j<1 { k=a[i+b[j]]; i=b[j]; a[i]=0; j=j+1; }
        return k;
      }
      proc main(){ b[0]=1; a[1]=79; number(1,f(0,0)); return 0; }
    }"""
    plain, opt = compare(work, arch, src, b"79")
    require(len(opt) < len(plain), "shorter load and store forms")
    if arch == "x86_64":
        # ADD directly into the unsigned comparison, two retargeted loads,
        # and a zero immediate store through the newly assigned index.
        patterns = [bytes.fromhex(p) for p in ("4801c8483d020000000f83", "4d8b94c708000000",
                                               "470fb68c0718000000", "4bc784cf0800000000000000")]
    else:
        patterns = [struct.pack("<II", 0xab010000, 0xd2800102)]
        patterns += [struct.pack("<I", w) for w in (0xf860784b, 0x3869684a, 0xf82a785f)]
    for pattern in patterns:
        require(pattern in opt and pattern not in plain, (arch, pattern.hex()))


def registers(work, arch):
    mask = 2**64-1
    ops = {"bor":operator.or_, "bit":operator.and_, "bxor":operator.xor,
           "wrap_add":operator.add, "wrap_sub":operator.sub, "wrap_mul":operator.mul}
    for name, op in ops.items():
        for memory in (False, True):
            values = [mask-17*i for i in range(11)]
            init = "".join(f"var r{i}={v}u;" for i,v in enumerate(values))
            body = ""
            for dst in range(11):
                src = (dst+3)%11
                rhs = "a[j]" if memory else f"r{dst}"
                body += f"r{dst}={name}(wrap_add(r{src},r{src}),{rhs});"
                values[dst] = op(values[src]*2 & mask, 259 if memory else values[dst]) & mask
            show = "".join(f"number(1,r{i});byte(1,10);" for i in range(11))
            program = f"""task {{ words a:u64[2]; proc f(){{var j=0; {init}
              while j<1 {{ {body} j=j+1; }} {show} return 0;}}
              proc main(){{ a[0]=259u;return f()+i64(bit(a[0],0u)); }} }}"""
            compare(work, arch, program, "".join(f"{n}\n" for n in values).encode())
    init = "".join(f"let a{i}=x+{i};" for i in range(40))
    total = "+".join(f"a{i}" for i in range(40))
    program = f"""task {{ proc f(x){{{init} byte(1,46); return {total};}}
      proc main(){{ number(1,f(5));return 0; }} }}"""
    compare(work, arch, program, b".980")


def slice_arguments(work, arch):
    source = """task {
      buf a[257]; buf b[514];
      proc group(x,y,n) {
        number(1,cmpbytes(a,x,b,y,n));
        number(1,sadbytes(a,x,b,y,n));
        copybytes(b,y,a,x,n);
        number(1,cmpbytes(a,x,b,y,n));
        number(1,findbyte(b,y,n,53));
        number(1,rfindbyte(b,y,n,53));
        number(1,countbyte(b,y,n,53));
        number(1,parse64(b,y,n));
        number(1,utf8(b,y,n));
        number(1,sum64(a,128,8));
        number(1,wrap_sum64(a,128,8));
        return 0;
      }
      proc main() {
        a[127]=53; b[128]=51;
        return group(127,128,1);
      }
    }"""
    plain,opt = compare(work,arch,source,b"1201281281512900")
    if arch=="x86_64":
        # Two distinct bases and lengths, three distinct frame arguments.
        args = bytes.fromhex("49 8d bf 08000000 be 01010000 48 8b 55 20 "
                             "49 8d 8f 10010000 41 b8 02020000 4c 8b 4d 18 4c 8b 55 10")
        require(opt.count(args)==3 and args not in plain, "direct slice registers")

    # Effects can nest inside any of the scalar arguments. Preserve
    # their order, including output before a failed range check.
    task = """task {buf a[257]; buf b[514];
      proc mark(x) {number(1,x); return x;}
      proc main() {a[1]=42; b[2]=42;
        number(1,cmpbytes(a,mark(1),b,mark(2),mark(3)));
        number(1,cmpbytes(a,findbyte(a,0,4,42),b,findbyte(b,0,4,42),1));
        return 0;
      }}"""
    compare(work,arch,task,b"12300")
    compare(work,arch,task.replace("mark(3)","mark(257)"),None,b"12257")
    for v in (-1,-128,-129,-2147483648,2147483648):
        bad = source.replace("a,x,b,y,n",f"a,{v},b,y,n",1)
        compare(work,arch,bad,None)

    # The sixteenth local fits a short displacement. The next
    # needs the full frame offset. Both must reference the same bytes.
    locals_ = "".join(f"var f{i}={i};" for i in range(1,18))
    total = "+".join(f"f{i}" for i in range(1,16))
    far = f"""task {{ buf a[257]; buf b[514];
      proc main() {{
        {locals_} a[16]=73; b[17]=42;
        number(1,cmpbytes(a,f16,b,f17,1));
        number(1,{total}); return 0;
      }}
    }}"""
    _,opt = compare(work,arch,far,b"1120")
    if arch=="x86_64":
        require(bytes.fromhex("48 8b 55 80") in opt and
                bytes.fromhex("4c 8b 8d 78ffffff") in opt, "signed frame offsets")

    # An outer call with effects must keep its stack even if an
    # inner call used the direct form. Check a handled syntax error.
    recover = """task {buf a[257];
      proc main() {
        a[119]=42;
        try let n=parse64(a,findbyte(a,0,257,42),1) else {
          number(1,errno()); return 0;
        }
        return n;
      }}"""
    compare(work,arch,recover,b"22")


def paired_comparisons(work, arch):
    # A shared position does not imply equal capacities. Check the smaller
    # buffer in each position, including zero-length and invalid requests.
    source = """task {buf a[97]; buf b[131]; buf out[3];
      proc compare(p,n) {
        out[0]=cmpbytes(a,p,b,p,n)+1;
        out[1]=cmpbytes(b,p,a,p,n)+254;
        out[2]=cmpbytes(a,p,a,p,n)+128;
        number(1,out[0]); number(1,out[1]); number(1,out[2]); return 0;
      }
      proc main() { a[96]=1; b[96]=255; return compare(33,64); }
    }"""
    plain,opt = compare(work,arch,source,b"0255128")
    if arch=="x86_64":
        # No duplicate capacity or position. The call still returns a
        # checked status before the result is narrowed to an unsigned byte.
        args = bytes.fromhex("49 8d bf 08000000 be 61000000 48 8b 55 18 "
                             "49 8d 8f 70000000 4c 8b 55 10")
        require(args in opt and args not in plain,"minimum extent")
        for bias in (1,128,254):
            op = b"\x05"+struct.pack("<I",bias)+b"\x59\x48\x81\xf9"
            require(op in opt and op not in plain,"order into byte")
    for n in (0,1,7,8,9,15,16,17,31,32,33,47,48,49,63,64,65,96):
        compare(work,arch,source.replace("33,64",f"{97-n},{n}"),b"0255128" if n else b"1254128")
    for pair in ("98,0","97,1","33,65","-1,0","1,-1","9223372036854775807,2"):
        for operands in ("a,p,b,p","b,p,a,p"):
            bad = source.replace("a,p,b,p",operands,1).replace("33,64",pair)
            compare(work,arch,bad,None)
    # Distinct slots must stay distinct even if both starts are in range.
    other = source.replace("a,p,b,p,n","a,p,b,n,p",1)
    compare(work,arch,other,b"0255128")
    # An out-of-range bias, an extra operation or an invalid destination
    # must still trap. The prior write is observable in every failure.
    for expr in ("cmpbytes(a,p,b,p,n)+0","cmpbytes(b,p,a,p,n)+255",
                 "cmpbytes(b,p,a,p,n)+254+1","(cmpbytes(b,p,a,p,n)+1)*128",
                 "cmpbytes(b,p,a,p,n)+9223372036854775807",
                 "cmpbytes(b,p,a,p,n)+1+9223372036854775807"):
        bad = source.replace("out[0]=cmpbytes(a,p,b,p,n)+1;",f"byte(1,46); out[0]={expr};")
        compare(work,arch,bad,None,b".")
    bad = source.replace("out[0]=", "byte(1,46); out[3]=")
    compare(work,arch,bad,None,b".")


def strided_orders(work, arch):
    program = """task {
      buf a[1033]; buf b[1024]; buf out[1024];
      proc sweep(start,last,n,stride,index) {
        var pos=start; var count=index;
        while pos<=last {
          out[count]=cmpbytes(a,pos,b,pos,n)+1;
          pos=pos+stride; count=count+1;
        }
        number(1,pos); byte(1,47); number(1,count); byte(1,58);
        write(1,out,index,count-index);
        return 0;
      }
      proc main() { BODY return 0; }
    }"""
    # Prefix reduction, packed counters, cursor bins, cached AVX2
    # check, group bounds, fallback sentinel and lane selection.
    patterns = tuple(map(bytes.fromhex,(
        "66 0f d7 c0 66 ff c0 75",
        "66 44 0f 7e c1 3c 01 81 d1 00 01 00 00 66 44 0f 6e c1",
        "48 0f ab f9 84 c0 48 0f 44 ca",
        "80 f9 14 0f 87",
        "c5 fd d7 c8 c5 fd d7 c1",
        "66 45 0f 7e d8 44 29 c7",
        "f7 c1 00 ff 0f 00",
        "41 81 f8 00 20 00 00",
        "42 0f 18 0c ef 42 0f 18 0c ee",
        # Check the alignment gate, five-step probe and both hint sites.
        "4d 6b dd 10 4d 89 f2 4d 29 da",
        "31 d2 f6 c1 01 74 18 89 f8 31 f0 44 09 e8 a8 3f 75 0d "
        "8d 47 d7 24 3f 3c 07 77 04 49 6b d5 05",
        "4c 39 d3 77 1a 42 0f 18 04 1f 42 0f 18 04 1e "
        "49 8d 43 17 85 d2 75 5a 0f 18 04 07 0f 18 04 06",
        "0f 10 14 17 0f 10 1c 16 66 0f 74 d3 66 0f d7 c2 "
        "66 83 f8 ff 48 8d 42 17 0f 42 c2 eb 89",
        "66 0f d7 c8 ff c1 0f bc c9 83 e1 f8 48 8b 04 0f "
        "4c 8b 0c 0e 48 0f c8 49 0f c9 4c 39 c8 0f 84",
        # An isolated reverse pass skips the already equal head.
        # A wide retry records equality and passes only the suffix.
        "41 83 f8 23 75 0a 41 b8 ff ff ff ff 89 d1",
        "41 b8 ff ff ff ff ba 23 00 00 00 3c 01 41 83 d8 00",
        "c5 f8 77 48 83 c7 40 48 83 c6 40 49 83 ea 40",
        "41 80 3b 02 74",
        "49 83 fa 40 77",
        "45 85 db 0f 88",
        "41 83 fb 40 41 0f 43 c8",
        "45 19 c0 41 83 e0 06 41 83 c0 03 41 8d 50 ff",
        "48 ff c1 48 0f bc c9 4a 8d 0c 11 4c 0f 45 d9",
    )))

    def check(body, answer, version=True, source=program, prefix=b""):
        images = compare(work,arch,source.replace("BODY",body),answer,prefix)
        if arch=="x86_64":
            for pattern in patterns:
                require(pattern not in images[0] and (pattern in images[1])==version,
                        (pattern.hex(),body[:120]))

    # Equal, final-byte and earlier differences. Subsequent differences
    # point the other way. Exercise both the window and helper paths.
    body = []
    want = bytearray()
    for n in (0,1,7,8,9,15,16,17,18,31,32,33,34,47,48,49,63,64,65,66,128,256,257):
        step = n+3
        start = 1024-n-2*step
        for i in sorted({0,n//2,n-1}) if n else (0,):
            if n:
                body.append(f"a[{1023-step}]=255; b[{1024-n+i}]=128;")
                if i+1<n:
                    body.append("a[1023]=255;")
            body.append(f"sweep({start},{1024-n},{n},{step},3);")
            want.extend(f"{1024-n+step}/6:".encode())
            want.extend((1,2,0) if n else (1,1,1))
            if n:
                body.append(f"a[{1023-step}]=0; b[{1024-n+i}]=0; a[1023]=0;")
    check("".join(body),bytes(want))
    reverse = program.replace("pos=pos+stride; count=count+1;", "count=count+1; pos=pos+stride;")
    check("b[32]=255; a[98]=1; sweep(0,66,33,33,9);",b"99/12:\xfd\xfe\xff",
          source=reverse.replace("n)+1;","n)+254;"))
    # The output can overwrite the next input. A block of speculative
    # comparisons across successive records would give the wrong answer.
    check("sweep(0,3,33,1,1);",b"4/5:\x01\x02\x02\x02",source=program.replace(" buf out[1024];","").replace("out","a"))

    # The first long comparison can probe CPU features. Check all
    # live loop registers across the probe and the cached helper.
    wide = program.replace("a[1033]; buf b[1024]","a[131088]; buf b[131087]")
    check("b[131086]=1; sweep(0,15,131072,1,0);",b"16/16:"+bytes([1])*15+b"\x00",source=wide)

    # On a cold task all four 16-byte bins in the first group differ.
    # A later matching prefix must retry that record before any store.
    # Cover a later mismatch, an equal record and an opposite sign.
    early = program.replace("1033","252000").replace("1024","252000")
    setup = """var j=0; while j<64 { b[j*512+(j%4)*16]=1; j=j+1; } """
    for op,order in (("a[32832]=128; b[33279]=255;",2),("",1),("b[33279]=1;",0)):
        body = setup+op+" a[33280]=1; sweep(0,163328,512,512,0);"
        expected = b"163840/320:"+bytes(64)+bytes([order,2])+bytes([1])*254
        check(body,expected,source=early)
        if arch=="x86_64":
            for cpu in ("qemu64,avx=off","max,avx2=off","max"):
                execute([work/"optimized"],["qemu-x86_64-static","-cpu",cpu],expected)

    # Alternate a decisive head with a later mismatch and check both
    # sizes of the countdown. Later bytes favor the opposite order.
    for width in (128,255,256,513,768):
        for gap in (2,3,8,9,33):
            body = f"""var j=0;
            while j<320 {{
                let p=j*{width};
                if j>=32 && (j-32)%{gap}==0 {{ a[p+64]=255; b[p+{width-1}]=1; }}
                else {{ b[p+(j%4)*16]=1; a[p+63]=255; }}
                j=j+1;
            }}
            sweep(0,{319*width},{width},{width},0);"""
            want = bytes(2 if j>=32 and (j-32)%gap==0 else 0 for j in range(320))
            check(body,f"{320*width}/320:".encode()+want,source=early)

    # The matching prefix on record 64 retries that record in full.
    # Its answer writes the first byte of record 65. One extra store,
    # or reading the next record too early, changes the result.
    overlap = early.replace(" buf out[252000];","").replace("out","a")
    check(setup+"sweep(0,163328,512,512,33216);",
          b"163840/33536:"+bytes(64)+bytes([1,2])+bytes([1])*254,source=overlap)

    # The probe at record 59 sees a match in the first 16 bytes of
    # record 64. Record 63 then overwrites its first byte. Compare
    # the fresh bytes even when the earlier hint requested byte 23.
    split = overlap.replace("252000","252032")
    code = """var j=0; while j<320 {
        if j==64 { b[j*512+49]=3; } else { b[j*512+33]=1; }
        j=j+1;
    }
    a[63*512+33]=2;
    sweep(33,163361,512,512,32738);"""
    expected = b"163873/33058:"+bytes(63)+bytes([2,2])+bytes(255)
    check(code,expected,source=split)
    if arch=="x86_64":
        for cpu in ("qemu64,avx=off","max,avx2=off","max"):
            execute([work/"optimized"],["qemu-x86_64-static","-cpu",cpu],expected)

    # The first 24 bytes can decide without AVX2. The first missing
    # prefix must retry the same record. Later bytes favor the wrong sign.
    large = early.replace("252000","336000")
    for width in (128,768,769,1024,1025):
        for stop in (24,width-1):
            body = f"""var j=0;
            while j<320 {{
                let p=j*{width};
                if j==287 {{ a[p+{stop}]=1; }}
                else {{
                    if j%2==0 {{ a[p+j%24]=128; b[p+j%24+1]=255; }}
                    else {{ b[p+j%24]=128; a[p+j%24+1]=255; }}
                }}
                j=j+1;
            }}
            sweep(0,{319*width},{width},{width},0);"""
            want = bytes(2 if j%2==0 or j==287 else 0 for j in range(320))
            expected = f"{320*width}/320:".encode()+want
            check(body,expected,source=large)
            if arch=="x86_64" and width==1024:
                for cpu in ("qemu64,avx=off","max,avx2=off","max"):
                    execute([work/"optimized"],["qemu-x86_64-static","-cpu",cpu],expected)

    # Wide records return to the prefix after an isolated helper call.
    # Vary the gap around two decisive heads and the earlier limit of eight.
    # Exercise both an equal record and a difference in the last byte.
    for width in (769,1023,1024,1025):
        for gap in (1,2,3,4,8,9,10):
            body = f"""var j=0;
            while j<320 {{
                let p=j*{width};
                if j==64 {{ b[p+{width-1}]=1; }}
                else {{
                    if j!=64+{gap} {{ a[p+(j%4)*16]=255; }}
                }}
                j=j+1;
            }}
            sweep(0,{319*width},{width},{width},0);"""
            want = bytes(0 if j==64 else 1 if j==64+gap else 2 for j in range(320))
            check(body,f"{320*width}/320:".encode()+want,source=large)

    # Cluster late differences with opposite signs, then try an
    # isolated miss at the final legal start. A shortened helper must
    # still include the last byte and skip no byte after the equal head.
    for width in (128,129,191,192,193,255,256,257,767,768,769,770,1024):
        exact = large.replace("336000",str(320*width))
        body = f"""var j=0;
        while j<320 {{
            let p=j*{width};
            if j==64 || j==67 || j==112 {{
                a[p+64]=128; b[p+65]=255;
            }} else {{
                if j==65 || j==66 || j==319 {{ b[p+{width-1}]=255; }}
                else {{
                    if j!=96 {{ a[p+(j%4)*16]=1; b[p+64]=255; }}
                }}
            }}
            j=j+1;
        }}
        sweep(0,{319*width},{width},{width},0);"""
        orders = bytes(0 if j in (65,66,319) else 1 if j==96 else 2 for j in range(320))
        expected = f"{320*width}/320:".encode()+orders
        check(body,expected,source=exact)
        if arch=="x86_64" and width in (129,768,769):
            for cpu in ("qemu64,avx=off","max,avx2=off","max"):
                execute([work/"optimized"],["qemu-x86_64-static","-cpu",cpu],expected)

    # Keep the original tight allocation as a fallback control.
    # The output span guard checks last-start+1 bytes, even at stride 1024.
    shared = large.replace(" buf out[336000];","").replace("out","a")
    for bins in (2,4):
        check(f"var j=0; while j<64 {{ b[j*1024+(j%{bins})*16]=1; j=j+1; }}"
              "sweep(0,326656,1024,1024,66496);",
              b"327680/66816:"+bytes(64)+bytes([1,2])+bytes([1])*254,source=shared)

    # Give the span guard room. Record 64 writes the decisive byte
    # of record 65. Its next byte would give the opposite answer.
    roomy = shared.replace("336000","400000")
    for lane in (0,7,8,15,16,23):
        index = 65*1024+lane-64
        body = f"""var j=0;
        while j<64 {{ b[j*1024+j%24]=1; j=j+1; }}
        a[65559]=255;
        b[{65*1024+lane+1}]=255;
        sweep(0,326656,1024,1024,{index});"""
        expected = f"327680/{index+320}:".encode()+bytes(64)+bytes([2,2])+bytes([1])*254
        check(body,expected,source=roomy)

    # Check a non-unit order bias with a partial final stride and
    # all 24 first positions. Stop at the first legal batch size.
    for rows in (288,289,290):
        body = f"""var j=0;
        while j<{rows} {{
            let p=29+j*320+j%24;
            if j%2==0 {{ a[p]=128; b[p+1]=255; }}
            else {{ b[p]=128; a[p+1]=255; }}
            j=j+1;
        }}
        sweep(29,{29+(rows-1)*320+13},211,320,17);"""
        want = bytes(255 if j%2==0 else 253 for j in range(rows))
        expected = f"{29+rows*320}/{rows+17}:".encode()+want
        check(body,expected,source=large.replace("n)+1;","n)+254;"))
        if arch=="x86_64" and rows==289:
            for cpu in ("qemu64,avx=off","max,avx2=off","max"):
                execute([work/"optimized"],["qemu-x86_64-static","-cpu",cpu],expected)

    # The first retry writes the decisive byte of the next suffix.
    # Reading the next suffix early or skipping lane 64 reverses its sign.
    for width in (128,211,768,769,1024):
        start = 65*width
        body = f"""var j=0;
        while j<64 {{ b[j*{width}+(j%4)*16]=1; j=j+1; }}
        a[{start-1}]=255;
        b[{start+width-1}]=255;
        sweep(0,{319*width},{width},{width},{start});"""
        expected = f"{320*width}/{start+320}:".encode()+bytes(64)+bytes([2,2])+bytes([1])*254
        check(body,expected,source=shared)
        if width==1024:
            check(body,expected,source=roomy)

    # Force a change of direction after 32 records on AVX2 machines.
    # Make the first unequal lane vary, followed by an opposite sign.
    # Long equal runs return to the helper before one last mismatch.
    mixed = large
    init = """proc prepare(start,n,step,different,bins,rows) {
        var i=0;
        while i<rows {
          let pos=start+i*step;
          if i<different {
            if n<384 { b[pos+(i%bins)*16]=255; }
            else {
              if n<=512 { b[pos+192+(i%bins)*32]=255; }
              else {
                if i==0 { b[pos+128]=255; }
                else { b[pos+320+(i%bins)*16]=255; }
              }
            }
          }
          if i>=32 && i<288 {
            let lane=((i-32)*197%256)*(n-1)/256;
            if i%2==0 { a[pos+lane]=128; b[pos+lane+1]=255; }
            else { b[pos+lane]=128; a[pos+lane+1]=255; }
          }
          if i==rows-1 && rows>=289 { a[pos+n-1]=1; }
          i=i+1;
        }
        sweep(start,start+(rows-1)*step,n,step,0);
        copybytes(a,0,out,320,335680);
        copybytes(b,0,out,320,335680);
        return 0;
      }
      """
    mixed = mixed.replace("proc main()",init+"proc main()")
    cases = []
    want = bytearray()
    widths = [(n,16,5 if n<=512 else 8,320) for n in range(127,1026)]
    for n,bins in ((255,4),(384,4),(512,4),(513,8),(768,8),(769,8),(1024,8)):
        widths.extend((n,d,b,r) for d in (11,12,16,32) for b in (bins-1,bins) for r in (288,289))
    for n,different,bins,rows in widths:
        start = n%16
        step = n+3
        cases.append(f"prepare({start},{n},{step},{different},{bins},{rows});")
        want.extend(f"{start+rows*step}/{rows}:".encode())
        result = bytes(different)+bytes([1])*(32-different)+bytes([2,0])*128
        want.extend(result+bytes([1])*(rows-289)+b"\x02" if rows>=289 else result)
    check("".join(cases),bytes(want),source=mixed)
    if arch=="x86_64":
        for cpu in ("qemu64,avx=off","max,avx2=off","max"):
            execute([work/"optimized"],["qemu-x86_64-static","-cpu",cpu],bytes(want))

    # Output 16 changes input 32. The resulting output 32 then
    # changes input 33. The first 16 results are all less.
    alias = program.replace("1033","45000").replace("1024","45000")
    alias = alias.replace(" buf out[45000];","").replace("out","a")
    init = "".join(f"b[{129*i+(i%8)*16}]=1;" for i in range(16))
    check(init+"sweep(0,41151,129,129,4225);",
          b"41280/4545:"+bytes(16)+bytes([1])*16+bytes([2])*2+bytes([1])*286,source=alias)

    # A conservative estimate may exceed the output size, or last+stride
    # may overflow when the actual final increment fits. Both must run.
    check("sweep(1,4,17,3,1022);",b"7/1024:\x01\x01")
    check(f"sweep(0,1,17,{HIGH},0);",f"{HIGH}/1:\x01".encode())
    check("sweep(-1,-2,-3,-4,0);",b"-1/0:")
    for args in (f"1,1,17,{HIGH},0", "0,1,17,-1,0", "1,3,33,0,1023",
                 "0,1,17,1,1023", "1,2,17,1,-1", "-1,0,1,1,0",
                 "991,992,33,1,0", "1,1,-1,1,0", f"0,1,{HIGH},1,0"):
        check(f"byte(1,46); sweep({args});",None,prefix=b".")

    # Reject near matches with mutable inputs, extra effects, a distinct
    # second start, different arithmetic or a different guard.
    for old,new,answer in (
        ("b,pos,n","b,pos,pos",b"5/2:\x01\x01"),
        ("b,pos,n","b,pos,count",b"5/2:\x01\x01"),
        ("b,pos,n","b,count,n",b"5/2:\x01\x01"),
        ("pos+stride","pos+pos",b"4/2:\x01\x01"),
        ("pos+stride","pos+count",b"4/3:\x01\x01\x01"),
        ("count=count+1","byte(1,46); count=count+1",b"..5/2:\x01\x01"),
        ("n)+1","n)+1+1",b"5/2:\x02\x02"),
        ("pos<=last","pos<last",b"3/1:\x01"),
        ("pos<=last","pos<=count",b"1/0:"),
    ):
        src = program.replace(old,new).replace("var pos=",
            "if n!=17 || last!=3 || stride!=2 { return 1; } var pos=")
        check("sweep(1,3,17,2,0);",answer,False,src)


def deferred_indices(work,arch):
    # A frame slot survives nested calls. Delaying an effect-free read
    # must leave the right-hand side before the destination check.
    source = """task { buf a[6]; words b[6];
      proc report(x) {number(1,x); return x;}
      proc apply(pos) {
        a[pos]=report(report(5));
        b[pos]=report(7);
        number(1,a[pos]); number(1,b[pos]);
        return 0;
      }
      proc main() { return apply(2); }
    }"""
    plain,opt = compare(work,arch,source,b"55757")
    if arch=="x86_64":
        short = bytes.fromhex("48 8b 4d 10 48 81 f9 06000000 0f 83")
        require(short in opt and short not in plain,"direct parameter store")
    for value in (-1,6,4294967296,9223372036854775807):
        invalid = source.replace("apply(2)",f"apply({value})")
        compare(work,arch,invalid,None,b"55")
        compare(work,arch,invalid.replace("a[pos]=","a[1]="),None,b"557")
    compare(work,arch,source.replace("report(5)","report(256)"),None,b"256256")
    compare(work,arch,source.replace("a[pos]=","a[report(pos)]="),b"255757")
    compare(work,arch,source.replace("a[pos]=","a[pos+1]="),b"55707")

    locals_ = "".join(f"var f{i}={i};" for i in range(1,18))
    total = "+".join(f"f{i}" for i in range(1,16))
    far = f"""task {{ buf a[18]; words b[18];
      proc f(x) {{return x;}}
      proc main() {{
        {locals_}
        a[f16]=f(55); b[f17]=f(-33);
        number(1,a[16]); number(1,b[17]); number(1,{total});
        return 0;
      }}
    }}"""
    _,opt = compare(work,arch,far,b"55-33120")
    if arch=="x86_64":
        for word in ("48 8b 4d 80","48 8b 8d 78ffffff"):
            require(bytes.fromhex(word+" 48 81 f9 12000000") in opt,"deferred signed displacement")


def adapters(work, arch):
    runner = dict(TARGETS)[arch]
    source = """task {
  buf b[32];
  proc stream(n) {
    var i=0;
    var z=0;
    let a=3; let c=5; let d=7; let e=11; let f=13; let g=17; let h=19; let j=23;
    while i<n {
      let got=read(0,b,i,read(0,b,31,1));
      if got==0 {return -1;}
      z=z+a+c+d+e+f+g+h+j+b[i]+b[31];
      i=i+1;
    }
    return z;
  }
  proc main(){ number(1,stream(4)); return 0; }
}"""
    images = compile_pair(work, arch, source, profiles=True)
    execute(images, runner, str(sum(b"abcdefgh")+4*98).encode(), b"abcdefgh")
    execute(images, runner, b"-1", b"abc")
    step = bytes.fromhex("49 ff c0" if arch=="x86_64" else "29 05 00 91")
    require(step in images[-1].read_bytes() and step not in images[0].read_bytes(), arch)
    # The final local would occupy the incoming argv register on x86.
    nested = source.replace("proc stream", "proc args(){return argc();} proc stream")
    nested = nested.replace("z=z+a", "z=z+args()+a")
    execute(compile_pair(work, arch, nested, profiles=True), runner,
            str(sum(b"abcdefgh")+4*99).encode(), b"abcdefgh")
    sums = source.replace("z=z+a", "z=z+countbyte(b,0,i+1,98)+sadbytes(b,i,b,31,1)+a")
    execute(compile_pair(work, arch, sums, profiles=True), runner,
            str(sum(b"abcdefgh")+4*100).encode(), b"abcdefgh")


def remainders(work, arch):
    # The mask reduction is only valid below (2^k-1)*2^k. Check the
    # largest fast input, both sides of the branch and negative residues.
    for k in range(2, 32):
        d = (1 << k)-1
        limit = d << k
        values = (LOW, -d-1, -d, -1, 0, d-1, d, d+1, 2*d, limit-1, limit, limit+1, HIGH)
        calls = "".join(f"number(1,f({x}));byte(1,10);" for x in values)
        program = f"task {{proc f(x){{return x%{d};}} proc main(){{{calls}return 0;}}}}"
        expected = "".join(f"{div(x,d)[1]}\n" for x in values)
        plain, opt = compare(work, arch, program, expected.encode())
        if arch=="x86_64":
            shift = bytes.fromhex("48 c1 ea")+bytes([k])+bytes.fromhex("48 39 ca")
            require(shift in opt and shift not in plain, (arch,k))

    # A small multiplier can favor a branch, but x is unrestricted.
    # Force both corrections, the wide fallback and multiplication failure.
    for k in (9, 12, 23, 31):
        d = (1 << k)-1
        for c in (d >> 8, (d >> 8)+1, -3):
            x = (d << k)//abs(c)
            values = (-d, -1, 0, 1, d-1, d, d+1, x-1, x, x+1)
            calls = "".join(f"number(1,f({v}));byte(1,10);" for v in values)
            src = f"task {{proc f(x){{return x*{c}%{d};}} proc main(){{CALLS return 0;}}}}"
            answer = "".join(f"{div(v*c,d)[1]}\n" for v in values)
            _, opt = compare(work, arch, src.replace("CALLS", calls), answer.encode())
            if arch=="x86_64":
                branch = bytes.fromhex("21 c8 01 d0 39 c8 72")
                require((branch in opt) == (1 < c <= d >> 8), (k,c))
            if abs(c)>1:
                compare(work, arch, src.replace("CALLS", f"number(1,f({HIGH}));"), None)

    edge = (LOW, -4294967296, -3, -1, 0, 1, 3, 2147483648, 4294967295, 4294967296, HIGH)
    pairs = [(x,d) for x in edge for d in edge if d and (x,d)!=(LOW,-1)]
    for j, op in enumerate("/%"):
        calls = "".join(f"number(1,f({x},{d}));byte(1,10);" for x,d in pairs)
        body = "var a=x; var b=y; while true {return a"+op+"b;} return 0;"
        source = "task {proc f(x,y){"+body+"} proc main(){CALLS return 0;}}"
        expected = "".join(f"{div(x,d)[j]}\n" for x,d in pairs)
        compare(work, arch, source.replace("CALLS", calls), expected.encode())
        for d in (0,-1):
            compare(work, arch, source.replace("CALLS", f"number(1,f({LOW},{d}));"), None)


def byte_stores(work, arch):
    for i,v in ((0,0),(1,255),(1,256),(1,-1),(2,1),(-1,5)):
        source = f"""task {{ buf b[2];
          proc f(k){{var i=k; while true {{ b[i]={v}; return b[i]; }} return 0;}}
          proc main(){{number(1,f({i}));return 0;}}
        }}"""
        want = str(v).encode() if 0 <= i < 2 and 0 <= v <= 255 else None
        plain, opt = compare(work, arch, source, want)
        if arch=="x86_64" and want:
            store = bytes.fromhex("43 c6 84 07")
            require(store in opt and store not in plain, (i,v))


def far(work, arch):
    if arch != "aarch64":
        return
    # Both bit-test and condition-code guards must keep long forms here.
    body = "x=x+17;"*60000
    for arg, extra in ((HIGH, "0u"), (0, "9223372036854775808u"), (0, "2u")):
        program = ("task {proc f(n,k:u64){var x=0;" + body + "return x+n+i64(k);}"
                   f"proc main(){{number(1,f({arg},{extra}));return 0;}}}}")
        _, opt = compare(work, arch, program, b"1020002" if extra == "2u" else None)
        require(len(opt)>1048576, "short branch control")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        replay_model(work, "Optimized", {
            "propext, Classical.choice, Quot.sound":"frameTag indexGuard globalSlot",
            "propext, Quot.sound":"deferredIndex immediate branch19 branch14 independent maskRemainder signedMask sliceSlot sliceConstant",
            "propext":"double pairedShift sliceArguments", "":"invert",
        })
        options(work)
        for arch, _ in TARGETS:
            for test in (scalar_globals, strided_orders, deferred_indices, paired_comparisons, slice_arguments, adapters, remainders, byte_stores, immediates, masked_shift, indices, encodings, registers, far):
                test(work, arch)
                print(arch, test.__name__, "passed")
