# Task-only unsigned arithmetic. UWORD is a scalar distinct from the
# signed, Boolean and enum sorts. No unsigned value reaches the solver.
.text
t_annotation:
    xor eax,eax
    cmp qword ptr [tok],58
    jne 3f
    call next
    cmp qword ptr [tok],T_I64
    je 1f
    mov rax,[tok]
    sub rax,T_F32
    cmp rax,1
    ja 2f
    add rax,F32
    push rax
    call next
    pop rax
    ret
2:
    cmp qword ptr [tok],T_U64
    jne .Lword_type
    call next
    mov eax,UWORD
    ret
1:  call next
    xor eax,eax
3:  ret
.Lword_type:
    error "E89 expected i64, u64, f32 or f64 in task signature"

# Preserve the existing diagnostic for signed-only contexts.
t_expect_sort:
    cmp rax,[rbx+T_SORT]
    je 1f
    cmp qword ptr [rbx+T_SORT],0
    je need_int
    jmp type_error
1:  ret

# The lexer has consumed a nonempty string of digits and a final u.
t_word_literal:
    mov rsi,[lexeme]
    xor eax,eax
    mov ecx,10
1:  movzx edi,byte ptr [rsi]
    cmp dil,117
    je 2f
    sub edi,48
    mul rcx
    jc .Lword_range
    add rax,rdi
    jc .Lword_range
    inc rsi
    jmp 1b
2:  call literal
.ifndef HEAD_TEST
    xor edx,edx
    call t_power_shape
    push r8
.endif
    call next
.ifndef HEAD_TEST
    pop r8
.endif
    mov eax,UWORD
    ret
.Lword_range:
    error "E90 literal outside u64"

# A value-preserving conversion in either direction is valid precisely
# when the high bit is clear. An identity conversion is already exact.
t_convert:
    call next
    want 40
    call t_expr
    cmp rax,F32
    je t_float_integer
    cmp rax,F64
    je t_float_integer
    cmp rax,UWORD
    je 1f
    test rax,rax
    jne type_error
1:  mov r13,rax
.ifndef HEAD_TEST
    # R15 starts at zero. Only a single checked u64-to-i64 conversion
    # of a direct word read yields shape 12. Do not combine casts.
    cmp r12,T_I64
    jne 4f
    cmp r13,UWORD
    jne 4f
    cmp r8b,11
    jne 4f
    lea r15,[r8+1]
4:
.endif
    want 41
    xor eax,eax
    cmp r12,T_I64
    je 2f
    mov eax,UWORD
2:  cmp rax,r13
    je 3f
    push rax
    web task_positive
    dual TOK,0x48,0x85,0xc0,0x0f,0x88
    call t_reject
    pop rax
3:  ret

# The caller has checked that both operands have type u64. On entry
# the left operand is on the expression stack. Return the new sort.
t_word_binary:
    dual SWAP,0x48,0x89,0xc1,0x58
    cmp r14,4
    jbe .Lword_compare
    cmp dword ptr [r13],43
    jne 1f
    dual UADD,0x48,0x01,0xc8,0x0f,0x82
    jmp .Lword_check
1:  cmp dword ptr [r13],45
    jne 2f
    dual USUB,0x48,0x29,0xc8,0x0f,0x82
    jmp .Lword_check
2:  cmp dword ptr [r13],42
    jne 3f
    dual UMUL,0x48,0xf7,0xe1,0x0f,0x82
.Lword_check:
    call t_reject
    jmp .Lword_done
3:  dual TDIVNZ,0x48,0x85,0xc9,0x0f,0x84
    call t_reject
    cmp dword ptr [r13],47
    jne 4f
    dual UQUOT,0x31,0xd2,0x48,0xf7,0xf1
    jmp .Lword_done
4:  dual UREM,0x31,0xd2,0x48,0xf7,0xf1,0x48,0x89,0xd0
.Lword_done:
    mov eax,UWORD
    ret

# The comparison order is the same as in the parser operator table.
.section .rodata
word_conditions: .byte 0x94,0x95,0x92,0x97,0x96,0x93
.text
.Lword_compare:
    mov rsi,r13
    sub rsi,offset operators+64
    shr rsi,5
    cmp qword ptr [arm_target],0
    jne 1f
    movzx eax,byte ptr [word_conditions+rsi]
    emit 0x48,0x39,0xc8,0x0f,0,0xc0,0x0f,0xb6,0xc0
    mov [rdi-5],al
    jmp 2f
1:  add esi,arm_UEQ
    call arm_emit
2:  mov eax,1
    ret

# Bit operations are defined on u64 words. Signed bit(x,y) retains
# the old mask semantics. A shift count always has type i64.
t_word_op:
    call next
    want 40
    mov r15,[code_end]
    mov rbp,r15
    call t_expr
    mov rbx,r8                       # whole first operand for Wasm
    mov r13,rax
    cmp rax,UWORD
    je 1f
    test rax,rax
    jnz need_int
    cmp r12,T_BOR
    jae type_error
1:  cmp r12,T_BNOT
    jne 2f
    want 41
    dual UCOM,0x48,0xf7,0xd0
    web task_complement
    xor r8d,r8d
    jmp .Lword_return
2:
.ifdef TASK_SHIFT
    cmp r12,T_SHL
    jne 1f
    cmp qword ptr [t_opt],0
    je 1f
    call t_shift_power
    test eax,eax
    jnz .Lword_return
1:
.endif
    call t_defer_word
    mov r14,[code_end]
    test r15,r15
    jnz 8f
    call push_result
8:  want 44
    call t_expr
    cmp r12,T_SHL
    jb 3f
    cmp r12,T_USHR
    ja 3f
    test rax,rax
    jnz need_int
    jmp 4f
3:  cmp rax,r13
    jne type_error
4:  cmp qword ptr [wasm_target],0
    je 8f
    push r8
    want 41
    pop r8
    web task_word
    jmp w_task_word_shape
8:  want 41
    test r15,r15
    jnz t_finish_deferred
    cmp qword ptr [t_opt],0
    je 1f
    call t_opt_word_literal
    cmp eax,T_FITS32
    je .Lword_narrow
    test eax,eax
    jnz .Lword_return
    cmp qword ptr [arm_target],0
    je 1f
    call t_opt_word
    test eax,eax
    jnz .Lword_return
1:  call t_word_direct
    test eax,eax
    jnz .Lword_return
    dual SWAP,0x48,0x89,0xc1,0x58
    cmp r12,T_BIT
    jne 5f
    dual TAND,0x48,0x21,0xc8
    jmp .Lword_return
5:  cmp r12,T_BOR
    jb .Lword_shift
    je .Lword_or
    cmp r12,T_BXOR
    jne 6f
    dual UXOR,0x48,0x31,0xc8
    jmp .Lword_return
6:  cmp r12,T_WRAP_ADD
    jne 7f
    dual ADD,0x48,0x01,0xc8
    jmp .Lword_return
7:  cmp r12,T_WRAP_SUB
    jne 8f
    dual SUB,0x48,0x29,0xc8
    jmp .Lword_return
8:  cmp r12,T_WRAP_MUL
    jne task_syntax
    dual MUL,0x48,0x0f,0xaf,0xc1
    jmp .Lword_return
.Lword_or:
    dual UOR,0x48,0x09,0xc8
    jmp .Lword_return
.Lword_narrow:
    mov r8d,T_FITS32
    mov rax,r13
    ret
.Lword_return:
    xor r8d,r8d
    mov rax,r13
    ret
.Lword_shift:
    dual TSHIFTCOUNT,0x48,0x83,0xf9,64,0x0f,0x83
    call t_reject
    cmp r12,T_SHL
    jne 2f
.ifdef TASK_SHIFT
    cmp qword ptr [t_mirrors],0
    jne t_shift_promoted
.endif
    call t_clobber
    cmp r13,UWORD
    je 1f
    dual TSHL,0x48,0x89,0xc2,0x48,0xd3,0xe0,0x48,0x89,0xc6,0x48,0xd3,0xfe,0x48,0x39,0xd6,0x0f,0x85
    jmp 3f
1:  dual USHL,0x48,0x89,0xc2,0x48,0xd3,0xe0,0x48,0x89,0xc6,0x48,0xd3,0xee,0x48,0x39,0xd6,0x0f,0x85
3:  call t_reject
    jmp .Lword_return
2:  cmp r13,UWORD
    je 4f
    cmp r12,T_USHR
    je 4f
    dual TSHR,0x48,0xd3,0xf8
    jmp .Lword_return
4:  dual TUSHR,0x48,0xd3,0xe8
    jmp .Lword_return

# Produce a decimal slice of at most 20 bytes, then use the existing
# checked write adapter. Both entry paths reserve aligned scratch space.
t_word_output:
    cmp qword ptr [arm_target],0
    jne 1f
    mov esi,offset tx_unsigned
    mov ecx,tx_unsigned_end-tx_unsigned
    call append_code
    jmp 2f
1:  arm UPRINT
2:  mov rax,[t_io]
    mov edx,[rax+16]
    add rax,rdx
    call t_call
    dual UPOP,0x48,0x83,0xc4,32
    ret

# Little-endian, potentially unaligned accesses. The number of valid
# starting offsets is max(capacity-(width-1),0). One unsigned test
# catches negative and oversized offsets before forming an address.
# The four-byte forms use i64, as do map32 keys and byte elements.
t_buffer_word:
    save
    call next
    want 40
    call t_lookup
    mov rbx,rax
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne task_buffer
    cmp r12,T_LOAD32
    je .Lword_read
    cmp r12,T_LOAD64
    jne 1f
.Lword_read:
    call t_access_read
    jmp 2f
1:  call t_access_write
2:
    want 44
    mov r14,[code_end]
    call t_int
    mov r13,[rbx+F_COUNT]
    cmp r12,T_LOAD32
    jb .Lword_eight
    sub r13,3
    jmp .Lword_room
.Lword_eight:
    sub r13,7
.Lword_room:
    ja 1f
    xor r13d,r13d
1:  cmp r12,T_LOAD32
    je .Lword_load
    cmp r12,T_LOAD64
    jne .Lword_store
.Lword_load:
    want 41
    cmp qword ptr [wasm_target],0
    je 5f
    web task_word_load
    jmp .Lword_access_done
5:
    cmp qword ptr [arm_target],0
    jne 2f
    cmp qword ptr [t_opt],0
    je 3f
    mov rbp,r14
    mov r15,[code_end]
    call .Lword_offset_sum
    jne 3f
    sub qword ptr [code_end],6     # remove the checked add branch
3:  mov rax,r13
    emit 0x48,0x3d
    call imm32
    emit 0x0f,0x83
    call t_reject
    cmp r12,T_LOAD32
    jne 1f
    emit 0x41,0x8b,0x84,0x07   # mov eax,[r15+rax+disp32]
    jmp .Lword_offset
1:  emit 0x49,0x8b,0x84,0x07
    jmp .Lword_offset
2:  call t_word_address
    arm TREAD
    call t_reject
    mov eax,0xf8606840           # ldr x0,[x2,x0]
    cmp r12,T_LOAD32
    jne 1f
    mov eax,0xb8606840           # ldr w0,[x2,x0]
1:
    call imm32
    jmp .Lword_access_done
.Lword_store:
    mov rbp,r14                     # start of the complete offset
    mov r15,[code_end]            # end of the complete byte offset
    call push_result
    want 44
    call t_expr
    mov r14,r8                    # complete RHS shape
    cmp r12,T_STORE32
    je .Lword_check32
    cmp rax,UWORD
    jne type_error
    jmp .Lword_checked
.Lword_check32:
    test rax,rax
    jnz type_error
    cmp qword ptr [t_opt],0
    je 3f
    cmp r14,T_FITS32
    je .Lword_checked
3:  # A narrow store must preserve its entire input, including the sign.
    cmp qword ptr [arm_target],0
    jne 1f
    emit 0x89,0xc2,0x48,0x39,0xd0,0x0f,0x85  # mov edx,eax / cmp rax,rdx / jne
    jmp 2f
1:  mov eax,0xeb20401f           # cmp x0,w0,uxtw
    call imm32
    mov eax,0x54000040           # b.eq .+8
    call imm32
2:  call t_reject
.Lword_checked:
    want 41
    cmp qword ptr [wasm_target],0
    je 6f
    web task_word_store
    jmp .Lword_access_done
6:
    # Capture the complete offset and load a masked frame word straight
    # into EAX. The original POP and zero extension are redundant.
    cmp r12,T_STORE32
    jne 4f
    cmp r14,T_FITS32
    jne 4f
    cmp qword ptr [arm_target],0
    jne 4f
    lea rax,[r15+10]
    cmp rax,[code_end]
    jne 4f
    cmp dword ptr [r15],0x858b4850
    jne 4f
    cmp word ptr [r15+8],0xc089
    jne 4f
    # Only a masked frame read remains. It has no side effects and
    # cannot trap. A positive overflow fails the unsigned bounds check.
    call .Lword_offset_sum
    jne .Lword_copy_offset
    mov eax,[r15+4]
    mov byte ptr [rbp+2],0x8d       # mov rcx,[rbp+disp32]
    mov byte ptr [rbp+9],0xc1       # add rcx,imm8
    mov word ptr [rbp+11],0x858b    # mov eax,[rbp+disp32]
    mov [rbp+13],eax
    mov [code_end],r15
    jmp 5f
.Lword_copy_offset:
    mov eax,[r15+4]
    mov [r15+5],eax
    mov dword ptr [r15],0x8bc18948
    mov byte ptr [r15+4],0x85
    dec qword ptr [code_end]
    jmp 5f
4:  dual TPOP1,0x59
    cmp qword ptr [arm_target],0
    jne 3f
5:  mov rax,r13
    emit 0x48,0x81,0xf9
    call imm32
    emit 0x0f,0x83
    call t_reject
    cmp r12,T_STORE32
    jne 1f
    emit 0x41,0x89,0x84,0x0f   # mov [r15+rcx+disp32],eax
    jmp .Lword_offset
1:  emit 0x49,0x89,0x84,0x0f
.Lword_offset:
    mov rax,[rbx+F_CODE]
    call imm32
    jmp .Lword_access_done
3:  call t_word_address
    arm TWRITE
    call t_reject
    mov eax,0xf8216840           # str x0,[x2,x1]
    cmp r12,T_STORE32
    jne 1f
    mov eax,0xb8216840           # str w0,[x2,x1]
1:
    call imm32
.Lword_access_done:
    mov eax,UWORD
    cmp r12,T_LOAD32
    jb 1f
    xor eax,eax
1:
    done
# ZF identifies an entire frame read plus a nonnegative signed byte
# with a checked add. Both reads and pure narrow stores use this form.
.Lword_offset_sum:
    lea rax,[rbp+17]
    cmp rax,r15
    jne 1f
    cmp word ptr [rbp],0x8b48
    jne 1f
    cmp byte ptr [rbp+2],0x85
    jne 1f
    mov eax,[rbp+7]
    and eax,0x80ffffff
    cmp eax,0xc08348
    jne 1f
    cmp word ptr [rbp+11],0x800f
    jne 1f
    movsxd rax,dword ptr [rbp+13]
    add rax,r15
    cmp rax,[t_error]
1:  ret

t_word_address:
    call t_address
    mov rax,r13
    mov ecx,0xd2800003
    jmp arm_immediate

# Recognize the complete saved-left and literal-right sequence after
# type checking. The left operand still runs exactly once. Keep dynamic
# and invalid counts on the checked path, and retain the stack budget.
# Return zero on fallback, T_FITS32 for a narrow result, one otherwise.
t_opt_word_literal:
    mov rdx,[code_end]
    sub rdx,r14
    cmp r12,T_BIT
    je .Lliteral_low
    cmp r12,T_SHR
    je 1f
    cmp r12,T_USHR
    jne .Lword_slow
1:  cmp rdx,8
    jne .Lword_slow
    cmp qword ptr [arm_target],0
    jne .Lliteral_arm
    cmp dword ptr [r14],0xc0c74850     # push rax and mov rax,imm32
    jne .Lword_slow
    mov eax,[r14+4]
    cmp eax,64
    jae .Lword_slow
    shl eax,24
    or eax,0xe8c148                   # shr rax,imm8
    cmp r13,UWORD
    je .Lliteral_write
    cmp r12,T_USHR
    je .Lliteral_write
    add eax,0x100000                  # sar rax,imm8
    jmp .Lliteral_write
.Lliteral_arm:
    cmp dword ptr [r14],0xf81f8f80
    jne .Lword_slow
    mov eax,[r14+4]
    mov edx,eax
    and edx,0xfffff81f
    cmp edx,0xd2800000                # movz x0,#0..63
    jne .Lword_slow
    and eax,0x7e0
    shl eax,11
    or eax,0xd340fc00                 # lsr x0,x0,#n
    cmp r13,UWORD
    je .Lliteral_write
    cmp r12,T_USHR
    je .Lliteral_write
    and eax,0xbfffffff                # asr x0,x0,#n
.Lliteral_write:
    mov [r14],eax
    lea rax,[r14+4]
    mov [code_end],rax
    jmp .Lword_fast
.Lliteral_low:
    cmp qword ptr [arm_target],0
    jne 1f
    # A sign-extended immediate AND has the same mask for signed words.
    cmp rdx,8
    jne 2f
    test r13,r13
    jnz .Lword_slow
    cmp dword ptr [r14],0xc0c74850
    jne .Lword_slow
    # An EAX write clears the high half. This is valid exactly when
    # the old sign-extended immediate leaves no high bits set.
.Lliteral_mask:
    mov eax,[r14+4]
    test eax,eax
    js .Lword_mask_signed
    jz .Lword_mask_zero
    cmp eax,127
    jbe .Lword_mask_byte
    cmp eax,255
    je .Lword_mask_low8
    cmp eax,65535
    je .Lword_mask_low16
    mov byte ptr [r14],0x25           # and eax,imm32
    mov [r14+1],eax
    lea rax,[r14+5]
    jmp .Lword_mask_end
.Lword_mask_signed:
    cmp eax,-128
    jl .Lword_mask_wide
    shl eax,24
    or eax,0xe08348                   # and rax,imm8
    jmp .Lliteral_write
.Lword_mask_wide:
    mov word ptr [r14],0x2548         # and rax,imm32
    mov [r14+2],eax
    lea rax,[r14+6]
    mov [code_end],rax
    jmp .Lword_fast
.Lword_mask_zero:
    mov word ptr [r14],0xc031         # xor eax,eax
    lea rax,[r14+2]
    jmp .Lword_mask_end
.Lword_mask_byte:
    shl eax,16
    or eax,0xe083                     # and eax,imm8
    jmp .Lword_mask_three
.Lword_mask_low8:
    mov eax,0xc0b60f                  # movzx eax,al
    jmp .Lword_mask_three
.Lword_mask_low16:
    mov eax,0xc0b70f                  # movzx eax,ax
.Lword_mask_three:
    mov [r14],eax
    lea rax,[r14+3]
.Lword_mask_end:
    # Only masks with a zero high half can certify a narrow result.
    mov [code_end],rax
    mov eax,T_FITS32
    ret
2:  cmp rdx,11
    jne .Lword_slow
    cmp dword ptr [r14],0xffb84850
    jne .Lword_slow
    mov eax,0xffffffff
    cmp [r14+3],rax
    jne .Lword_slow
    mov word ptr [r14],0xc089         # mov eax,eax
    lea rax,[r14+2]
    jmp .Lword_mask_end
1:  cmp rdx,12
    jne .Lword_slow
    cmp dword ptr [r14],0xf81f8f80
    jne .Lword_slow
    cmp dword ptr [r14+4],0xd29fffe0
    jne .Lword_slow
    cmp dword ptr [r14+8],0xf2bfffe0
    jne .Lword_slow
    mov dword ptr [r14],0x2a0003e0    # mov w0,w0
    lea rax,[r14+4]
    jmp .Lword_mask_end

# A single right operand can be read directly by x86 word instructions.
# Require the entire push and load. No search for partial opcode suffixes.
# The conservative stack accounting is unchanged.
.section .rodata
word_reg_op: .byte 0x09,0x31,0,0x01,0x29
.text
t_word_direct:
    cmp r13,UWORD
    je 1f
    # The bitwise AND of two i64 values uses the same register and
    # memory forms as u64. Signed shifts still need arithmetic semantics.
    cmp r12,T_BIT
    jne .Lword_slow
    cmp qword ptr [t_opt],0
    je .Lword_slow
1:
    cmp qword ptr [arm_target],0
    jne .Lword_slow
    cmp r12,T_SHR
    je .Lword_right
    cmp r12,T_USHR
    je .Lword_right
    mov edx,0x21
    cmp r12,T_BIT
    je 1f
    lea rax,[r12-T_BOR]
    cmp rax,T_WRAP_SUB-T_BOR
    ja .Lword_slow
    movzx edx,byte ptr [word_reg_op+rax]
    test edx,edx
    jz .Lword_slow
1:  lea rax,[r14+4]
    cmp rax,[code_end]
    je .Lword_reg
    add rax,4
    cmp rax,[code_end]
.ifndef MIRROR_FRAME
    jne .Lword_indexed
.else
    jne .Lword_slow
.endif
    cmp dword ptr [r14],0x858b4850
    je .Lword_frame
    cmp dword ptr [r14],0xc0c74850
    jne .Lword_slow
.ifndef LEAF_ONLY
    cmp r12,T_BIT
    jne 2f
    cmp dword ptr [r14+4],1
    jne 2f
    call t_bit_test
    test eax,eax
    jnz .Lword_fast
    mov edx,0x21
2:
.endif
    cmp r12,T_BIT
    jne 3f
    cmp qword ptr [t_opt],0
    jne .Lliteral_mask
3:  # The immediate forms sign-extend the exact same 32 bits as MOV.
    add dl,4
    mov byte ptr [r14],0x48
    mov [r14+1],dl
    mov eax,[r14+4]
    mov [r14+2],eax
    sub qword ptr [code_end],2
    jmp .Lword_fast
.ifndef MIRROR_FRAME
.Lword_indexed:
    # Fuse a push and one indexed word read with the register operation.
    # The index is a live register, never the accumulator. This exact
    # load occurs only after a dominating capacity check.
    inc rax
    cmp rax,[code_end]
    jne .Lword_slow
    cmp qword ptr [t_mirrors],0
    je .Lword_slow
    mov eax,[r14]
    and eax,0xfffffdff
    cmp eax,0x848b4950
    jne .Lword_slow
    mov al,[r14+4]
    and al,0xc7
    cmp al,0xc7
    jne .Lword_slow
    push rdx
    mov al,[r14+4]
    mov dl,[r14+1]
    call t_index_source
    pop rdx
    jc .Lword_slow
    add dl,2
    mov [r14+2],dl
    jmp .Lword_drop_push
.endif
.Lword_frame:
    add dl,2
    mov [r14+2],dl
    jmp .Lword_drop_push
.Lword_reg:
    cmp qword ptr [t_mirrors],0
    je .Lword_slow
    cmp byte ptr [r14],0x50
    jne .Lword_slow
    mov eax,[r14]
    shr eax,8
    xor ecx,ecx
1:  lea esi,[rcx+rcx*2]
    mov edi,[mirror_read+rsi]
    and edi,0xffffff
    cmp edi,eax
    je 2f
    inc ecx
    cmp ecx,(mirror_write-mirror_read)/3
    jb 1b
    jmp .Lword_slow
2:
.ifdef TASK_SHIFT
    cmp r12,T_SHR
    je .Lword_count
    cmp r12,T_USHR
    je .Lword_count
.endif
    mov [r14+2],dl
.Lword_drop_push:
    mov rcx,[code_end]
    sub rcx,r14
    dec rcx
    mov rdi,r14
    lea rsi,[rdi+1]
    rep movsb
    mov [code_end],rdi
.Lword_fast:
    mov eax,1
    ret
.Lword_slow:
    xor eax,eax
    ret

# An expression cannot change the caller's locals. Direct calls restore
# promoted locals. Defer a single register or frame read across the other
# operand of a commutative word operation. No guard, global read,
# indexed access or branch may move. R15 holds the final instruction.
t_defer_word:
.ifdef BASE_LOOPS
    jmp .Lno_defer
.endif
    cmp r13,UWORD
    jne .Lno_defer
    cmp qword ptr [arm_target],0
    jne .Lno_defer
    cmp qword ptr [t_mirrors],0
    je .Lno_defer
    mov edx,0x21
    cmp r12,T_BIT
    je 1f
    lea rax,[r12-T_BOR]
    cmp rax,T_WRAP_ADD-T_BOR
    ja .Lno_defer
    movzx edx,byte ptr [word_reg_op+rax]
    test edx,edx
    jz .Lno_defer
1:  mov rcx,[code_end]
    sub rcx,r15
    cmp rcx,7
    jne 2f
    cmp word ptr [r15],0x8b48
    jne .Lno_defer
    cmp byte ptr [r15+2],0x85
    jne .Lno_defer
    mov eax,[r15+3]
    shl rax,24
    or rax,0x850048
    add dl,2
    jmp 4f
2:  cmp rcx,3
    jne .Lno_defer
    mov eax,[r15-1]
    shr eax,8
    mov esi,offset mirror_read
3:  mov ecx,[rsi]
    and ecx,0xffffff
    cmp eax,ecx
    je 4f
    add esi,3
    cmp esi,offset mirror_write
    jb 3b
.Lno_defer:
    xor r15d,r15d
    ret
4:  mov [code_end],r15
    mov ah,dl
    mov r15,rax
    ret
t_finish_deferred:
    push r15
    mov rsi,rsp
    mov ecx,3
    cmp byte ptr [rsi+2],0x85
    jne 1f
    mov ecx,7
1:  call append_code
    pop r15
    jmp .Lword_return
.ifdef TASK_SHIFT
# The complete count is a promoted local. Redirect its MOV to RCX,
# leaving RAX and the source stack budget intact. The successful
# unsigned check establishes the same bound as indexing 64 elements.
.Lword_count:
    or eax,0x10000
    mov [r14],eax
    sub qword ptr [code_end],1
    mov rax,[t_bounds+rcx*8]
    dec rax
    cmp rax,64
    jb .Lword_shr
    mov qword ptr [t_bounds+rcx*8],64
    jmp .Lword_check_count
.endif
.Lword_right:
.ifdef TASK_SHIFT
    lea rax,[r14+4]
    cmp rax,[code_end]
    jne 1f
    cmp qword ptr [t_opt],0
    jne .Lword_reg
1:
.endif
    lea rax,[r14+8]
    cmp rax,[code_end]
    jne .Lword_slow
    cmp dword ptr [r14],0xc0c74850
    jne 1f
    mov eax,[r14+4]
    cmp eax,64
    jae .Lword_slow
    shl eax,24
    or eax,0xe8c148                # shr rax,imm8
    mov [r14],eax
    sub qword ptr [code_end],4
    jmp .Lword_fast
1:  cmp dword ptr [r14],0x858b4850
    jne .Lword_slow
    mov byte ptr [r14+3],0x8d      # mov rcx,[rbp+disp32]
    call .Lword_drop_push
.ifndef LEAF_ONLY
    # Only the 32 immutable incoming arguments have positive offsets.
    # The first check dominates later shifts until a control-flow join.
    mov eax,[r14+3]
    sub eax,16
    cmp eax,31*8
    ja 1f
    shr eax,3
    bts [t_shift_counts],rax
    jc 2f
1:
.endif
.Lword_check_count:
    emit 0x48,0x83,0xf9,64,0x0f,0x83
    call t_reject
.Lword_shr:
2:  emit 0x48,0xd3,0xe8
    jmp .Lword_fast

.ifndef LEAF_ONLY
# bit(shr(register,count),1u) selects one bit. Match the entire left
# operand, including the optional check and its precise failure target.
# Retain the count load and guard in place. BT sets CF, SETC consumes it.
t_bit_test:
    mov rcx,r14
    sub rcx,rbp
    cmp rcx,13
    je 1f
    cmp rcx,23
    jne .Lword_slow
    cmp dword ptr [rbp+10],0x40f98348
    jne .Lword_slow
    cmp word ptr [rbp+14],0x830f
    jne .Lword_slow
    movsxd rax,dword ptr [rbp+16]
    lea rax,[rbp+rax+20]
    cmp rax,[t_error]
    jne .Lword_slow
1:  mov eax,[rbp+3]
    and eax,0xffffff
    cmp eax,0x8d8b48
    jne .Lword_slow
    mov eax,[r14-4]
    shr eax,8
    cmp eax,0xe8d348
    jne .Lword_slow
    mov eax,[rbp]
    and eax,0xffffff
    mov esi,offset mirror_read
2:  mov edx,[rsi]
    and edx,0xffffff
    cmp eax,edx
    je 3f
    add esi,3
    cmp esi,offset mirror_write
    jb 2b
    jmp .Lword_slow
3:  mov word ptr [rbp],0x3148
    mov byte ptr [rbp+2],0xc0      # xor rax,rax
    movzx eax,byte ptr [rsi+2]
    shr eax,3
    and eax,7
    or eax,0xc8
    shl eax,24
    or eax,0xa30f48
    test byte ptr [rsi],4
    jz 4f
    inc eax
4:  lea rdi,[r14-3]
    mov [code_end],rdi
    call imm32
    emit 0x0f,0x92,0xc0
    jmp .Lword_fast
.endif

# R15 starts the entire argument list, R12 holds the checked arity.
# A frame base followed by adjacent +4 byte offsets needs one unsigned
# range check. Require exactly the ordinary load32 lowering for every
# argument, including the same buffer, frame slot and failure target.
# There is no intervening call, store, user branch or observable effect.
t_word_arguments:
    cmp r12,2
    jb .Largs_keep
    cmp r12,32                     # last displacement must fit imm8
    ja .Largs_keep
    cmp qword ptr [t_opt],0
    je .Largs_keep
    mov rax,[arm_target]
    or rax,[wasm_target]
    jnz .Largs_keep
    mov rcx,r12
    shl ecx,5                      # 28 bytes, then 32 per additional word
    lea rax,[r15+rcx-4]
    cmp rax,[code_end]
    jne .Largs_keep
    cmp word ptr [r15],0x8b48
    jne .Largs_keep
    cmp byte ptr [r15+2],0x85
    jne .Largs_keep
    mov r8d,[r15+9]                # exclusive limit for one load
    lea r9,[r12*4-4]
    cmp r8d,r9d
    jbe .Largs_keep
    mov r10d,[r15+23]              # buffer displacement
    mov eax,r10d
    add eax,r9d
    jo .Largs_keep
    lea rsi,[r15+7]
    xor ecx,ecx
    jmp 2f
1:  mov rax,[rsi]
    xor rax,[r15]
    shl rax,8                      # compare all seven frame-read bytes
    jnz .Largs_keep
    mov eax,[rsi+7]
    and eax,0xffffff
    cmp eax,0xc08348               # add rax,imm8
    jne .Largs_keep
    cmp [rsi+10],cl
    jne .Largs_keep
    add rsi,11
2:  cmp word ptr [rsi],0x3d48      # cmp rax,imm32
    jne .Largs_keep
    cmp [rsi+2],r8d
    jne .Largs_keep
    cmp word ptr [rsi+6],0x830f    # jae task failure
    jne .Largs_keep
    movsxd rax,dword ptr [rsi+8]
    lea rax,[rsi+rax+12]
    cmp rax,[t_error]
    jne .Largs_keep
    cmp dword ptr [rsi+12],0x07848b41
    jne .Largs_keep
    cmp [rsi+16],r10d
    jne .Largs_keep
    cmp byte ptr [rsi+20],0x50
    jne .Largs_keep
    add rsi,21
    add ecx,4
    cmp ecx,r9d
    jbe 1b

    # The original first check now proves all offsets are nonnegative,
    # representable and in range. Keep the original argument stack order
    # and charge. ECX zero-extends, leaving the base in RAX throughout.
    sub r8d,r9d
    mov [r15+9],r8d
    lea rdi,[r15+19]
    mov rcx,r12
3:  mov dword ptr [rdi],0x078c8b41 # mov ecx,[r15+rax+disp32]
    mov [rdi+4],r10d
    mov byte ptr [rdi+8],0x51      # push rcx
    add r10d,4
    add rdi,9
    dec ecx
    jnz 3b
    mov [code_end],rdi
.Largs_keep:
    ret
