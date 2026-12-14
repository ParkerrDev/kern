.intel_syntax noprefix
.globl main
main:
    push rbp
    mov rdi, [rsi+8]
    call atol
    xor esi, esi
    test rax, rax
    cmovg rsi, rax
    mov eax, 100
    cmp rsi, rax
    cmovg rsi, rax
    lea rdi, [rip+fmt]
    xor eax, eax
    call printf
    xor eax, eax
    pop rbp
    ret
fmt: .asciz "%ld\n"
.section .note.GNU-stack,"",@progbits
