.intel_syntax noprefix
.text
# Child processes, descriptor readiness, a monotonic clock and
# environment lookup. See proc.md for the calling convention.
# Direct Linux syscalls, base integer instructions, no relocations.
proc_begin:
    .long .Lproc_spawn - proc_begin
    .long .Lproc_reap - proc_begin
    .long .Lproc_kill - proc_begin
    .long .Lproc_wait - proc_begin
    .long .Lproc_clock - proc_begin
    .long .Lproc_getenv - proc_begin

.Lproc_invalid:
    mov rax, -22
    ret

# monotonic() -> nanoseconds since an unspecified start.
.Lproc_clock:
    sub rsp, 16
    mov edi, 1
    mov rsi, rsp
    mov eax, 228
    syscall
    test rax, rax
    js 1f
    imul rax, qword ptr [rsp], 1000000000
    add rax, [rsp+8]
1:  add rsp, 16
    ret

# kill(pid, signal). A negative pid names a process group. Zero and -1
# would reach the caller's own group or every process, so both fail.
.Lproc_kill:
    test rdi, rdi
    jz .Lproc_invalid
    cmp rdi, -1
    je .Lproc_invalid
    mov rax, rdi
    neg rax
    cmovs rax, rdi
    cmp rax, 0x7fffffff
    ja .Lproc_invalid
    cmp rsi, 64
    ja .Lproc_invalid
    mov eax, 62
    syscall
    ret

# reap(pid, block) -> exit code 0..255, or 256 + signal number.
# Without blocking, a running child returns -EAGAIN.
.Lproc_reap:
    test rdi, rdi
    jle .Lproc_invalid
    cmp rdi, 0x7fffffff
    ja .Lproc_invalid
    cmp rsi, 1
    ja .Lproc_invalid
    xor edx, edx
    test rsi, rsi
    jnz 1f
    mov edx, 1
1:  sub rsp, 16
    mov dword ptr [rsp], 0
    mov r8, rdi
    mov r9d, edx
2:  mov rdi, r8
    mov rsi, rsp
    mov edx, r9d
    xor r10d, r10d
    mov eax, 61
    syscall
    cmp rax, -4
    je 2b
    test rax, rax
    js 4f
    jnz 3f
    mov rax, -11
    jmp 4f
3:  mov eax, [rsp]
    mov ecx, eax
    and ecx, 0x7f
    jnz 5f
    shr eax, 8
    and eax, 0xff
    jmp 4f
5:  lea eax, [rcx+256]
4:  add rsp, 16
    ret

# waitfds(base, count, n, writemask, ms) -> bit i for each ready entry.
# Negative entries are ignored. A bit in writemask asks for room to
# write instead of data to read. Hangup and error count as ready.
.Lproc_wait:
    test rdi, rdi
    jz .Lproc_invalid
    test rdx, rdx
    jle .Lproc_invalid
    cmp rdx, 63
    ja .Lproc_invalid
    cmp rdx, rsi
    ja .Lproc_invalid
    mov r9, rcx
    mov rax, rcx
    mov ecx, edx
    shr rax, cl
    jnz .Lproc_invalid
    cmp r8, -1
    jl .Lproc_invalid
    cmp r8, 0x7fffffff
    jg .Lproc_invalid
    sub rsp, 512
    xor ecx, ecx
1:  mov rax, [rdi+rcx*8]
    test rax, rax
    jns 2f
    mov eax, -1
    jmp 3f
2:  cmp rax, 0x7fffffff
    ja 8f
3:  mov [rsp+rcx*8], eax
    mov r10d, 1
    bt r9, rcx
    jnc 4f
    mov r10d, 4
4:  mov [rsp+rcx*8+4], r10d
    inc ecx
    cmp rcx, rdx
    jb 1b
    mov r9, rdx
5:  mov rdi, rsp
    mov rsi, r9
    mov rdx, r8
    mov eax, 7
    syscall
    cmp rax, -4
    je 5b
    test rax, rax
    js 9f
    xor eax, eax
    xor ecx, ecx
6:  movzx edx, word ptr [rsp+rcx*8+6]
    test edx, 0x20
    jnz 8f
    test edx, edx
    jz 7f
    bts rax, rcx
7:  inc ecx
    cmp rcx, r9
    jb 6b
    jmp 9f
8:  mov rax, -9
9:  add rsp, 512
    ret

# getenv(name, capacity, length, out, outCapacity) -> value length.
# The name cannot be empty or contain = or NUL. A missing variable
# returns -ENOENT and a value longer than the output returns -E2BIG,
# both without writing.
.Lproc_getenv:
    test rdi, rdi
    jz .Lproc_invalid
    test rsi, rsi
    js .Lproc_invalid
    test rdx, rdx
    jle .Lproc_invalid
    cmp rdx, rsi
    ja .Lproc_invalid
    mov rax, rdi
    add rax, rsi
    jc .Lproc_invalid
    test rcx, rcx
    jz .Lproc_invalid
    test r8, r8
    js .Lproc_invalid
    mov rax, rcx
    add rax, r8
    jc .Lproc_invalid
    xor eax, eax
1:  movzx r9d, byte ptr [rdi+rax]
    test r9d, r9d
    jz .Lproc_invalid
    cmp r9d, 61
    je .Lproc_invalid
    inc rax
    cmp rax, rdx
    jb 1b
    mov rax, [r14]
    lea r10, [r14+rax*8+16]
2:  mov r11, [r10]
    test r11, r11
    jz 8f
    xor eax, eax
3:  movzx r9d, byte ptr [r11+rax]
    cmp r9b, [rdi+rax]
    jne 4f
    inc rax
    cmp rax, rdx
    jb 3b
    cmp byte ptr [r11+rax], 61
    je 5f
4:  add r10, 8
    jmp 2b
5:  lea rsi, [r11+rax+1]
    xor eax, eax
6:  cmp byte ptr [rsi+rax], 0
    je 7f
    inc rax
    jmp 6b
7:  cmp rax, r8
    ja 9f
    mov rdi, rcx
    mov rcx, rax
    mov rdx, rax
    cld
    rep movsb
    mov rax, rdx
    ret
8:  mov rax, -2
    ret
9:  mov rax, -7
    ret

# spawn(spec, capacity, length, mode, ids, idCount) -> pid.
# The spec holds NUL-terminated fields: the program and its arguments,
# then optionally an empty field and environment edits, then optionally
# another empty field and one working directory.
.Lproc_spawn:
    test rdi, rdi
    jz .Lproc_invalid
    test rsi, rsi
    js .Lproc_invalid
    mov rax, rdi
    add rax, rsi
    jc .Lproc_invalid
    cmp rdx, 2
    jl .Lproc_invalid
    cmp rdx, rsi
    ja .Lproc_invalid
    test r8, r8
    jz .Lproc_invalid
    cmp r9, 4
    jb .Lproc_invalid
    test rcx, -256
    jnz .Lproc_invalid
    mov eax, ecx
    and eax, 3
    cmp eax, 3
    je .Lproc_invalid
    mov eax, ecx
    shr eax, 2
    and eax, 3
    cmp eax, 3
    je .Lproc_invalid
    cmp byte ptr [rdi+rdx-1], 0
    jne .Lproc_invalid
    cmp byte ptr [rdi], 0
    je .Lproc_invalid
    push rbx
    push rbp
    push r12
    push r13
    sub rsp, 192
    mov rbx, rdi
    mov r12, rdx
    mov r13, rcx
    mov [rsp+56], r8
    xor eax, eax
    mov [rsp+64], rax
    mov [rsp+72], rax
    mov qword ptr [rsp+80], -1
    mov qword ptr [rsp+88], -1
    mov qword ptr [rsp], -1
    mov qword ptr [rsp+8], -1
    mov qword ptr [rsp+16], -1
    mov qword ptr [rsp+24], -1
    xor eax, eax
    xor ecx, ecx
    xor r10d, r10d
    xor r11d, r11d
.Lscan:
    cmp byte ptr [rbx+rax], 0
    jne .Lscan_next
    cmp rax, rcx
    jne .Lscan_field
    inc r10d
    cmp r10d, 2
    ja .Lspawn_bad
    xor r11d, r11d
    lea rdx, [rax+1]
    cmp r10d, 1
    jne 1f
    mov [rsp+80], rdx
    jmp .Lscan_advance
1:  mov [rsp+88], rdx
    jmp .Lscan_advance
.Lscan_field:
    inc r11
    cmp r10d, 1
    jb 2f
    je 3f
    cmp r11, 1
    ja .Lspawn_bad
    jmp .Lscan_advance
2:  mov [rsp+64], r11
    jmp .Lscan_advance
3:  cmp byte ptr [rbx+rcx], 61
    je .Lspawn_bad
    mov [rsp+72], r11
.Lscan_advance:
    lea rcx, [rax+1]
.Lscan_next:
    inc rax
    cmp rax, r12
    jb .Lscan
    cmp r10d, 2
    jne 4f
    test r11, r11
    jnz 5f
4:  mov qword ptr [rsp+88], -1
5:  cmp qword ptr [rsp+64], 65536
    ja .Lspawn_bad
    cmp qword ptr [rsp+72], 65536
    ja .Lspawn_bad
    test r13d, 3
    jnz 6f
    lea rdi, [rsp]
    call .Lproc_pipe
    js .Lspawn_fail
6:  test r13d, 12
    jnz 7f
    lea rdi, [rsp+8]
    call .Lproc_pipe
    js .Lspawn_fail
7:  test r13d, 48
    jnz 8f
    lea rdi, [rsp+16]
    call .Lproc_pipe
    js .Lspawn_fail
8:  lea rdi, [rsp+24]
    call .Lproc_pipe
    js .Lspawn_fail
    mov edi, 17
    xor esi, esi
    xor edx, edx
    xor r10d, r10d
    xor r8d, r8d
    mov eax, 56
    syscall
    test rax, rax
    js .Lspawn_fail
    jz .Lspawn_child
    mov [rsp+104], rax
    mov edi, [rsp]
    call .Lproc_close
    mov edi, [rsp+12]
    call .Lproc_close
    mov edi, [rsp+20]
    call .Lproc_close
    mov edi, [rsp+28]
    call .Lproc_close
.Lspawn_status:
    mov edi, [rsp+24]
    lea rsi, [rsp+96]
    mov edx, 4
    xor eax, eax
    syscall
    cmp rax, -4
    je .Lspawn_status
    mov rbp, rax
    mov edi, [rsp+24]
    call .Lproc_close
    test rbp, rbp
    jz .Lspawn_ok
    cmp rbp, 4
    jne 1f
    mov ebp, [rsp+96]
    neg rbp
    jmp .Lspawn_reap
1:  mov rbp, -5
.Lspawn_reap:
    mov rdi, [rsp+104]
    xor esi, esi
    xor edx, edx
    xor r10d, r10d
    mov eax, 61
    syscall
    cmp rax, -4
    je .Lspawn_reap
    mov edi, [rsp+4]
    call .Lproc_close
    mov edi, [rsp+8]
    call .Lproc_close
    mov edi, [rsp+16]
    call .Lproc_close
    mov rax, rbp
    jmp .Lspawn_out
.Lspawn_ok:
    mov rdi, [rsp+56]
    mov rax, [rsp+104]
    mov [rdi], rax
    movsxd rax, dword ptr [rsp+4]
    mov [rdi+8], rax
    movsxd rax, dword ptr [rsp+8]
    mov [rdi+16], rax
    movsxd rax, dword ptr [rsp+16]
    mov [rdi+24], rax
    mov rax, [rsp+104]
.Lspawn_out:
    add rsp, 192
    pop r13
    pop r12
    pop rbp
    pop rbx
    ret
.Lspawn_bad:
    mov rax, -22
    jmp .Lspawn_out
.Lspawn_fail:
    mov rbp, rax
    xor ecx, ecx
1:  mov edi, [rsp+rcx*4]
    push rcx
    call .Lproc_close
    pop rcx
    inc ecx
    cmp ecx, 8
    jb 1b
    mov rax, rbp
    jmp .Lspawn_out

# pipe2(rdi, O_CLOEXEC). Sets the sign flag on failure.
.Lproc_pipe:
    mov esi, 0x80000
    mov eax, 293
    syscall
    test rax, rax
    ret

.Lproc_close:
    test edi, edi
    js 1f
    mov eax, 3
    syscall
1:  ret

# The child owns a copy of the parent's memory. RBX is the spec, R12 its
# length and R13 the mode. Any failure reports its errno through the
# close-on-exec status pipe and exits with 127.
.Lspawn_child:
    mov edi, [rsp+28]
    mov esi, 1030
    mov edx, 3
    mov eax, 72
    syscall
    test rax, rax
    js .Lchild_quiet
    mov ebp, eax
    xor eax, eax
    mov [rsp+112], rax
    mov [rsp+120], rax
    mov [rsp+128], rax
    mov [rsp+136], rax
    mov edi, 2
    lea rsi, [rsp+112]
    xor edx, edx
    mov r10d, 8
    mov eax, 14
    syscall
    mov edi, 13
    lea rsi, [rsp+112]
    xor edx, edx
    mov r10d, 8
    mov eax, 13
    syscall
    test r13d, 128
    jz 1f
    xor edi, edi
    xor esi, esi
    mov eax, 109
    syscall
    test rax, rax
    js .Lchild_fail
1:  mov eax, r13d
    and eax, 3
    mov edi, [rsp]
    xor esi, esi
    call .Lchild_stream
    mov eax, r13d
    shr eax, 2
    and eax, 3
    mov edi, [rsp+12]
    mov esi, 1
    call .Lchild_stream
    mov eax, r13d
    shr eax, 4
    and eax, 3
    cmp eax, 3
    je 2f
    mov edi, [rsp+20]
    mov esi, 2
    call .Lchild_stream
    jmp 3f
2:  mov edi, 1
    mov esi, 2
    mov eax, 33
    syscall
    test rax, rax
    js .Lchild_fail
3:  mov rax, [rsp+88]
    test rax, rax
    js 4f
    lea rdi, [rbx+rax]
    mov eax, 80
    syscall
    test rax, rax
    js .Lchild_fail
4:  mov rax, [r14]
    lea r8, [r14+rax*8+16]
    mov [rsp+144], r8
    xor ecx, ecx
5:  cmp qword ptr [r8+rcx*8], 0
    je 6f
    inc rcx
    jmp 5b
6:  mov rax, [rsp+64]
    add rax, [rsp+72]
    add rax, rcx
    add rax, 2
    shl rax, 3
    mov [rsp+152], rax
    lea rsi, [rax+4096]
    xor edi, edi
    mov edx, 3
    mov r10d, 0x22
    mov r8, -1
    xor r9d, r9d
    mov eax, 9
    syscall
    test rax, rax
    js .Lchild_fail
    mov r15, rax
    add rax, [rsp+152]
    mov [rsp+168], rax
    xor ecx, ecx
    xor edx, edx
7:  lea rax, [rbx+rcx]
    mov [r15+rdx*8], rax
8:  cmp byte ptr [rbx+rcx], 0
    je 9f
    inc rcx
    jmp 8b
9:  inc rcx
    inc rdx
    cmp rdx, [rsp+64]
    jb 7b
    mov qword ptr [r15+rdx*8], 0
    lea r14, [r15+rdx*8+8]
    mov r10, [rsp+80]
    add r10, rbx
    mov r11, [rsp+72]
    xor r9d, r9d
    test r13d, 64
    jnz .Lenv_edits
    mov r8, [rsp+144]
.Lenv_parent:
    mov rsi, [r8]
    test rsi, rsi
    jz .Lenv_edits
    mov rdi, r10
    mov rdx, r11
.Lenv_check:
    test rdx, rdx
    jz .Lenv_keep
    call .Lkey_equal
    jz .Lenv_skip
    call .Lnext_field
    dec rdx
    jmp .Lenv_check
.Lenv_keep:
    mov [r14+r9*8], rsi
    inc r9
.Lenv_skip:
    add r8, 8
    jmp .Lenv_parent
.Lenv_edits:
    mov rsi, r10
    mov r8, r11
.Lenv_edit:
    test r8, r8
    jz .Lenv_done
    xor ecx, ecx
1:  movzx eax, byte ptr [rsi+rcx]
    test eax, eax
    jz .Lenv_next
    inc rcx
    cmp eax, 61
    jne 1b
    mov rdi, rsi
    call .Lnext_field
    lea rdx, [r8-1]
2:  test rdx, rdx
    jz 3f
    call .Lkey_equal
    jz .Lenv_next
    call .Lnext_field
    dec rdx
    jmp 2b
3:  mov [r14+r9*8], rsi
    inc r9
.Lenv_next:
    mov rdi, rsi
    call .Lnext_field
    mov rsi, rdi
    dec r8
    jmp .Lenv_edit
.Lenv_done:
    mov qword ptr [r14+r9*8], 0
    mov rdi, [r15]
    xor ecx, ecx
1:  movzx eax, byte ptr [rdi+rcx]
    test eax, eax
    jz .Lexec_search
    inc rcx
    cmp eax, 47
    jne 1b
    mov rsi, r15
    mov rdx, r14
    mov eax, 59
    syscall
    jmp .Lchild_fail
.Lexec_search:
    mov r8, r14
1:  mov rsi, [r8]
    test rsi, rsi
    jz .Lexec_missing
    add r8, 8
    cmp dword ptr [rsi], 0x48544150
    jne 1b
    cmp byte ptr [rsi+4], 61
    jne 1b
    lea r12, [rsi+5]
    xor r13d, r13d
.Lexec_entry:
    mov rdi, [rsp+168]
    xor ecx, ecx
2:  movzx eax, byte ptr [r12+rcx]
    test eax, eax
    jz 3f
    cmp eax, 58
    je 3f
    cmp ecx, 4000
    jae .Lexec_skip
    mov [rdi+rcx], al
    inc rcx
    jmp 2b
3:  test rcx, rcx
    jnz 4f
    mov byte ptr [rdi], 46
    mov ecx, 1
4:  mov byte ptr [rdi+rcx], 47
    inc rcx
    mov rsi, [r15]
    xor edx, edx
5:  movzx eax, byte ptr [rsi+rdx]
    mov [rdi+rcx], al
    test eax, eax
    jz 6f
    inc rcx
    inc rdx
    cmp ecx, 4095
    jb 5b
    jmp .Lexec_skip
6:  mov rsi, r15
    mov rdx, r14
    mov eax, 59
    syscall
    cmp rax, -13
    jne 7f
    mov r13d, 1
    jmp .Lexec_skip
7:  cmp rax, -2
    je .Lexec_skip
    cmp rax, -20
    jne .Lchild_fail
.Lexec_skip:
    movzx eax, byte ptr [r12]
    test eax, eax
    jz .Lexec_done
    inc r12
    cmp eax, 58
    jne .Lexec_skip
    jmp .Lexec_entry
.Lexec_done:
    mov rax, -2
    test r13d, r13d
    jz .Lchild_fail
    mov rax, -13
    jmp .Lchild_fail
.Lexec_missing:
    mov rax, -2
.Lchild_fail:
    neg eax
    push rax
1:  mov edi, ebp
    mov rsi, rsp
    mov edx, 4
    mov eax, 1
    syscall
    cmp rax, -4
    je 1b
.Lchild_quiet:
    mov edi, 127
    mov eax, 231
    syscall
    ud2

# eax kind (0 pipe, 1 null, 2 inherit), edi pipe end, esi target.
# Lift the source above the standard descriptors before dup2 so a
# source that is itself 0, 1 or 2 cannot be overwritten early.
.Lchild_stream:
    cmp eax, 2
    je 3f
    push rsi
    cmp eax, 1
    jne 1f
    mov rdi, -100
    lea rsi, [rip+.Ldevnull]
    mov edx, 0x80002
    xor r10d, r10d
    mov eax, 257
    syscall
    test rax, rax
    js 2f
    mov edi, eax
1:  mov esi, 1030
    mov edx, 3
    mov eax, 72
    syscall
    test rax, rax
    js 2f
    mov edi, eax
    pop rsi
    mov eax, 33
    syscall
    test rax, rax
    js .Lchild_fail
3:  ret
2:  pop rsi
    jmp .Lchild_fail

# Compare the keys of rsi and rdi, each ending at = or NUL.
# Sets ZF when equal. Preserves every register except flags.
.Lkey_equal:
    push rax
    push rcx
    push rdx
    xor ecx, ecx
1:  movzx eax, byte ptr [rsi+rcx]
    movzx edx, byte ptr [rdi+rcx]
    cmp eax, 61
    jne 2f
    xor eax, eax
2:  cmp edx, 61
    jne 3f
    xor edx, edx
3:  cmp eax, edx
    jne 4f
    inc rcx
    test eax, eax
    jnz 1b
4:  pop rdx
    pop rcx
    pop rax
    ret

# Advance rdi past the next NUL.
.Lnext_field:
    cmp byte ptr [rdi], 0
    je 1f
    inc rdi
    jmp .Lnext_field
1:  inc rdi
    ret
.Ldevnull:
    .asciz "/dev/null"
proc_end:
