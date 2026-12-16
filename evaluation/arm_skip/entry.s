// The helper starts at 0x210100 with -Ttext=0x210000. Supply an
// immutable packet and write just the returned 64-bit offset.
.text
.global _start
_start:
    adr x0,packet
    ldp x1,x2,[x0]
    ldp x3,x4,[x0,#16]
    ldr x5,[x0,#32]
    add x0,x0,#40
    bl helper
    str x0,[sp,#-16]!
    mov x1,sp
    mov x0,#1
    mov x2,#8
    mov x8,#64
    svc #0
    cmp x0,#8
    cset x0,ne
    mov x8,#93
    svc #0
.balign 256
helper:
    .incbin "helper.bin"
.balign 8
packet:
    .incbin "packet.bin"
