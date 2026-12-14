// The host owns a fresh task allocation and two disjoint byte streams.
// Storage starts with the recovery SP, three adapter addresses, then
// input and output triples (base, capacity, cursor). Task data follows.
#ifdef __APPLE__
#define STREAM _kern_stream
#else
#define STREAM kern_stream
#endif
.text
.balign 16
.globl STREAM
STREAM:
#ifdef __x86_64__
    .intel_syntax noprefix
    .include "src/crc.inc"
    push rbp
    push rbx
    push rsi
    push rdi
    push r12
    push r13
    push r14
    push r15
#ifdef _WIN32
    mov r15,rcx
    sub rsp,160
    .irp n,6,7,8,9,10,11,12,13,14,15
    movdqu [rsp+(\n-6)*16],xmm\n
    .endr
#else
    mov r15,rdi
#endif
    sub rsp,8
    stmxcsr [rsp]
    lea rsi,[rip+Lpayload]
    lea rdi,[rsi+KERN_BYTES-4]
    crc32c
    cmp eax,[rdi]
    mov eax,65
    jne Ldone
    mov [r15],rsp
    lea rax,[rip+Lfault]
    mov [r15+8],rax
    lea rax,[rip+Lread]
    mov [r15+16],rax
    lea rax,[rip+Lwrite]
    mov [r15+24],rax
    call Lmain
    cmp rax,255
    jbe Lrestore
Lfault:
    mov eax,2
Lrestore:
    // A failed check can jump here from any procedure depth.
    mov rsp,[r15]
    pxor xmm0,xmm0
    movdqu [r15],xmm0
    movdqu [r15+16],xmm0
Ldone:
    ldmxcsr [rsp]
    add rsp,8
#ifdef _WIN32
    .irp n,6,7,8,9,10,11,12,13,14,15
    movdqu xmm\n,[rsp+(\n-6)*16]
    .endr
    add rsp,160
#endif
    pop r15
    pop r14
    pop r13
    pop r12
    pop rdi
    pop rsi
    pop rbx
    pop rbp
    ret

// Internal task ABI on all systems. Unsigned comparisons reject negative
// offsets and lengths once the capacity is known to be nonnegative.
Lread:
    xor r10d,r10d
    lea r9,[r15+32]
    jmp Lslice
Lwrite:
    mov r10d,1
    lea r9,[r15+56]
Lslice:
    test rdx,rdx
    js Linvalid
    mov rax,rsi
    add rax,rdx
    jc Linvalid
    sub rdx,rcx
    jc Linvalid
    cmp r8,rdx
    ja Linvalid
    cmp rdi,r10
    jne Lbadfd
    add rsi,rcx
    mov r10,[r9+16]
    mov r11,[r9+8]
    test r11,r11
    js Linvalid
    mov rax,[r9]
    add rax,r11
    jc Linvalid
    sub r11,r10
    jc Linvalid
    mov rax,rdi
    mov rdi,[r9]
    add rdi,r10
    test rax,rax
    jnz Loutput
    cmp r8,r11
    cmova r8,r11
    xchg rsi,rdi
    jmp Lcopy
Loutput:
    cmp r8,r11
    ja Lfull
Lcopy:
    mov rcx,r8
    rep movsb
    add r10,r8
    mov [r9+16],r10
    mov rax,r8
    ret
Lbadfd:
    mov rax,-9
    ret
Lfull:
    mov rax,-28
    ret
Linvalid:
    mov rax,-22
    ret
#elif defined(__aarch64__)
    stp x29,x30,[sp,#-16]!
    mov x29,sp
    stp x27,x28,[sp,#-16]!
    stp x25,x26,[sp,#-16]!
    stp x23,x24,[sp,#-16]!
    stp x21,x22,[sp,#-16]!
    stp x19,x20,[sp,#-16]!
    stp d14,d15,[sp,#-16]!
    stp d12,d13,[sp,#-16]!
    stp d10,d11,[sp,#-16]!
    stp d8,d9,[sp,#-16]!
    mrs x1,fpcr
    mrs x2,fpsr
    stp x1,x2,[sp,#-16]!
    mov x26,x0
    adr x1,Lpayload
    movz w5,#((KERN_BYTES-4) & 65535)
    movk w5,#((KERN_BYTES-4) >> 16),lsl #16
    add x5,x1,x5
    mov w0,#-1
    movz w4,#0x3b78
    movk w4,#0x82f6,lsl #16
Lbyte:
    ldrb w2,[x1],#1
    eor w0,w0,w2
    mov w3,#8
Lbit:
    and w2,w0,#1
    neg w2,w2
    and w2,w2,w4
    eor w0,w2,w0,lsr #1
    subs w3,w3,#1
    b.ne Lbit
    cmp x1,x5
    b.lo Lbyte
    mvn w0,w0
    ldr w1,[x5]
    cmp w0,w1
    mov w0,#65
    b.ne Ldone
    mov x28,sp
    adr x1,Lfault
    stp x28,x1,[x26]
    adr x1,Lread
    adr x2,Lwrite
    stp x1,x2,[x26,#16]
    // Keep SP below the compiler's entire x28 expression stack.
    sub sp,sp,#256,lsl #12
    bl Lmain
    cmp x0,#255
    b.ls Lrestore
Lfault:
    mov w0,#2
Lrestore:
    ldr x1,[x26]
    mov sp,x1
    stp xzr,xzr,[x26]
    stp xzr,xzr,[x26,#16]
Ldone:
    ldp x1,x2,[sp],#16
    msr fpcr,x1
    msr fpsr,x2
    isb
    ldp d8,d9,[sp],#16
    ldp d10,d11,[sp],#16
    ldp d12,d13,[sp],#16
    ldp d14,d15,[sp],#16
    ldp x19,x20,[sp],#16
    ldp x21,x22,[sp],#16
    ldp x23,x24,[sp],#16
    ldp x25,x26,[sp],#16
    ldp x27,x28,[sp],#16
    ldp x29,x30,[sp],#16
    ret

Lread:
    mov x9,#0
    add x6,x26,#32
    b Lslice
Lwrite:
    mov x9,#1
    add x6,x26,#56
Lslice:
    tbnz x2,#63,Linvalid
    adds x5,x1,x2
    b.cs Linvalid
    subs x2,x2,x3
    b.lo Linvalid
    cmp x4,x2
    b.hi Linvalid
    cmp x0,x9
    b.ne Lbadfd
    add x1,x1,x3
    ldp x7,x8,[x6]
    ldr x9,[x6,#16]
    tbnz x8,#63,Linvalid
    adds x5,x7,x8
    b.cs Linvalid
    subs x8,x8,x9
    b.lo Linvalid
    add x7,x7,x9
    cbnz x0,Loutput
    cmp x4,x8
    csel x4,x4,x8,ls
    mov x5,x1
    mov x1,x7
    mov x7,x5
    b Lcopy
Loutput:
    cmp x4,x8
    b.hi Lfull
Lcopy:
    mov x0,x4
Lblock:
    cmp x4,#16
    b.lo Ltail
    ldp x2,x3,[x1],#16
    stp x2,x3,[x7],#16
    sub x4,x4,#16
    b Lblock
Ltail:
    cbz x4,Lcopied
Lsingle:
    ldrb w2,[x1],#1
    strb w2,[x7],#1
    subs x4,x4,#1
    b.ne Lsingle
Lcopied:
    add x9,x9,x0
    str x9,[x6,#16]
    ret
Lbadfd:
    mov x0,#-9
    ret
Lfull:
    mov x0,#-28
    ret
Linvalid:
    mov x0,#-22
    ret
#else
#error Unsupported Kern CPU
#endif

.balign 16
Lpayload:
    .incbin "module.ksm", 0, KERN_ENTRY
Lmain:
    .incbin "module.ksm", KERN_ENTRY
#ifdef __ELF__
.section .note.GNU-stack,"",@progbits
#endif
