// Operands arrive in x0 and x1. Use scalar baseline FP only.
.macro fp_cmp name,cc
op_F32_\name:
    fmov s0,w0
    fmov s1,w1
    fcmp s0,s1
    cset x0,\cc
op_F64_\name:
    fmov d0,x0
    fmov d1,x1
    fcmp d0,d1
    cset x0,\cc
.endm
// Unordered sets NZCV to 0011. Only NE should be true there.
fp_cmp EQ,eq
fp_cmp NE,ne
fp_cmp LT,mi
fp_cmp GT,gt
fp_cmp LE,ls
fp_cmp GE,ge

.macro fp_result32
    fcmp s0,s0
    fmov w0,s0
    mov w2,#0x7fc00000
    csel w0,w2,w0,vs
.endm
.macro fp_result64
    fcmp d0,d0
    fmov x0,d0
    mov x2,#0x7ff8000000000000
    csel x0,x2,x0,vs
.endm
.macro fp_math name,op
op_F32_\name:
    fmov s0,w0
    fmov s1,w1
    \op s0,s0,s1
    fp_result32
op_F64_\name:
    fmov d0,x0
    fmov d1,x1
    \op d0,d0,d1
    fp_result64
.endm
fp_math ADD,fadd
fp_math SUB,fsub
fp_math MUL,fmul
fp_math DIV,fdiv
.macro fp_unary name,op
op_F32_\name:
    fmov s0,w0
    \op s0,s0
    fp_result32
op_F64_\name:
    fmov d0,x0
    \op d0,d0
    fp_result64
.endm
fp_unary NEG,fneg
fp_unary SQRT,fsqrt
op_F32_RAW:
    fmov s0,w0
    fp_result32
op_F64_RAW:
    fmov d0,x0
    fp_result64

.macro fp_class name,cc
op_F32_\name:
    lsl w0,w0,#1
    mov w2,#0xff000000
    cmp w0,w2
    cset x0,\cc
op_F64_\name:
    lsl x0,x0,#1
    mov x2,#0xffe0000000000000
    cmp x0,x2
    cset x0,\cc
.endm
fp_class FINITE,lo
fp_class NAN,hi
op_F32_SIGNED:
    scvtf s0,x0
    fmov w0,s0
op_F64_SIGNED:
    scvtf d0,x0
    fmov x0,d0
op_F32_UNSIGNED:
    ucvtf s0,x0
    fmov w0,s0
op_F64_UNSIGNED:
    ucvtf d0,x0
    fmov x0,d0
op_F32_RESIZE:
    fmov d0,x0
    fcvt s0,d0
    fp_result32
op_F64_RESIZE:
    fmov s0,w0
    fcvt d0,s0
    fp_result64

// The positive saturation endpoint rounds back to 2^63. Reject
// it separately since INT64_MAX has no exact input encoding.
.macro fp_exact size,fp,gp,temp
op_F\size\()_EXACT:
    fmov \fp,\gp
    fcvtzs x0,\fp
    mov x2,#0x7fffffffffffffff
    cmp x0,x2
    b.eq 1f
    scvtf \temp,x0
    fcmp \fp,\temp
    b.eq .+8
1:
.endm
fp_exact 32,s0,w0,s1
fp_exact 64,d0,x0,d1
op_F32_WIDTH:
    lsr x2,x0,#32
    cbz x2,.+8
op_FP_BEGIN:
    mrs x2,fpcr
    stp x2,x30,[x28,#-16]!
    msr fpcr,xzr
    isb
op_FP_END:
    ldp x2,x30,[x28],#16
    msr fpcr,x2
    isb
    ret
