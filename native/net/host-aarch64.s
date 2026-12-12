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
    cmp x0,#11
    b.eq .Lauth_send
    cmp x0,#2
    b.eq .Lauth_connect
    cmp x0,#3
    b.lo 1f
    cmp x0,#5
    b.hi 1f
    adrp x9,auth_state
    mov w10,#2
    strb w10,[x9,:lo12:auth_state]
1:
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
// 0 is a fresh process, 1 authorizes the initial verified TLS stream,
// 2 is permanently spent. This state and token are outside task storage.
.bss
.balign 8
auth_state: .skip 1
.balign 8
auth_token: .skip 1032
.section .rodata
auth_field: .ascii "\r\nAuthorization: Bearer "
.text
.Lauth_connect:
    adrp x9,auth_state
    add x9,x9,:lo12:auth_state
    ldrb w10,[x9]
    mov w11,#2
    strb w11,[x9]
    cbnz w10,net_transport
    mov x10,#65536
    cmp x4,x10
    b.ls net_transport
    cmp x4,x10,lsl #1
    b.hs net_transport
    stp x9,x30,[sp,#-16]!
    bl net_transport
    ldp x9,x30,[sp],#16
    cbnz x0,1f
    mov w10,#1
    strb w10,[x9]
1:  ret

.Lauth_send:
    adrp x9,auth_state
    add x9,x9,:lo12:auth_state
    ldrb w10,[x9]
    mov w11,#2
    strb w11,[x9]
    cmp w10,#1
    b.ne .La_denied
    cbnz x4,.La_denied
    cmp x3,#24
    b.lo .La_denied
    cmp x3,x2
    b.hi .La_denied
    cmp x3,#18,lsl #12
    b.hi .La_denied
    stp x19,x20,[sp,#-48]!
    stp x21,x22,[sp,#16]
    str x30,[sp,#32]
    mov x19,x1
    mov x20,x3
    adrp x21,auth_token
    add x21,x21,:lo12:auth_token
    adrp x9,auth_field
    add x9,x9,:lo12:auth_field
    add x10,x19,x20
    sub x10,x10,#24
    mov x11,#24
1:  ldrb w12,[x9],#1
    ldrb w13,[x10],#1
    cmp w12,w13
    b.ne .La_bad
    subs x11,x11,#1
    b.ne 1b
    mov x9,x19
    sub x10,x10,#3
    mov w11,#0x0a0d
    movk w11,#0x0a0d,lsl #16
1:  ldr w12,[x9],#1
    cmp w12,w11
    b.eq .La_bad
    cmp x9,x10
    b.lo 1b
    mov x22,#0
.La_read:
    mov x0,#0
    add x1,x21,x22
    mov x2,#1026
    sub x2,x2,x22
    cbz x2,.La_bad
    mov x8,#63
    svc #0
    tbnz x0,#63,.La_bad
    cbz x0,.La_validate
    add x22,x22,x0
    b .La_read
.La_validate:
    cbz x22,.La_bad
    add x9,x21,x22
    ldurb w10,[x9,#-1]
    cmp w10,#10
    b.ne 1f
    subs x22,x22,#1
    b.eq .La_bad
1:  cmp x22,#1024
    b.hi .La_bad
    mov x9,#0
    mov x10,#0
.La_letter:
    ldrb w11,[x21,x9]
    cmp w11,#61
    b.ne 1f
    cbz x9,.La_bad
    mov w10,#1
    b .La_next
1:  cbnz w10,.La_bad
    cmp w11,#43
    b.eq .La_next
    cmp w11,#45
    b.lo .La_bad
    cmp w11,#57
    b.ls .La_next
    cmp w11,#95
    b.eq .La_next
    cmp w11,#126
    b.eq .La_next
    orr w11,w11,#32
    sub w11,w11,#97
    cmp w11,#25
    b.hi .La_bad
.La_next:
    add x9,x9,#1
    cmp x9,x22
    b.lo .La_letter
    mov x0,#4
    mov x1,x19
    mov x2,x20
    mov x3,x20
    mov x4,#0
    bl net_transport
    cbnz x0,.La_clear
    mov x0,#4
    mov x1,x21
    mov x2,#1024
    mov x3,x22
    mov x4,#0
    bl net_transport
    b .La_clear
.La_bad:
    mov x0,#-2
.La_clear:
    mov x9,#129
1:  str xzr,[x21],#8
    subs x9,x9,#1
    b.ne 1b
    ldp x21,x22,[sp,#16]
    ldr x30,[sp,#32]
    ldp x19,x20,[sp],#48
    ret
.La_denied:
    mov x0,#-2
    ret

.balign 16
module:
    .incbin "build/lfetch.aarch64.ktm"
module_end:
.section .note.GNU-stack,"",%progbits
