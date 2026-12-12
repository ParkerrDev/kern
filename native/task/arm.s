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
op_TPOP5:
    ldr x5,[x28],#8
op_TNEGATIVE:
    tbnz x0,#63,.+8
op_TAND:
    and x0,x0,x1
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
op_TNET:
    blr x25
