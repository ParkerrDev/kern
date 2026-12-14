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
#include "../module_crc.inc"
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
#include "../module_crc.inc"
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
