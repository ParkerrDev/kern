.intel_syntax noprefix
.text
.macro io_open invalid
# openat(AT_FDCWD, temporary_path, O_RDONLY | O_CLOEXEC, 0)
    test rsi, rsi
    js \invalid
    cmp rdx, rsi
    ja \invalid
    add rsi, rdi
    jc \invalid
    test rdx, rdx
    jz \invalid
    cmp rdx, 4095
    ja .Lio_long\@
    sub rsp, 4096
    xor ecx, ecx
.Lio_path\@:
    mov al, [rdi+rcx]
    test al, al
    jz .Lio_nul\@
    mov [rsp+rcx], al
    inc rcx
    cmp rcx, rdx
    jb .Lio_path\@
    mov byte ptr [rsp+rcx], 0
    mov rdi, -100
    mov rsi, rsp
    mov edx, 0x80000
    xor r10d, r10d
.Lio_open_again\@:
    mov eax, 257
    syscall
    cmp rax, -4
    je .Lio_open_again\@
    add rsp, 4096
    ret
.Lio_nul\@:
    add rsp, 4096
    jmp \invalid
.Lio_long\@:
    mov rax, -36
    ret
.endm

# The standalone table has all nine entries. In an optimized task the
# vector scanner handles arg. Open and signed output are emitted on first
# use. Unused slots point at the ordinary invalid argument return.
.macro io_adapters table,full
\table:
    .long .Lio_argc\@ - \table
    .long .Lio_arg\@ - \table
    .long .Lio_open\@ - \table
    .long .Lio_read\@ - \table
    .long .Lio_write\@ - \table
    .long .Lio_close\@ - \table
    .long .Lio_number\@ - \table
    .long .Lio_byte\@ - \table
    .long .Lio_ignorepipe\@ - \table

.if !\full
.Lio_arg\@:
.Lio_open\@:
.Lio_number\@:
.endif
.Lio_invalid\@:
    mov rax, -22
    ret
.Lio_badfd\@:
    mov rax, -9
    ret
.Lio_argc\@:
    mov rax, [r14]
    ret

.if \full
# Find the terminator before touching the destination, even for exact fits.
.Lio_arg\@:
    cmp rdi, [r14]
    jae .Lio_invalid\@
    test rdx, rdx
    js .Lio_invalid\@
    mov rax, rsi
    add rax, rdx
    jc .Lio_invalid\@
    mov r9, [r14+rdi*8+8]
    xor eax, eax
.Lio_count\@:
    cmp byte ptr [r9+rax], 0
    je .Lio_copy\@
    cmp rax, rdx
    jae .Lio_too_big\@
    inc rax
    jmp .Lio_count\@
.Lio_too_big\@:
    mov rax, -7
    ret
.Lio_copy\@:
    mov rdi, rsi
    mov rsi, r9
    mov rcx, rax
    cld
    rep movsb
    ret

.Lio_open\@:
    io_open .Lio_invalid\@
.endif

.Lio_read\@:
    xor r9d, r9d
    jmp .Lio_slice\@
.Lio_write\@:
    mov r9d, 1
.Lio_slice\@:
    test rdx, rdx
    js .Lio_invalid\@
    mov rax, rsi
    add rax, rdx
    jc .Lio_invalid\@
    cmp rcx, rdx
    ja .Lio_invalid\@
    sub rdx, rcx
    cmp r8, rdx
    ja .Lio_invalid\@
    add rsi, rcx
    mov rdx, r8
    test r9d, r9d
    jnz .Lio_flush\@
    cmp rdi, 0x7fffffff
    ja .Lio_badfd\@
.Lio_read_again\@:
    xor eax, eax
    syscall
    cmp rax, -4
    je .Lio_read_again\@
    ret

# Return either the full count or a negative error, including after partial I/O.
.Lio_flush\@:
    cmp rdi, 0x7fffffff
    ja .Lio_badfd\@
    mov r9, rdx
.Lio_write_again\@:
    mov eax, 1
    syscall
    cmp rax, -4
    je .Lio_write_again\@
    test rax, rax
    js .Lio_return\@
    cmp rax, rdx
    je .Lio_written\@
    test rax, rax
    jz .Lio_stalled\@
    add rsi, rax
    sub rdx, rax
    jmp .Lio_write_again\@
.Lio_stalled\@:
    mov rax, -5
    ret
.Lio_written\@:
    mov rax, r9
.Lio_return\@:
    ret

.Lio_close\@:
    cmp rdi, 0x7fffffff
    ja .Lio_badfd\@
    mov eax, 3
    syscall
    ret

.if \full
# Divide an unsigned magnitude to handle INT64_MIN exactly.
tx_signed_output:
.Lio_number\@:
    sub rsp, 24
    mov rax, rsi
    mov r10, rsi
    lea rsi, [rsp+24]
    mov r8d, 10
    test rax, rax
    jns .Lio_digit\@
    neg rax
.Lio_digit\@:
    xor edx, edx
    div r8
    add dl, 48
    dec rsi
    mov [rsi], dl
    test rax, rax
    jnz .Lio_digit\@
    test r10, r10
    jns .Lio_number_ready\@
    dec rsi
    mov byte ptr [rsi], 45
.Lio_number_ready\@:
    lea rdx, [rsp+24]
    sub rdx, rsi
tx_signed_output_end:
    jmp .Lio_emit\@
.endif
.Lio_byte\@:
    cmp rsi, 255
    ja .Lio_invalid\@
    sub rsp, 24
    mov [rsp], sil
    mov rsi, rsp
    mov edx, 1
.if !\full
tx_compact_emit:
.endif
.Lio_emit\@:
    call .Lio_flush\@
    add rsp, 24
    ret

# Kernel sigaction with SIG_IGN, zero flags, restorer and mask.
.Lio_ignorepipe\@:
    sub rsp, 32
    mov qword ptr [rsp], 1
    mov qword ptr [rsp+8], 0
    mov qword ptr [rsp+16], 0
    mov qword ptr [rsp+24], 0
    mov edi, 13
    mov rsi, rsp
    xor edx, edx
    mov r10d, 8
    mov eax, 13
    syscall
    add rsp, 32
    ret
.endm
io_adapters io_begin,1
io_end:
