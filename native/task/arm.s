op_TIO:
.include "native/task/io-aarch64.s"
op_TEQUAL:
    cmp x2,x1
    b.hi op_TERROR
    cmp x2,x4
    b.ne 2f
    cbz x2,3f
1:  ldrb w5,[x0],#1
    ldrb w6,[x3],#1
    cmp w5,w6
    b.ne 2f
    subs x2,x2,#1
    b.ne 1b
3:  mov x0,#1
    ret
2:  mov x0,#0
    ret
op_TERROR:
    mov x0,#2
    adr x1,task_message
    mov x2,#43
    mov x8,#64
    svc #0
op_TDIE:
    mov x0,#2
    mov x8,#94
    svc #0
    brk #0
task_message:
    .ascii "kern: task failed (I/O, range or overflow)\n"
    .balign 4
op_TSTART:
    .long 0,0,0,0
    adr x20,op_TSTART
    .inst 0x90000013            // ADRP x19, image
    adr x17,task_end
    mov x1,x19
    mov w0,#-1
    movz w4,#0x3b78
    movk w4,#0x82f6,lsl #16
1:  ldrb w2,[x1],#1
    eor w0,w0,w2
    mov w3,#8
2:  and w2,w0,#1
    neg w2,w2
    and w2,w2,w4
    eor w0,w2,w0,lsr #1
    subs w3,w3,#1
    b.ne 2b
    cmp x1,x17
    b.lo 1b
    mvn w0,w0
    ldr w1,[x17]
    cmp w0,w1
    b.ne 3f
    mov x27,sp
    mov x28,sp
    sub sp,sp,#256,lsl #12
    ldr w2,[x20,#8]
    add x2,x19,x2
    blr x2
    tbnz x0,#63,4f
    mov x0,#0
    ldr w1,[x20]
    mov x2,#3
    mov x3,#0x22
    mov x4,#-1
    mov x5,#0
    mov x8,#222
    svc #0
    tbnz x0,#63,4f
    mov x26,x0
    ldr w2,[x20,#4]
    add x2,x19,x2
    blr x2
    cmp x0,#255
    b.hi 4f
    b 5f
3:  mov x0,#65
5:  mov x8,#93
    svc #0
    brk #0
4:  ldr w2,[x20,#12]
    add x2,x19,x2
    br x2
    .ascii "KRN1"
task_end:
op_TBASE:
    add x2,x26,x2
op_TPTR:
    mov x0,x2
op_TPOP4:
    ldr x4,[x28],#8
op_TPOP3:
    ldr x3,[x28],#8
op_TPOP2:
    ldr x2,[x28],#8
op_TPOP1:
    ldr x1,[x28],#8
op_TADD:
    adds x0,x0,x1
    b.vc .+8
op_TSUB:
    subs x0,x0,x1
    b.vc .+8
op_TMUL:
    smulh x2,x0,x1
    mul x0,x0,x1
    cmp x2,x0,asr #63
    b.eq .+8
op_TNEG:
    negs x0,x0
    b.vc .+8
op_TREAD:
    cmp x0,x3
    b.lo .+8
op_TWRITE:
    cmp x1,x3
    b.lo .+8
op_TU8:
    cmp x0,#255
    b.ls .+8
op_TGET:
    ldrb w0,[x2,x0]
op_TPUT:
    strb w0,[x2,x1]
op_TSET:
    str x0,[x2,x1,lsl #3]
op_TOK:
    tbz x0,#63,.+8
op_TZERO:
    cbz x0,.+8
op_TEXIT:
    mov x0,#2
    mov x8,#94
    svc #0
    brk #0

op_TFS:
.include "native/task/fs-aarch64.s"
op_TPROC:
.include "native/task/proc-aarch64.s"
op_TPOP5:
    ldr x5,[x28],#8
op_TPOP6:
    ldr x6,[x28],#8
op_TPOP7:
    ldr x7,[x28],#8
.include "native/task/json-spans-aarch64.s"
.include "native/task/json-compact-aarch64.s"
op_TNEGATIVE:
    tbnz x0,#63,.+8
op_TAND:
    and x0,x0,x1
op_TSHIFTCOUNT:
    cmp x1,#64
    b.lo .+8
op_TSHL:
    lsl x2,x0,x1
    asr x3,x2,x1
    cmp x3,x0
    mov x0,x2
    b.eq .+8
op_TSHR:
    asr x0,x0,x1
op_TUSHR:
    lsr x0,x0,x1
op_TDIVNZ:
    cbnz x1,.+8
op_TDIVOK:
    mov x2,#0x8000000000000000
    cmp x0,x2
    ccmn x1,#1,#0,eq
    b.ne .+8
op_TINT:
    adr x4,.Lcancel
    stp x4,xzr,[sp,#-32]!
    stp xzr,xzr,[sp,#16]
    mov x0,#2
    mov x1,sp
    mov x2,#0
    mov x3,#8
    mov x8,#134
    svc #0
    add sp,sp,#32
    b .Lint_done
.Lcancel:
    mov x0,#2
    adr x1,.Lint_message
    mov x2,#18
    mov x8,#64
    svc #0
    mov x0,#1
    mov x8,#93
    svc #0
    brk #0
.Lint_message:
    .ascii "kern: interrupted\n"
    .balign 4
.Lint_done:

op_TCOPY:
    cmp x2,x1
    b.hi 2f
    sub x1,x1,x2
    cmp x4,x1
    b.hi 2f
    add x1,x0,x2
    add x0,x2,x4
    cbz x4,3f
1:  ldrb w5,[x3],#1
    strb w5,[x1],#1
    subs x4,x4,#1
    b.ne 1b
    b 3f
2:  mov x0,#-1
3:
// Validate both slices before copying. Higher overlapping destinations
// require descending stores. Every other copy can proceed forward.
op_TCOPYBYTES:
    cmp x2,x1
    b.hi 6f
    sub x1,x1,x2
    cmp x6,x1
    b.hi 6f
    cmp x5,x4
    b.hi 6f
    sub x4,x4,x5
    cmp x6,x4
    b.hi 6f
    add x0,x0,x2
    add x3,x3,x5
    sub x1,x0,x3
    cmp x1,x6
    b.lo 5f
1:  cmp x6,#16
    b.lo 2f
    ldp x1,x2,[x3],#16
    stp x1,x2,[x0],#16
    sub x6,x6,#16
    b 1b
2:  cbz x6,4f
3:  ldrb w1,[x3],#1
    strb w1,[x0],#1
    subs x6,x6,#1
    b.ne 3b
4:  mov x0,#0
    ret
5:  cbz x1,4b
    // Copy from high to low. Read a full pair before either store.
    add x0,x0,x6
    add x3,x3,x6
7:  cmp x6,#16
    b.lo 8f
    ldp x1,x2,[x3,#-16]!
    stp x1,x2,[x0,#-16]!
    sub x6,x6,#16
    b 7b
8:  cbz x6,4b
9:  ldrb w1,[x3,#-1]!
    strb w1,[x0,#-1]!
    subs x6,x6,#1
    b.ne 9b
    b 4b
6:  mov x0,#-1
    ret

.macro ta_byte_range error
    cmp x4,#255
    b.hi \error
    cmp x2,x1
    b.hi \error
    sub x1,x1,x2
    cmp x3,x1
    b.hi \error
.endm
// Four 16-byte equality masks filter a complete 64-byte span. Resolve
// the first possible hit in address order and inspect the tail exactly.
op_TFINDBYTE:
    ta_byte_range 5f
    cmp x3,#16
    b.lo 2f
    dup v0.16b,w4
    add x5,x0,x2
    ldr q1,[x5]
    cmeq v1.16b,v1.16b,v0.16b
    shrn v1.8b,v1.8h,#4
    fmov x6,d1
    cbnz x6,6f
    add x5,x5,#16
    sub x3,x3,#16
    cmp x3,#64
    b.lo 7f
1:  ldp q1,q2,[x5]
    ldp q3,q4,[x5,#32]
    cmeq v1.16b,v1.16b,v0.16b
    cmeq v2.16b,v2.16b,v0.16b
    cmeq v3.16b,v3.16b,v0.16b
    cmeq v4.16b,v4.16b,v0.16b
    orr v1.16b,v1.16b,v2.16b
    orr v3.16b,v3.16b,v4.16b
    orr v1.16b,v1.16b,v3.16b
    umaxv b1,v1.16b
    umov w6,v1.b[0]
    cbnz w6,8f
    add x5,x5,#64
    sub x3,x3,#64
    cmp x3,#64
    b.hs 1b
7:  cmp x3,#16
    b.lo 9f
8:  ldr q1,[x5]
    cmeq v1.16b,v1.16b,v0.16b
    // Each pair of equality bytes becomes two corresponding nibbles.
    shrn v1.8b,v1.8h,#4
    fmov x6,d1
    cbnz x6,6f
    add x5,x5,#16
    sub x3,x3,#16
    b 7b
6:  rbit x6,x6
    clz x6,x6
    add x5,x5,x6,lsr #2
    sub x0,x5,x0
    ret
9:  sub x2,x5,x0
2:  cbz x3,4f
3:  ldrb w7,[x0,x2]
    cmp w7,w4
    b.eq 4f
    add x2,x2,#1
    subs x3,x3,#1
    b.ne 3b
4:  mov x0,x2
    ret
5:  mov x0,#-1
    ret
op_TRFINDBYTE:
    ta_byte_range 5f
    add x5,x2,x3
    mov x6,x5
1:  cmp x6,x2
    b.eq 3f
    sub x6,x6,#1
    ldrb w7,[x0,x6]
    cmp w7,w4
    b.ne 1b
    mov x0,x6
    ret
3:  mov x0,x5
    ret
5:  mov x0,#-1
    ret

// x5 counts matching bytes to ignore. Return the absolute end on miss.
op_TFIND_SKIP:
    ta_byte_range 5f
    tbnz x5,#63,5f
    add x6,x2,x3
    cmp x5,x3
    b.hs 3f
    cmp x3,#16
    b.lo 1f
    dup v0.16b,w4
    add x8,x0,x2
    cmp x3,#64
    ccmp x5,#16,#0,hs
    b.lo .Lrank_mask
// Four comparisons produce zero or -1 per byte. Negate the lane
// totals before the horizontal sum. No group has more than 64 hits.
.Lrank_group:
    ldp q1,q2,[x8]
    ldp q3,q4,[x8,#32]
    cmeq v1.16b,v1.16b,v0.16b
    cmeq v2.16b,v2.16b,v0.16b
    cmeq v3.16b,v3.16b,v0.16b
    cmeq v4.16b,v4.16b,v0.16b
    add v1.16b,v1.16b,v2.16b
    add v3.16b,v3.16b,v4.16b
    add v1.16b,v1.16b,v3.16b
    neg v1.16b,v1.16b
    addv b1,v1.16b
    umov w7,v1.b[0]
    cmp x5,x7
    b.lo .Lrank_mask
    sub x5,x5,x7
    add x8,x8,#64
    sub x3,x3,#64
    cmp x3,#64
    ccmp x5,#16,#0,hs
    b.hs .Lrank_group
    cmp x3,#16
    b.lo .Lrank_tail
.Lrank_mask:
    ldr q1,[x8]
    cmeq v1.16b,v1.16b,v0.16b
    // A positive skip can discard a full vector without packing it.
    cbz x5,.Lrank_pack
    neg v2.16b,v1.16b
    addv b2,v2.16b
    umov w7,v2.b[0]
    cmp x5,x7
    b.lo .Lrank_pack
    sub x5,x5,x7
.Lrank_next:
    add x8,x8,#16
    sub x3,x3,#16
    cmp x3,#16
    b.hs .Lrank_mask
.Lrank_tail:
    cbz x3,3f
    sub x2,x8,x0
    b 1f
.Lrank_pack:
    shrn v1.8b,v1.8h,#4
    fmov x7,d1
    ands x7,x7,#0x1111111111111111
    b.eq .Lrank_next
// SHRN places one nibble per byte. Keep just its low bit. A positive
// skip here is strictly less than the hit count, so a bit must remain.
    cbz x5,.Lrank_hit
.Lrank_pop:
    sub x9,x7,#1
    and x7,x7,x9
    subs x5,x5,#1
    b.ne .Lrank_pop
.Lrank_hit:
    rbit x7,x7
    clz x7,x7
    add x8,x8,x7,lsr #2
    sub x0,x8,x0
    ret
1:  ldrb w7,[x0,x2]
    cmp w7,w4
    b.ne 2f
    cbz x5,4f
    sub x5,x5,#1
2:  add x2,x2,#1
    cmp x2,x6
    b.lo 1b
3:  mov x0,x6
    ret
4:  mov x0,x2
    ret
5:  mov x0,#-1
    ret

// Record the absolute offset of each change between spaces/tabs and
// other bytes. An open span has one reserved slot for the final edge.
op_TWORDSPANS:
    subs x1,x1,x2
    b.lo 9f
    cmp x3,x1
    b.hi 9f
    cmp x6,x5,lsr #1
    b.hi 9f
    add x3,x2,x3
    mov x7,#0
    mov x8,#0
    lsl x6,x6,#1
    cbz x6,5f
1:  cmp x2,x3
    b.hs 4f
    ldrb w9,[x0,x2]
    cmp w9,#32
    ccmp w9,#9,#4,ne
    cset w9,ne
    cmp w9,w8
    b.eq 3f
    mov w8,w9
    str x2,[x4,x7,lsl #3]
    add x7,x7,#1
    cmp x7,x6
    b.eq 5f
3:  add x2,x2,#1
    b 1b
4:  cbz w8,5f
    str x3,[x4,x7,lsl #3]
    add x7,x7,#1
5:  lsr x0,x7,#1
    ret
9:  mov x0,#-1
    ret

// A 32-byte bitset admits every possible input byte. Validate the
// complete slice even when the empty run succeeds at the start.
op_TFINDRUN:
    subs x1,x1,x2
    b.lo 9f
    cmp x3,x1
    b.hi 9f
    cmp x5,#32
    b.lo 9f
    tbnz x6,#63,9f
    cbz x6,7f
    add x1,x2,x3
    cmp x6,x3
    b.hi 8f
    cmp x6,#8
    b.hi 4f
    cmp x3,#16
    b.lo 4f
    ld1 {v4.16b,v5.16b},[x4]
    movi v6.16b,#7
    movi v7.16b,#1
    mov w5,#17
    sub w5,w5,w6
    sub x3,x1,#16
1:  add x7,x0,x2
    ldr q0,[x7]
    ushr v1.16b,v0.16b,#3
    tbl v2.16b,{v4.16b,v5.16b},v1.16b
    and v0.16b,v0.16b,v6.16b
    ushl v0.16b,v7.16b,v0.16b
    cmtst v2.16b,v2.16b,v0.16b
    shrn v2.8b,v2.8h,#4
    fmov x7,d2
    cbz x7,3f
    // Each byte now occupies a nibble. Slide one position per step.
    mov x8,x7
    subs x9,x6,#1
    b.eq 6f
2:  lsr x8,x8,#4
    ands x7,x7,x8
    b.eq 3f
    subs x9,x9,#1
    b.ne 2b
    b 6f
3:  add x2,x2,x5
    cmp x2,x3
    b.ls 1b
4:  mov x3,#0
5:  cmp x2,x1
    b.hs 8f
    ldrb w7,[x0,x2]
    add x2,x2,#1
    lsr w8,w7,#3
    ldrb w8,[x4,x8]
    and w7,w7,#7
    lsr w8,w8,w7
    tbz w8,#0,4b
    add x3,x3,#1
    cmp x3,x6
    b.lo 5b
    sub x2,x2,x6
    b 7f
6:  rbit x7,x7
    clz x7,x7
    add x2,x2,x7,lsr #2
7:  mov x0,x2
    ret
8:  mov x0,x1
    ret
9:  mov x0,#-1
    ret

// Mask off each high bit before the addition to prevent inter-byte
// carries. A high bit stays clear only for a zero byte of the XOR.
op_TCOUNTBYTE:
    ta_byte_range 5f
    add x0,x0,x2
    mov x1,#0
    mov x5,#0x0101010101010101
    mul x6,x4,x5
    mov x7,#0x7f7f7f7f7f7f7f7f
1:  cmp x3,#8
    b.lo 2f
    ldr x8,[x0],#8
    eor x8,x8,x6
    and x9,x8,x7
    add x9,x9,x7
    orr x9,x9,x8
    bic x9,x5,x9,lsr #7
    mul x9,x9,x5
    add x1,x1,x9,lsr #56
    sub x3,x3,#8
    b 1b
2:  cbz x3,4f
3:  ldrb w8,[x0],#1
    cmp w8,w4
    cinc x1,x1,eq
    subs x3,x3,#1
    b.ne 3b
4:  mov x0,x1
    ret
5:  mov x0,#-1
    ret

// Test adjacency in the original slice. The output never overtakes
// the input, including runs where both keys are the same byte.
op_TDROPBEFORE:
    ta_byte_range 6f
    cmp x5,#255
    b.hi 6f
    add x0,x0,x2
    mov x1,#0
    mov x2,#0
1:  cmp x2,x3
    b.hs 4f
    ldrb w6,[x0,x2]
    add x2,x2,#1
    cmp w6,w4
    b.ne 3f
    cmp x2,x3
    b.hs 3f
    ldrb w7,[x0,x2]
    cmp w7,w5
    b.eq 1b
3:  strb w6,[x0,x1]
    add x1,x1,#1
    b 1b
4:  cmp x2,x1
    b.ls 5f
    sub x2,x2,#1
    strb wzr,[x0,x2]
    b 4b
5:  mov x0,x1
    ret
6:  mov x0,#-1
    ret

// Validate both slices, even for a zero-width or oversize needle.
// Check eight possible starts per word, then verify in forward order.
op_TFINDBYTES:
    cmp x2,x1
    b.hi 9f
    sub x1,x1,x2
    cmp x3,x1
    b.hi 9f
    cmp x6,x5
    b.hi 9f
    sub x5,x5,x6
    cmp x7,x5
    b.hi 9f
    cbz x7,7f
    add x1,x2,x3
    cmp x7,x3
    b.hi 6f
    add x4,x4,x6
    sub x3,x1,x7
    add x3,x3,#1
    ldrb w5,[x4]
    mov x6,#0x0101010101010101
    mul x8,x5,x6
1:  sub x9,x3,x2
    cmp x9,#8
    b.lo 2f
    ldr x10,[x0,x2]
    eor x10,x10,x8
    sub x11,x10,x6
    bic x11,x11,x10
    tst x11,#0x8080808080808080
    b.ne 2f
    add x2,x2,#8
    b 1b
2:  cmp x2,x3
    b.eq 6f
    ldrb w10,[x0,x2]
    cmp w10,w5
    b.ne 4f
    add x9,x0,x2
    mov x10,#1
3:  cmp x10,x7
    b.eq 7f
    ldrb w11,[x9,x10]
    ldrb w12,[x4,x10]
    add x10,x10,#1
    cmp w11,w12
    b.eq 3b
4:  add x2,x2,#1
    b 1b
6:  mov x0,x1
    ret
7:  mov x0,x2
    ret
9:  mov x0,#-1
    ret
// X2 indexes the first byte. X8 + X2 addresses its partner.
// X3 is the miss offset and X1 bounds both loads in each group.
op_TFINDPAIR:
    subs x1,x1,x2
    b.lo 9f
    cmp x3,x1
    b.hi 9f
    orr x8,x5,x6
    orr x8,x8,x7
    cmp x8,#255
    b.hi 9f
    tbnz x4,#63,9f
    cmp x4,x3
    add x3,x3,x2
    b.hs 6f
    add x8,x0,x4
    sub x1,x3,x4
    and x5,x5,x7
    and x6,x6,x7
    dup v0.16b,w5
    dup v1.16b,w6
    dup v2.16b,w7
1:  sub x9,x1,x2
    cmp x9,#16
    b.lo 2f
    ldr q3,[x0,x2]
    ldr q4,[x8,x2]
    and v3.16b,v3.16b,v2.16b
    and v4.16b,v4.16b,v2.16b
    cmeq v3.16b,v3.16b,v0.16b
    cmeq v4.16b,v4.16b,v1.16b
    and v3.16b,v3.16b,v4.16b
    umaxv b3,v3.16b
    umov w9,v3.b[0]
    cbnz w9,2f
    add x2,x2,#16
    b 1b
2:  cmp x2,x1
    b.hs 6f
3:  ldrb w9,[x0,x2]
    and w9,w9,w7
    cmp w9,w5
    b.ne 4f
    ldrb w9,[x8,x2]
    and w9,w9,w7
    cmp w9,w6
    b.eq 7f
4:  add x2,x2,#1
    cmp x2,x1
    b.lo 3b
6:  mov x0,x3
    ret
7:  mov x0,x2
    ret
9:  mov x0,#-1
    ret
op_TNET:
    blr x25

compare UEQ,eq
compare UNE,ne
compare ULT,lo
compare UGT,hi
compare ULE,ls
compare UGE,hs
op_UADD:
    adds x0,x0,x1
    b.cc .+8
op_USUB:
    subs x0,x0,x1
    b.cs .+8
op_UMUL:
    umulh x2,x0,x1
    mul x0,x0,x1
    cbz x2,.+8
op_UQUOT:
    udiv x0,x0,x1
op_UREM:
    udiv x2,x0,x1
    msub x0,x2,x1,x0
op_UOR:
    orr x0,x0,x1
op_UXOR:
    eor x0,x0,x1
op_UCOM:
    mvn x0,x0
op_USHL:
    lsl x2,x0,x1
    lsr x3,x2,x1
    cmp x3,x0
    mov x0,x2
    b.eq .+8
op_UPRINT:
    mov x5,x1
    mov x1,sp
    sub sp,sp,#32
    mov x7,#10
1:  udiv x3,x5,x7
    msub x4,x3,x7,x5
    add w4,w4,#48
    strb w4,[x1,#-1]!
    mov x5,x3
    cbnz x5,1b
    add x2,sp,#32
    sub x2,x2,x1
    mov x3,#0
    mov x4,x2
op_UPOP:
    add sp,sp,#32

.include "native/task/float-aarch64.s"

op_TSIGN:
    asr x4,x3,#63
    eor x3,x3,x4
    sub x3,x3,x4
op_TPOS:
    mov x4,#0
op_TDIGITS:
    cmp x2,x1
    b.hi 9f
    sub x1,x1,x2
    add x0,x0,x2
    mov x5,sp
    sub sp,sp,#32
    mov x6,#10
1:  udiv x7,x3,x6
    msub x8,x7,x6,x3
    add w8,w8,#48
    strb w8,[x5,#-1]!
    mov x3,x7
    cbnz x3,1b
    cbz x4,2f
    mov w8,#45
    strb w8,[x5,#-1]!
2:  add x7,sp,#32
    sub x6,x7,x5
    cmp x6,x1
    b.hi 8f
    add x2,x2,x6
3:  ldrb w8,[x5],#1
    strb w8,[x0],#1
    cmp x5,x7
    b.ne 3b
    mov x0,x2
    add sp,sp,#32
    ret
8:  add sp,sp,#32
9:  mov x0,#-1
    ret

// Same read-only ranges and status as TCMPBYTES. UADDLV sums each
// block into 16 bits (maximum 4080). The full sum needs 37 bits.
op_TSADBYTES:
    subs x1,x1,x2
    b.lo 9f
    cmp x6,x1
    b.hi 9f
    subs x4,x4,x5
    b.lo 9f
    cmp x6,x4
    b.hi 9f
    add x2,x0,x2
    add x3,x3,x5
    mov w1,#0
    mov x0,#0
    cmp x6,#16
    b.lo 2f
1:  ldr q0,[x2],#16
    ldr q1,[x3],#16
    uabd v0.16b,v0.16b,v1.16b
    uaddlv h0,v0.16b
    umov w4,v0.h[0]
    add x0,x0,x4
    sub x6,x6,#16
    cmp x6,#16
    b.hs 1b
2:  cbz x6,4f
3:  ldrb w4,[x2],#1
    ldrb w5,[x3],#1
    subs w4,w4,w5
    cneg w4,w4,mi
    add x0,x0,x4
    subs x6,x6,#1
    b.ne 3b
4:  ret
9:  mov w1,#-1
    ret

// One read-only slice: x0 base, x1 capacity, x2 start, x3 length.
// Same result and status as tx_utf8. UMAXV finds a 16-byte block with a
// byte at or above 0x80, which is then checked one sequence at a time.
op_TUTF8:
    subs x1,x1,x2
    b.lo 9f
    cmp x3,x1
    b.hi 9f
    add x4,x0,x2
    mov x5,x4
    add x6,x4,x3
1:  sub x7,x6,x4
    cbz x7,8f
    cmp x7,#16
    b.lo 2f
    ldr q0,[x4]
    umaxv b1,v0.16b
    umov w7,v1.b[0]
    tbnz w7,#7,2f
    add x4,x4,#16
    b 1b
2:  ldrb w7,[x4]
    tbnz w7,#7,4f
    add x4,x4,#1
    b 1b
4:  sub x3,x6,x4
    mov w0,#0x80
    mov w1,#0xbf
    cmp w7,#0xc2
    b.lo 8f
    cmp w7,#0xe0
    b.lo 5f
    cmp w7,#0xf0
    b.lo 6f
    cmp w7,#0xf4
    b.hi 8f
    cmp x3,#4
    b.lo 8f
    cmp w7,#0xf0
    b.ne 41f
    mov w0,#0x90
41: cmp w7,#0xf4
    b.ne 42f
    mov w1,#0x8f
42: mov x3,#3
    b 7f
6:  cmp x3,#3
    b.lo 8f
    cmp w7,#0xe0
    b.ne 61f
    mov w0,#0xa0
61: cmp w7,#0xed
    b.ne 62f
    mov w1,#0x9f
62: mov x3,#2
    b 7f
5:  cmp x3,#2
    b.lo 8f
    mov x3,#1
7:  ldrb w7,[x4,#1]
    sub w7,w7,w0
    sub w1,w1,w0
    cmp w7,w1
    b.hi 8f
    cmp x3,#2
    b.lo 10f
    ldrb w7,[x4,#2]
    and w7,w7,#0xc0
    cmp w7,#0x80
    b.ne 8f
    cmp x3,#3
    b.lo 10f
    ldrb w7,[x4,#3]
    and w7,w7,#0xc0
    cmp w7,#0x80
    b.ne 8f
10: add x4,x4,x3
    add x4,x4,#1
    b 1b
8:  sub x4,x4,x5
    add x0,x2,x4
    mov w1,#0
    ret
9:  mov w1,#-1
    ret

// x0..x2 and x3..x5 are base, capacity, start. x6 is the byte count.
// The 64-byte filter only skips equal blocks. Rescan the first
// unequal block in memory order, including an unaligned final tail.
op_TCMPBYTES:
    subs x1,x1,x2
    b.lo 9f
    cmp x6,x1
    b.hi 9f
    subs x4,x4,x5
    b.lo 9f
    cmp x6,x4
    b.hi 9f
    add x2,x0,x2
    add x3,x3,x5
    mov w1,#0
    cmp x6,#8
    b.lo 2f
    ldr x4,[x2]
    ldr x5,[x3]
    cmp x4,x5
    b.ne 6f
    cmp x6,#64
    b.lo 2f
1:  ldp q0,q1,[x2]
    ldp q2,q3,[x3]
    eor v0.16b,v0.16b,v2.16b
    eor v1.16b,v1.16b,v3.16b
    ldp q4,q5,[x2,#32]
    ldp q6,q7,[x3,#32]
    eor v4.16b,v4.16b,v6.16b
    eor v5.16b,v5.16b,v7.16b
    orr v0.16b,v0.16b,v1.16b
    orr v4.16b,v4.16b,v5.16b
    orr v0.16b,v0.16b,v4.16b
    umaxv b0,v0.16b
    umov w4,v0.b[0]
    cbnz w4,2f
    add x2,x2,#64
    add x3,x3,#64
    sub x6,x6,#64
    cmp x6,#64
    b.hs 1b
2:  mov x0,#0
    cmp x6,#8
    b.lo 7f
    // Resolve an unequal group in address order. Byte reversal makes
    // unsigned word order equal to lexical order on the original bytes.
8:  ldr x4,[x2],#8
    ldr x5,[x3],#8
    cmp x4,x5
    b.ne 6f
    sub x6,x6,#8
    cmp x6,#8
    b.hs 8b
7:  cbz x6,5f
3:  ldrb w4,[x2],#1
    ldrb w5,[x3],#1
    cmp w4,w5
    b.ne 4f
    subs x6,x6,#1
    b.ne 3b
    ret
6:  rev x4,x4
    rev x5,x5
    cmp x4,x5
4:  mov x0,#1
    cneg x0,x0,lo
5:  ret
9:  mov w1,#-1
    ret

.macro ta_word_slice
    subs x1,x1,x2
    b.lo 9f
    cmp x3,x1
    b.hi 9f
    tst x3,#7
    b.ne 9f
    add x2,x0,x2
    mov w1,#0
    mov x0,#0
.endm

op_TSUM64:
    ta_word_slice
    cmp x3,#32
    b.lo 2f
1:  ldp x4,x5,[x2]
    ldp x6,x7,[x2,#16]
    .irp n,4,5,6,7
        adds x0,x0,x\n
        b.vs 8f
    .endr
    add x2,x2,#32
    sub x3,x3,#32
    cmp x3,#32
    b.hs 1b
2:  cbz x3,4f
3:  ldr x4,[x2],#8
    adds x0,x0,x4
    b.vs 8f
    subs x3,x3,#8
    b.ne 3b
4:  ret
8:  mov x0,#-75
    mov w1,#1
    ret
9:  mov w1,#-1
    ret

op_TWRAP_SUM64:
    ta_word_slice
    cmp x3,#64
    b.lo 2f
    movi v0.2d,#0
    movi v1.2d,#0
    movi v2.2d,#0
    movi v3.2d,#0
1:  ldp q4,q5,[x2],#32
    ldp q6,q7,[x2],#32
    add v0.2d,v0.2d,v4.2d
    add v1.2d,v1.2d,v5.2d
    add v2.2d,v2.2d,v6.2d
    add v3.2d,v3.2d,v7.2d
    sub x3,x3,#64
    cmp x3,#64
    b.hs 1b
    add v0.2d,v0.2d,v1.2d
    add v2.2d,v2.2d,v3.2d
    add v0.2d,v0.2d,v2.2d
    addp d0,v0.2d
    fmov x0,d0
2:  cbz x3,4f
3:  ldr x4,[x2],#8
    add x0,x0,x4
    subs x3,x3,#8
    b.ne 3b
4:  ret
9:  mov w1,#-1
    ret
.purgem ta_word_slice

// A scalar prefix and two possibly overlapping eight-byte loads. Check
// the entire decimal field before classifying range errors.
op_TPARSE64:
    subs x1,x1,x2
    b.lo 9f
    cmp x3,x1
    b.hi 9f
    cbz x3,7f
    add x2,x0,x2
    ldrb w4,[x2]
    cmp w4,#45
    cset x4,eq
    add x2,x2,x4
    sub x3,x3,x4
    sub x5,x3,#1
    cmp x5,#18
    b.hi 7f
    mov x0,#0
    cmp w3,#8
    b.lo 1f
    cmp w3,#16
    b.ls 2f
1:  ldrb w5,[x2],#1
    sub w5,w5,#48
    cmp w5,#9
    b.hi 7f
    add w0,w0,w0,lsl #2
    add w0,w5,w0,lsl #1
    subs w3,w3,#1
    b.eq 4f
    cmp w3,#16
    b.ne 1b

2:  add x5,x2,x3
    ldr d0,[x2]
    ldur d1,[x5,#-8]
    mov v0.d[1],v1.d[0]
    movi v1.16b,#48
    sub v0.16b,v0.16b,v1.16b
    umaxv b1,v0.16b
    umov w5,v1.b[0]
    cmp w5,#9
    b.hi 7f
    mov w5,#16
    sub w5,w5,w3
    lsl w5,w5,#3
    fmov d1,x5
    ushl d1,d0,d1
    mov v0.d[0],v1.d[0]

    // Each pair contributes its first member times the corresponding
    // power of ten plus its second member. Widen before the next stage.
    mov w5,#0x010a
    dup v1.8h,w5
    mul v0.16b,v0.16b,v1.16b
    uaddlp v0.8h,v0.16b
    mov w5,#100
    movk w5,#1,lsl #16
    dup v1.4s,w5
    mul v0.8h,v0.8h,v1.8h
    uaddlp v0.4s,v0.8h
    mov x5,#10000
    movk x5,#1,lsl #32
    dup v1.2d,x5
    mul v0.4s,v0.4s,v1.4s
    uaddlp v0.2d,v0.4s
    umov x5,v0.d[0]
    umov x6,v0.d[1]
    mov w7,#0xe100
    movk w7,#0x05f5,lsl #16
    madd x0,x0,x7,x5
    madd x0,x0,x7,x6
4:  mov x5,#0x7fffffffffffffff
    add x5,x5,x4
    cmp x0,x5
    b.hi 8f
    cmp x4,#0
    cneg x0,x0,ne
    mov w1,#0
    ret
7:  mov x0,#-22
    mov w1,#1
    ret
8:  mov x0,#-75
    mov w1,#1
    ret
9:  mov w1,#-1
    ret

// Destination, capacity, offset, source, capacity, offset, length, separator.
// Count validated fields before committing. Source storage is immutable
// during the call and the frontend rejects aliased buffers.
op_TPARSE64S:
    cmp x2,x1
    b.hi 9f
    subs x4,x4,x5
    b.lo 9f
    cmp x6,x4
    b.hi 9f
    cmp x7,#255
    b.hi 7f
    cmp x7,#45
    b.eq 7f
    sub w8,w7,#48
    cmp w8,#9
    b.ls 7f
    add x3,x3,x5
    add x6,x3,x6
    cmp x6,x3
    b.eq 5f
    ldurb w8,[x6,#-1]
    cmp w8,w7
    b.ne 7f
    mov x4,x3
    mov x5,x2
    mov x12,#0x7fffffffffffffff
1:  ldrb w8,[x4]
    cmp w8,#45
    cset x9,eq
    add x4,x4,x9
    mov x10,x4
    mov x11,#0
2:  ldrb w8,[x4],#1
    cmp w8,w7
    b.eq 3f
    sub w8,w8,#48
    cmp w8,#9
    b.hi 7f
    add x11,x11,x11,lsl #2
    add x11,x8,x11,lsl #1
    b 2b
3:  sub x10,x4,x10
    sub x10,x10,#2
    cmp x10,#18
    b.hi 7f
    add x8,x12,x9
    cmp x11,x8
    b.hi 8f
    add x5,x5,#8
    cmp x4,x6
    b.lo 1b
    cmp x5,x1
    b.hi 6f
    // Every field now contains one to nineteen digits and a terminator.
1:  ldrb w8,[x3]
    cmp w8,#45
    cset x9,eq
    add x3,x3,x9
    mov x11,#0
2:  ldrb w8,[x3],#1
    cmp w8,w7
    b.eq 3f
    sub w8,w8,#48
    add x11,x11,x11,lsl #2
    add x11,x8,x11,lsl #1
    b 2b
3:  cmp x9,#0
    cneg x11,x11,ne
    str x11,[x0,x2]
    add x2,x2,#8
    cmp x3,x6
    b.lo 1b
5:  mov x0,x2
    mov w1,#0
    ret
6:  mov x0,#-28
    b 4f
7:  mov x0,#-22
    b 4f
8:  mov x0,#-75
4:  mov w1,#1
    ret
9:  mov w1,#-1
    ret

// Stable radix passes on the low x7 bytes. x2 remembers the result
// bank, x3 is the validated length in bytes, x4 the varying key bits.
op_TRADIX64:
    sub x7,x7,#1
    cmp x7,#7
    b.hi .Lradix_invalid
    subs x1,x1,x2
    b.lo .Lradix_invalid
    subs x4,x4,x5
    b.lo .Lradix_invalid
    cmp x1,x4
    csel x1,x1,x4,lo
    cmp x6,x1,lsr #3
    b.hi .Lradix_invalid
    cbz x6,.Lradix_done
    add x0,x0,x2
    add x1,x3,x5
    mov x2,x0
    lsl x3,x6,#3
    mov x8,#7
    sub x7,x8,x7
    lsl x7,x7,#3
    mov x8,#-1
    lsr x7,x8,x7

    // Compare only the requested key bits, including for a reverse.
    cmp x3,#8
    b.eq .Lradix_copy
    ldp x9,x10,[x1]
    and x9,x9,x7
    and x10,x10,x7
    mov x8,#8
    cmp x10,x9
    b.lo .Lradix_down
1:  add x8,x8,#8
    cmp x8,x3
    b.eq .Lradix_copy
    mov x9,x10
    ldr x10,[x1,x8]
    and x10,x10,x7
    cmp x10,x9
    b.hs 1b
    b .Lradix_unsorted
.Lradix_down:
    add x8,x8,#8
    cmp x8,x3
    b.eq .Lradix_reverse
    mov x9,x10
    ldr x10,[x1,x8]
    and x10,x10,x7
    cmp x10,x9
    b.lo .Lradix_down

.Lradix_unsorted:
    mov x4,#0
    mov x8,#0
    ldr x9,[x1]
1:  ldr x10,[x1,x8]
    eor x10,x10,x9
    orr x4,x4,x10
    add x8,x8,#8
    cmp x8,x3
    b.lo 1b
    ands x4,x4,x7
    b.eq .Lradix_copy

    sub sp,sp,#1024
    mov x6,sp
    mov x5,#0
.Lradix_pass:
    tst x4,#255
    b.eq .Lradix_next
    mov x8,x6
    add x9,x6,#1024
1:  stp xzr,xzr,[x8],#16
    cmp x8,x9
    b.lo 1b
    add x7,x1,x5
    mov x8,#0
2:  ldrb w9,[x7,x8]
    ldr w10,[x6,x9,lsl #2]
    add w10,w10,#8
    str w10,[x6,x9,lsl #2]
    add x8,x8,#8
    cmp x8,x3
    b.lo 2b
    mov w9,#0
    mov x8,#0
3:  ldr w10,[x6,x8]
    str w9,[x6,x8]
    add w9,w9,w10
    add x8,x8,#4
    cmp x8,#1024
    b.lo 3b
    mov x8,#0
4:  ldrb w9,[x7,x8]
    ldr x11,[x1,x8]
    ldr w10,[x6,x9,lsl #2]
    add w12,w10,#8
    str w12,[x6,x9,lsl #2]
    str x11,[x0,x10]
    add x8,x8,#8
    cmp x8,x3
    b.lo 4b
    mov x8,x0
    mov x0,x1
    mov x1,x8
.Lradix_next:
    add x5,x5,#1
    lsr x4,x4,#8
    cbnz x4,.Lradix_pass
    add sp,sp,#1024
    cmp x1,x2
    b.eq .Lradix_done
.Lradix_copy:
    mov x8,#0
1:  ldr x9,[x1,x8]
    str x9,[x0,x8]
    add x8,x8,#8
    cmp x8,x3
    b.lo 1b
.Lradix_done:
    mov x0,#0
    ret
.Lradix_reverse:
    sub x3,x3,#8
    ldr x9,[x1,x3]
    str x9,[x0],#8
    cbnz x3,.Lradix_reverse
    b .Lradix_done
.Lradix_invalid:
    mov x0,#-22
    ret

// The next instruction is a patchable unconditional branch.
op_TSLICE_OK:
    cbz w1,.+8
op_TSLICE_RANGE:
    tbz w1,#31,.+8
op_TSUM_DONE:
    cbnz w1,.+8

// x0 = opaque map32 storage, x1 = declared capacity, x2 = key or
// active capacity, x3 = value. Mask each step and stop on a full cycle.
.macro ta_probe32 miss
    ldr w1,[x0]
    cbz w1,3f
    sub w1,w1,#1
    and w4,w2,w1
    add x6,x0,#16
    // Without displacement all live keys are at home. Key zero
    // still needs the tag to distinguish an empty slot.
    ldr w7,[x0,#12]
    cbnz w7,7f
    cbz w2,7f
    ldr x3,[x6,x4,lsl #3]
    lsr x7,x3,#32
    cmp w3,w2
    mov x0,\miss
    csel x0,x7,x0,eq
    b 6f
7:  mov w5,w4
1:  ldr x3,[x6,x4,lsl #3]
    cbz x3,2f
4:  cmp w3,w2
    b.eq 5f
    add w4,w4,#1
    and w4,w4,w1
    cmp w4,w5
    b.ne 1b
    b 3f
2:  ldr w7,[x0,#4]
    add w8,w4,#1
    cmp w7,w8
    b.eq 4b
3:  mov x0,\miss
    b 6f
5:  lsr x0,x3,#32
6:
.endm
op_TROWARGS:
    mov x1,x28
op_TROWCLEAN:
    add x28,x28,#72

// Same stack record and preflight as tx_get32s. A valid strided
// source fits at most 2^27 keys, so the output size fits in 64 bits.
op_TGET32S:
    mov x10,x0
    ldp x13,x14,[x1]
    cmp x13,#0
    b.le .Lquery_bad
    cmp x13,x14,asr #2
    b.gt .Lquery_bad
    ldp x15,x2,[x1,#16]
    ldp x3,x11,[x1,#32]
    subs x3,x3,x2
    b.lo .Lquery_bad
    ldp x0,x4,[x1,#48]
    cmp x0,x4
    b.hi .Lquery_bad
    tbnz x15,#63,.Lquery_bad
    cbz x15,.Lquery_return
    subs x3,x3,x13,lsl #2
    b.lo .Lquery_bad
    sub x5,x15,#1
    umulh x6,x5,x14
    cbnz x6,.Lquery_bad
    mul x5,x5,x14
    cmp x5,x3
    b.hi .Lquery_bad
    sub x14,x14,x13,lsl #2
    mul x5,x15,x13
    add x5,x5,x5,lsl #2
    add x17,x0,x5
    cmp x17,x4
    b.hi .Lquery_bad
    ldr x12,[x1,#64]
    add x12,x12,x0
    add x11,x11,x2
.Lquery_row:
    mov x16,x13
.Lquery_key:
    ldr w2,[x11],#4
    mov x0,x10
    ta_probe32 -2
    cmp x0,#0
    cset w2,ge
    csel w3,w0,wzr,ge
    strb w2,[x12],#1
    str w3,[x12],#4
    subs x16,x16,#1
    b.ne .Lquery_key
    add x11,x11,x14
    subs x15,x15,#1
    b.ne .Lquery_row
    mov x0,x17
.Lquery_return:
    ret
.Lquery_bad:
    mov x0,#-22
    ret

op_TGET32:
    lsr x4,x2,#32
    cbnz x4,8f
    ta_probe32 -2
    ret
8:  mov x0,#-34
    ret

op_TCHECKKEY32:
    cmp x2,w2,uxtw
    b.eq .+8
op_TDEFAULT32:
    ta_probe32 x9
.purgem ta_probe32
op_TCOUNT32:
    ldr w0,[x0,#8]
    ret

op_TPUT32:
    orr x4,x2,x3
    lsr x4,x4,#32
    cbnz x4,8f
    ldr w4,[x0]
    cbnz w4,1f
    str w1,[x0]
    mov w4,w1
1:  sub w1,w4,#1
    and w4,w2,w1
    mov w5,w4
    add x6,x0,#16
2:  ldr x7,[x6,x4,lsl #3]
    cbz x7,4f
3:  cmp w7,w2
    b.eq 6f
    add w4,w4,#1
    and w4,w4,w1
    cmp w4,w5
    b.ne 2b
    mov x0,#-28
    ret
4:  ldr w8,[x0,#4]
    add w9,w4,#1
    cmp w8,w9
    b.eq 3b
    ldr w7,[x0,#8]
    add w7,w7,#1
    str w7,[x0,#8]
    cmp w4,w5
    b.eq 7f
    mov w7,#1
    str w7,[x0,#12]
7:  cbnz w2,6f
    str w9,[x0,#4]
6:  orr x3,x2,x3,lsl #32
    str x3,[x6,x4,lsl #3]
    mov x0,#0
    ret
8:  mov x0,#-34
    ret

// x0..x6 = map, limit, source, capacity, start, count, stride.
// Reject a high product before comparing the last start offset.
// x10 holds the zero-key slot or 0xffffffff if there is none.
op_TPUT32S:
    cmp x4,x3
    b.hi 9f
    cmp x6,#8
    b.lt 9f
    tbnz x5,#63,9f
    cbz x5,8f
    sub x3,x3,x4
    subs x3,x3,#8
    b.lo 9f
    sub x5,x5,#1
    umulh x7,x5,x6
    cbnz x7,9f
    mul x7,x5,x6
    cmp x7,x3
    b.hi 9f
    add x2,x2,x4
    add x7,x2,x7
    ldp w8,w10,[x0]
    cmp w8,#0
    csel w8,w1,w8,eq
    str w8,[x0]
    sub w1,w8,#1
    sub w10,w10,#1
    ldr w9,[x0,#8]
    add x0,x0,#16
1:  ldr x8,[x2]
    and w4,w8,w1
    mov w5,w4
2:  ldr x3,[x0,x4,lsl #3]
    cbnz x3,4f
    cmp w4,w10
    b.eq 4f
    add w9,w9,#1
    cmp w4,w5
    b.eq 7f
    mov w3,#1
    stur w3,[x0,#-4]
7:  cmp w8,#0
    csel w10,w4,w10,eq
3:  str x8,[x0,x4,lsl #3]
    cmp x2,x7
    b.eq 5f
    add x2,x2,x6
    b 1b
4:  cmp w3,w8
    b.eq 3b
    add w4,w4,#1
    and w4,w4,w1
    cmp w4,w5
    b.ne 2b
    mov x8,#-28
    b 6f
5:  mov x8,#0
6:  add w10,w10,#1
    stur w10,[x0,#-12]
    stur w9,[x0,#-8]
    mov x0,x8
    ret
8:  mov x0,#0
    ret
9:  mov x0,#-22
    ret

op_TRESET32:
    cmp x2,x1
    b.hi 9f
    cbz x2,9f
    sub x3,x2,#1
    tst x3,x2
    b.ne 9f
    ldr w3,[x0]
    str x2,[x0],#8
    add x3,x3,#1
1:  str xzr,[x0],#8
    subs x3,x3,#1
    b.ne 1b
    mov x0,#0
    ret
9:  mov x0,#-22
    ret

op_TKEY32:
    mov x2,x0
op_TVAL32:
    mov x3,x0
    ldr x2,[x28],#8
op_TMAPBASE:
    add x0,x26,x0
op_TFALLBACK32:
    mov x9,x0
    ldr x2,[x28],#8
op_TRANGE32:
    cmn x0,#34
    b.ne .+8
op_TMISS32:
    cmn x0,#2
    csel x0,x9,x0,eq

.include "native/task/workers-aarch64.s"
