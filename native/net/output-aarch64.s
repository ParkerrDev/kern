// Sequential output adapter. The directory entry is changed only on
// successful validation when the caller requests atomic replacement.
.equ CTX,0
.equ FD,8
.equ OWNED,12
.equ STAGED,16
.equ HASH,24
.bss
.balign 8
state: .skip 96
dest: .skip 4096
temp: .skip 4128
.section .rodata
suffix: .asciz ".kern-XXXXXX"
digits: .ascii "0123456789abcdef"
.text
.macro address reg,name
    adrp \reg,\name
    add \reg,\reg,:lo12:\name
.endm
.global net_output
.global cancel_output
net_output:
    stp x29,x30,[sp,#-64]!
    stp x19,x20,[sp,#16]
    stp x21,x22,[sp,#32]
    stp x23,x24,[sp,#48]
    address x19,state
    mov x20,x1
    mov x21,x3
    mov x22,x4
    cmp x21,x2
    b.hi usage
    cmp x0,#9
    b.eq release
    cmp x0,#6
    b.eq create
    ldr x5,[x19,#CTX]
    cbz x5,usage
    cmp x0,#8
    b.eq final
    cmp x0,#7
    b.ne usage
    sub x2,x2,x21
    cmp x22,x2
    b.hi usage
    add x20,x20,x22
    mov x0,x5
    mov x1,x20
    mov x2,x21
    bl EVP_DigestUpdate
    cmp w0,#1
    b.ne integrity
write_more:
    cbz x21,ok
    ldr w0,[x19,#FD]
    mov x1,x20
    mov x2,x21
    mov x8,#64
    svc #0
    cmn x0,#4
    b.eq write_more
    cmp x0,#0
    b.le io_error
    add x20,x20,x0
    sub x21,x21,x0
    b write_more
create:
    ldr x5,[x19,#CTX]
    cbnz x5,usage
    cmp x21,#4095
    b.hi usage
    cmp x22,#1
    b.hi usage
    bl EVP_MD_CTX_new
    cbz x0,integrity
    str x0,[x19,#CTX]
    bl EVP_sha256
    mov x1,x0
    ldr x0,[x19,#CTX]
    mov x2,#0
    bl EVP_DigestInit_ex
    cmp w0,#1
    b.ne integrity
    cbnz x21,1f
    cbnz x22,usage
    mov w0,#1
    str w0,[x19,#FD]
    b ok
1:  address x23,dest
    address x24,temp
    mov x3,#0
2:  ldrb w4,[x20,x3]
    cbz w4,usage
    strb w4,[x23,x3]
    strb w4,[x24,x3]
    add x3,x3,#1
    cmp x3,x21
    b.lo 2b
    strb wzr,[x23,x3]
    cbnz x22,3f
    mov x0,#-100
    mov x1,x23
    movz w2,#0x241
    movk w2,#0xa,lsl #16
    mov w3,#384
    mov x8,#56
    svc #0
    b 5f
3:  add x0,x24,x21
    address x1,suffix
4:  ldrb w2,[x1],#1
    strb w2,[x0],#1
    cbnz w2,4b
    mov x0,x24
    bl mkstemp
    tbnz w0,#31,io_error
    mov w1,#1
    str w1,[x19,#STAGED]
5:  tbnz w0,#31,io_error
    str w0,[x19,#FD]
    mov w1,#1
    str w1,[x19,#OWNED]
    b ok
final:
    add x23,x19,#HASH
    ldr x0,[x19,#CTX]
    mov x1,x23
    mov x2,#0
    bl EVP_DigestFinal_ex
    cmp w0,#1
    b.ne integrity
    cbz x21,commit
    cmp x21,#64
    b.ne usage
    address x1,digits
    mov x2,#32
1:  ldrb w3,[x23],#1
    lsr w4,w3,#4
    and w3,w3,#15
    ldrb w4,[x1,x4]
    ldrb w3,[x1,x3]
    ldrb w5,[x20],#1
    ldrb w6,[x20],#1
    orr w5,w5,#32
    orr w6,w6,#32
    cmp w5,w4
    ccmp w6,w3,#0,eq
    b.ne integrity
    subs x2,x2,#1
    b.ne 1b
commit:
    ldr w0,[x19,#OWNED]
    cbz w0,release
    ldr w0,[x19,#STAGED]
    cbz w0,1f
    ldr w0,[x19,#FD]
    mov x8,#82
    svc #0
    tbnz x0,#63,io_error
1:  str wzr,[x19,#OWNED]
    ldr w0,[x19,#FD]
    mov x8,#57
    svc #0
    tbnz x0,#63,io_error
    ldr w0,[x19,#STAGED]
    cbz w0,release
    mov w0,#0
    bl alarm
    mov x0,#-100
    address x1,temp
    mov x2,#-100
    address x3,dest
    mov x8,#38
    svc #0
    tbnz x0,#63,io_error
    str wzr,[x19,#STAGED]
release:
    bl cancel_output
    b done
usage:
    mov x0,#-2
    b done
io_error:
    mov x0,#-23
    b done
integrity:
    mov x0,#-65
    b done
ok:
    mov x0,#0
done:
    ldp x23,x24,[sp,#48]
    ldp x21,x22,[sp,#32]
    ldp x19,x20,[sp,#16]
    ldp x29,x30,[sp],#64
    ret

cancel_output:
    stp x29,x30,[sp,#-32]!
    stp x19,x20,[sp,#16]
    address x19,state
    mov x20,#0
    ldr x0,[x19,#CTX]
    cbz x0,1f
    str xzr,[x19,#CTX]
    bl EVP_MD_CTX_free
1:  ldr w0,[x19,#OWNED]
    cbz w0,2f
    str wzr,[x19,#OWNED]
    ldr w0,[x19,#FD]
    mov x8,#57
    svc #0
    tbz x0,#63,2f
    mov x20,#-23
2:  ldr w0,[x19,#STAGED]
    cbz w0,3f
    mov x0,#-100
    address x1,temp
    mov x2,#0
    mov x8,#35
    svc #0
    tbz x0,#63,4f
    mov x20,#-23
    b 3f
4:  str wzr,[x19,#STAGED]
3:  mov x0,x20
    ldp x19,x20,[sp,#16]
    ldp x29,x30,[sp],#32
    ret

.global timeout_cancel
timeout_cancel:
    address x6,state
    ldr w0,[x6,#STAGED]
    cbz w0,1f
    mov x0,#-100
    address x1,temp
    mov x2,#0
    mov x8,#35
    svc #0
1:  mov x0,#2
    adr x1,timeout_text
    mov x2,#26
    mov x8,#64
    svc #0
    mov x0,#28
    mov x8,#94
    svc #0
    brk #0
timeout_text: .ascii "lfetch: deadline exceeded\n"
.section .note.GNU-stack,"",%progbits
