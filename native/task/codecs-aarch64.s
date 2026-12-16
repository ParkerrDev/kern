// Linux AArch64 byte decoding. The private task frame and storage base
// are preserved. The helpers need only x0 through x17.
.macro zread reg,field,limit
    ldrb w3,[\reg,#\field]
    cmp w3,#\limit
    b.hi .Lz_error
    subs w8,w8,w3
    b.lo .Lz_error
    ldr w5,[x2,#16]
    cmp w8,w5
    b.lo .Lz_error
    mov w17,#1
    lsl w17,w17,w3
    sub w17,w17,#1
    lsr w5,w8,#3
    ldr x5,[x4,x5]
    and w3,w8,#7
    lsr x5,x5,x3
    and w17,w5,w17
.endm

.macro znext reg,word,limit
    zread \reg,6,\limit
    ldrh \word,[\reg,#4]
    add \word,\word,w17
.endm

// zstdseq(history, plan, input, literals). Each eight-byte lookup
// is confined to its own table. Only full guarded bit loads are allowed.
op_TZSTDSEQ:
    mov w17,#12352
    cmp x3,x17
    b.lo .Lz_error
    mov x16,x7
    ldp w7,w3,[x2]
    cmp w7,w3
    b.hi .Lz_error
    cmp x3,x1
    b.hi .Lz_error
    ldr w10,[x2,#12]
    add x3,x10,#4
    cmp x3,x16
    b.hi .Lz_error
    ldp w3,w8,[x2,#16]
    cmp w8,w3
    b.lo .Lz_error
    lsr w3,w8,#3
    add w3,w3,#8
    cmp x3,x5
    b.hi .Lz_error
    ldr w9,[x2,#24]
    cbz w9,.Lz_error
    mov w3,#0x7eff
    movk w3,#1,lsl #16
    cmp w9,w3
    b.hi .Lz_error
    ldp w11,w12,[x2,#40]
    ldr w13,[x2,#48]
    add x1,x2,#64
    b .Lz_loop
.Lz_step:
    znext x11,w11,9
    znext x12,w12,9
    znext x13,w13,8
.Lz_loop:
    cmp w11,#512
    b.hs .Lz_error
    sub w3,w12,#1024
    cmp w3,#512
    b.hs .Lz_error
    sub w3,w13,#512
    cmp w3,#256
    b.hs .Lz_error
    add x11,x1,x11,lsl #3
    add x12,x1,x12,lsl #3
    add x13,x1,x13,lsl #3
    ldr w14,[x11]
    ldr w15,[x12]
    ldr w16,[x13]
    ldrb w3,[x13,#7]
    cbz w3,1f
    zread x13,7,31
    adds w16,w16,w17
    b.cs .Lz_error
1:  ldrb w3,[x12,#7]
    cbz w3,2f
    zread x12,7,16
    add x15,x15,x17
2:  ldrb w3,[x11,#7]
    cbz w3,3f
    zread x11,7,16
    add x14,x14,x17
3:  cmp x15,#3
    b.lo .Lz_error
    subs x10,x10,x14
    b.lo .Lz_error
    add x3,x7,x14
    add x3,x3,x15
    ldr w5,[x2,#4]
    cmp x3,x5
    b.hi .Lz_error
    // Update the repeat list. A zero literal length shifts the
    // interpretation of codes one through three.
    cbz w16,.Lz_error
    cmp w16,#3
    b.hi .Lz_new
    cmp x14,#0
    cinc w16,w16,eq
    cmp w16,#1
    b.eq .Lz_last
    cmp w16,#2
    b.eq .Lz_older
    cmp w16,#3
    b.ne .Lz_minus
    ldr w16,[x2,#36]
    b .Lz_rotate
.Lz_minus:
    ldr w16,[x2,#28]
    subs w16,w16,#1
    b.lo .Lz_error
    b .Lz_rotate
.Lz_new:
    sub w16,w16,#3
.Lz_rotate:
    ldr w5,[x2,#32]
    str w5,[x2,#36]
    b .Lz_swap
.Lz_older:
    ldr w16,[x2,#32]
.Lz_swap:
    ldr w5,[x2,#28]
    stp w16,w5,[x2,#28]
    b .Lz_distance
.Lz_last:
    ldr w16,[x2,#28]
.Lz_distance:
    cbz w16,.Lz_error
    ldr w5,[x2,#8]
    cmp w16,w5
    b.hi .Lz_error
    add x5,x7,x14
    cmp x16,x5
    b.hi .Lz_error
    cbz x14,.Lz_match
    cmp x14,#4
    b.hi .Lz_literals
    ldr w17,[x6]
    str w17,[x0,x7]
    add x6,x6,x14
    mov x7,x5
    b .Lz_match
.Lz_literals:
    ldrb w17,[x6],#1
    strb w17,[x0,x7]
    add x7,x7,#1
    cmp x7,x5
    b.lo .Lz_literals
.Lz_match:
    sub x5,x7,x16
    cmp w16,#8
    b.lo .Lz_byte
    // An overlapping match must observe previous stores.
.Lz_word:
    cmp x15,#8
    b.lo .Lz_byte
    ldr x17,[x0,x5]
    str x17,[x0,x7]
    add x5,x5,#8
    add x7,x7,#8
    subs x15,x15,#8
    b.ne .Lz_word
    b .Lz_more
.Lz_byte:
    ldrb w17,[x0,x5]
    strb w17,[x0,x7]
    add x5,x5,#1
    add x7,x7,#1
    subs x15,x15,#1
    b.ne .Lz_byte
.Lz_more:
    subs w9,w9,#1
    b.ne .Lz_step
    ldr w3,[x2,#16]
    cmp w8,w3
    b.ne .Lz_error
    str w7,[x2]
    ldr w3,[x2,#12]
    sub w3,w3,w10
    str w3,[x2,#52]
    mov w0,#0
    ret
.Lz_error:
    mov w0,#1
    ret

// xxhstripes(state, input, start, n). Four independent modular lanes.
op_TXXHSTRIPES:
    cmp x1,#32
    b.lo .Lxx_bad
    subs x3,x3,x4
    b.lo .Lxx_bad
    cmp x5,x3
    b.hi .Lxx_bad
    tst x5,#31
    b.ne .Lxx_bad
    cbz x5,.Lxx_ok
    add x2,x2,x4
    ldp x6,x7,[x0]
    ldp x8,x9,[x0,#16]
    mov x10,#0xeb4f
    movk x10,#0x27d4,lsl #16
    movk x10,#0xae3d,lsl #32
    movk x10,#0xc2b2,lsl #48
    mov x11,#0xca87
    movk x11,#0x85eb,lsl #16
    movk x11,#0x79b1,lsl #32
    movk x11,#0x9e37,lsl #48
.Lxx_loop:
    ldp x12,x13,[x2]
    ldp x14,x15,[x2,#16]
    madd x6,x12,x10,x6
    madd x7,x13,x10,x7
    madd x8,x14,x10,x8
    madd x9,x15,x10,x9
    ror x6,x6,#33
    ror x7,x7,#33
    ror x8,x8,#33
    ror x9,x9,#33
    mul x6,x6,x11
    mul x7,x7,x11
    mul x8,x8,x11
    mul x9,x9,x11
    add x2,x2,#32
    subs x5,x5,#32
    b.ne .Lxx_loop
    stp x6,x7,[x0]
    stp x8,x9,[x0,#16]
.Lxx_ok:
    mov w0,#0
    ret
.Lxx_bad:
    mov w0,#1
    ret

// huffread(out, input, book). Lanes occupy consecutive output ranges.
op_THUFFREAD:
    cmp x5,#64
    b.lo .Lhu_bad
    ldp w6,w7,[x4]
    add x8,x6,x7
    cmp x8,x1
    b.hi .Lhu_bad
    add x0,x0,x6
    ldp w8,w9,[x4,#8]
    sub w10,w8,#1
    cmp w10,#10
    b.hi .Lhu_bad
    mov w10,#1
    lsl w10,w10,w8
    lsl w11,w10,#1
    add w11,w11,#64
    cmp x5,x11
    b.lo .Lhu_bad
    add x5,x4,#64
    mov x11,#0
.Lhu_table:
    ldrh w12,[x5,x11,lsl #1]
    lsr w12,w12,#8
    cbz w12,.Lhu_bad
    cmp w12,w8
    b.hi .Lhu_bad
    add w11,w11,#1
    cmp w11,w10
    b.lo .Lhu_table
    sub w10,w10,#1
    add x4,x4,#16
    mov x11,x7
    cmp w9,#1
    b.eq .Lhu_lane
    cmp w9,#4
    b.ne .Lhu_bad
    add x11,x7,#3
    lsr x11,x11,#2
    add x12,x11,x11,lsl #1
    cmp x7,x12
    b.lo .Lhu_bad
.Lhu_lane:
    ldp w12,w13,[x4],#8
    cmp w12,w8
    b.lo .Lhu_bad
    cmp w13,w12
    b.lo .Lhu_bad
    lsr w14,w13,#3
    add w14,w14,#4
    cmp x14,x3
    b.hi .Lhu_bad
    cmp w9,#1
    csel x14,x7,x11,eq
    sub x7,x7,x14
    cbz x14,.Lhu_end
.Lhu_loop:
    sub w15,w13,w8
    lsr w16,w15,#3
    ldr w16,[x2,x16]
    and w15,w15,#7
    lsr w16,w16,w15
    and w16,w16,w10
    ldrh w16,[x5,x16,lsl #1]
    strb w16,[x0],#1
    sub w13,w13,w16,lsr #8
    cmp w13,w12
    b.lo .Lhu_bad
    subs x14,x14,#1
    b.ne .Lhu_loop
.Lhu_end:
    cmp w13,w12
    b.ne .Lhu_bad
    subs w9,w9,#1
    b.ne .Lhu_lane
    mov w0,#0
    ret
.Lhu_bad:
    mov w0,#1
    ret

// crcbytes(input,start,n,prior). Base ARMv8-A with four software
// tables, so a CPU without the optional CRC extension also works.
op_TCRCBYTES:
    subs x1,x1,x2
    b.lo .Lcrc_bad
    cmp x3,x1
    b.hi .Lcrc_bad
    lsr x5,x4,#32
    cbnz x5,.Lcrc_bad
    add x1,x0,x2
    mvn w0,w4
    adr x4,.Lcrc_table
    cmp x3,#4
    b.lo .Lcrc_tail
    add x5,x4,#1024
    add x6,x4,#2048
    add x7,x4,#3072
.Lcrc_word:
    ldr w8,[x1],#4
    eor w8,w8,w0
    and w9,w8,#255
    ubfx w10,w8,#8,#8
    ubfx w11,w8,#16,#8
    lsr w12,w8,#24
    ldr w9,[x7,w9,uxtw #2]
    ldr w10,[x6,w10,uxtw #2]
    ldr w11,[x5,w11,uxtw #2]
    ldr w12,[x4,w12,uxtw #2]
    eor w9,w9,w10
    eor w11,w11,w12
    eor w0,w9,w11
    sub x3,x3,#4
    cmp x3,#4
    b.hs .Lcrc_word
.Lcrc_tail:
    cbz x3,.Lcrc_return
.Lcrc_byte:
    ldrb w8,[x1],#1
    eor w8,w8,w0
    and w8,w8,#255
    ldr w8,[x4,w8,uxtw #2]
    eor w0,w8,w0,lsr #8
    subs x3,x3,#1
    b.ne .Lcrc_byte
.Lcrc_return:
    mvn w0,w0
    ret
.Lcrc_bad:
    mov x0,#-1
    ret
.Lcrc_table:
    .irp steps,8,16,24,32
        .set .Lcrc_i,0
        .rept 256
            .set .Lcrc_t,.Lcrc_i
            .rept \steps
                .set .Lcrc_t,(.Lcrc_t >> 1) ^ ((0 - (.Lcrc_t & 1)) & 0xedb88320)
            .endr
            .long .Lcrc_t
            .set .Lcrc_i,.Lcrc_i+1
        .endr
    .endr

// Linux dirent64. Return width + 65536 * non-dot name length.
op_TDIRRECORD:
    cmp x3,x1
    b.hi .Ldr_short
    subs x3,x3,x2
    b.lo .Ldr_short
    cmp x3,#20
    b.lo .Ldr_short
    add x4,x0,x2
    ldrh w0,[x4,#16]
    cmp w0,#20
    b.lo .Ldr_width
    cmp x0,x3
    b.hi .Ldr_width
    mov w5,#19
.Ldr_scan:
    ldrb w6,[x4,x5]
    cbz w6,.Ldr_nul
    cmp w6,#47
    b.eq .Ldr_slash
    add w5,w5,#1
    cmp w5,w0
    b.lo .Ldr_scan
.Ldr_missing:
    mov w0,#3
    ret
.Ldr_short:
    mov w0,#0
    ret
.Ldr_width:
    mov w0,#1
    ret
.Ldr_slash:
    mov w0,#2
    ret
.Ldr_nul:
    subs w5,w5,#19
    b.eq .Ldr_missing
    ldrb w6,[x4,#19]
    cmp w6,#46
    b.ne .Ldr_name
    cmp w5,#1
    b.eq .Ldr_done
    cmp w5,#2
    b.ne .Ldr_name
    ldrb w6,[x4,#20]
    cmp w6,#46
    b.eq .Ldr_done
.Ldr_name:
    orr w0,w0,w5,lsl #16
.Ldr_done:
    ret
