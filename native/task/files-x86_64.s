.intel_syntax noprefix
.text
# Durable file changes: open files for writing, flush them to storage,
# resize, rename, lock, remove, make directories and seek. See files.md
# for the calling convention. Direct Linux syscalls, base integer
# instructions, no relocations. Every call retries EINTR where Linux can
# report it and returns a negative errno on failure.
files_begin:
    .long .Lfiles_create - files_begin
    .long .Lfiles_seek - files_begin
    .long .Lfiles_sync - files_begin
    .long .Lfiles_lock - files_begin
    .long .Lfiles_resize - files_begin
    .long .Lfiles_rename - files_begin
    .long .Lfiles_unlink - files_begin
    .long .Lfiles_mkdir - files_begin

.Lfiles_invalid:
    mov rax, -22
    ret
.Lfiles_badfd:
    mov rax, -9
    ret

# Copy the path slice rdi (base), rsi (capacity), rdx (length) into the
# 4,096-byte buffer at r8 and terminate it. Returns zero or a negative
# errno in rax. Uses only rax and r11, so the other arguments survive.
.Lfiles_path:
    test rdi, rdi
    jz 8f
    test rsi, rsi
    js 8f
    test rdx, rdx
    jle 8f
    cmp rdx, rsi
    ja 8f
    mov rax, rdi
    add rax, rsi
    jc 8f
    cmp rdx, 4095
    ja 9f
    xor r11d, r11d
1:  mov al, [rdi+r11]
    test al, al
    jz 8f
    mov [r8+r11], al
    inc r11
    cmp r11, rdx
    jb 1b
    mov byte ptr [r8+r11], 0
    xor eax, eax
    ret
8:  mov rax, -22
    ret
9:  mov rax, -36
    ret

# create(base, capacity, length, how, perm) -> descriptor. The low two
# bits of how choose the creation policy: 0 the file must exist, 1 create
# it when missing, 2 create a new file only, 3 create it or empty it.
# Bit 2 appends every write. The file opens for reading and writing with
# close-on-exec and without following a final symbolic link. perm is
# 0 through 0o777 and the process umask still applies.
.Lfiles_create:
    cmp rcx, 7
    ja .Lfiles_invalid
    cmp r8, 0x1ff
    ja .Lfiles_invalid
    mov r9, r8
    mov r10, rcx
    sub rsp, 4096
    mov r8, rsp
    call .Lfiles_path
    test rax, rax
    js 9f
    mov edx, 0xa0002
    mov eax, r10d
    and eax, 3
    jz 3f
    or edx, 0x40
    cmp eax, 2
    jb 3f
    ja 2f
    or edx, 0x80
    jmp 3f
2:  or edx, 0x200
3:  test r10d, 4
    jz 4f
    or edx, 0x400
4:  mov rdi, -100
    mov rsi, rsp
    mov r10, r9
5:  mov eax, 257
    syscall
    cmp rax, -4
    je 5b
9:  add rsp, 4096
    ret

# seek(fd, offset, whence) -> new offset. whence 0 counts from the start,
# 1 from the current offset and 2 from the end.
.Lfiles_seek:
    cmp rdi, 0x7fffffff
    ja .Lfiles_badfd
    cmp rdx, 2
    ja .Lfiles_invalid
    mov eax, 8
    syscall
    ret

# sync(fd) flushes file data and metadata, or a directory's entries.
.Lfiles_sync:
    cmp rdi, 0x7fffffff
    ja .Lfiles_badfd
1:  mov eax, 74
    syscall
    cmp rax, -4
    je 1b
    ret

# lock(fd, how) takes a whole-file advisory lock: 0 releases it, 1 shares
# it and 2 holds it alone. Adding 4 fails with EAGAIN instead of waiting.
.Lfiles_lock:
    cmp rdi, 0x7fffffff
    ja .Lfiles_badfd
    cmp rsi, 6
    ja .Lfiles_invalid
    mov eax, esi
    and eax, 3
    cmp eax, 3
    je .Lfiles_invalid
    test eax, eax
    jnz 1f
    or esi, 8
1:  mov eax, 73
    syscall
    cmp rax, -4
    je 1b
    ret

# resize(fd, size) cuts or extends a file opened for writing.
.Lfiles_resize:
    cmp rdi, 0x7fffffff
    ja .Lfiles_badfd
    test rsi, rsi
    js .Lfiles_invalid
1:  mov eax, 77
    syscall
    cmp rax, -4
    je 1b
    ret

# rename(fromBase, fromCapacity, fromLength, toBase, toCapacity, toLength)
# replaces the target in one step when both names share a filesystem.
.Lfiles_rename:
    sub rsp, 8216
    mov [rsp+8192], rcx
    mov [rsp+8200], r8
    mov [rsp+8208], r9
    mov r8, rsp
    call .Lfiles_path
    test rax, rax
    js 9f
    mov rdi, [rsp+8192]
    mov rsi, [rsp+8200]
    mov rdx, [rsp+8208]
    lea r8, [rsp+4096]
    call .Lfiles_path
    test rax, rax
    js 9f
    mov rdi, -100
    mov rsi, rsp
    mov rdx, -100
    lea r10, [rsp+4096]
    xor r8d, r8d
1:  mov eax, 316
    syscall
    cmp rax, -4
    je 1b
9:  add rsp, 8216
    ret

# unlink(base, capacity, length) removes a name that is not a directory.
.Lfiles_unlink:
    sub rsp, 4096
    mov r8, rsp
    call .Lfiles_path
    test rax, rax
    js 9f
    mov rdi, -100
    mov rsi, rsp
    xor edx, edx
1:  mov eax, 263
    syscall
    cmp rax, -4
    je 1b
9:  add rsp, 4096
    ret

# mkdir(base, capacity, length, perm) makes one directory.
.Lfiles_mkdir:
    cmp rcx, 0x1ff
    ja .Lfiles_invalid
    mov r9, rcx
    sub rsp, 4096
    mov r8, rsp
    call .Lfiles_path
    test rax, rax
    js 9f
    mov rdi, -100
    mov rsi, rsp
    mov rdx, r9
1:  mov eax, 258
    syscall
    cmp rax, -4
    je 1b
9:  add rsp, 4096
    ret
files_end:
