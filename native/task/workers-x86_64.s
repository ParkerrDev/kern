# A bounded snapshot group. No child shares writable memory or an fd
# table. Only pipepool can keep the original writer. Each worker reads
# one byte of actual group width before calling the statically bound job.
.section .rodata
.macro wg_close slot
    mov edi,[rsp+\slot]
    mov eax,3
    syscall
.endm
# Ordered groups retain one private reader per live child above the
# relay buffer. Only the parent owns those readers after startup.
.macro wg_template ordered,direct=0,batched=0,capture=0
.if \capture
    # Stack arguments are capacity, base and limit, in that order.
    mov rax,[rsp+16]
.endif
    push rbx
    push r12
    push r13
    sub rsp,4192+64*\ordered
    mov r13,rax
    dec rax
    cmp rax,16
    jae .Lwg_invalid\@
    mov eax,39
    syscall
    mov [rsp+88],rax
    mov rdi,rsp
    xor esi,esi
    mov eax,293
    syscall
    test rax,rax
    js .Lwg_unavailable\@
    cmp dword ptr [rsp],2
    jle .Lwg_drop_gate\@
.if \ordered
    xor r12d,r12d
.Lwg_spawn\@:
.endif
    lea rdi,[rsp+8]
.if \batched
    mov esi,0x80000
.else
    xor esi,esi
.endif
    mov eax,293
    syscall
    test rax,rax
.if \ordered
    js .Lwg_started\@
    # Best effort only. Retain the default pipe size if growth fails.
    mov edi,[rsp+8]
    mov esi,1031
    mov edx,262144
    mov eax,72
    syscall
.else
    js .Lwg_drop_gate\@
.if \direct
    # Make one decision before cloning. Never mix split relay writes
    # with direct records. Require plain O_WRONLY and a real pipe.
    mov dword ptr [rsp+84],0
    mov edi,1
    mov esi,3
    xor edx,edx
    mov eax,72
    syscall
    cmp rax,1
    jne .Lwg_mode\@
    mov esi,1032
    mov eax,72
    syscall
    cmp rax,4096
    jl .Lwg_mode\@
    mov dword ptr [rsp+84],1
.Lwg_mode\@:
.if \batched
    # One group-private lock inode, even when stdout bypasses the relay.
    # Packet headers end at 1024 and the reduction slots end at 1152.
    mov rdx,[r15]
    mov eax,[rsp+12]
    mov [rdx+1152],eax
.endif
.endif
    xor r12d,r12d
.Lwg_spawn\@:
.endif
    mov edi,17
    xor esi,esi
    xor edx,edx
    xor r10d,r10d
    xor r8d,r8d
    mov eax,56
    syscall
    test rax,rax
    jz .Lwg_child\@
.if \ordered
    js .Lwg_clone_failed\@
.else
    js .Lwg_started\@
.endif
    mov [rsp+16+r12*4],eax
.if \ordered
    wg_close 12
    mov eax,[rsp+8]
    mov [rsp+4192+r12*4],eax
.endif
    inc r12d
    cmp r12d,r13d
    jb .Lwg_spawn\@
.if \ordered
    jmp .Lwg_release\@
.Lwg_clone_failed\@:
    wg_close 8
    wg_close 12
.Lwg_started\@:
    test r12,r12
    jnz .Lwg_release\@
.else
.Lwg_started\@:
    wg_close 12
    test r12,r12
    jnz .Lwg_release\@
    wg_close 8
.endif
.Lwg_drop_gate\@:
    wg_close 0
    wg_close 4
.Lwg_unavailable\@:
    mov rax,-1
    jmp .Lwg_done\@
.Lwg_release\@:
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
.if \ordered
.if \capture
    # r8 and r9 survive read, close and wait4 in the parent.
    mov r8,[rsp+4288]
    mov r9,[rsp+4280]
.endif
    xor ebx,ebx
.Lwg_next\@:
    mov edi,[rsp+4192+rbx*4]
    mov [rsp+8],edi
    # An earlier failed join suppresses output. Still drain live
    # producers so the parent does not cause a second error. A real
    # relay failure closes readers to stop even unbounded producers.
    test r13d,4
    jnz .Lwg_eof\@
.if !\capture
    test r13d,2
    jnz .Lwg_drain\@
    # Try pipe-to-pipe forwarding. A sink such as an append-only file
    # can reject splice. In that case resume at the unread pipe suffix.
.Lwg_splice\@:
    mov edi,[rsp+8]
    xor esi,esi
    mov edx,1
    xor r10d,r10d
    mov r8d,65536
    xor r9d,r9d
    mov eax,275
    syscall
    test rax,rax
    jg .Lwg_splice\@
    jz .Lwg_eof\@
    cmp rax,-4
    je .Lwg_splice\@
.endif
.endif
.Lwg_drain\@:
    mov edi,[rsp+8]
.if \capture
    mov rsi,r8
    mov rdx,r9
    test rdx,rdx
    jnz 1f
    # A full destination still needs an EOF check, including later pipes.
    lea rsi,[rsp+96]
    mov edx,1
1:
.else
    lea rsi,[rsp+96]
    mov edx,4096
.endif
    xor eax,eax
    syscall
    cmp rax,-4
    je .Lwg_drain\@
    test rax,rax
    jz .Lwg_eof\@
    js .Lwg_io_error\@
.if \capture
    sub r9,rax
    jc .Lwg_io_error\@
    add r8,rax
.else
.if \ordered
    test r13d,2
    jnz .Lwg_drain\@
.endif
    mov rdx,rax
.Lwg_forward\@:
    mov edi,1
    mov eax,1
    syscall
    cmp rax,-4
    je .Lwg_forward\@
    test rax,rax
    jle .Lwg_io_error\@
    add rsi,rax
    sub rdx,rax
    jnz .Lwg_forward\@
.endif
    jmp .Lwg_drain\@
.Lwg_io_error\@:
.if \ordered
    mov r13d,4
.else
    mov r13d,2
.endif
.Lwg_eof\@:
    wg_close 8
.if \ordered
    mov edi,[rsp+16+rbx*4]
.else
.Lwg_join\@:
    dec r12d
    mov edi,[rsp+16+r12*4]
.endif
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
2:
.if \ordered
    or r13d,2
.else
    mov r13d,2
.endif
3:
.if \ordered
    inc ebx
    cmp ebx,r12d
    jb .Lwg_next\@
.else
    test r12d,r12d
    jnz .Lwg_join\@
.endif
.if \capture
    mov rax,[rsp+4280]
    sub rax,r9
    test r13d,r13d
    jz .Lwg_done\@
.else
    mov eax,r13d
    cmp eax,1
    jbe .Lwg_done\@
.endif
.Lwg_invalid\@:
    mov rax,-2
    jmp .Lwg_done\@
.Lwg_child\@:
    # Cancel on parent death, including the interval before prctl.
    mov edi,1
    mov esi,9
    mov eax,157
    syscall
    test rax,rax
    jnz .Lwg_bad_child\@
    mov eax,110
    syscall
    cmp rax,[rsp+88]
    jne .Lwg_bad_child\@
    wg_close 4
    wg_close 8
.if \ordered
    xor ebx,ebx
1:  cmp ebx,r12d
    jae 2f
    mov edi,[rsp+4192+rbx*4]
    mov eax,3
    syscall
    inc ebx
    jmp 1b
2:
.endif
.if \direct
    cmp dword ptr [rsp+84],0
    jne .Lwg_keep\@
.endif
    mov edi,[rsp+12]
    mov esi,1
    xor edx,edx
    mov eax,292
    syscall
    cmp rax,1
    jne .Lwg_bad_child\@
.Lwg_keep\@:
.if !\batched
    wg_close 12
.endif
1:  mov edi,[rsp]
    lea rsi,[rsp+96]
    mov edx,1
    xor eax,eax
    syscall
    cmp rax,-4
    je 1b
    cmp rax,1
    jne .Lwg_bad_child\@
    wg_close 0
    movzx eax,byte ptr [rsp+96]
    cmp r12,rax
    jae .Lwg_bad_child\@
    add rsp,4216+64*\ordered
    push r12
    push rax
    call .Lwg_job\@
    cmp rax,1
    ja .Lwg_bad_child\@
    lea edi,[rax+48]
    jmp 1f
.Lwg_bad_child\@:
    mov edi,74
1:  mov eax,60
    syscall
    ud2
.Lwg_done\@:
    add rsp,4192+64*\ordered
    pop r13
    pop r12
    pop rbx
.if \capture
    add rsp,24
.endif
    .byte 0xeb,5                # skip the five-byte callback jump
.Lwg_job\@:
.endm
tx_workers:
    wg_template 0
tx_worker_job:
tx_ordered:
    wg_template 1
tx_ordered_job:
tx_capture:
    wg_template 1,0,0,1
tx_capture_job:
tx_pipepool:
    wg_template 0,1
tx_pipepool_job:
tx_batchpool:
    wg_template 0,1,1
tx_batchpool_job:
.purgem wg_template
.purgem wg_close
.text

# writebatch(src,capacity,count). Lock across every retry, including
# the final short batch. Process locks survive neither exit nor a crash.
.section .rodata
tx_batch:
    cmp rdx,rsi
    ja .Lbatch_invalid
    mov r8,rdx
    mov rdx,rsi
    mov rsi,rdi
    mov edi,1
    xor ecx,ecx
    mov rax,[r15]
    test rax,rax
    jz tx_batch_write
    # Linux struct flock, F_WRLCK from SEEK_SET to EOF. The descriptor
    # belongs to the private relay, never to the caller's output file.
    push qword ptr [rax+1152]
    push rsi
    push rdx
    push 0
    push 0
    push 0
    push 1
    mov edi,[rsp+48]
    mov esi,7
    mov rdx,rsp
1:  mov eax,72
    syscall
    cmp rax,-4
    je 1b
    test rax,rax
    js 3f
    mov edi,1
    mov rsi,[rsp+40]
    mov rdx,[rsp+32]
    xor ecx,ecx
    call tx_batch_write
    mov [rsp+32],rax
    mov word ptr [rsp],2
    mov edi,[rsp+48]
    mov esi,6
    mov rdx,rsp
2:  mov eax,72
    syscall
    cmp rax,-4
    je 2b
    test rax,rax
    js 3f
    mov rax,[rsp+32]
3:  add rsp,56
    ret
.Lbatch_invalid:
    mov rax,-22
    ret
tx_batch_write:
.text
