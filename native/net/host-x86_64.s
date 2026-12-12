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
.balign 16
module:
    .incbin "build/lfetch.x86_64.ktm"
module_end:
.section .note.GNU-stack,"",@progbits
