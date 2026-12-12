.text
.global _start
_start:
    mov x27,sp
    mov x28,sp
    sub sp,sp,#256,lsl #12
    adrp x19,module
    add x19,x19,:lo12:module
    adrp x17,module_end
    add x17,x17,:lo12:module_end
    sub x17,x17,#4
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
    b.ne corrupt
    ldr w1,[x19]
    movz w2,#0x544b
    movk w2,#0x314d,lsl #16
    cmp w1,w2
    b.ne corrupt
    ldrh w1,[x19,#18]
    cmp w1,#183
    b.ne corrupt
    sub x1,x17,x19
    add x1,x1,#4
    ldr x2,[x19,#96]
    cmp x1,x2
    b.ne corrupt
    ldr x2,[x19,#24]
    cmp x2,x1
    b.hs corrupt
    mov x0,#13
    mov x1,#1
    bl signal
    cmn x0,#1
    b.eq failure
    mov x0,#25
    mov x1,#1
    bl signal
    cmn x0,#1
    b.eq failure
    mov x0,#14
    adr x1,timeout_cancel
    bl signal
    cmn x0,#1
    b.eq failure
    mov x0,#0
    ldr x1,[x19,#32]
    mov x2,#3
    mov x3,#0x22
    mov x4,#-1
    mov x5,#0
    mov x8,#222
    svc #0
    tbnz x0,#63,failure
    mov x26,x0
    adr x25,adapter
    ldr x1,[x19,#24]
    add x1,x1,x19
    blr x1
    mov x19,x0
    bl cancel_output
    mov x0,x19
    cmp x0,#255
    b.ls finish
failure:
    mov x0,#2
    b finish
corrupt:
    mov x0,#65
finish:
    mov x8,#94
    svc #0
    brk #0
adapter:
    cbz x0,configure
    cmp x0,#10
    b.eq net_transport
    cmp x0,#5
    b.hi 1f
    b net_transport
1:  b net_output
configure:
    stp x4,x30,[sp,#-16]!
    bl net_transport
    cbnz x0,1f
    ldr x0,[sp]
    bl alarm
    mov x0,#0
1:  ldp x4,x30,[sp],#16
    ret
.balign 16
module:
    .incbin "build/lfetch.aarch64.ktm"
module_end:
.section .note.GNU-stack,"",%progbits
