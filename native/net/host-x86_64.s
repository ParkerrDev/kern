.intel_syntax noprefix
.include "src/crc.inc"
.text
.global _start
_start:
    mov r14,rsp
    lea rbx,[rip+module]
    lea rdi,[rip+module_end-4]
    mov rsi,rbx
    crc32c
    cmp eax,[rdi]
    jne .Lcorrupt
    cmp dword ptr [rbx],0x314d544b
    jne .Lcorrupt
    cmp word ptr [rbx+18],62
    jne .Lcorrupt
    mov eax,module_end-module
    cmp [rbx+96],rax
    jne .Lcorrupt
    cmp [rbx+24],rax
    jae .Lcorrupt
    mov edi,13
    mov esi,1
    call signal@PLT
    cmp rax,-1
    je .Lfailure
    mov edi,25
    mov esi,1
    call signal@PLT
    cmp rax,-1
    je .Lfailure
    mov edi,14
    lea rsi,[rip+timeout_cancel]
    call signal@PLT
    cmp rax,-1
    je .Lfailure
    xor edi,edi
    mov rsi,[rbx+32]
    mov edx,3
    mov r10d,0x22
    mov r8,-1
    xor r9d,r9d
    mov eax,9
    syscall
    cmp rax,-4095
    jae .Lfailure
    mov r15,rax
    lea r13,[rip+adapter]
    mov rax,[rbx+24]
    add rax,rbx
    call rax
    mov r12,rax
    call cancel_output
    mov rdi,r12
    cmp rdi,255
    jbe .Lexit
.Lfailure:
    mov edi,2
    jmp .Lexit
.Lcorrupt:
    mov edi,65
.Lexit:
    mov eax,231
    syscall
    ud2

# The only dynamic call target available to the module.
adapter:
    cmp rdi,11
    je .Lauth_send
    cmp rdi,2
    je .Lauth_connect
    cmp rdi,3
    jb 1f
    cmp rdi,5
    ja 1f
    mov byte ptr [rip+auth_state],2
1:
    test rdi,rdi
    jz .Lconfigure
    cmp rdi,10
    je net_transport
    cmp rdi,5
    jbe net_transport
    jmp net_output
.Lconfigure:
    push r8
    call net_transport
    pop rdi
    test rax,rax
    jnz 1f
    sub rsp,8
    call alarm@PLT
    add rsp,8
    xor eax,eax
1:  ret
# A bearer is releasable once, on the first connection after TLS verification
# and before ordinary I/O. Only this host can address its token scratch space.
.bss
.balign 8
auth_state: .skip 1
.balign 8
auth_token: .skip 1032
.section .rodata
auth_field: .ascii "\r\nAuthorization: Bearer "
.text
.Lauth_connect:
    cmp byte ptr [rip+auth_state],0
    mov byte ptr [rip+auth_state],2
    jne net_transport
    cmp r8,65536
    jbe net_transport
    cmp r8,131071
    ja net_transport
    sub rsp,8
    call net_transport
    add rsp,8
    test rax,rax
    jnz 1f
    mov byte ptr [rip+auth_state],1
1:  ret

.Lauth_send:
    cmp byte ptr [rip+auth_state],1
    mov byte ptr [rip+auth_state],2
    jne .La_denied
    test r8,r8
    jnz .La_denied
    cmp rcx,24
    jb .La_denied
    cmp rcx,rdx
    ja .La_denied
    cmp rcx,73728
    ja .La_denied
    push r12
    push r13
    push r14
    mov r12,rsi
    mov r13,rcx
    lea rdi,[rsi+rcx-24]
    lea rsi,[rip+auth_field]
    mov ecx,24
    repe cmpsb
    jne .La_bad
    mov rsi,r12
    lea rdi,[r12+r13-3]
.La_scan:
    cmp dword ptr [rsi],0x0a0d0a0d
    je .La_bad
    inc rsi
    cmp rsi,rdi
    jb .La_scan
    xor r14d,r14d
.La_read:
    lea rsi,[rip+auth_token]
    add rsi,r14
    mov edx,1026
    sub rdx,r14
    jz .La_bad
    xor edi,edi
    xor eax,eax
    syscall
    test rax,rax
    js .La_bad
    jz .La_validate
    add r14,rax
    jmp .La_read
.La_validate:
    test r14,r14
    jz .La_bad
    lea rsi,[rip+auth_token]
    cmp byte ptr [rsi+r14-1],10
    jne 1f
    dec r14
    jz .La_bad
1:  cmp r14,1024
    ja .La_bad
    xor ecx,ecx
    xor edx,edx
.La_letter:
    movzx eax,byte ptr [rsi+rcx]
    cmp al,61
    jne 1f
    test ecx,ecx
    jz .La_bad
    mov edx,1
    jmp .La_next
1:  test edx,edx
    jnz .La_bad
    cmp al,43
    je .La_next
    cmp al,45
    jb .La_bad
    cmp al,57
    jbe .La_next
    cmp al,95
    je .La_next
    cmp al,126
    je .La_next
    or al,32
    sub al,97
    cmp al,25
    ja .La_bad
.La_next:
    inc ecx
    cmp rcx,r14
    jb .La_letter
    mov edi,4
    mov rsi,r12
    mov rdx,r13
    mov rcx,r13
    xor r8d,r8d
    call net_transport
    test rax,rax
    jne .La_clear
    mov edi,4
    lea rsi,[rip+auth_token]
    mov edx,1024
    mov rcx,r14
    xor r8d,r8d
    call net_transport
    jmp .La_clear
.La_bad:
    mov rax,-2
.La_clear:
    mov rdx,rax
    xor eax,eax
    lea rdi,[rip+auth_token]
    mov ecx,129
    rep stosq
    mov rax,rdx
    pop r14
    pop r13
    pop r12
    ret
.La_denied:
    mov rax,-2
    ret

.balign 16
module:
    .incbin "build/lfetch.x86_64.ktm"
module_end:
.section .note.GNU-stack,"",@progbits
