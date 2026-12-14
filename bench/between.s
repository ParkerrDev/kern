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
    xor esi, esi
    cmp r12, r13
    setle sil
    cmp r13, rax
    setle al
    and sil, al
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
