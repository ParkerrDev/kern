.text
io_begin:
    .long .Lio_argc - io_begin
    .long .Lio_arg - io_begin
    .long .Lio_open - io_begin
    .long .Lio_read - io_begin
    .long .Lio_write - io_begin
    .long .Lio_close - io_begin
    .long .Lio_number - io_begin
    .long .Lio_byte - io_begin
    .long .Lio_ignorepipe - io_begin

.Lio_invalid:
    mov x0, #-22
    ret
.Lio_badfd:
    mov x0, #-9
    ret
.Lio_argc:
    ldr x0, [x27]
    ret

// Find the terminator before touching the destination, even for exact fits.
.Lio_arg:
    ldr x3, [x27]
    cmp x0, x3
    b.hs .Lio_invalid
    tbnz x2, #63, .Lio_invalid
    adds x3, x1, x2
    b.cs .Lio_invalid
    add x0, x0, #1
    ldr x3, [x27, x0, lsl #3]
    mov x0, #0
.Lio_count:
    ldrb w4, [x3, x0]
    cbz w4, .Lio_copy
    cmp x0, x2
    b.hs .Lio_too_big
    add x0, x0, #1
    b .Lio_count
.Lio_too_big:
    mov x0, #-7
    ret
.Lio_copy:
    cbz x0, .Lio_return
    mov x2, #0
.Lio_copy_next:
    ldrb w4, [x3, x2]
    strb w4, [x1, x2]
    add x2, x2, #1
    cmp x2, x0
    b.lo .Lio_copy_next
    ret

// openat(AT_FDCWD, temporary_path, O_RDONLY | O_CLOEXEC, 0)
.Lio_open:
    tbnz x1, #63, .Lio_invalid
    cmp x2, x1
    b.hi .Lio_invalid
    adds x1, x0, x1
    b.cs .Lio_invalid
    cbz x2, .Lio_invalid
    cmp x2, #4095
    b.hi .Lio_long
    sub sp, sp, #4096
    mov x3, #0
.Lio_path:
    ldrb w4, [x0, x3]
    cbz w4, .Lio_nul
    strb w4, [sp, x3]
    add x3, x3, #1
    cmp x3, x2
    b.lo .Lio_path
    strb wzr, [sp, x3]
    mov x1, sp
    mov x2, #0x80000
    mov x3, #0
    mov x8, #56
.Lio_open_again:
    mov x0, #-100
    svc #0
    cmn x0, #4
    b.eq .Lio_open_again
    add sp, sp, #4096
    ret
.Lio_nul:
    add sp, sp, #4096
    b .Lio_invalid
.Lio_long:
    mov x0, #-36
    ret

.Lio_read:
    mov x8, #63
    b .Lio_slice
.Lio_write:
    mov x8, #64
.Lio_slice:
    tbnz x2, #63, .Lio_invalid
    adds x5, x1, x2
    b.cs .Lio_invalid
    cmp x3, x2
    b.hi .Lio_invalid
    sub x2, x2, x3
    cmp x4, x2
    b.hi .Lio_invalid
    add x1, x1, x3
    mov x2, x4
    cmp x8, #64
    b.eq .Lio_flush
    lsr x5, x0, #31
    cbnz x5, .Lio_badfd
    mov x9, x0
.Lio_read_again:
    mov x0, x9
    svc #0
    cmn x0, #4
    b.eq .Lio_read_again
    ret

// Return either the full count or a negative error, including after partial I/O.
.Lio_flush:
    lsr x5, x0, #31
    cbnz x5, .Lio_badfd
    mov x9, x0
    mov x10, x2
    mov x8, #64
.Lio_write_again:
    mov x0, x9
    svc #0
    cmn x0, #4
    b.eq .Lio_write_again
    tbnz x0, #63, .Lio_return
    cmp x0, x2
    b.eq .Lio_written
    cbz x0, .Lio_stalled
    add x1, x1, x0
    sub x2, x2, x0
    b .Lio_write_again
.Lio_stalled:
    mov x0, #-5
    ret
.Lio_written:
    mov x0, x10
.Lio_return:
    ret

.Lio_close:
    lsr x5, x0, #31
    cbnz x5, .Lio_badfd
    mov x8, #57
    svc #0
    ret

// Divide an unsigned magnitude to handle INT64_MIN exactly.
.Lio_number:
    str x30, [sp, #-48]!
    cmp x1, #0
    cneg x5, x1, mi
    mov x6, x1
    add x1, sp, #48
    mov x7, #10
.Lio_digit:
    udiv x3, x5, x7
    msub x4, x3, x7, x5
    add w4, w4, #48
    strb w4, [x1, #-1]!
    mov x5, x3
    cbnz x5, .Lio_digit
    tbz x6, #63, .Lio_number_ready
    mov w4, #45
    strb w4, [x1, #-1]!
.Lio_number_ready:
    add x2, sp, #48
    sub x2, x2, x1
    b .Lio_emit
.Lio_byte:
    cmp x1, #255
    b.hi .Lio_invalid
    str x30, [sp, #-48]!
    strb w1, [sp, #16]
    add x1, sp, #16
    mov x2, #1
.Lio_emit:
    bl .Lio_flush
    ldr x30, [sp], #48
    ret

// Kernel sigaction with SIG_IGN, zero flags, restorer and mask.
.Lio_ignorepipe:
    mov x3, #1
    stp x3, xzr, [sp, #-32]!
    stp xzr, xzr, [sp, #16]
    mov x0, #13
    mov x1, sp
    mov x2, #0
    mov x3, #8
    mov x8, #134
    svc #0
    add sp, sp, #32
    ret
io_end:
