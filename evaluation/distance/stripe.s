.intel_syntax noprefix
.text
.globl stripes
.type stripes, @function
# SysV AMD64. Arguments m, text, n, masks, rise, fall.
# The caller enforces byte strings of length 0 through 1024.
stripes:
    test rdi, rdi
    jz .done
    test rdx, rdx
    jz .done
    push rbx
    push rbp
    push r12
    push r13
    push r14
    push r15
    mov r10, rcx
.block:
    mov ecx, 63
    lea eax, [rdi-1]
    cmp eax, ecx
    cmovb ecx, eax
    mov rbp, -1
    xor ebx, ebx
    xor r11d, r11d
.pair:
    movzx eax, byte ptr [rsi+r11]
    mov rax, [r10+8*rax]
    mov r12, [r9+8*r11]
    mov r13, rax
    or r13, rbx
    or rax, r12
    # r14 = horizontal, from seed, positive vector and wraparound sum
    mov r14, rax
    and r14, rbp
    add r14, rbp
    xor r14, rbp
    or r14, rax
    # r15 = plus, r14 = minus
    mov r15, r14
    or r15, rbp
    not r15
    or r15, rbx
    and r14, rbp
    # Add the boundary bits from the previous stripe.
    mov rbx, [r8+8*r11]
    lea rbx, [rbx+2*r15]
    lea r12, [r12+2*r14]
    mov rbp, r13
    or rbp, rbx
    not rbp
    or rbp, r12
    and rbx, r13
    shr r15, cl
    shr r14, cl
    and r15d, 1
    and r14d, 1
    mov [r8+8*r11], r15
    mov [r9+8*r11], r14
    inc r11
    cmp r11, rdx
    jb .pair
    add r10, 2048
    sub rdi, 64
    ja .block
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
.done:
    ret
.size stripes, .-stripes
.section .note.GNU-stack,"",@progbits
