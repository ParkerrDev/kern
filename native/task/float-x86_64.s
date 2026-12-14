# SSE2 scalar fragments. Every result is an integer word containing
# the encoding. A NaN has a single representation, including after negation.
.section .rodata
.balign 4
fx_table:
.irp op,EQ,NE,LT,GT,LE,GE,ADD,SUB,MUL,DIV,NEG,SQRT,RAW,FINITE,NAN,SIGNED,UNSIGNED,RESIZE,EXACT
    .long fx32_\op,fx64_\op
.endr
.long fx_end

.macro fx_read size
.if \size == 32
    movd xmm0,eax
.else
    movq xmm0,rax
.endif
.endm
.macro fx_pair size
    fx_read \size
.if \size == 32
    movd xmm1,ecx
.else
    movq xmm1,rcx
.endif
.endm
.macro fx_result size
.if \size == 32
    ucomiss xmm0,xmm0
    movd eax,xmm0
    mov edx,0x7fc00000
    cmovp eax,edx
.else
    ucomisd xmm0,xmm0
    movq rax,xmm0
    movabs rdx,0x7ff8000000000000
    cmovp rax,rdx
.endif
.endm
.macro fx_cmp name, pred, a=xmm0, b=xmm1
fx32_\name:
    fx_pair 32
    cmpss \a,\b,\pred
    movd eax,\a
    and eax,1
fx64_\name:
    fx_pair 64
    cmpsd \a,\b,\pred
    movd eax,\a
    and eax,1
.endm
fx_cmp EQ,0
fx_cmp NE,4
fx_cmp LT,1
fx_cmp GT,1,xmm1,xmm0
fx_cmp LE,2
fx_cmp GE,2,xmm1,xmm0

.macro fx_math name, instruction
fx32_\name:
    fx_pair 32
    \instruction\()ss xmm0,xmm1
    fx_result 32
fx64_\name:
    fx_pair 64
    \instruction\()sd xmm0,xmm1
    fx_result 64
.endm
fx_math ADD,add
fx_math SUB,sub
fx_math MUL,mul
fx_math DIV,div
fx32_NEG:
    btc eax,31
    fx_read 32
    fx_result 32
fx64_NEG:
    btc rax,63
    fx_read 64
    fx_result 64
fx32_SQRT:
    fx_read 32
    sqrtss xmm0,xmm0
    fx_result 32
fx64_SQRT:
    fx_read 64
    sqrtsd xmm0,xmm0
    fx_result 64
fx32_RAW:
    fx_read 32
    fx_result 32
fx64_RAW:
    fx_read 64
    fx_result 64

.macro fx_class name, cc
fx32_\name:
    add eax,eax
    cmp eax,0xff000000
    set\cc al
    movzx eax,al
fx64_\name:
    add rax,rax
    movabs rdx,0xffe0000000000000
    cmp rax,rdx
    set\cc al
    movzx eax,al
.endm
fx_class FINITE,b
fx_class NAN,a
fx32_SIGNED:
    cvtsi2ss xmm0,rax
    movd eax,xmm0
fx64_SIGNED:
    cvtsi2sd xmm0,rax
    movq rax,xmm0

# For high unsigned inputs keep a sticky low bit before the single
# rounded conversion. Scaling back by two is exact in both formats.
.macro fx_unsigned suffix
    test rax,rax
    jns 1f
    mov ecx,eax
    and ecx,1
    shr rax,1
    or rax,rcx
    cvtsi2\suffix xmm0,rax
    add\suffix xmm0,xmm0
    jmp 2f
1:  cvtsi2\suffix xmm0,rax
2:
.endm
fx32_UNSIGNED:
    fx_unsigned ss
    movd eax,xmm0
fx64_UNSIGNED:
    fx_unsigned sd
    movq rax,xmm0
fx32_RESIZE:
    fx_read 64
    cvtsd2ss xmm0,xmm0
    fx_result 32
fx64_RESIZE:
    fx_read 32
    cvtss2sd xmm0,xmm0
    fx_result 64

# Exact cast only. A failed CVTT produces INT64_MIN, which passes
# the ordered round trip only for the valid endpoint itself.
fx32_EXACT:
    fx_read 32
    cvttss2si rax,xmm0
    cvtsi2ss xmm1,rax
    cmpneqss xmm0,xmm1
    movd edx,xmm0
    test edx,edx
    .byte 0x0f,0x85
fx64_EXACT:
    fx_read 64
    cvttsd2si rax,xmm0
    cvtsi2sd xmm1,rax
    cmpneqsd xmm0,xmm1
    movd edx,xmm0
    test edx,edx
    .byte 0x0f,0x85
fx_end:
.text
