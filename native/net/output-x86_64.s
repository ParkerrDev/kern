.intel_syntax noprefix
# One response per process. Descriptor state is separate from its number
# because an open may reuse 0, 1 or 2 if the parent closed a stream.
.bss
.balign 8
ctx: .quad 0
fd: .long 0
owned: .long 0
staged: .long 0
dest: .skip 4096
temp: .skip 4128
digest: .skip 64
.section .rodata
suffix: .asciz ".kern-XXXXXX"
digits: .ascii "0123456789abcdef"
.text
.global net_output
.global cancel_output
net_output:
    push rbx
    push r12
    push r13
    push r14
    push r15
    mov r12,rsi
    mov r13,rcx
    mov r14,r8
    cmp r13,rdx
    ja .Lusage
    cmp edi,9
    je .Lcancel
    cmp edi,6
    je .Lcreate
    cmp qword ptr [rip+ctx],0
    je .Lusage
    cmp edi,8
    je .Lfinish
    cmp edi,7
    jne .Lusage
    sub rdx,r13
    cmp r14,rdx
    ja .Lusage
    add r12,r14
    mov rdi,[rip+ctx]
    mov rsi,r12
    mov rdx,r13
    call EVP_DigestUpdate@PLT
    cmp eax,1
    jne .Lintegrity
.Lwrite:
    test r13,r13
    jz .Lok
    mov edi,[rip+fd]
    mov rsi,r12
    mov rdx,r13
    mov eax,1
    syscall
    cmp rax,-4
    je .Lwrite
    test rax,rax
    jle .Lio
    add r12,rax
    sub r13,rax
    jmp .Lwrite

.Lcreate:
    cmp qword ptr [rip+ctx],0
    jne .Lusage
    cmp r13,4095
    ja .Lusage
    cmp r14,1
    ja .Lusage
    call EVP_MD_CTX_new@PLT
    test rax,rax
    jz .Lintegrity
    mov [rip+ctx],rax
    call EVP_sha256@PLT
    mov rsi,rax
    mov rdi,[rip+ctx]
    xor edx,edx
    call EVP_DigestInit_ex@PLT
    cmp eax,1
    jne .Lintegrity
    test r13,r13
    jnz 1f
    test r14,r14
    jnz .Lusage
    mov dword ptr [rip+fd],1
    jmp .Lok
1:  lea rbx,[rip+dest]
    lea r15,[rip+temp]
    xor ecx,ecx
2:  mov al,[r12+rcx]
    test al,al
    jz .Lusage
    mov [rbx+rcx],al
    mov [r15+rcx],al
    inc rcx
    cmp rcx,r13
    jb 2b
    mov byte ptr [rbx+rcx],0
    test r14,r14
    jnz 3f
    mov rdi,rbx
    mov esi,0xa0241                # WRONLY | CREAT | TRUNC | NOFOLLOW | CLOEXEC
    mov edx,384
    mov eax,2
    syscall
    jmp 4f
3:  lea rdi,[r15+r13]
    lea rsi,[rip+suffix]
    mov ecx,13
    rep movsb
    mov rdi,r15
    call mkstemp@PLT
    test eax,eax
    js .Lio
    mov dword ptr [rip+staged],1
4:  test eax,eax
    js .Lio
    mov [rip+fd],eax
    mov dword ptr [rip+owned],1
    jmp .Lok

.Lfinish:
    lea rbx,[rip+digest]
    mov rdi,[rip+ctx]
    mov rsi,rbx
    xor edx,edx
    call EVP_DigestFinal_ex@PLT
    cmp eax,1
    jne .Lintegrity
    test r13,r13
    jz .Lcommit
    cmp r13,64
    jne .Lusage
    lea rdi,[rip+digits]
    xor ecx,ecx
1:  movzx eax,byte ptr [rbx+rcx]
    mov edx,eax
    shr eax,4
    and edx,15
    mov sil,[r12+rcx*2]
    or sil,32
    cmp sil,[rdi+rax]
    jne .Lintegrity
    mov sil,[r12+rcx*2+1]
    or sil,32
    cmp sil,[rdi+rdx]
    jne .Lintegrity
    inc ecx
    cmp ecx,32
    jb 1b
.Lcommit:
    cmp dword ptr [rip+owned],0
    je .Lrelease
    mov edi,[rip+fd]
    cmp dword ptr [rip+staged],0
    je 1f
    mov eax,74
    syscall
    test eax,eax
    js .Lio
1:  mov dword ptr [rip+owned],0
    mov eax,3
    syscall
    test eax,eax
    js .Lio
    cmp dword ptr [rip+staged],0
    je .Lrelease
    xor edi,edi
    call alarm@PLT
    lea rdi,[rip+temp]
    lea rsi,[rip+dest]
    mov eax,82
    syscall
    test eax,eax
    js .Lio
    mov dword ptr [rip+staged],0
.Lrelease:
    call cancel_output
    jmp .Lreturn
.Lcancel:
    call cancel_output
    jmp .Lreturn
.Lusage:
    mov rax,-2
    jmp .Lreturn
.Lio:
    mov rax,-23
    jmp .Lreturn
.Lintegrity:
    mov rax,-65
    jmp .Lreturn
.Lok:
    xor eax,eax
.Lreturn:
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbx
    ret
cancel_output:
    push rbx
    xor ebx,ebx
    mov rdi,[rip+ctx]
    test rdi,rdi
    jz 1f
    mov qword ptr [rip+ctx],0
    call EVP_MD_CTX_free@PLT
1:  cmp dword ptr [rip+owned],0
    je 2f
    mov dword ptr [rip+owned],0
    mov edi,[rip+fd]
    mov eax,3
    syscall
    test eax,eax
    jns 2f
    mov rbx,-23
2:  cmp dword ptr [rip+staged],0
    je 3f
    lea rdi,[rip+temp]
    mov eax,87
    syscall
    test eax,eax
    jns 4f
    mov rbx,-23
    jmp 3f
4:  mov dword ptr [rip+staged],0
3:  mov rax,rbx
    pop rbx
    ret

# Async handler for stalls outside socket polling. Never re-enter libc,
# the resolver or OpenSSL. Cleanup is best effort after a deadline.
.global timeout_cancel
timeout_cancel:
    cmp dword ptr [rip+staged],0
    je 1f
    lea rdi,[rip+temp]
    mov eax,87
    syscall
1:  mov edi,2
    lea rsi,[rip+timeout_text]
    mov edx,timeout_end-timeout_text
    mov eax,1
    syscall
    mov edi,28
    mov eax,231
    syscall
    ud2
timeout_text: .ascii "lfetch: deadline exceeded\n"
timeout_end:
.section .note.GNU-stack,"",@progbits
