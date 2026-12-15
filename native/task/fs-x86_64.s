.intel_syntax noprefix
.text
fs_begin:
    .long .Lfs_dir - fs_begin
    .long .Lfs_entries - fs_begin
    .long .Lfs_meta - fs_begin
    .long .Lfs_target - fs_begin
    .long .Lfs_dirmeta - fs_begin
    .long .Lfs_childdir - fs_begin
    .long .Lfs_childmeta - fs_begin
    .long .Lfs_diskmeta - fs_begin
    .long .Lfs_childdisk - fs_begin

.Lfs_invalid:
    mov rax, -22
    ret
.Lfs_long:
    mov rax, -36
    ret
.Lfs_badfd:
    mov rax, -9
    ret

.Lfs_entries:
    cmp rdi, 0x7fffffff
    ja .Lfs_badfd
    test rdx, rdx
    jz .Lfs_invalid
    cmp rdx, 0x7fffffff
    ja .Lfs_invalid
    test rsi, rsi
    jz .Lfs_invalid
    mov rax, rsi
    add rax, rdx
    jc .Lfs_invalid
.Lfs_entries_again:
    mov eax, 217
    syscall
    cmp rax, -4
    je .Lfs_entries_again
    ret

# Resolve "." against the descriptor. This requires directory search
# permission, unlike statx with AT_EMPTY_PATH.
.Lfs_dirmeta:
    cmp rdi, 0x7fffffff
    ja .Lfs_badfd
    test rsi, rsi
    jz .Lfs_invalid
    cmp rdx, 10
    jb .Lfs_invalid
    mov rax, rdx
    shr rax, 60
    jnz .Lfs_invalid
    shl rdx, 3
    add rdx, rsi
    jc .Lfs_invalid
    mov r8, rsi
    sub rsp, 4096
    mov word ptr [rsp], 46
    mov rsi, rsp
    xor ecx, ecx
    mov r10d, 0x7ff
    jmp .Lfs_stat

# Child lookups require one ordinary name. Carry the request mask in
# r10, distinct from the openat and readlinkat dispatch numbers.
.Lfs_childdisk:
    mov rax, r10
    mov r10d, 0x707
    jmp .Lfs_child
.Lfs_childmeta:
    mov rax, r10
    mov r10d, 0x7ff
    jmp .Lfs_child
.Lfs_childdir:
    mov r10d, 257
.Lfs_child:
    cmp rdi, 0x7fffffff
    ja .Lfs_badfd
    test rsi, rsi
    jz .Lfs_invalid
    test rdx, rdx
    js .Lfs_invalid
    cmp rcx, rdx
    ja .Lfs_invalid
    add rsi, rcx
    jc .Lfs_invalid
    mov r11, rdi
    mov rdi, rsi
    sub rdx, rcx
    mov rsi, rdx
    mov rdx, r8
    xor ecx, ecx
    cmp r10d, 257
    je .Lfs_slice
    mov r8, r9
    mov r9, rax
    jmp .Lfs_words

.Lfs_dir:
    cmp rcx, 1
    ja .Lfs_invalid
    mov r10d, 257
    mov r11, -100
    jmp .Lfs_slice

.Lfs_diskmeta:
    mov r10d, 0x707
    jmp .Lfs_follow
.Lfs_meta:
    mov r10d, 0x7ff
.Lfs_follow:
    cmp rcx, 1
    ja .Lfs_invalid
    mov r11, -100
.Lfs_words:
    cmp r9, 7
    jb .Lfs_invalid
    cmp r10d, 0x707
    je .Lfs_extent
    cmp r9, 10
    jb .Lfs_invalid
.Lfs_extent:
    mov rax, r9
    shr rax, 60
    jnz .Lfs_invalid
    shl r9, 3
    jmp .Lfs_output

.Lfs_target:
    test r8, r8
    jz .Lfs_invalid
    cmp r8, 0x7fffffff
    ja .Lfs_invalid
    mov r9, r8
    mov r8, rcx
    mov r10d, 267
    mov r11, -100

# r8 and r9 hold the output address and byte capacity. Keep the path read-only.
.Lfs_output:
    test r8, r8
    jz .Lfs_invalid
    mov rax, r8
    add rax, r9
    jc .Lfs_invalid
    cmp rax, rdi
    jbe .Lfs_slice
    mov rax, rdi
    add rax, rdx
    jc .Lfs_invalid
    cmp r8, rax
    jb .Lfs_invalid

.Lfs_slice:
    test rdi, rdi
    jz .Lfs_invalid
    test rsi, rsi
    js .Lfs_invalid
    test rdx, rdx
    jz .Lfs_invalid
    cmp rdx, rsi
    ja .Lfs_invalid
    add rsi, rdi
    jc .Lfs_invalid
    cmp rdx, 4095
    ja .Lfs_long
    sub rsp, 4096
    xor esi, esi
.Lfs_copy:
    mov al, [rdi+rsi]
    test al, al
    jz .Lfs_nul
    cmp al, 47
    jne .Lfs_store
    test r11, r11
    jns .Lfs_nul
.Lfs_store:
    mov [rsp+rsi], al
    inc rsi
    cmp rsi, rdx
    jb .Lfs_copy
    mov byte ptr [rsp+rsi], 0
    mov rsi, rsp
    mov rdi, r11
    test rdi, rdi
    js .Lfs_dispatch
    cmp word ptr [rsp], 46
    je .Lfs_nul
    cmp rdx, 2
    jne .Lfs_dispatch
    cmp word ptr [rsp], 0x2e2e
    je .Lfs_nul
.Lfs_dispatch:
    cmp r10d, 257
    je .Lfs_open
    cmp r10d, 267
    je .Lfs_link

# statx(dirfd, path, flags, mask, scratch)
.Lfs_stat:
    mov r9, r8
    xor ecx, 1
    shl ecx, 8
    mov edx, ecx
    sub rsp, 256
    mov r8, rsp
.Lfs_stat_again:
    mov eax, 332
    syscall
    cmp rax, -4
    je .Lfs_stat_again
    test rax, rax
    js .Lfs_stat_done
    mov eax, [rsp]
    cmp r10d, 0x707
    je .Lfs_disk
    and eax, 0x35f
    cmp eax, 0x35f
    jne .Lfs_missing
    movzx eax, word ptr [rsp+28]
    mov [r9], rax
    mov eax, [rsp+16]
    mov [r9+8], rax
    mov eax, [rsp+20]
    mov [r9+16], rax
    mov eax, [rsp+24]
    mov [r9+24], rax
    mov rax, [rsp+40]
    mov [r9+32], rax
    mov rax, [rsp+112]
    mov [r9+40], rax
    mov rax, [rsp+32]
    mov [r9+48], rax
    mov eax, [rsp+136]
    mov [r9+56], rax
    mov eax, [rsp+140]
    mov [r9+64], rax
    mov eax, [rsp+120]
    mov [r9+72], rax
    xor eax, eax
    jmp .Lfs_stat_done
.Lfs_disk:
    and eax, 0x707
    cmp eax, 0x707
    jne .Lfs_missing
    movzx eax, word ptr [rsp+28]
    mov [r9], rax
    mov eax, [rsp+16]
    mov [r9+8], rax
    mov rax, [rsp+40]
    mov [r9+16], rax
    mov rax, [rsp+48]
    mov [r9+24], rax
    mov rax, [rsp+32]
    mov [r9+32], rax
    mov eax, [rsp+136]
    mov [r9+40], rax
    mov eax, [rsp+140]
    mov [r9+48], rax
    xor eax, eax
    jmp .Lfs_stat_done
.Lfs_missing:
    mov rax, -61
.Lfs_stat_done:
    add rsp, 256
    jmp .Lfs_done

# O_DIRECTORY | O_CLOEXEC, plus O_NOFOLLOW when requested.
.Lfs_open:
    mov edx, 0x90000
    test rcx, rcx
    jnz .Lfs_flags
    or edx, 0x20000
.Lfs_flags:
    xor r10d, r10d
.Lfs_open_again:
    mov eax, 257
    syscall
    cmp rax, -4
    je .Lfs_open_again
    jmp .Lfs_done

.Lfs_link:
    mov rdx, r8
    mov r10, r9
.Lfs_link_again:
    mov eax, 267
    syscall
    cmp rax, -4
    je .Lfs_link_again
    cmp rax, r10
    jne .Lfs_done
    mov rax, -36
    jmp .Lfs_done
.Lfs_nul:
    mov rax, -22
.Lfs_done:
    add rsp, 4096
    ret
fs_end:

# Emitted independently of the table. searchdir(fd,base,capacity,offset,n)
# appends "/." in private storage, so search on the child is required.
tx_searchdir:
    cmp rdi, 0x7fffffff
    ja .Lsd_badfd
    test rsi, rsi
    jz .Lsd_invalid
    test rdx, rdx
    js .Lsd_invalid
    mov rax, rsi
    add rax, rdx
    jc .Lsd_invalid
    sub rdx, rcx
    jb .Lsd_invalid
    test r8, r8
    jz .Lsd_invalid
    cmp r8, rdx
    ja .Lsd_invalid
    cmp r8, 4093
    ja .Lsd_long
    add rsi, rcx
    sub rsp, 4096
    xor ecx, ecx
.Lsd_copy:
    mov al, [rsi+rcx]
    test al, al
    jz .Lsd_name
    cmp al, 47
    je .Lsd_name
    mov [rsp+rcx], al
    inc rcx
    cmp rcx, r8
    jb .Lsd_copy
    mov byte ptr [rsp+rcx], 0
    cmp word ptr [rsp], 46
    je .Lsd_name
    cmp ecx, 2
    jne .Lsd_open
    cmp word ptr [rsp], 0x2e2e
    je .Lsd_name
.Lsd_open:
    mov word ptr [rsp+rcx], 0x2e2f
    mov byte ptr [rsp+rcx+2], 0
    mov rsi, rsp
    # RESOLVE_NO_SYMLINKS, mode zero, O_CLOEXEC | O_NOFOLLOW | O_DIRECTORY
    push 4
    push 0
    push 0xb0000
    mov rdx, rsp
    mov r10d, 24
.Lsd_retry:
    mov eax, 437
    syscall
    cmp rax, -4
    je .Lsd_retry
    add rsp, 4120
    ret
.Lsd_name:
    add rsp, 4096
.Lsd_invalid:
    mov rax, -22
    ret
.Lsd_long:
    mov rax, -36
    ret
.Lsd_badfd:
    mov rax, -9
    ret
tx_searchdir_end:
