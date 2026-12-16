// AArch64 Linux, little endian, base ARMv8-A. Every block must be
// position independent and the assembled section free of relocations.
.text
pack:
.macro op_id name
    .long op_\name - pack
.endm
.include "native/aarch64/ops.inc"

.macro compare name, condition
op_\name:
    cmp x0,x1
    cset x0,\condition
.endm
compare EQ,eq
compare NE,ne
compare LT,lt
compare GT,gt
compare LE,le
compare GE,ge
op_ADD:
    add x0,x0,x1
op_SUB:
    sub x0,x0,x1
op_MUL:
    mul x0,x0,x1
op_QUOT:
    sdiv x0,x0,x1
op_REM:
    sdiv x2,x0,x1
    msub x0,x2,x1,x0
op_PUSH:
    str x0,[x28,#-8]!
op_POP:
    ldr x0,[x28],#8
op_SWAP:
    mov x1,x0
    ldr x0,[x28],#8
op_MIDDLE:
    mov x0,x1
op_TEST:
    cmp x0,#0
// Skip over one patched B instruction when the condition is false.
op_JNZ:
    b.eq .+8
op_JZ:
    b.ne .+8
op_IF_FALSE:
    cmp x0,#0
    b.ne .+8
op_JMP:
op_NEG:
    neg x0,x0
op_NOT:
    eor x0,x0,#1
op_EXTREMA:
    mov x1,x0
    ldr x0,[x28],#8
    cmp x0,x1
op_MIN:
    csel x0,x0,x1,le
op_MAX:
    csel x0,x0,x1,ge
op_MEDIAN:
    ldp x1,x2,[x28],#16
    cmp x0,x1
    csel x3,x0,x1,lt
    csel x0,x0,x1,ge
    cmp x0,x2
    csel x0,x0,x2,le
    cmp x0,x3
    csel x0,x0,x3,ge

// Chunked stream entry. Zero length calls main. The compiler inserts
// branches to main and the fault continuation after the two tests.
op_SSTEP:
    ldr x4,[x26,#40]
    cbnz x4,.+8
op_SREADARG:
    str x30,[x28,#-8]!
    mov x0,#0
    add x1,x26,x1
    mov x3,#0
op_SREADSIZE:
    ldr x4,[x26,#40]
    cmp x0,x4
    b.eq .+8
op_SRETURN:
    ldr x30,[x28,#8]
    add x28,x28,#16
    ret

// Reserve 20 bytes for the longest decimal, with the original
// descriptor beyond the slice. SOUTPUT takes the result length in x0.
op_SFORMAT:
    sub sp,sp,#32
    str x0,[sp,#24]
    mov x3,x1
    mov x0,sp
    mov x1,#20
    mov x2,#0
op_SBYTECHECK:
    cmp x1,#255
    b.ls .+8
op_SBYTE:
    sub sp,sp,#32
    str x0,[sp,#24]
    strb w1,[sp]
    mov x0,#1
op_SOUTPUT:
    mov x4,x0
    mov x1,sp
    mov x2,#20
    mov x3,#0
    ldr x0,[sp,#24]

// Keep SP aligned. x28 is Kern's private word stack, x29 the frame base.
// The compiler inserts MOVZ x2, #words between ENTER and FRAME.
op_ENTER:
    stp x29,x30,[x28,#-16]!
    mov x29,x28
op_FRAME:
    sub x28,x28,x2,lsl #3
op_LEAVE:
    mov x28,x29
    ldp x29,x30,[x28],#16
    ret
op_LOCAL:
    sub x2,x29,x2,lsl #3
op_ARG:
    add x2,x29,x2,lsl #3
op_LOAD:
    ldr x0,[x2]
op_STORE:
    str x0,[x2]
op_GUARD:
    b.lo 1f
    brk #0
1:  dsb sy
    isb
op_INDEX:
    ldr x0,[x2,x0,lsl #3]
.macro monitors module,prefix=
op_\prefix\()VOTE4:
    ldp x0,x1,[x2]
    ldp x3,x4,[x2,#16]
    cmp x0,x1
    b.ne 1f
    cmp x0,x3
    b.eq 2f
    cmp x0,x4
    b.eq 2f
    b 3f
1:  cmp x3,x4
    b.ne 3f
    cmp x0,x3
    b.eq 2f
    cmp x1,x3
    b.ne 3f
    mov x0,x3
2:  stp x0,x0,[x2]
    stp x0,x0,[x2,#16]
    b 4f
3:  mov x0,#66
    .if \module
    br x27
    .else
    mov x8,#93
    svc #0
    brk #0
    .endif
4:
op_\prefix\()VOTE:
    ldp x0,x1,[x2]
    ldr x3,[x2,#16]
    cmp x0,x1
    b.eq 1f
    cmp x0,x3
    b.eq 1f
    cmp x1,x3
    b.ne 2f
    mov x0,x1
1:  stp x0,x0,[x2]
    str x0,[x2,#16]
    b 3f
2:  mov x0,#66
    .if \module
    br x27
    .else
    mov x8,#93
    svc #0
    brk #0
    .endif
3:
op_\prefix\()WATCH:
    cmp x0,#1
    b.eq 1f
    mov x0,#67
    .if \module
    br x27
    .else
    mov x8,#93
    svc #0
    brk #0
    .endif
1:
.endm
monitors 0
monitors 1,MODULE_
op_LOOP:
    ldr x1,[x2]
    cmp x0,x1
    b.lt .+8
op_INC:
    ldr x1,[x2]
    add x1,x1,#1
    str x1,[x2]

// Preceded by the main function and all callees. These two fields
// are data for the compiler, never supplied by the program's caller.
op_START:
    .long 0,0
    adr x15,op_START
    .inst 0x90000010    // ADRP x16, ELF base (patched at publication)
    adr x17,op_TIO
    mov x1,x16
    mov w0,#-1
    movz w4,#0x3b78
    movk w4,#0x82f6,lsl #16
crc_byte:
    ldrb w2,[x1],#1
    eor w0,w0,w2
    mov w3,#8
crc_bit:
    and w2,w0,#1
    neg w2,w2
    and w2,w2,w4
    eor w0,w2,w0,lsr #1
    subs w3,w3,#1
    b.ne crc_bit
    cmp x1,x17
    b.lo crc_byte
    mvn w0,w0
    ldr w1,[x17]
    cmp w0,w1
    b.ne corrupt

    ldr w10,[x15]
    ldr x11,[sp]
    sub x11,x11,#1
    cmp x11,x10
    b.ne invalid
    mov x28,sp
    sub sp,sp,#256,lsl #12
    cbz x10,invoke
    add x9,x28,#16
    // floor(2^63 / 10), with final digit at most 7 or 8.
    mov x6,#0xcccccccccccccccc
    lsr x6,x6,#4
    mov x7,#10
next_arg:
    ldr x1,[x9],#8
    ldrb w2,[x1]
    cmp w2,#45
    cset w5,eq
    add x1,x1,x5
    add w8,w5,#7
    mov x0,#0
digit:
    ldrb w2,[x1],#1
    sub w2,w2,#48
    cmp w2,#9
    b.hi invalid
    cmp x0,x6
    b.hi invalid
    b.lo 1f
    cmp w2,w8
    b.hi invalid
1:  madd x0,x0,x7,x2
    ldrb w2,[x1]
    cbnz w2,digit
    cmp w5,#0
    cneg x0,x0,ne
    str x0,[x28,#-8]!
    subs x10,x10,#1
    b.ne next_arg
invoke:
    ldr w2,[x15,#4]
    add x2,x16,x2
    blr x2
    cmp x0,#0
    cset w5,lt
    cneg x0,x0,lt
    mov x1,x28
    mov w2,#10
    strb w2,[x1,#-1]!
format:
    udiv x3,x0,x2
    msub x4,x3,x2,x0
    add w4,w4,#48
    strb w4,[x1,#-1]!
    mov x0,x3
    cbnz x0,format
    cbz w5,output
    mov w4,#45
    strb w4,[x1,#-1]!
output:
    sub x2,x28,x1
    mov x0,#1
    mov x8,#64
    svc #0
    cmp x0,x2
    cset x0,ne
    b exit
invalid:
    mov x0,#64
    b exit
corrupt:
    mov x0,#65
exit:
    mov x8,#93
    svc #0
    brk #0
    .ascii "KRN1"
.include "native/task/arm.s"
// One private child. No CLONE_VM or CLONE_FILES.
op_PAIR:
    mov x0,#17
    mov x1,#0
    mov x2,#0
    mov x3,#0
    mov x4,#0
    mov x8,#220
    svc #0
    tbz x0,#63,1f
    mov x0,#74
    mov x8,#93
    svc #0
    brk #0
1:  cbz x0,.+8
    // Patched B to the right operand goes here.
op_FINISH:
    add x0,x0,#48
    mov x8,#93
    svc #0
    brk #0
op_JOIN:
    mov x10,x0
    ldr x9,[x28]
    mov x0,x9
    mov x1,x28
    mov x2,#0
    mov x3,#0
    mov x8,#260
    svc #0
    cmp x0,x9
    b.ne 2f
    ldr w11,[x28],#8
    mov w12,#0x3000
    sub w11,w11,w12
    cbz w11,1f
    cmp w11,#256
    b.ne 2f
1:  and x0,x10,x11,lsr #8
    b 3f
2:  mov x0,#74
    mov x8,#93
    svc #0
    brk #0
3:
// A vector prefix uses x0 for its exclusive stop, x1 for the cursor,
// x2/x3 for temporary addresses, and caller-saved vector registers.
// Each conditional skip is followed by one compiler-patched B.
op_VBOUND:
    cmp x0,x2
    b.ls .+8
op_VINDEX:
    cmp x1,x0
    b.lo .+8
op_VCOUNT:
    sub x0,x0,x1
    ands x0,x0,#-4
    b.ne .+8
op_VEND:
    add x0,x0,x1
op_VDUP0:
    dup v0.2d,x2
op_VDUP1:
    dup v1.2d,x2
op_VZERO:
    movi v0.2d,#0
    movi v1.2d,#0
op_VRANGE:
    adds x2,x2,x2
    b.vc .+8
op_VADDR0:
    add x2,x26,x2
    add x2,x2,x1,lsl #3
op_VADDR1:
    add x3,x26,x3
    add x3,x3,x1,lsl #3
op_VLOAD0:
    ldp q2,q3,[x2],#32
    orr v1.16b,v1.16b,v2.16b
    orr v1.16b,v1.16b,v3.16b
op_VLOAD1:
    ldp q2,q3,[x3],#32
    orr v1.16b,v1.16b,v2.16b
    orr v1.16b,v1.16b,v3.16b
op_VADD:
    add v0.2d,v0.2d,v2.2d
    add v0.2d,v0.2d,v3.2d
op_VSUB:
    sub v0.2d,v0.2d,v2.2d
    sub v0.2d,v0.2d,v3.2d
op_VSTORE0:
    stp q0,q0,[x2],#32
op_VSTORE1:
    stp q1,q1,[x3],#32
op_VNEXT:
    add x1,x1,#4
    cmp x1,x0
    b.eq .+8
op_VFIT:
    umov x2,v1.d[1]
    fmov x3,d1
    orr x2,x2,x3
    lsr x2,x2,#32
    cbz x2,.+8
op_VFOLD:
    addp d0,v0.2d
    fmov x2,d0
// The startup string and task buffer are disjoint. Probe only aligned
// blocks within capacity. The first NUL ends the scan before any copy.
op_TARGSCAN:
    ldr x3,[x27]
    cmp x0,x3
    b.hs 8f
    tbnz x2,#63,8f
    adds x3,x1,x2
    b.cs 8f
    add x0,x0,#1
    ldr x3,[x27,x0,lsl #3]
    mov x0,#0
    sub x4,x2,#16
1:  add x5,x3,x0
    tst x5,#15
    b.eq 2f
    ldrb w6,[x5]
    cbz w6,5f
    cmp x0,x2
    b.hs 9f
    add x0,x0,#1
    b 1b
2:  cmp x0,x4
    b.gt 4f
    ldr q0,[x3,x0]
    uminv b1,v0.16b
    umov w6,v1.b[0]
    cbz w6,3f
    add x0,x0,#16
    b 2b
3:  movi v0.16b,#0
4:  ldrb w6,[x3,x0]
    cbz w6,5f
    cmp x0,x2
    b.hs 9f
    add x0,x0,#1
    b 4b
5:  mov x2,#0
    sub x4,x0,#16
6:  cmp x2,x4
    b.gt 7f
    ldr q0,[x3,x2]
    str q0,[x1,x2]
    add x2,x2,#16
    b 6b
7:  cmp x2,x0
    b.hs 0f
    ldrb w6,[x3,x2]
    strb w6,[x1,x2]
    add x2,x2,#1
    b 7b
0:  ret
8:  mov x0,#-22
    ret
9:  mov x0,#-7
    ret
.include "native/task/pool-aarch64.s"
op_SFAULT:
    ldr x16,[x26,#8]
    br x16
op_SREAD:
    ldr x16,[x26,#16]
    blr x16
op_SWRITE:
    ldr x16,[x26,#24]
    blr x16
// The callback uses the existing argument slots on x28. Preserve the
// original index and the worker trampoline return address across BL.
op_TSUM_ARGS:
    ldr x9,[x28,#8]
    stp x9,x30,[sp,#-16]!
op_TSUM_SAVE:
    ldp x9,x30,[sp],#16
    tbnz x0,#63,1f
    ldr x10,[x26]
    add x10,x10,#1024
    add x10,x10,x9,lsl #3
    stlr x0,[x10]
    mov x0,#0
    ret
1:  mov x0,#2
    ret
op_TSUM_MERGE:
    cbnz x0,3f
    ldr x9,[x26]
    add x9,x9,#1024
    mov x10,#16
1:  ldar x11,[x9]
    adds x0,x0,x11
    b.vs 2f
    add x9,x9,#8
    subs x10,x10,#1
    b.ne 1b
    b 3f
2:  mov x0,#-2
3:
.include "native/task/codecs-aarch64.s"
op_END:
