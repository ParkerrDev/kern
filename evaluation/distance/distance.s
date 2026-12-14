.intel_syntax noprefix
.text
.global distance
.type distance, @function
# SysV. The caller guarantees 0 <= m <= n <= 1024.
# rdi = columns, esi = m, rdx = rows, ecx = n.
distance:
    mov eax, ecx
    test esi, esi
    jz .done
    push rbx
    push rbp
    sub rsp, 4104
    xor r8d, r8d
    xor r9d, r9d
.init:
    mov [rsp + r9*4], r9d
    inc r9d
    cmp r9d, esi
    jbe .init
.outer:
    movzx ebx, byte ptr [rdx + r8]
    mov r10d, r8d
    inc r8d
    mov eax, r8d
    xor r9d, r9d
.inner:
    xor ebp, ebp
    cmp bl, [rdi + r9]
    setne bpl
    add ebp, r10d
    mov r10d, [rsp + r9*4 + 4]
    cmp eax, r10d
    cmova eax, r10d
    inc eax
    cmp eax, ebp
    cmova eax, ebp
    mov [rsp + r9*4 + 4], eax
    inc r9d
    cmp r9d, esi
    jb .inner
    cmp r8d, ecx
    jb .outer
    add rsp, 4104
    pop rbp
    pop rbx
.done:
    ret
.size distance, .-distance
.section .note.GNU-stack,"",@progbits
