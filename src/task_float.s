# Strict task floating point. Only scalar encodings travel through
# the ordinary expression stack, local mirrors and task call ABI.
.include "native/task/float-x86_64.s"
.bss
t_has_float: .quad 0
.text
# ESI is a binary32 template index. RAX is the chosen result format
# (or the input format for classification and exact conversion).
t_float_emit:
    mov qword ptr [t_has_float],1
    lea esi,[rsi+rax-F32]
t_float_piece:
    cmp qword ptr [wasm_target],0
    je 5f
    web task_float
    ret
5:
    cmp qword ptr [arm_target],0
    jne arm_emit
    sub esi,arm_F32_EQ
    mov ecx,[fx_table+4+rsi*4]
    mov esi,[fx_table+rsi*4]
    sub ecx,esi
    jmp append_code

# Executable and network entry points both use this wrapper. Keep
# exceptions masked, denormals enabled and rounding at nearest-even.
# The original entry and control register are restored on normal exit.
t_float_entry:
    cmp qword ptr [t_has_float],0
    je 1f
    add qword ptr [stack_budget],16
    cmp qword ptr [stack_budget],1048576
    ja large
    mov rax,[t_main]
    mov rdx,[code_end]
    mov [t_main],rdx
    dual FP_BEGIN,0x68,0x80,0x1f,0,0,0x0f,0xae,0x5c,0x24,4,0x0f,0xae,0x14,0x24
    call t_call
    dual FP_END,0x0f,0xae,0x54,0x24,4,0x48,0x83,0xc4,8,0xc3
1:  ret

# Table order follows the parser's equality through division entries.
# Arithmetic is scalar with explicit rounding at every operator.
t_float_binary:
    cmp dword ptr [r13],37
    je .Lfloat_remainder
    dual SWAP,0x48,0x89,0xc1,0x58
    mov rsi,r13
    sub rsi,offset operators+64
    shr rsi,4
    add esi,arm_F32_EQ
    mov rax,r12
    call t_float_emit
    mov rax,r12
    cmp r14,4
    ja 1f
    mov eax,1
1:  ret
.Lfloat_remainder:
    error "E91 floating remainder is undefined"
.Lfloat_cast:
    error "E92 unsupported floating conversion"

t_float_integer:
    cmp r12,T_I64
    jne .Lfloat_cast
    mov r13,rax
    want 41
    mov rax,r13
    mov esi,arm_F32_EXACT
    call t_float_emit
    call t_reject
    xor eax,eax
    ret

t_float_unary:
    call next
    want 40
    call t_expr
    mov r13,rax
    want 41
    cmp r12,T_F64
    jbe .Lfloat_number
    cmp r12,T_RAW64
    jbe .Lfloat_raw
    lea rax,[r13-F32]
    cmp rax,1
    ja type_error
    cmp r12,T_BITS
    jne 1f
    web task_bits
    mov eax,UWORD
    ret
1:  mov rax,r13
    mov esi,arm_F32_SQRT
    cmp r12,T_SQRT
    je .Lfloat_value
    mov esi,arm_F32_FINITE
    cmp r12,T_FINITE
    je 2f
    mov esi,arm_F32_NAN
2:  call t_float_emit
    mov eax,1
    ret
.Lfloat_raw:
    cmp r13,UWORD
    jne type_error
    lea r13,[r12-T_RAW32+F32]
    cmp r13,F64
    je 1f
    web task_width
    dual F32_WIDTH,0x48,0x89,0xc2,0x48,0xc1,0xea,32,0x0f,0x85
    call t_reject
1:  mov eax,r13d
    mov esi,arm_F32_RAW
    jmp .Lfloat_value
.Lfloat_number:
    lea rax,[r12-T_F32+F32]
    cmp rax,r13
    je .Lfloat_done
    mov esi,arm_F32_SIGNED
    test r13,r13
    jz 1f
    mov esi,arm_F32_UNSIGNED
    cmp r13,UWORD
    je 1f
    mov esi,arm_F32_RESIZE
    sub r13,F32
    cmp r13,1
    ja .Lfloat_cast
1:  mov r13,rax
.Lfloat_value:
    call t_float_emit
    mov rax,r13
.Lfloat_done:
    ret

# Task decimal constants: digits.digits followed by f32 or f64.
# Both integer operands must be exactly representable. One division in
# the requested format then gives a single nearest-even rounding.
t_decimal:
    mov rsi,[lexeme]
    xor eax,eax
    mov rdx,9007199254740992
1:  movzx ecx,byte ptr [rsi]
    test ecx,ecx
    jz 2f
    imul rax,rax,10
    lea rax,[rax+rcx-48]
    cmp rax,rdx
    ja .Ldecimal_range
    inc rsi
    jmp 1b
2:  mov rsi,[cursor]
    inc rsi
    mov edi,1
3:  movzx ecx,byte ptr [rsi]
    sub ecx,48
    cmp ecx,9
    ja 4f
    imul rax,rax,10
    add rax,rcx
    cmp rax,rdx
    ja .Ldecimal_range
    imul rdi,rdi,10
    cmp rdi,rdx
    ja .Ldecimal_range
    inc rsi
    jmp 3b
4:  cmp rdi,1
    je .Ldecimal_bad
    cmp byte ptr [rsi],102
    jne .Ldecimal_bad
    cmp word ptr [rsi+1],0x3233
    je 5f
    cmp word ptr [rsi+1],0x3436
    jne .Ldecimal_bad
    cvtsi2sd xmm0,rax
    cvtsi2sd xmm1,rdi
    divsd xmm0,xmm1
    movq rax,xmm0
    mov r13d,F64
    jmp 6f
5:  cmp rax,16777216
    ja .Ldecimal_range
    cmp rdi,16777216
    ja .Ldecimal_range
    cvtsi2ss xmm0,rax
    cvtsi2ss xmm1,rdi
    divss xmm0,xmm1
    movd eax,xmm0
    mov r13d,F32
6:  add rsi,3
    movzx edx,byte ptr [rsi]
    cmp dl,95
    je .Ldecimal_bad
    lea ecx,[rdx-48]
    cmp ecx,9
    jbe .Ldecimal_bad
    or dl,32
    sub dl,97
    cmp dl,25
    jbe .Ldecimal_bad
    mov [cursor],rsi
    mov qword ptr [t_has_float],1
    call literal
    call next
    mov eax,r13d
    ret
.Ldecimal_bad:
    error "E02 expected fractional digits and f32 or f64"
.Ldecimal_range:
    error "E13 decimal numerator or scale exceeds exact precision"
