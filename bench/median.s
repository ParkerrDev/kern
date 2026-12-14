.intel_syntax noprefix
.globl main
main:
    push rbx
    push r12
    push r13
    mov rbx, rsi
    mov rdi, [rbx+8]
    call atol
    mov r12, rax
    mov rdi, [rbx+16]
    call atol
    mov r13, rax
    mov rdi, [rbx+24]
    call atol
    mov rsi, r12
    cmp r12, r13
    cmovg r12, r13
    cmovg r13, rsi
    cmp rax, r13
    cmovg rax, r13
    cmp rax, r12
    cmovl rax, r12
    mov rsi, rax
    lea rdi, [rip+fmt]
    xor eax, eax
    call printf
    xor eax, eax
    pop r13
    pop r12
    pop rbx
    ret
fmt: .asciz "%ld\n"
.section .note.GNU-stack,"",@progbits
