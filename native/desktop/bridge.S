// The native caller supplies signed words in argument order and a result
// pointer. Status is separate so every signed word remains representable.
// The CRC covers the whole embedded module up to its trailing checksum.
// Both displacements come from the build, never from bytes read at runtime.
#ifdef __APPLE__
#define RUN _kern_run
#else
#define RUN kern_run
#endif
.text
.balign 16
.globl RUN
RUN:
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
    mov r12,rcx
    mov r13,rdx
#else
    mov r12,rdi
    mov r13,rsi
#endif
    mov r14,rsp
    lea r15,[rip+Lreturn]
    lea rsi,[rip+Lpayload]
    lea rdi,[rsi+KERN_BYTES-4]
    crc32c
    cmp eax,[rdi]
    mov eax,65
    jne Lreturn
    .rept KERN_ARITY
    push qword ptr [r12]
    add r12,8
    .endr
    call Lmain
    mov [r13],rax
    xor eax,eax
Lreturn:
    mov rsp,r14
    pop r15
    pop r14
    pop r13
    pop r12
    pop rdi
    pop rsi
    pop rbx
    pop rbp
    ret
#elif defined(__aarch64__)
    stp x29,x30,[sp,#-16]!
    stp x27,x28,[sp,#-16]!
    stp x19,x20,[sp,#-16]!
    mov x19,x0
    mov x20,x1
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
    b.ne Lreturn
    // Keep the host SP aligned and below Kern's private word stack.
    mov x28,sp
    sub sp,sp,#256,lsl #12
    adr x27,Lrestore
    .rept KERN_ARITY
    ldr x2,[x19],#8
    str x2,[x28,#-8]!
    .endr
    bl Lmain
    str x0,[x20]
    mov w0,#0
Lrestore:
    add sp,sp,#256,lsl #12
Lreturn:
    ldp x19,x20,[sp],#16
    ldp x27,x28,[sp],#16
    ldp x29,x30,[sp],#16
    ret
#else
#error Unsupported Kern CPU
#endif

.balign 16
Lpayload:
    .incbin "module.kpm", 0, KERN_ENTRY
Lmain:
    .incbin "module.kpm", KERN_ENTRY
#ifdef __ELF__
.section .note.GNU-stack,"",@progbits
#endif
