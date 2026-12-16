"""Public unscored checks for the opaque bearer path. No real credentials or sockets."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile

from listing_proofs import ROOT, CONTRACT, digest, need, run

PINS = {
    "native/task/codecs-aarch64.s": "d44baaf22d42030e385e8b8ca4f26605e4269c755146f2bbb836346ab98215f1",
    "native/task/codecs-x86_64.s": "57d9db6efee195e5cf75ec8fcd3b8ac46988cbd9be76892e373dbfd07066f123",
    "src/bitwise.s": "888add6f0c6814147698567da7856750869fe8259965f2cba16da07140104632",
    "src/geometry.s": "0ac0679ae7575a67ab06efc73da3b36efbf7e76a6b8e1558d33478798ab6f6eb",
    "src/icons.s": "0aad8a1a5af2a1caa5ab1c8208605325572cbaa932fea672a18818669fd2255a",
    "src/mesh.s": "e5181ba452ef1669c9f92cecfad5e7b75ceaf96fee110e01b98a5b482cd7c1d3",
    "src/paths.s": "0a2ac1e75b7956862fdee01e6c55d0f6f133f6a2d0bfa34cbc94a0ddaed6e423",
    "src/queries.s": "3783b05e8f43db86b0bc9322a6d96bfc88556c02b79e7a22694e938045382175",
    "src/tables.s": "72ddd9f0b0fee3af6f70d6117e72412d531f3fd1e2bb450c3a217fa9f95829f8",
    "src/lists.s": "51506541178e4ca010a4beaff69afcc92e5fcd6cdea3205a439185b1ec821022",
    "src/verify.s": "207d7df013b427ad8b0f1a3eba6943733b016bda3e7ce41d112a130958b941f0",
    "src/incremental.s": "dcaa257ba157944c40a94cd86abee0d3c9f7ed5a1a0e55081b81f708f0631717",
    "src/dispatch.s": "8829bca62088f944ca62ed7879787de1cbbd9855da8fba174d069396c9fc71a0",
    "src/session.s": "ba09d977fc9467955cda67fb20131bca53aae3c8a4c62d08da630ab018808528",
    "src/native.s": "257f10ae2e5e50fbd4378c5f9627778a75eda31eac7ced1d4254498e979c77e5",
    "src/expr.s": "e4bb7ec053f9fd6ea1ccb86ca5bdfb6596ba16a20d757389bcdaa0b727784eb5",
    "src/arm.s": "7b69fbabd1be0070c934d193e40328bd045310bee0113f3ba4f589437c4426dd",
    "src/bindings.s": "d5c0eafdd5948ca9e6283049ed1aa268638d3b01c9a47fd2e620654b87cf0371",
    "src/lex.s": "0abb1789c2165e90708e035cae6efc716c39c69af6f8719c5427625ef7d8c452",
    "src/assumptions.s": "7f83c045ea427aa9335e4d0afc41643493de19cc2402fa0ff46571fd2de51cff",
    "src/layout.s": "5574e36808f93404a9daa5d602bfb348727673597c042007b459e12c7788473a",
    "src/layout_native.s": "7af350789523fb1f463075971660816a2b64a094d2a27d4ef96e834ec0229cce",
    "src/sequences.s": "ca186238a95b4531f2fb535ac0f8797b95a7d58296c92d6764786b9ee7715d1d",
    "src/order.s": "4c39b0f9c54b3025a052241c222b6c2fca26165fac9e9d8ab2b555bf25a38a5e",
    "src/kern.s": "49e31558f34dd65837e924e06b78cc56f20a3995cf79ef67f253dc8b8ac50f40",
    "src/symbols.s": "a0dd681826807f0b4c2d72478f98cabe9afc8ea96a4164e74b618eceb73f1599",
    "src/function.s": "cc68b8e3a63b08eb2d0c9fdac34a6fc26a8b209c89a827b9d1de5f4e504ad76d",
    "src/naturals.s": "e3a44f08f6facc6194fa71a547bb14ae596fcbd6f78140cbe346f8ff964bf115",
    "src/induction.s": "3feb466e01bd434a49109b2c2527c35b83dd6bee85dd442fc38c440afcc843e8",
    "src/include.s": "52568153fe2dfad421ef08c81d20b72e646b0f69869a4b569ff8dd0e0283417b",
    "src/driver.s": "cfeba281b6177f5ca6890d71e00442b4044d926bccf296a16483abcfe7987ad5",
    "native/task/pool-x86_64.s": "3f742a69300361e6061a0c5c468fc89ef9dda49bd0acf101533f6b7ee3e7606c",
    "native/task/pool-aarch64.s": "8af54c640e94959109f376babd8357ebcd6140f55a40c010b6282236aa2a9e36",
    "src/task_workers.s": "6ace05ecb1c762603f4b1db1e2305993c4b92eb25518237d9ab8ea70a7951847",
    "native/task/runtime.s": "16f4c2f18749ca37759edb7e361ea8a362e8dc74b77386d5643b48e6fd1aab36",
    "native/task/workers-x86_64.s": "63ec2480285e735ace3635838a50a8586d6940a27eb68d5be69cf8d7d6e04087",
    "native/task/workers-aarch64.s": "d33fa51ec59eaf4da4832d1cdda8da5c056096842ee6628f82e984e6ea885034",
    "utilities/lfetch.kn": "1d6593ae996ed169d383f080238186fd89ff200a9672ac8431e1c37210c02f9a",
    "src/task.s": "3b937d57d351c619f56e852ba047c1b06e52f7677bedc99a05ee90896a3bd229",
    "src/task_borrow.s": "733d9571bd090bb81fbe437cd898af6da5b1e75d0539056d39a95a559008c911",
    "src/task_expr.s": "5c297b5a3a3e54aef4f45dce14bfb90d8cb3d96688ad86d60ab7dbf50c62c9b8",
    "src/task_word.s": "604d5c793cfcb33568dbf61f8b7bdf30043c91eab7310e24a883cebb08976bb3",
    "src/task_registers.s": "c36b7a529e4d51e8e2f8262af8c28d6e3fae30744c12ced332f66f167bce4a13",
    "src/task_opt.s": "bdf543fd7ce678875bf37658852850104dd1fd82135f6c4c96a18a5ec7c07fe8",
    "src/task_power.s": "738695bcb735b3810a0d689940b4d3568dcfd05158bf83783992fd8a80da5b8e",
    "src/task_shift.s": "ada443481769232d215fa0cb1629bde6d2f2fbb00623348e58aed7161aae0490",
    "src/task_stream.s": "5d75a83d19d646f5a9add4ef6b45cb1c7816e39f256ad3b124a5a747bb2160a5",
    "src/task_vector.s": "aec8bee176371a2cd4b9238c7e7bffe630a18d8e220a504ee6cff703bdd71a38",
    "native/aarch64/templates.s": "3a6f6523b157659da24cafdd9f39752ff10879643ae0ae4c8fc136ec167e77f4",
    "native/aarch64/ops.inc": "62478a0de6f98b686b1b22ce8637b98f7bbf83c3f41c0057905a05f249a70845",
    "src/task_repeat.s": "a54a0ed12d777e7a690027a6546279b93b8b40ad937c57c9f08987194c2ce91f",
    "src/task_native.s": "48fce2c62641421c6c83c251c84f8f847c82d24e6527c2c2e7129cd1493fb658",
    "src/match.s": "4c737bfa32a968978a2825e38df339dae89db49e65d98693bf2fb9dca32e744e",
    "src/task_index.s": "7226d8425f8fcfeada3285a26d7190309f169a64493bc380c7934b203eafdd39",
    "src/task_float.s": "69a963e9cad7eeda8a45e92a4cc1d3f88dd43a88d2da3271a255ec5780620de0",
    "native/task/float-x86_64.s": "f257fd9f7509498c5db95d63148374754a3a37d8f19e30d3ad46460c73b130ff",
    "native/task/float-aarch64.s": "5cdfcbd352135ced2ce5f3eafff54265f678cd9350b3ef816bcd10e7271c54cc",
    "src/crc.inc": "935d55d32218483f0ba6b40245bd2ae98955cb22a14ddb100028a07d940c106a",
    "native/net/host-x86_64.s": "0fed64ed23b2faa51332acbb5a91f746ba1938a895c3fd515bfe76f37ebdb598",
    "native/net/host-aarch64.s": "e2689b76a0e5c63ef52655bb15beb560f256592f4b858587fe487da866ec220b",
    "native/net/transport-x86_64.s": "4e21c798a14a31b3e5d187ad0a0846424c158560b09f3e7266ac30af4c95936c",
    "native/net/transport-aarch64.s": "b8504ad1d848e3244a667423acc4106ea11429f7dab94a15c6608650635ee3ff",
    "native/net/output-x86_64.s": "34b33a2bc77d19b1e91ca1f2fbef35db501179350b93dda9ccf790acfb63fe36",
    "native/net/output-aarch64.s": "e633f00d2a791c488a038acdccb9414d04ad13775a42aec05eeee47ac55cb2a2",
}
LEAF_MODULES = {
    "x86_64": ("21c2de50b93ebf12878e2c86a8e149b1c2cf4ff0ac158ca0b5999e12757633e4",
               "e2ea95cfd7bd4db760f097f8c55f51de35d8e7cfec95cf4b94975739df6553ad"),
    "aarch64": ("7ffe05ccd0688ae772cceaae9045a50e99304e98263cfbb98474a3c88287f358",
                "13d00f3f7c8f0267920f362e47238d2f77b1eacb6d653883c48a111dd8589c06"),
}
HEAD_MODULES = {
    "x86_64": ("d92b31fe0f7a651c52f6ff942ee5577c6a9cbe99c8528e9e74361ef3f0409c0f",
               "e2ea95cfd7bd4db760f097f8c55f51de35d8e7cfec95cf4b94975739df6553ad"),
    "aarch64": ("157650e227bc5d6c13e391fff5a1b647424475080f964cfd22772ca8faa77e03",
                "13d00f3f7c8f0267920f362e47238d2f77b1eacb6d653883c48a111dd8589c06"),
}
MODULES = {
    "x86_64": ("657a3b95bf38bfd74a39f188953da33cf6c9dc46f2c8e861040ba6eba219c4f8",
               "e2ea95cfd7bd4db760f097f8c55f51de35d8e7cfec95cf4b94975739df6553ad"),
    "aarch64": ("0c364cde8ddc50c35db449309d464302c2d7e57a2d0bde5dd3efd261c5f45503",
                "13d00f3f7c8f0267920f362e47238d2f77b1eacb6d653883c48a111dd8589c06"),
}
LAWS = {
    "LAW-021": "d8a798df0571bae9d78668b3266e215f5dc70d3810de285234318c0f93f2a261",
    "LAW-022": "7ff4768f09e48067433e8f48c9aa626ec49dad3f47220d151f76619b3cd3fff7",
}


def laws(path):
    if path is None:
        path = ROOT/".research/contracts/language_goal_v0_1/formal_laws.md"
        if not path.exists():
            return dict(available=False, sections=LAWS)
    raw = path.read_bytes()
    need(digest(raw) == CONTRACT, "formal laws changed")
    a, b, c = (raw.index(marker) for marker in (b"### LAW-021 ", b"### LAW-022 ", b"## Fault detection"))
    need([digest(raw[a:b]), digest(raw[b:c])] == list(LAWS.values()), "laws changed")
    return dict(available=True, contract=CONTRACT, sections=LAWS, boundaries=[a,b,c])


# Link only these local, socket-free observers to the original host. The
# mock compares the exact token pointer and bytes to an anonymous input fd.
# The five output bytes are dial count, public sends, private sends, first
# connection of a private send, and final state. None is payload or length.
COMMON = r"""
.global signal,alarm,timeout_cancel,cancel_output,net_output,net_transport
.bss
.balign 8
port: .skip 8
stats: .skip 5
.section .rodata
moved: .ascii "HTTP/1.1 307 Temporary Redirect\r\nLocation: https://second.invalid/\r\nContent-Length: 0\r\n\r\n"
moved_end:
done: .ascii "HTTP/1.1 204 No Content\r\n\r\n"
done_end:
second: .ascii "GET / HTTP/1.1\r\nHost: second.invalid\r\nAccept-Encoding: identity\r\nConnection: close\r\n\r\n"
second_end:
.text
"""

X86 = r"""
.intel_syntax noprefix
net_transport:
    cmp edi,2
    je dial
    cmp edi,3
    je receive
    cmp edi,4
    je send
signal:
alarm:
timeout_cancel:
net_output:
    xor eax,eax
    ret
dial:
    inc byte ptr [rip+stats]
    mov [rip+port],r8w
    cmp r8w,444
    jne net_output
    mov rax,-60
    ret
receive:
    lea rdi,[rip+done]
    mov eax,done_end-done
    cmp word ptr [rip+port],447
    jne copy
    lea rdi,[rip+moved]
    mov eax,moved_end-moved
copy:
    cmp rcx,rax
    jb mismatch
    xchg rsi,rdi
    mov rcx,rax
    rep movsb
    ret
send:
    lea rax,[rip+auth_token]
    cmp rsi,rax
    je private_send
    inc byte ptr [rip+stats+1]
    cmp byte ptr [rip+stats],2
    jne first
    cmp rcx,second_end-second
    jne mismatch
    lea rdi,[rip+second]
    repe cmpsb
    jne mismatch
    jmp net_output
first:
    cmp byte ptr [rip+stats+1],2
    jne 1f
    cmp rcx,4
    jne mismatch
    cmp dword ptr [rsi],0x0a0d0a0d
    jne mismatch
1:  cmp word ptr [rip+port],445
    jne net_output
    mov rax,-35
    ret
private_send:
    inc byte ptr [rip+stats+2]
    mov al,[rip+stats]
    mov [rip+stats+3],al
    cmp rdx,1024
    jne mismatch
    test rcx,rcx
    jz mismatch
    cmp rcx,1024
    ja mismatch
    mov r9,rcx
    sub rsp,1040
    xor edi,edi
    mov rsi,rsp
    mov edx,1026
    xor r10d,r10d
    mov eax,17
    syscall
    cmp rax,r9
    je compare
    dec rax
    cmp rax,r9
    jne mismatch
    cmp byte ptr [rsp+r9],10
    jne mismatch
compare:
    lea rdi,[rip+auth_token]
    mov rsi,rsp
    mov rcx,r9
    repe cmpsb
    jne mismatch
    mov rdi,rsp
    mov ecx,130
    xor eax,eax
    rep stosq
    add rsp,1040
    cmp word ptr [rip+port],446
    jne net_output
    mov rax,-28
    ret
cancel_output:
    lea rdi,[rip+auth_token]
    xor eax,eax
    mov ecx,129
    repe scasq
    jne mismatch
    mov al,[rip+auth_state]
    mov [rip+stats+4],al
    mov edi,1
    lea rsi,[rip+stats]
    mov edx,5
    mov eax,1
    syscall
    ret
mismatch:
    mov edi,90
    mov eax,231
    syscall
    ud2
.section .note.GNU-stack,"",@progbits
"""

ARM = r"""
net_transport:
    adr x9,port
    adr x10,stats
    cmp x0,#2
    b.eq dial
    cmp x0,#3
    b.eq receive
    cmp x0,#4
    b.eq send
signal:
alarm:
timeout_cancel:
net_output:
    mov x0,#0
    ret
dial:
    ldrb w11,[x10]
    add w11,w11,#1
    strb w11,[x10]
    strh w4,[x9]
    ldrh w11,[x9]
    cmp w11,#444
    b.ne net_output
    mov x0,#-60
    ret
receive:
    adr x11,done
    mov x0,#(done_end-done)
    ldrh w12,[x9]
    cmp w12,#447
    b.ne copy
    adr x11,moved
    mov x0,#(moved_end-moved)
copy:
    cmp x3,x0
    b.lo mismatch
    mov x12,x0
1:  ldrb w13,[x11],#1
    strb w13,[x1],#1
    subs x12,x12,#1
    b.ne 1b
    ret
send:
    adr x11,auth_token
    cmp x1,x11
    b.eq private_send
    ldrb w12,[x10,#1]
    add w12,w12,#1
    strb w12,[x10,#1]
    ldrb w13,[x10]
    cmp w13,#2
    b.ne first
    cmp x3,#(second_end-second)
    b.ne mismatch
    adr x11,second
1:  ldrb w12,[x11],#1
    ldrb w13,[x1],#1
    cmp w12,w13
    b.ne mismatch
    subs x3,x3,#1
    b.ne 1b
    b net_output
first:
    cmp w12,#2
    b.ne 1f
    cmp x3,#4
    b.ne mismatch
    ldr w13,[x1]
    mov w12,#0x0a0d
    movk w12,#0x0a0d,lsl #16
    cmp w12,w13
    b.ne mismatch
1:  ldrh w12,[x9]
    cmp w12,#445
    b.ne net_output
    mov x0,#-35
    ret
private_send:
    ldrb w12,[x10,#2]
    add w12,w12,#1
    strb w12,[x10,#2]
    ldrb w12,[x10]
    strb w12,[x10,#3]
    cmp x2,#1024
    b.ne mismatch
    cbz x3,mismatch
    cmp x3,#1024
    b.hi mismatch
    mov x12,x3
    sub sp,sp,#1040
    mov x0,#0
    mov x1,sp
    mov x2,#1026
    mov x3,#0
    mov x8,#67
    svc #0
    cmp x0,x12
    b.eq compare
    sub x0,x0,#1
    cmp x0,x12
    b.ne mismatch
    ldrb w13,[sp,x12]
    cmp w13,#10
    b.ne mismatch
compare:
    mov x1,sp
1:  ldrb w13,[x11],#1
    ldrb w14,[x1],#1
    cmp w13,w14
    b.ne mismatch
    subs x12,x12,#1
    b.ne 1b
    mov x1,sp
    mov x12,#130
1:  str xzr,[x1],#8
    subs x12,x12,#1
    b.ne 1b
    add sp,sp,#1040
    ldrh w12,[x9]
    cmp w12,#446
    b.ne net_output
    mov x0,#-28
    ret
cancel_output:
    adr x9,auth_token
    mov x10,#129
1:  ldr x11,[x9],#8
    cbnz x11,mismatch
    subs x10,x10,#1
    b.ne 1b
    adr x9,auth_state
    ldrb w10,[x9]
    adr x1,stats
    strb w10,[x1,#4]
    mov x0,#1
    mov x2,#5
    mov x8,#64
    svc #0
    ret
mismatch:
    mov x0,#90
    mov x8,#94
    svc #0
    brk #0
.section .note.GNU-stack,"",%progbits
"""


PROBE = """task net {
  secret access;
  buf request[73730];
  buf label[64];
  proc main() {
    let n=arg(1,label);
    try net(0,request,2,5) else { return errno(); }
    if !is(label,n,"early") {
      try net(2,label,n,65979) else { return errno(); }
    }
    var pos=0;
    if is(label,n,"end") { request[0]=13; request[1]=10; pos=2; }
    if is(label,n,"over") { pos=73705; }
    if is(label,n,"limit") { pos=73704; }
    request[pos]=13;
    request[pos+1]=10;
    pos=put(request,pos+2,"Authorization: Bearer ");
    if is(label,n,"broken") { request[2]=0; }
    if is(label,n,"short") { pos=23; }
    if is(label,n,"capacity") { pos=len(request)+1; }
    if is(label,n,"io") {
      try net(4,label,n,0) else { return errno(); }
    }
    if is(label,n,"reconnect") {
      try net(5,request,0,0) else { return errno(); }
      try net(2,label,n,65979) else { return errno(); }
    }
    if is(label,n,"query") {
      try let count=net(10,label,0,0) else { return errno(); }
      if count!=0 { return 77; }
    }
    try bearer(access,request,pos) else { return errno(); }
    if is(label,n,"again") {
      try bearer(access,request,pos) else { return errno(); }
    }
    return 0;
  }
}
"""


def assemble(work, arch, source):
    compiler = ["as", "--64"] if arch == "x86_64" else ["clang", "--target=aarch64-linux-gnu", "-c"]
    obj = str(Path(source).with_suffix(".o"))
    run(work, [*compiler, source, "-o", obj])
    return obj


def build(work, arch):
    arm = arch == "aarch64"
    (work/"src").mkdir()
    (work/"build").mkdir()
    for path in ("utilities/lfetch.kn", "src/crc.inc", f"native/net/host-{arch}.s"):
        dest = work/("src/crc.inc" if path.startswith("src/") else Path(path).name)
        shutil.copyfile(ROOT/path, dest)
        need(digest(dest.read_bytes()) == PINS[path], "copy mismatch")
    (work/"observer.s").write_text(COMMON+(ARM if arm else X86))
    (work/"probe.kn").write_text(PROBE)
    observer = assemble(work, arch, "observer.s")
    compiler = str(ROOT/("kern-cross" if arm else "kern"))
    flags = ["--io", "--net", "--target", arch]
    linker = ["ld.lld", "-m", "aarch64elf"] if arm else ["ld"]
    runner = ["qemu-aarch64-static"] if arm else []
    # The control compiler resolves z3 relative to its own executable.
    shutil.copy2(ROOT/"build/kern-leaf", work/"leaf")
    # Keep Lean's module scan out of the rest of the Python environment.
    provider = ROOT/".venv/bin/z3"
    if provider.is_file():
        (work/".venv/bin").mkdir(parents=True)
        (work/".venv/bin/z3").symlink_to(provider)
    run(work, ["./leaf", "build", "lfetch.kn", *flags, "-o", "leaf.ktm"])
    need((digest((work/"leaf.ktm").read_bytes()), MODULES[arch][1]) == LEAF_MODULES[arch],
         ("changed leaf module or host adapter", arch))
    shutil.copy2(ROOT/"build/kern-head", work/"head")
    run(work, ["./head", "build", "lfetch.kn", *flags, "-o", "head.ktm"])
    need((digest((work/"head.ktm").read_bytes()), MODULES[arch][1]) == HEAD_MODULES[arch],
         ("changed head module or host adapter", arch))
    binaries = {}
    for name in ("probe", "lfetch"):
        module = "build/lfetch."+arch+".ktm"
        run(work, [compiler, "build", name+".kn", *flags, "-o", module])
        obj = assemble(work, arch, "host-"+arch+".s")
        exposed = name+".o"
        run(work, ["llvm-objcopy", "--globalize-symbol=auth_token", "--globalize-symbol=auth_state", obj, exposed])
        for src, target in ((obj, "original"), (exposed, "observer")):
            run(work, ["llvm-objcopy", "--dump-section", ".text="+target+".text", src, "copy.o"])
        text = (work/"original.text").read_bytes()
        need(text == (work/"observer.text").read_bytes(), "host instruction bytes changed")
        body = (work/module).read_bytes()
        need(text.endswith(body) and body.startswith(b"KTM1"), "wrong embedded module")
        run(work, [*linker, "-z", "noexecstack", exposed, observer, "-o", name])
        symbols = run(work, ["llvm-nm", obj]).stdout
        start = int(re.search(rb"^([0-9a-f]+) t adapter$", symbols, re.M).group(1), 16)
        binaries[name] = dict(adapter=digest(text[start:-len(body)]), artifact=digest((work/name).read_bytes()), module=digest(body),
                              host_text=digest(text[:-len(body)]))
        (work/module).rename(work/(name+".ktm"))
        (work/obj).rename(work/(name+".original.o"))
    need(binaries["probe"]["adapter"] == binaries["lfetch"]["adapter"], "host changed")
    need((binaries["lfetch"]["module"], binaries["lfetch"]["adapter"]) == MODULES[arch],
         ("changed lfetch module or adapter", arch, binaries))
    run(work, ["llvm-objcopy", "--dump-section", ".rodata=host.rodata", "lfetch.original.o", "copy.o"])
    need((work/"host.rodata").read_bytes() == b"\r\nAuthorization: Bearer ", "unexpected field marker")
    return compiler, flags, runner, binaries


def negatives(work, compiler, flags):
    cases = [
        ("share", "borrow x=access {number(1,x);}", "E82"),
        ("exclusive", "borrow var x=access {x=1;}", "E82"),
        ("format", "number(1,access);", "E82"),
        ("log", "byte(2,access);", "E82"),
        ("serialize", "write(1,access,0,1);", "E82"),
        ("convert", "let x=access+0;", "E82"),
        ("unsigned", "number(1,u64(access));", "E82"),
        ("bit-mask", "number(1,bit(1u,access));", "E82"),
        ("wrapping", "number(1,wrap_add(access,1u));", "E82"),
        ("word-read", "number(1,load64(access,0));", "E82"),
        ("word-write", "store64(access,0,1u);", "E82"),
        ("word-value", "store64(xs,0,access);", "E82"),
        ("dirrecord-buffer", "let x=dirrecord(access,0,32);", "E82"),
        ("zstd-buffer", "let x=zstdseq(access,xs,xs,xs);", "E82"),
        ("huff-source", "let x=huffread(xs,access,xs);", "E82"),
        ("xxh-state", "let x=xxhstripes(access,xs,0,32);", "E82"),
        ("crc-source", "let x=crcbytes(access,0,1,0);", "E82"),
        ("crc-prior", "let x=crcbytes(xs,0,1,access);", "E82"),
        ("word-offset", "store64(xs,access,1u);", "E82"),
        ("float", "let x=f32(access);", "E82"),
        ("encoding", "let x=from_bits64(access);", "E82"),
        ("decimal", "let x=putnum(xs,0,access);", "E82"),
        ("decimal-buffer", "let x=putnum(access,0,1);", "E82"),
        ("branch", "if access==1 {return 3;}", "E82"),
        ("argument", "let x=arg(access,xs);", "E82"),
        ("prefix-buffer", "say(cmpbytes.prefix(access,0,1));", "E82"),
        ("prefix-width", "say(findbytes.prefix(xs,0,1,access));", "E82"),
        ("prefix-offset", "say(sadbytes.prefix(xs,access,1));", "E82"),
        ("decimal-argument-index", "say(arg.i64(xs,access));", "E82"),
        ("decimal-argument-buffer", "say(arg.i64(access,1));", "E82"),
        ("container", "xs[0]=access;", "E82"),
        ("nested", "ys[0]=xs[access];", "E82"),
        ("index", "xs[0]=access[0];", "E82"),
        ("default-debug", "say(access);", "E82"),
        ("diagnostic", "warn(access);", "E82"),
        ("error", "fail(access);", "E82"),
        ("return", "return access;", "E82"),
        ("bind-result", "try let x=bearer(access,xs,0) else {return 2;}", "E82"),
        ("sink", "try net(4,access,0,0) else {return 2;}", "E82"),
        ("invent-authority", "try bearer(xs,xs,0) else {return 2;}", "E82"),
        ("workers", "let x=workers(2,access);", "E93"),
        ("ordered", "let x=ordered(2,access);", "E93"),
        ("ordered-flag", "let x=ordered(2,access);", "E93"),
        ("workers-flag", "let x=workers(2,access);", "E93"),
        ("private-op", "try net(11,xs,0,0) else {return 2;}", "E79"),
    ]
    results = {}
    for name, body, code in cases:
        source = "task net {secret access; buf xs[64]; words ys[2]; proc main(){"+body+"return 0;}}"
        (work/"rejected.kn").write_text(source)
        opts = [*flags,"--workers"] if name in ("workers-flag","ordered-flag") else flags
        p = run(work, [compiler, "--json", "build", "rejected.kn", *opts, "-o", "rejected.ktm"], code=1)
        diag = json.loads(p.stderr)
        need(not p.stdout and diag["code"] == code and diag["level"] == "error", (name, code, diag))
        need(not (work/"rejected.ktm").exists(), "output after rejection")
        results[name] = dict(source=source, diagnostic=diag)
    return results


def observe(work, runner, name, args, synthetic, expected, code, diagnostic=b"", unread=False):
    # The only input is generated here, never inherited from the invoking shell.
    fd = os.memfd_create("public-control")
    try:
        need(os.write(fd, synthetic) == len(synthetic), "control write")
        os.lseek(fd, 0, os.SEEK_SET)
        p = subprocess.run([*runner, "./"+name, *args], cwd=work, stdin=fd, capture_output=True, timeout=5)
        # Never include streams, payloads, fingerprints or payload lengths in a failure.
        need(p.returncode == code, (name, args, "unexpected status", p.returncode, code))
        need(p.stdout == bytes(expected), (name, args, "unexpected observer trace"))
        need(p.stderr == diagnostic, (name, args, "unexpected diagnostic"))
        consumed = os.lseek(fd, 0, os.SEEK_CUR)
        need(consumed == (0 if unread else min(len(synthetic), 1026)), (name, args, "read policy"))
        return dict(status=code, observer=list(p.stdout), diagnostic=diagnostic.decode(), unread=unread)
    finally:
        os.close(fd)


BAD_INPUT = b"lfetch: invalid arguments or upload source\n"
BAD_ID = b"lfetch: server identity verification failed\n"
BAD_TLS = b"lfetch: TLS handshake failed\n"
BAD_TIME = b"lfetch: deadline exceeded\n"
SUCCESS = [1,2,1,1,2]
REJECT = [1,0,0,0,2]


def exercise(work, runner):
    initial = "https://first.invalid"
    synthetic = bytes([98])*32+b"==\n"

    def fetch(raw, valid):
        return observe(work, runner, "lfetch", ["--bearer-stdin", initial], raw,
                       SUCCESS if valid else REJECT, 0 if valid else 2, b"" if valid else BAD_INPUT)

    # Each candidate byte is first and is followed by a letter, so neither a
    # final LF nor padding can turn an invalid first character into a match.
    accepted = []
    for byte in range(256):
        valid = bytes([byte]).isalnum() or byte in b"-._~+/"
        accepted.append(fetch(bytes([byte,99]), valid)["status"] == 0)
    result = dict(allowed=accepted, boundaries={}, branches={}, probe={})
    for label, raw, valid in [
        ("empty", b"", False), ("newline", b"\n", False), ("initial-pad", b"=A", False),
        ("extra-line", b"a\n\n", False), ("carriage", b"x\r\n", False), ("interior-pad", b"a=b", False),
        ("pad", synthetic, True), ("first", b"b", True), ("limit", b"z"*1024, True),
        ("limit-lf", b"z"*1024+b"\n", True), ("long", b"z"*1025, False),
        ("full", b"a"*1026, False), ("excess", b"k"*4096, False),
    ]:
        result["boundaries"][label] = fetch(raw, valid)
    for label, args, counts, rc, diagnostic, unread in [
        ("identity", [initial+":444"], REJECT, 60, BAD_ID, True),
        ("header", [initial+":445"], [1,1,0,0,2], 35, BAD_TLS, False),
        ("credential", [initial+":446"], [1,1,1,1,2], 28, BAD_TIME, False),
        ("redirect", ["-L",initial+":447"], [2,3,1,1,2], 0, b"", False),
        ("http", ["http://first.invalid"], [0]*5, 2, BAD_INPUT, True),
        ("custom", ["-H","X-Other: test",initial], [0]*5, 2, BAD_INPUT, True),
        ("stdin", ["--data-binary","@-",initial], [0]*5, 2, BAD_INPUT, True),
        ("file", ["--data-binary","@input",initial], [0]*5, 2, BAD_INPUT, True),
    ]:
        result["branches"][label] = observe(work, runner, "lfetch", ["--bearer-stdin", *args],
                                           synthetic, counts, rc, diagnostic, unread)
    rfd, wfd = os.pipe()
    try:
        p = subprocess.run([*runner, "./lfetch", "--bearer-stdin", initial], cwd=work, stdin=wfd,
                           capture_output=True, timeout=5)
        need(p.returncode == 2 and p.stdout == bytes(REJECT) and p.stderr == BAD_INPUT, "read failure")
        result["branches"]["read"] = dict(status=2, observer=list(p.stdout), diagnostic=BAD_INPUT.decode())
    finally:
        os.close(rfd)
        os.close(wfd)
    for label, connections, public, private, status in [
        ("early",0,0,0,2), ("io",1,1,0,2), ("reconnect",2,0,0,2), ("again",1,1,1,2),
        ("short",1,0,0,2), ("over",1,0,0,2), ("end",1,0,0,2), ("broken",1,0,0,2),
        ("capacity",1,0,0,2), ("query",1,1,1,0), ("limit",1,1,1,0)
    ]:
        result["probe"][label] = observe(work, runner, "probe", [label], synthetic,
                                         [connections,public,private,private,2], status, unread=not private)
    return result


def equations(work, data, arch):
    tag = "arm" if arch == "aarch64" else "x86"
    marker = list((work/"host.rodata").read_bytes())
    lines = [
        f"theorem marker_{tag} : field = {marker} := by decide",
        f"#print axioms marker_{tag}",
        f"theorem alphabet_{tag} : (List.range 256).map alphabet = {json.dumps(data['allowed'])} := by decide",
        f"#print axioms alphabet_{tag}",
    ]
    valid = "⟨field, 73730, 0⟩"
    # Map only the public shape of a single attempted bearer call. The
    # closing CRLFs and any subsequent ordinary writes are counted separately.
    cases = [
        ("branches", "header", "[.dial 1 65981 true]", valid, 35, 0, True, 0, 0),
        ("branches", "credential", "[.dial 1 65982 true]", valid, 0, 28, True, 0, 0),
        ("branches", "redirect", "[.dial 1 65983 true]", valid, 0, 0, True, 2, 0),
        ("branches", "read", "[.dial 1 65979 true]", valid, 0, 0, False, 0, 0),
        ("probe", "early", "[]", valid, 0, 0, True, 0, 0),
        ("probe", "io", "[.stream,.dial 1 65979 true]", valid, 0, 0, True, 1, 0),
        ("probe", "again", "[.attempt,.dial 1 65979 true]", valid, 0, 0, True, 1, 1),
        ("probe", "reconnect", "[.dial 2 65979 true,.stream,.dial 1 65979 true]", valid, 0, 0, True, 0, 0),
        ("probe", "end", "[.dial 1 65979 true]", "⟨[13,10] ++ field,73730,0⟩", 0, 0, True, 0, 0),
        ("probe", "short", "[.dial 1 65979 true]", "⟨field.take 23,73730,0⟩", 0, 0, True, 0, 0),
        ("probe", "broken", "[.dial 1 65979 true]", "⟨field.set 2 0,73730,0⟩", 0, 0, True, 0, 0),
        ("probe", "query", "[.localOp,.dial 1 65979 true]", valid, 0, 0, True, 0, 0),
    ]
    for part, label, prior, req, head, token, ok, extra, earlier in cases:
        record = data[part][label]
        _, sent, private, _, _ = record["observer"]
        sent, private = sent-extra, private-earlier
        need(sent in (0,1) and private in (0,1), "malformed trace")
        result = f"({str(bool(sent)).lower()},{str(bool(private)).lower()},{record['status']})"
        name = f"{label}_{tag}"
        context = f"⟨{prior},{req},{head},{token}⟩"
        lines += [
            f"theorem {name} : projected {context} {str(ok).lower()} = {result} := by decide",
            f"#print axioms {name}",
        ]
    return lines


def replay(work, name, lean, checker, count):
    source = (work/(name+".lean")).read_text()
    p = run(work, [lean, "-j1", "-t0", "-DwarningAsError=true", "-o", name+".olean", name+".lean"])
    log = (p.stdout+p.stderr).decode()
    (work/(name+".log")).write_text(log)
    checked = {}
    names = set(re.findall(r"^theorem (\w+)", source, re.M))
    need(len(names) == count, (name, count, names))
    for theorem in sorted(names):
        qualified = ("Secrets." if name == "Secrets" else "")+theorem
        pattern = r"^'"+re.escape(qualified)+r"' (?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])$"
        matches = re.findall(pattern, log, re.M)
        need(len(matches) == 1, (qualified, "missing axiom audit"))
        checked[qualified] = matches[0].split(", ") if matches[0] else []
        need(set(checked[qualified]) <= {"propext", "Quot.sound"}, (qualified, checked[qualified]))
    p = run(work, [checker, "-v", name])
    need(("replaying "+name).encode() in p.stdout+p.stderr, "missing replay")
    (work/(name+".replay")).write_bytes(p.stdout+p.stderr)
    return checked


def kernel(work, lean, checker, equations):
    checked = {"Secrets":replay(work, "Secrets", lean, checker, 25)}
    intro = ["import Secrets", "open Secrets", "set_option maxRecDepth 8192", "set_option maxHeartbeats 3000000"]
    (work/"Observed.lean").write_text("\n".join(intro+equations)+"\n")
    checked["Observed"] = replay(work, "Observed", lean, checker, 28)
    bad = [
        "ordinary .debug (.pair .ordinary (.convert (.secret []))) = true",
        "ordinary .error (.branch (.secret []) .ordinary .ordinary) = true",
        "ordinary .serialize (.secret []) = true",
        "state [.dial 0 443 true] = .ready 0",
        "state [.dial 0 65536 true] = .ready 0",
        "state [.dial 1 131072 true] = .ready 1",
        "state [.dial 2 65979 false] = .ready 2",
        "state [.dial 1 65979 true,.dial 1 65979 true] = .ready 1",
        "state [.attempt,.dial 1 65979 true] = .ready 1",
        "accepted ⟨field,23,0⟩ = true",
        "accepted ⟨field,24,1⟩ = true",
        "accepted ⟨[13,10] ++ field,26,0⟩ = true",
        "projected ⟨[.dial 1 65979 true],⟨field,24,0⟩,35,0⟩ true = (true,true,35)",
        "projected ⟨[.dial 1 65979 true],⟨field,24,0⟩,0,28⟩ true = (true,false,28)",
    ]
    lines = [f"example : {claim} := by decide" for claim in bad]
    (work/"Rejected.lean").write_text("\n".join(intro+lines)+"\n")
    p = run(work, [lean, "-j1", "-t0", "Rejected.lean"], code=1)
    log = p.stdout+p.stderr
    (work/"Rejected.log").write_bytes(log)
    errors = re.findall(rb"Rejected.lean:(\d+):\d+: error", log)
    first = len(intro)+1
    need(list(map(int,errors)) == list(range(first, first+len(lines))), log[-1500:])
    need(log.count(b"proved that the proposition") == len(lines), log[-1500:])
    return checked, len(lines)


def execute(work, contract):
    need(platform.system() == "Linux" and platform.machine() == "x86_64", "requires Linux x86-64")
    binding = laws(contract)
    dependencies = [*(ROOT/p for p in PINS), ROOT/"proofs/Secrets.lean", ROOT/"proofs/Secrets.md",
                    ROOT/"tests/listing_proofs.py", Path(__file__).resolve(), ROOT/"Makefile",
                    *sorted((ROOT/"src").glob("*.s")), *sorted((ROOT/"native/task").glob("*.s")),
                    ROOT/"native/aarch64/templates.s", ROOT/"native/aarch64/ops.inc"]
    inputs = {str(p.relative_to(ROOT)):digest(p.read_bytes()) for p in dependencies}
    for name, expected in PINS.items():
        need(inputs[name] == expected, f"changed input, review {name}")
    tools = [Path(shutil.which(t)).resolve() for t in ("lean", "as", "ld", "clang", "ld.lld", "llvm-objcopy",
                                                      "llvm-nm", "qemu-aarch64-static")]
    lean = tools[0]
    checker = lean.with_name("leanchecker")
    tools.extend([checker, ROOT/"kern", ROOT/"kern-cross", ROOT/"build/kern-leaf", ROOT/"build/kern-head"])
    hashes = {str(p):digest(p.read_bytes()) for p in tools}
    shutil.copyfile(ROOT/"proofs/Secrets.lean", work/"Secrets.lean")
    traces, checks = {}, []
    for arch in ("x86_64", "aarch64"):
        here = work/arch
        here.mkdir()
        compiler, flags, runner, bins = build(here, arch)
        rejected = negatives(here, compiler, flags)
        cases = exercise(here, runner)
        checks.extend(equations(here, cases, arch))
        count = sum(len(group) for group in cases.values())
        traces[arch] = dict(cases=cases, count=count, emulated=bool(runner), runner=runner, flags=flags,
                            compiler=compiler, artifacts=bins, rejected=rejected)
    checked, refuted = kernel(work, lean, checker, checks)
    need(hashes == {str(p):digest(p.read_bytes()) for p in tools}, "tool changed")
    need(inputs == {str(p.relative_to(ROOT)):digest(p.read_bytes()) for p in dependencies}, "input changed")
    files = {str(p.relative_to(work)):digest(p.read_bytes()) for p in sorted(work.rglob("*")) if p.is_file()}
    need(files["Secrets.lean"] == inputs["proofs/Secrets.lean"], "proof changed")
    report = dict(purpose="public development controls with simulated providers", status="NOT_RUN",
                  scoring=False, digest_algorithm="SHA-256", laws=binding, inputs=inputs,
                  files=files, tools=hashes, host=platform.platform(), assumptions="proofs/Secrets.md",
                  lean=run(work, [lean, "--version"]).stdout.decode(), checked=checked, refuted=refuted,
                  traces=traces, replay="python3 -B tests/secret_proofs.py")
    (work/"evidence.json").write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")
    print("Lean replay", {k:len(v) for k,v in checked.items()}, "refutations", refuted)
    for arch, trace in traces.items():
        print(arch, "emulated" if trace["emulated"] else "host", trace["count"], "provider controls,",
              len(trace["rejected"]), "compiler rejections")
    print("LAW-021 and LAW-022 remain NOT_RUN. No acceptance scoring.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, help="require the original v0.1 formal_laws.md")
    parser.add_argument("--out", type=Path, help="retain evidence in a new directory")
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(mode=0o700)
        execute(args.out.resolve(), args.contract)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            execute(Path(tmp), args.contract)


if __name__ == "__main__":
    main()
