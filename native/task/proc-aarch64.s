# Linux AArch64 process operations. Copy the whole table and its code.
.text
proc_begin:
    .long .Lpr_spawn - proc_begin
    .long .Lpr_reap - proc_begin
    .long .Lpr_kill - proc_begin
    .long .Lpr_wait - proc_begin
    .long .Lpr_clock - proc_begin
    .long .Lpr_getenv - proc_begin

.Lpr_invalid:
    mov x0, #-22
    ret

.Lpr_clock:
    sub sp, sp, #16
    mov x0, #1
    mov x1, sp
    mov x8, #113
    svc #0
    cbnz x0, 1f
    ldp x1, x2, [sp]
    mov x3, #0xca00
    movk x3, #0x3b9a, lsl #16
    madd x0, x1, x3, x2
1:  add sp, sp, #16
    ret

.Lpr_kill:
    cbz x0, .Lpr_invalid
    cmn x0, #1
    b.eq .Lpr_invalid
    cmp x0, #0
    cneg x2, x0, lt
    lsr x2, x2, #31
    cbnz x2, .Lpr_invalid
    cmp x1, #64
    b.hi .Lpr_invalid
    mov x8, #129
    svc #0
    ret

.Lpr_reap:
    cbz x0, .Lpr_invalid
    lsr x2, x0, #31
    cbnz x2, .Lpr_invalid
    cmp x1, #1
    b.hi .Lpr_invalid
    mov x9, x0
    eor x2, x1, #1
    sub sp, sp, #16
    mov x1, sp
    mov x3, #0
    mov x8, #260
1:  mov x0, x9
    svc #0
    cmn x0, #4
    b.eq 1b
    ldr w1, [sp], #16
    tbnz x0, #63, 3f
    cbnz x0, 2f
    mov x0, #-11
    ret
2:  ands w2, w1, #127
    add w2, w2, #256
    ubfx w1, w1, #8, #8
    csel w0, w1, w2, eq
3:  ret

# ppoll takes a timespec and may change it on interruption.
.Lpr_wait:
    cbz x0, .Lpr_invalid
    cbz x2, .Lpr_invalid
    cmp x2, #63
    b.hi .Lpr_invalid
    cmp x2, x1
    b.hi .Lpr_invalid
    lsr x5, x3, x2
    cbnz x5, .Lpr_invalid
    cmn x4, #1
    b.eq 1f
    lsr x5, x4, #31
    cbnz x5, .Lpr_invalid
1:  sub sp, sp, #528
    mov x9, x2
    mov x10, x4
    mov x11, #0
    mov x12, sp
2:  ldr x5, [x0, x11, lsl #3]
    cmp x5, #0
    csinv x5, x5, xzr, ge
    tbnz x5, #63, 3f
    lsr x6, x5, #31
    cbnz x6, .Lpr_badfd
3:  lsr x6, x3, x11
    tst x6, #1
    mov w6, #1
    mov w7, #4
    csel w6, w6, w7, eq
    stp w5, w6, [x12], #8
    add x11, x11, #1
    cmp x11, x9
    b.lo 2b
.Lpr_poll:
    mov x2, #0
    tbnz x10, #63, 4f
    mov x5, #1000
    udiv x6, x10, x5
    msub x7, x6, x5, x10
    mul x7, x7, x5
    mul x7, x7, x5
    add x2, sp, #512
    stp x6, x7, [x2]
4:  mov x0, sp
    mov x1, x9
    mov x3, #0
    mov x4, #8
    mov x8, #73
    svc #0
    cmn x0, #4
    b.eq .Lpr_poll
    tbnz x0, #63, .Lpr_poll_out
    mov x0, #0
    mov x1, #1
    add x2, sp, #6
5:  ldrh w3, [x2], #8
    tbnz w3, #5, .Lpr_badfd
    cbz w3, 6f
    orr x0, x0, x1
6:  lsl x1, x1, #1
    subs x9, x9, #1
    b.ne 5b
    b .Lpr_poll_out
.Lpr_badfd:
    mov x0, #-9
.Lpr_poll_out:
    add sp, sp, #528
    ret

# Validate both slices before searching the entry environment in x27.
.Lpr_getenv:
    cbz x0, .Lpr_invalid
    cbz x3, .Lpr_invalid
    tbnz x1, #63, .Lpr_invalid
    tbnz x4, #63, .Lpr_invalid
    cbz x2, .Lpr_invalid
    cmp x2, x1
    b.hi .Lpr_invalid
    adds x5, x0, x1
    b.cs .Lpr_invalid
    adds x5, x3, x4
    b.cs .Lpr_invalid
    mov x5, #0
1:  ldrb w6, [x0, x5]
    cbz w6, .Lpr_invalid
    cmp w6, #61
    b.eq .Lpr_invalid
    add x5, x5, #1
    cmp x5, x2
    b.lo 1b
    ldr x5, [x27]
    add x5, x27, x5, lsl #3
    add x5, x5, #16
2:  ldr x6, [x5], #8
    cbz x6, 7f
    mov x7, #0
3:  ldrb w8, [x6], #1
    ldrb w9, [x0, x7]
    cmp w8, w9
    b.ne 2b
    add x7, x7, #1
    cmp x7, x2
    b.lo 3b
    ldrb w8, [x6], #1
    cmp w8, #61
    b.ne 2b
    mov x0, #0
4:  ldrb w8, [x6, x0]
    cbz w8, 5f
    add x0, x0, #1
    cmp x0, x4
    b.ls 4b
    mov x0, #-7
    ret
5:  mov x7, #0
    cbz x0, 8f
6:  ldrb w8, [x6, x7]
    strb w8, [x3, x7]
    add x7, x7, #1
    cmp x7, x0
    b.lo 6b
    ret
7:  mov x0, #-2
8:  ret

# Validate the entire specification before allocating pipes. x19 points to
# argv strings, x20 to the end, x21 holds the mode, x22 the result slice.
# x23 counts arguments, x24 points to edits, x25 to cwd, x26 counts edits.
.Lpr_spawn:
    cbz x0, .Lpr_invalid
    cbz x4, .Lpr_invalid
    tbnz x1, #63, .Lpr_invalid
    adds x6, x0, x1
    b.cs .Lpr_invalid
    cmp x2, #2
    b.lt .Lpr_invalid
    cmp x2, x1
    b.hi .Lpr_invalid
    cmp x5, #4
    b.lt .Lpr_invalid
    cmp x3, #255
    b.hi .Lpr_invalid
    and x6, x3, #3
    cmp x6, #3
    b.eq .Lpr_invalid
    and x6, x3, #12
    cmp x6, #12
    b.eq .Lpr_invalid
    ldrb w6, [x0]
    cbz w6, .Lpr_invalid
    add x6, x0, x2
    ldurb w7, [x6, #-1]
    cbnz w7, .Lpr_invalid

    sub sp, sp, #160
    stp x19, x20, [sp, #80]
    stp x21, x22, [sp, #96]
    stp x23, x24, [sp, #112]
    stp x25, x26, [sp, #128]
    str x30, [sp, #144]
    mov x19, x0
    mov x20, x6
    mov x21, x3
    mov x22, x4
    mov x23, #0
    mov x24, #0
    mov x25, #0
    mov x26, #0
    mov x9, x0
    mov x10, #0
.Lpr_scan:
    ldrb w11, [x9]
    cbnz w11, .Lpr_field
    add x9, x9, #1
    add x10, x10, #1
    cmp x10, #2
    b.hi .Lpr_bad_spec
    csel x24, x9, x24, lo
    b .Lpr_next
.Lpr_field:
    cbnz x10, 1f
    add x23, x23, #1
    cmp x23, #65536
    b.hi .Lpr_bad_spec
    b 3f
1:  cmp x10, #2
    b.eq 2f
    cmp w11, #61
    b.eq .Lpr_bad_spec
    add x26, x26, #1
    cmp x26, #65536
    b.hi .Lpr_bad_spec
    b 3f
2:  cbnz x25, .Lpr_bad_spec
    mov x25, x9
3:  ldrb w11, [x9], #1
    cbnz w11, 3b
.Lpr_next:
    cmp x9, x20
    b.lo .Lpr_scan

    # Four pairs of read/write descriptors, the last for exec status.
    mov x9, #-1
    stp x9, x9, [sp]
    stp x9, x9, [sp, #16]
    mov x9, #0
.Lpr_pair:
    cmp x9, #3
    b.eq 1f
    lsl x10, x9, #1
    lsr x10, x21, x10
    tst x10, #3
    b.ne .Lpr_next_pair
1:  add x11, sp, x9, lsl #3
    mov x0, x11
    mov x1, #0x80000
    mov x8, #59
    svc #0
    tbnz x0, #63, .Lpr_fail
    # Keep all sources above stdio even when the parent closed a stream.
    mov x12, #2
2:  ldr w13, [x11]
    cmp w13, #3
    b.hs 3f
    mov w0, w13
    mov x1, #1030
    mov x2, #3
    mov x8, #25
    svc #0
    tbnz x0, #63, .Lpr_fail
    str w0, [x11]
    mov w0, w13
    mov x8, #57
    svc #0
3:  add x11, x11, #4
    subs x12, x12, #1
    b.ne 2b
.Lpr_next_pair:
    add x9, x9, #1
    cmp x9, #4
    b.lo .Lpr_pair
    mov x0, #17
    mov x1, #0
    mov x2, #0
    mov x3, #0
    mov x4, #0
    mov x8, #220
    svc #0
    tbnz x0, #63, .Lpr_fail
    cbz x0, .Lpr_child
    mov x19, x0
    mov x9, #0xa9                // close bits 0, 3, 5, 7
    bl .Lpr_close
1:  ldr w0, [sp, #24]
    add x1, sp, #32
    mov x2, #4
    mov x8, #63
    svc #0
    cmn x0, #4
    b.eq 1b
    mov x20, x0
    mov x9, #64
    bl .Lpr_close
    cbz x20, .Lpr_publish
    cmp x20, #4
    mov x20, #-5
    b.ne 2f
    ldrsw x20, [sp, #32]
2:  mov x0, x19
    mov x1, #1
    bl .Lpr_reap
    mov x0, x20
.Lpr_fail:
    mov x20, x0
    mov x9, #255
    bl .Lpr_close
    mov x0, x20
    b .Lpr_out
.Lpr_publish:
    ldrsw x1, [sp, #4]
    ldrsw x2, [sp, #8]
    ldrsw x3, [sp, #16]
    stp x19, x1, [x22]
    stp x2, x3, [x22, #16]
    mov x0, x19
    b .Lpr_out
.Lpr_bad_spec:
    mov x0, #-22
.Lpr_out:
    ldp x19, x20, [sp, #80]
    ldp x21, x22, [sp, #96]
    ldp x23, x24, [sp, #112]
    ldp x25, x26, [sp, #128]
    ldr x30, [sp, #144]
    add sp, sp, #160
    ret

.Lpr_close:
    mov x10, sp
    mov x8, #57
1:  tbz x9, #0, 2f
    ldr w0, [x10]
    tbnz w0, #31, 2f
    mov w11, #-1
    str w11, [x10]
    svc #0
2:  add x10, x10, #4
    lsr x9, x9, #1
    cbnz x9, 1b
    ret

# The child keeps the status writer open until exec closes it. Report
# negative errno directly so the parent can distinguish failure from exit 127.
.Lpr_child:
    ldr w22, [sp, #28]
    stp xzr, xzr, [sp, #32]
    stp xzr, xzr, [sp, #48]
    mov x0, #2
    add x1, sp, #32
    mov x2, #0
    mov x3, #8
    mov x8, #135
    svc #0
    cbnz x0, .Lpr_child_error
    mov x0, #13
    mov x8, #134
    svc #0
    cbnz x0, .Lpr_child_error
    tbz x21, #7, 1f
    mov x0, #0
    mov x1, #0
    mov x8, #154
    svc #0
    cbnz x0, .Lpr_child_error
1:  mov x9, #0
.Lpr_stream:
    lsl x10, x9, #1
    lsr x10, x21, x10
    and x10, x10, #3
    cmp x10, #2
    b.eq .Lpr_stream_next
    mov x11, #-1
    mov x0, #1
    b.hi .Lpr_dup
    cbnz x10, .Lpr_null
    add x12, sp, x9, lsl #3
    cbz x9, 2f
    add x12, x12, #4
2:  ldr w0, [x12]
    b .Lpr_dup
.Lpr_null:
    mov x0, #-100
    adr x1, .Lpr_null_name
    mov x2, #2
    mov x3, #0
    mov x8, #56
    svc #0
    tbnz x0, #63, .Lpr_child_error
    cmp x0, x9
    b.eq .Lpr_stream_next
    mov x11, x0
.Lpr_dup:
    mov x1, x9
    mov x2, #0
    mov x8, #24
    svc #0
    tbnz x0, #63, .Lpr_child_error
    tbnz x11, #63, .Lpr_stream_next
    mov x0, x11
    mov x8, #57
    svc #0
.Lpr_stream_next:
    add x9, x9, #1
    cmp x9, #3
    b.lo .Lpr_stream
    cbz x25, 3f
    mov x0, x25
    mov x8, #49
    svc #0
    cbnz x0, .Lpr_child_error

# Map space for pointers only. The strings still belong to the entry
# environment or the already validated specification.
3:  ldr x13, [x27]
    add x13, x27, x13, lsl #3
    add x13, x13, #16
    mov x9, #0
    tbnz x21, #6, 5f
4:  ldr x10, [x13, x9, lsl #3]
    cbz x10, 5f
    add x9, x9, #1
    b 4b
5:  add x1, x9, x23
    add x1, x1, x26
    add x1, x1, #2
    lsl x1, x1, #3
    mov x0, #0
    mov x2, #3
    mov x3, #0x22
    mov x4, #-1
    mov x5, #0
    mov x8, #222
    svc #0
    tbnz x0, #63, .Lpr_child_error
    mov x20, x0
    mov x12, x0
    mov x9, x19
6:  str x9, [x12], #8
7:  ldrb w10, [x9], #1
    cbnz w10, 7b
    subs x23, x23, #1
    b.ne 6b
    str xzr, [x12], #8
    mov x25, x12

    tbnz x21, #6, .Lpr_edit
.Lpr_inherit:
    ldr x14, [x13], #8
    cbz x14, .Lpr_edit
    mov x15, x24
    mov x16, x26
    bl .Lpr_if_final
    b .Lpr_inherit
.Lpr_edit:
    cbz x26, .Lpr_exec
    mov x14, x24
    mov w9, #0
1:  ldrb w10, [x24], #1
    cmp w10, #61
    cinc w9, w9, eq
    cbnz w10, 1b
    sub x26, x26, #1
    cbz w9, .Lpr_edit
    mov x15, x24
    mov x16, x26
    bl .Lpr_if_final
    b .Lpr_edit

# Keep x14 unless a later set or removal names its exact key.
.Lpr_if_final:
    cbz x16, 5f
1:  mov x0, x14
    mov x1, x15
2:  ldrb w2, [x0], #1
    ldrb w3, [x1], #1
    cmp w2, #61
    csel w2, wzr, w2, eq
    cmp w3, #61
    csel w3, wzr, w3, eq
    cmp w2, w3
    b.ne 3f
    cbnz w2, 2b
    ret
3:  ldrb w2, [x15], #1
    cbnz w2, 3b
    subs x16, x16, #1
    b.ne 1b
5:  str x14, [x12], #8
    ret

.Lpr_exec:
    str xzr, [x12]
    mov x9, x19
1:  ldrb w10, [x9], #1
    cbz w10, .Lpr_search
    cmp w10, #47
    b.ne 1b
    mov x0, x19
    mov x1, x20
    mov x2, x25
    mov x8, #221
    svc #0
    b .Lpr_child_error

.Lpr_search:
    mov x9, x25
    mov x14, #-2
1:  ldr x10, [x9], #8
    cbz x10, .Lpr_missing
    adr x11, .Lpr_path_key
2:  ldrb w12, [x11], #1
    cbz w12, 3f
    ldrb w13, [x10], #1
    cmp w12, w13
    b.ne 1b
    b 2b
3:  sub sp, sp, #4096
.Lpr_entry:
    mov x11, #0
1:  ldrb w12, [x10]
    cbz w12, 2f
    cmp w12, #58
    b.eq 2f
    cmp x11, #4095
    b.hs .Lpr_skip
    strb w12, [sp, x11]
    add x10, x10, #1
    add x11, x11, #1
    b 1b
2:  cbnz x11, 3f
    mov w12, #46
    strb w12, [sp]
    mov x11, #1
3:  mov w12, #47
    strb w12, [sp, x11]
    add x11, x11, #1
    mov x13, x19
4:  cmp x11, #4095
    b.hi .Lpr_skip
    ldrb w12, [x13], #1
    strb w12, [sp, x11]
    add x11, x11, #1
    cbnz w12, 4b
    mov x0, sp
    mov x1, x20
    mov x2, x25
    mov x8, #221
    svc #0
    cmn x0, #13
    b.ne 5f
    mov x14, x0
    b .Lpr_skip
5:  cmn x0, #2
    b.eq .Lpr_skip
    cmn x0, #20
    b.ne .Lpr_child_error
.Lpr_skip:
    ldrb w12, [x10], #1
    cbz w12, .Lpr_missing
    cmp w12, #58
    b.ne .Lpr_skip
    b .Lpr_entry
.Lpr_missing:
    mov x0, x14
.Lpr_child_error:
    str w0, [sp]
1:  mov x0, x22
    mov x1, sp
    mov x2, #4
    mov x8, #64
    svc #0
    cmn x0, #4
    b.eq 1b
    mov x0, #127
    mov x8, #93
    svc #0
    brk #0
.Lpr_null_name:
    .asciz "/dev/null"
.Lpr_path_key:
    .asciz "PATH="
    .balign 4
proc_end:
