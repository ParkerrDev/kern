// Public KERNMIC1 adapter and AAPCS64 leaf routines.
.text
.globl modular_u64_add, bounded_byte_scan, bounded_byte_copy, _start
.type modular_u64_add,%function
modular_u64_add:
    // add x0,x0,x1 / ret
    .byte 0x00,0x00,0x01,0x8b,0xc0,0x03,0x5f,0xd6
.size modular_u64_add,.-modular_u64_add

.type bounded_byte_scan,%function
bounded_byte_scan:
    mov x3,0
.Lnext:
    cmp x3,x1
    b.hs .Lfound
    ldrb w4,[x0,x3]
    cmp w4,w2
    b.eq .Lfound
    add x3,x3,1
    b .Lnext
.Lfound:
    mov x0,x3
    ret
.size bounded_byte_scan,.-bounded_byte_scan

.type bounded_byte_copy,%function
bounded_byte_copy:
    mov x3,0
.Lcopy:
    cmp x3,x2
    b.hs .Lcopied
    ldrb w4,[x1,x3]
    strb w4,[x0,x3]
    add x3,x3,1
    b .Lcopy
.Lcopied:
    mov x0,x3
    ret
.size bounded_byte_copy,.-bounded_byte_copy

_start:
    ldr x0,[sp]
    cmp x0,2
    b.ne .Lusage
    ldr x0,[sp,16]
    ldrb w25,[x0]
    cbz w25,.Lusage
    ldrb w0,[x0,1]
    cbnz w0,.Lusage
    adrp x19,input
    add x19,x19,:lo12:input
    mov x20,0
.Lread:
    mov x8,63
    mov x0,0
    add x1,x19,x20
    mov x2,32817
    subs x2,x2,x20
    b.eq .Lshape
    svc 0
    cmn x0,4
    b.eq .Lread
    tbnz x0,63,.Lio
    cbz x0,.Lparse
    add x20,x20,x0
    b .Lread
.Lparse:
    cmp x20,48
    b.lo .Lshape
    ldr x0,[x19]
    ldr x1,magic
    cmp x0,x1
    b.ne .Lshape
    ldp x21,x22,[x19,24]
    cmp x21,16384
    b.hi .Lshape
    cmp x22,16384
    b.hi .Lshape
    add x0,x21,x22
    add x0,x0,48
    cmp x0,x20
    b.ne .Lshape
    ldr x2,[x19,40]
    cmp x2,255
    b.hi .Lshape
    ldp x23,x24,[x19,8]
    adds x3,x23,x24
    b.cs .Lbounds
    cmp x3,x21
    b.hi .Lbounds
    add x26,x19,48
    add x0,x26,x23
    cmp w25,'a'
    b.eq .Ladd
    cmp w25,'s'
    b.eq .Lscan
    cmp w25,'c'
    b.ne .Lusage
    cmp x3,x22
    b.hi .Lbounds
    adrp x27,other
    add x27,x27,:lo12:other
    add x28,x26,x21
    mov x4,0
.Lalign:
    cmp x4,x22
    b.hs .Linvoke
    ldrb w5,[x28,x4]
    strb w5,[x27,x4]
    add x4,x4,1
    b .Lalign
.Linvoke:
    add x0,x27,x23
    add x1,x26,x23
    mov x2,x24
    bl bounded_byte_copy
    cmp x0,x24
    b.ne .Lio
    mov x4,0
.Lpack:
    cmp x4,x22
    b.hs .Lbuffers
    ldrb w5,[x27,x4]
    strb w5,[x28,x4]
    add x4,x4,1
    b .Lpack
.Lbuffers:
    sub x1,x26,1
    strb wzr,[x1]
    add x2,x21,x22
    add x2,x2,1
    b .Lwrite
.Ladd:
    cmp x24,16
    b.ne .Lshape
    ldp x0,x1,[x0]
    bl modular_u64_add
    b .Lword
.Lscan:
    mov x1,x24
    bl bounded_byte_scan
.Lword:
    str x0,[x19,8]
    strb wzr,[x19,7]
    add x1,x19,7
    mov x2,9
    b .Lwrite
.Lshape:
    mov w0,4
    b .Lerror
.Lbounds:
    mov w0,1
.Lerror:
    strb w0,[x19]
    mov x1,x19
    mov x2,1
.Lwrite:
    mov x8,64
    mov x0,1
    svc 0
    cmn x0,4
    b.eq .Lwrite
    cmp x0,0
    b.le .Lio
    add x1,x1,x0
    subs x2,x2,x0
    b.ne .Lwrite
    mov x0,0
    b .Lexit
.Lusage:
    mov x0,64
    b .Lexit
.Lio:
    mov x0,74
.Lexit:
    mov x8,93
    svc 0
.balign 8
magic: .ascii "KERNMIC1"
.bss
.balign 16
input: .skip 32817
.balign 16
other: .skip 16384
.section .note.GNU-stack,"",%progbits
