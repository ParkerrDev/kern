# A bounded snapshot group. No child shares writable memory or an fd
# table. Only the parent writes the original stdout. Each worker reads
# one byte of actual group width before calling the statically bound job.
.section .rodata
.macro wg_close slot
    mov edi,[rsp+\slot]
    mov eax,3
    syscall
.endm
tx_workers:
    push rbx
    push r12
    push r13
    sub rsp,4192
    mov r13,rax
    dec rax
    cmp rax,16
    jae .Lwg_invalid
    mov eax,39
    syscall
    mov [rsp+88],rax
    mov rdi,rsp
    xor esi,esi
    mov eax,293
    syscall
    test rax,rax
    js .Lwg_unavailable
    cmp dword ptr [rsp],2
    jle .Lwg_drop_gate
    lea rdi,[rsp+8]
    xor esi,esi
    mov eax,293
    syscall
    test rax,rax
    js .Lwg_drop_gate
    xor r12d,r12d
.Lwg_spawn:
    mov edi,17
    xor esi,esi
    xor edx,edx
    xor r10d,r10d
    xor r8d,r8d
    mov eax,56
    syscall
    test rax,rax
    jz .Lwg_child
    js .Lwg_started
    mov [rsp+16+r12*4],eax
    inc r12d
    cmp r12d,r13d
    jb .Lwg_spawn
.Lwg_started:
    wg_close 12
    test r12,r12
    jnz .Lwg_release
    wg_close 8
.Lwg_drop_gate:
    wg_close 0
    wg_close 4
.Lwg_unavailable:
    mov rax,-1
    jmp .Lwg_done
.Lwg_release:
    wg_close 0
    xor r13d,r13d
    mov eax,r12d
    mov ecx,r12d
    lea rdi,[rsp+96]
    cld
    rep stosb
1:  mov edi,[rsp+4]
    lea rsi,[rsp+96]
    mov edx,r12d
    mov eax,1
    syscall
    cmp rax,-4
    je 1b
    cmp rax,r12
    je 2f
    mov r13d,2
2:  wg_close 4
.Lwg_drain:
    mov edi,[rsp+8]
    lea rsi,[rsp+96]
    mov edx,4096
    xor eax,eax
    syscall
    cmp rax,-4
    je .Lwg_drain
    test rax,rax
    jz .Lwg_eof
    js .Lwg_io_error
    mov rdx,rax
.Lwg_forward:
    mov edi,1
    mov eax,1
    syscall
    cmp rax,-4
    je .Lwg_forward
    test rax,rax
    jle .Lwg_io_error
    add rsi,rax
    sub rdx,rax
    jnz .Lwg_forward
    jmp .Lwg_drain
.Lwg_io_error:
    mov r13d,2
.Lwg_eof:
    wg_close 8
.Lwg_join:
    dec r12d
    mov edi,[rsp+16+r12*4]
1:  lea rsi,[rsp+80]
    xor edx,edx
    xor r10d,r10d
    mov eax,61
    syscall
    cmp rax,-4
    je 1b
    cmp rax,rdi
    jne 2f
    mov eax,[rsp+80]
    sub eax,0x3000
    jz 3f
    cmp eax,256
    jne 2f
    or r13d,1
    jmp 3f
2:  mov r13d,2
3:  test r12d,r12d
    jnz .Lwg_join
    mov eax,r13d
    cmp eax,1
    jbe .Lwg_done
.Lwg_invalid:
    mov rax,-2
    jmp .Lwg_done
.Lwg_child:
    # Cancel on parent death, including the interval before prctl.
    mov edi,1
    mov esi,9
    mov eax,157
    syscall
    test rax,rax
    jnz .Lwg_bad_child
    mov eax,110
    syscall
    cmp rax,[rsp+88]
    jne .Lwg_bad_child
    wg_close 4
    wg_close 8
    mov edi,[rsp+12]
    mov esi,1
    xor edx,edx
    mov eax,292
    syscall
    cmp rax,1
    jne .Lwg_bad_child
    wg_close 12
1:  mov edi,[rsp]
    lea rsi,[rsp+96]
    mov edx,1
    xor eax,eax
    syscall
    cmp rax,-4
    je 1b
    cmp rax,1
    jne .Lwg_bad_child
    wg_close 0
    movzx eax,byte ptr [rsp+96]
    cmp r12,rax
    jae .Lwg_bad_child
    add rsp,4216
    push r12
    push rax
    call tx_worker_job
    cmp rax,1
    ja .Lwg_bad_child
    lea edi,[rax+48]
    jmp 1f
.Lwg_bad_child:
    mov edi,74
1:  mov eax,60
    syscall
    ud2
.Lwg_done:
    add rsp,4192
    pop r13
    pop r12
    pop rbx
    .byte 0xeb,5                # skip the five-byte callback jump
tx_worker_job:
.purgem wg_close
.text
