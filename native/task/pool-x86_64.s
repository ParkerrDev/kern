# Process-private task storage reserves word zero. Only pool opens a
# shared mapping there. Its sixteen slot headers occupy separate cache
# lines. The copy area begins at 4096 and ends at 4096 + 16*8192.
.section .rodata
tx_pool:
    mov r9,rax
    dec rax
    cmp rax,16
    jb 1f
    mov rax,-2
    jmp 3f
1:  push r9
    xor edi,edi
    mov esi,135168
    mov edx,3
    mov r10d,33
    mov r8,-1
    xor r9d,r9d
    mov eax,9
    syscall
    pop r9
    cmp rax,-4095
    jae 2f
    test rax,rax
    jnz 4f
    # Address zero is the unavailable sentinel even if permitted by Linux.
    xor edi,edi
    mov esi,135168
    mov eax,11
    syscall
2:  mov rax,-1
3:  jmp 5f
4:  mov [r15],rax
    mov rax,r9
5:  test rax,rax
    .byte 0x0f,0x88             # js past group and cleanup
tx_pool_end:
    # All children have been reaped. A locked or unread slot fails the
    # task, even if every job returned success.
    mov r8,rax
    mov rdi,[r15]
    mov qword ptr [r15],0
    xor ecx,ecx
1:  cmp dword ptr [rdi+rcx],0
    jne 2f
    add ecx,64
    cmp ecx,1024
    jb 1b
    jmp 3f
2:  mov r8,-2
3:  mov esi,135168
    mov eax,11
    syscall
    test rax,rax
    jz 4f
    mov r8,-2
4:  mov rax,r8
tx_pool_ops:
    # offer(src, capacity, bytes). States are 0 free, -1 exclusively
    # owned, or a published byte count. The locked claim acquires the
    # previous release. Aligned x86 stores release all preceding copies.
    cmp rdx,rsi
    ja 4f
    lea rax,[rdx-1]
    cmp rax,8192
    jae 4f
    mov r8,[r15]
    test r8,r8
    jz 3f
    mov r9,r8
    lea r10,[r8+4096]
    mov r11d,-1
1:  cmp dword ptr [r9],0
    jne 2f
    xor eax,eax
    lock cmpxchg [r9],r11d
    jne 2f
    mov rsi,rdi
    mov rdi,r10
    mov ecx,edx
    cld
    rep movsb
    mov [r9],edx
    mov eax,1
    ret
2:  add r9,64
    add r10,8192
    lea rax,[r8+1024]
    cmp r9,rax
    jb 1b
3:  xor eax,eax
    ret
4:  mov rax,-1
    ret
tx_pool_poll:
    # poll(dst, capacity). No packet length can exceed the checked
    # destination. Read the payload only after claiming its length.
    mov r8,[r15]
    test r8,r8
    jz 3f
    mov r9,r8
    lea r10,[r8+4096]
    mov r11d,-1
1:  mov eax,[r9]
    test eax,eax
    jle 2f
    cmp eax,8192
    ja 4f
    cmp rax,rsi
    ja 4f
    lock cmpxchg [r9],r11d
    jne 1b
    mov rsi,r10
    mov ecx,eax
    cld
    rep movsb
    mov dword ptr [r9],0
    ret
2:  add r9,64
    add r10,8192
    lea rax,[r8+1024]
    cmp r9,rax
    jb 1b
3:  xor eax,eax
    ret
4:  mov rax,-1
    ret
tx_pool_finish:
.text
