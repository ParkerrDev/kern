// Same private pointer, shared layout and state machine as x86-64.
.macro pool_map start, finish, pages
\start:
    mov x9,x0
    sub x0,x0,#1
    cmp x0,#16
    b.lo 1f
    mov x0,#-2
    b 5f
1:  mov x0,#0
    mov x1,#\pages
    lsl x1,x1,#12
    mov x2,#3
    mov x3,#33
    mov x4,#-1
    mov x5,#0
    mov x8,#222
    svc #0
    tbnz x0,#63,2f
    cbnz x0,4f
    mov x1,#\pages
    lsl x1,x1,#12
    mov x8,#215
    svc #0
2:  mov x0,#-1
    b 5f
4:  str x0,[x26]
    mov x0,x9
5:  tbz x0,#63,.+8
\finish:
    mov x9,x0
    ldr x0,[x26]
    str xzr,[x26]
    mov x1,x0
    add x2,x0,#1024
1:  ldar w3,[x1]
    cbnz w3,2f
    add x1,x1,#64
    cmp x1,x2
    b.lo 1b
    b 3f
2:  mov x9,#-2
3:  mov x1,#\pages
    lsl x1,x1,#12
    mov x8,#215
    svc #0
    cbz x0,4f
    mov x9,#-2
4:  mov x0,x9

.endm
pool_map op_TPOOL,op_TPOOL_END,33
pool_map op_TKEYPOOL,op_TKEYPOOL_END,1313
.purgem pool_map

// Copy exactly x2 bytes from x4 to x5. Keep the exclusive monitor
// region small. No access to payload bytes precedes a successful STXR.
.macro pool_copy
    mov x6,#0
1:  sub x7,x2,x6
    cmp x7,#8
    b.lo 2f
    ldr x8,[x4,x6]
    str x8,[x5,x6]
    add x6,x6,#8
    b 1b
2:  cmp x6,x2
    b.hs 3f
    ldrb w8,[x4,x6]
    strb w8,[x5,x6]
    add x6,x6,#1
    b 2b
3:
.endm
op_TOFFER:
    cmp x2,x1
    b.hi 9f
    sub x3,x2,#1
    cmp x3,#2,lsl #12
    b.hs 9f
    ldr x3,[x26]
    cbz x3,8f
    mov x4,x0
    add x5,x3,#1,lsl #12
    add x10,x3,#1024
    mov w11,#-1
4:  ldaxr w6,[x3]
    cbnz w6,6f
    stxr w7,w11,[x3]
    cbnz w7,4b
    pool_copy
    stlr w2,[x3]
    mov x0,#1
    ret
6:  clrex
    add x3,x3,#64
    add x5,x5,#2,lsl #12
    cmp x3,x10
    b.lo 4b
8:  mov x0,#0
    ret
9:  mov x0,#-1
    ret
op_TPOLL:
    ldr x3,[x26]
    cbz x3,8f
    mov x5,x0
    add x4,x3,#1,lsl #12
    add x10,x3,#1024
    mov w11,#-1
4:  ldaxr w2,[x3]
    cmp w2,#0
    b.le 6f
    cmp x2,#2,lsl #12
    b.hi 9f
    cmp x2,x1
    b.hi 9f
    stxr w7,w11,[x3]
    cbnz w7,4b
    pool_copy
    stlr wzr,[x3]
    mov x0,x2
    ret
6:  clrex
    add x3,x3,#64
    add x4,x4,#2,lsl #12
    cmp x3,x10
    b.lo 4b
8:  mov x0,#0
    ret
9:  clrex
    mov x0,#-1
    ret
.purgem pool_copy

// The index store releases both immutable key words. A losing writer
// reads the published index with acquire semantics before comparing.
op_TCLAIM:
    ldr x2,[x26]
    cbz x2,.Lclaim_error
    add x3,x2,#33,lsl #12
    add x4,x3,#256,lsl #12
    sub x4,x4,#16
    add x2,x2,#1216
    eor x5,x0,x1,ror #37
    movz x6,#0x7c15
    movk x6,#0x7f4a,lsl #16
    movk x6,#0x79b9,lsl #32
    movk x6,#0x9e37,lsl #48
    mul x5,x5,x6
    lsr x5,x5,#46
    mov w6,#262144
    mov w7,#0
.Lclaim_probe:
    add x8,x3,x5,lsl #2
    ldar w9,[x8]
    cbnz w9,.Lclaim_compare
    cbnz w7,.Lclaim_publish
.Lclaim_reserve:
    ldxr w7,[x2]
    cmp w7,#64,lsl #12
    b.hs .Lclaim_full
    add w7,w7,#1
    stxr w10,w7,[x2]
    cbnz w10,.Lclaim_reserve
    add x9,x4,x7,lsl #4
    stp x0,x1,[x9]
.Lclaim_publish:
    ldaxr w9,[x8]
    cbnz w9,.Lclaim_lost
    stlxr w10,w7,[x8]
    cbnz w10,.Lclaim_publish
    mov x0,#1
    ret
.Lclaim_lost:
    clrex
.Lclaim_compare:
    add x9,x4,x9,lsl #4
    ldp x10,x11,[x9]
    cmp x0,x10
    ccmp x1,x11,#0,eq
    b.eq .Lclaim_found
    add w5,w5,#1
    and w5,w5,#0x3ffff
    subs w6,w6,#1
    b.ne .Lclaim_probe
    b .Lclaim_error
.Lclaim_full:
    clrex
.Lclaim_error:
    mov x0,#-1
    ret
.Lclaim_found:
    mov x0,#0
    ret
