# Public KERNMIC1 adapter and System V AMD64 leaf routines.
.intel_syntax noprefix
.section .text
.global modular_u64_add, bounded_byte_scan, bounded_byte_copy, _start

.type modular_u64_add,@function
modular_u64_add:
    # mov rax,rdi / add rax,rsi / ret
    .byte 0x48,0x89,0xf8,0x48,0x01,0xf0,0xc3
.size modular_u64_add,.-modular_u64_add

.type bounded_byte_scan,@function
bounded_byte_scan:
    xor eax,eax
.Lnext:
    cmp rax,rsi
    jae .Lfound
    cmp byte ptr [rdi+rax],dl
    je .Lfound
    inc rax
    jmp .Lnext
.Lfound:
    ret
.size bounded_byte_scan,.-bounded_byte_scan

.type bounded_byte_copy,@function
bounded_byte_copy:
    mov rax,rdx
    mov rcx,rdx
    cld
    rep movsb
    ret
.size bounded_byte_copy,.-bounded_byte_copy

_start:
    cmp qword ptr [rsp],2
    jne .Lusage
    mov rax,[rsp+16]
    movzx r15d,byte ptr [rax]
    test r15d,r15d
    jz .Lusage
    cmp byte ptr [rax+1],0
    jne .Lusage
    lea rbp,[rip+input]
    xor r12d,r12d
.Lread:
    xor eax,eax
    xor edi,edi
    lea rsi,[rbp+r12]
    mov edx,32817
    sub rdx,r12
    jz .Lshape
    syscall
    cmp rax,-4
    je .Lread
    test rax,rax
    js .Lio
    jz .Lparse
    add r12,rax
    jmp .Lread
.Lparse:
    cmp r12,48
    jb .Lshape
    movabs rax,0x3143494d4e52454b
    cmp [rbp],rax
    jne .Lshape
    mov r13,[rbp+24]
    mov r14,[rbp+32]
    cmp r13,16384
    ja .Lshape
    cmp r14,16384
    ja .Lshape
    lea rax,[r13+r14+48]
    cmp rax,r12
    jne .Lshape
    cmp qword ptr [rbp+40],255
    ja .Lshape
    mov rbx,[rbp+8]
    mov r12,[rbp+16]
    mov rax,rbx
    add rax,r12
    jc .Lbounds
    cmp rax,r13
    ja .Lbounds
    lea rdi,[rbp+rbx+48]
    cmp r15b,'a'
    je .Ladd
    cmp r15b,'s'
    je .Lscan
    cmp r15b,'c'
    jne .Lusage
    cmp rax,r14
    ja .Lbounds
    # Keep the second buffer independently aligned, including its guards.
    lea rsi,[rbp+r13+48]
    lea rdi,[rip+other]
    mov rcx,r14
    cld
    rep movsb
    lea rdi,[rip+other]
    add rdi,rbx
    lea rsi,[rbp+rbx+48]
    mov rdx,r12
    call bounded_byte_copy
    cmp rax,r12
    jne .Lio
    lea rdi,[rbp+r13+48]
    lea rsi,[rip+other]
    mov rcx,r14
    rep movsb
    lea rsi,[rbp+47]
    mov byte ptr [rsi],0
    lea rdx,[r13+r14+1]
    jmp .Lwrite
.Ladd:
    cmp r12,16
    jne .Lshape
    mov rsi,[rdi+8]
    mov rdi,[rdi]
    call modular_u64_add
    jmp .Lword
.Lscan:
    mov rsi,r12
    mov rdx,[rbp+40]
    call bounded_byte_scan
.Lword:
    mov [rbp+8],rax
    mov byte ptr [rbp+7],0
    lea rsi,[rbp+7]
    mov edx,9
    jmp .Lwrite
.Lshape:
    mov al,4
    jmp .Lerror
.Lbounds:
    mov al,1
.Lerror:
    mov [rbp],al
    mov rsi,rbp
    mov edx,1
.Lwrite:
    mov eax,1
    mov edi,1
    syscall
    cmp rax,-4
    je .Lwrite
    test rax,rax
    jle .Lio
    add rsi,rax
    sub rdx,rax
    jnz .Lwrite
    xor edi,edi
    jmp .Lexit
.Lusage:
    mov edi,64
    jmp .Lexit
.Lio:
    mov edi,74
.Lexit:
    mov eax,60
    syscall

.bss
.balign 16
input: .skip 32817
.balign 16
other: .skip 16384
.section .note.GNU-stack,"",@progbits
