# Position-independent task support. The first nine offsets target the
# syscall adapters. The compiler can only call a statically selected entry.
.include "native/task/io-x86_64.s"
tx_equal:
    cmp rdx,rsi
    ja tx_error
    cmp rdx,r8
    jne 1f
    mov rsi,rcx
    mov rcx,rdx
    xor eax,eax
    cmp rcx,rcx
    repe cmpsb
    sete al
    ret
1:  xor eax,eax
    ret
tx_error:
    mov eax,1
    mov edi,2
    lea rsi,[rip+.Ltask_message]
    mov edx,tx_end-.Ltask_message
    syscall
    mov eax,231
    .byte 0xbf
tx_status: .long 2
    syscall
    ud2
.Ltask_message:
    .ascii "kern: task failed (I/O, range or overflow)\n"
tx_end:

# Fixed runtime fields are storage size, main offset, signal setup and
# failure handler offsets. No field is consulted until the CRC agrees.
tx_start:
    .long 0,0,0,0
    .byte 0x48,0x8d,0x35
    .long 0
    mov r12,rsi
    lea rdi,[rip+tx_finish]
    crc32c
    cmp eax,[rdi]
    je 1f
    mov edi,65
    jmp .Ltx_exit
1:  mov r14,rsp
    lea rbx,[rip+tx_start]
    mov eax,[rbx+8]
    add rax,r12
    call rax
    test rax,rax
    js .Ltx_error
    xor edi,edi
    mov esi,[rbx]
    mov edx,3
    mov r10d,0x22
    mov r8,-1
    xor r9d,r9d
    mov eax,9
    syscall
    cmp rax,-4095
    jae .Ltx_error
    mov r15,rax
    mov eax,[rbx+4]
    add rax,r12
    call rax
    cmp rax,255
    ja .Ltx_error
    mov edi,eax
.Ltx_exit:
    mov eax,60
    syscall
    ud2
.Ltx_error:
    mov eax,[rbx+12]
    add rax,r12
    jmp rax
    .ascii "KRN1"
tx_finish:

.include "native/task/fs-x86_64.s"
tx_interrupt:
    sub rsp,32
    lea rax,[rip+.Ltx_cancel]
    mov [rsp],rax
    mov qword ptr [rsp+8],0x04000000
    mov [rsp+16],rax
    mov qword ptr [rsp+24],0
    mov edi,2
    mov rsi,rsp
    xor edx,edx
    mov r10d,8
    mov eax,13
    syscall
    add rsp,32
    jmp tx_int_end
.Ltx_cancel:
    mov eax,1
    mov edi,2
    lea rsi,[rip+.Ltx_int_message]
    mov edx,18
    syscall
    mov eax,60
    mov edi,1
    syscall
    ud2
.Ltx_int_message:
    .ascii "kern: interrupted\n"
tx_int_end:

tx_put:
    mov rax,-1
    cmp rdx,rsi
    ja tx_put_end
    sub rsi,rdx
    cmp r8,rsi
    ja tx_put_end
    lea rax,[rdx+r8]
    add rdi,rdx
    mov rsi,rcx
    mov rcx,r8
    rep movsb
tx_put_end:
