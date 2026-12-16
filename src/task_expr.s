.equ T_WORD_SUM,24                  # checked sum of two indexed words
# Internal adapter chosen after validating all cmpbytes arguments.
.equ TB_CMP_SHARED,0x10000
.equ TA_CMP_SHARED,TB_CMP_SHARED+1
.equ T_POWER_REM,23               # signed x86 remainder with a positive imm32 mask
.equ T_WASM_NONNEG,21             # sign bit clear, no narrower bound implied
.equ T_FITS32,20                  # whole value in [0,2^32)
.equ T_WASM_U32,T_FITS32
.equ T_CMP_SIGN,18                 # accepted order in {-1,0,1}
.equ T_CMP_BYTE,19                 # order plus an integer from 1 to 254
# Return an i64, bool, u64 or named enum sort. Each expression
# leaves exactly one value in the target result register.
t_int:
    call t_expr
    test eax,eax
    jnz need_int
    ret
# A scalar update reads its target once, before the full right expression.
# Use the same precedence frame and binary emitter as x = x op (rhs).
t_compound:
    save
    mov eax,[tok]
    mov r13d,offset plus_operator
1:  cmp dword ptr [r13],0
    je task_syntax
    cmp [r13],eax
    je 2f
    add r13,32
    jmp 1b
2:  cmp qword ptr [rbx+T_KIND],T_VAR
    je 3f
    cmp qword ptr [rbx+T_KIND],T_GLOBAL
    jne task_readonly
3:
    cmp qword ptr [rbx+T_UPDATE],0
    jne .Lbad_write
    inc qword ptr [depth]
    cmp qword ptr [depth],128
    ja large
    call .Lte_read_target
    push r8
    mov r12,rax
    xor ebx,ebx
    mov ebp,1
    mov r14d,[r13+4]
    call next
    want 61
    web task_float_left
    mov r15,[code_end]
    call push_result
    call t_expr
    jmp .Lte_combine
.Lte_read_target:
    save
    mov qword ptr [rbx+T_USED],1
    mov r13,[rbx+T_KIND]
    jmp .Lta_scalar

t_expr:
    mov edi,1
t_prec:
    save
    inc qword ptr [depth]
    cmp qword ptr [depth],128
    ja large
    mov ebp,edi
    call t_atom
    push r8                        # compact expression shape
    mov r12,rax
    xor ebx,ebx
.Lte_more:
    mov r13,offset operators
    mov rax,[tok]
1:  cmp dword ptr [r13],0
    je .Lte_done
    cmp [r13],eax
    je 2f
    add r13,32
    jmp 1b
2:  mov r14d,[r13+4]
    cmp r14d,ebp
    jb .Lte_done
    call next
    cmp r14d,2
    jbe .Lte_short
    web task_float_left
    mov r15,[code_end]
    call push_result
    lea edi,[r14+1]
    call t_prec
.Lte_combine:
    cmp rax,r12
    jne type_error
    cmp qword ptr [wasm_target],0
    je .Lte_native
    cmp r12,F32
    je .Lte_float
    cmp r12,F64
    je .Lte_float
    cmp r14d,3
    je .Lte_wasm_binary
    test eax,eax
    jz .Lte_wasm_binary
    cmp r12,UWORD
    jne need_int
.Lte_wasm_binary:
    # A binary operation can widen a narrow atom or make it negative.
    mov r9,[rsp]                   # left shape, right shape in R8
    mov qword ptr [rsp],0
    web task_binary
    cmp r14d,4
    ja .Lte_more
    mov r12d,1
    jmp .Lte_more
.Lte_native:
.ifndef HEAD_TEST
    test r12,r12
    jne 5f
    cmp r8b,11
    je 4f
    cmp r8b,12
    jne 5f
4:
.ifdef TASK_VECTOR
    call t_vec_term
.else
    mov qword ptr [rsp],0
.endif
    call t_index_operand
    jmp .Lte_paired
5:  cmp r14d,6
    jne 7f
    test r12,r12
    jz 6f
    cmp r12,UWORD
    jne 7f
6:  call t_power_div
    test eax,eax
    jz 7f
    cmp eax,T_POWER_REM
    je 8f
    xor eax,eax
8:  mov [rsp],rax
    xor ebx,ebx
    jmp .Lte_more
7:  mov rax,r12
.endif
    # Match the whole saved right operand of a signed addition.
    # Truncating an order to EAX before this addition gives the same
    # result modulo 2^32. The exact answer is already in [0,255].
    cmp qword ptr [rsp],T_CMP_SIGN
    jne 1f
    cmp dword ptr [r13],43
    jne 1f
    lea rcx,[r15+8]
    cmp rcx,[code_end]
    jne 1f
    cmp dword ptr [r15],0xc0c74850
    jne 1f
    mov ecx,[r15+4]
    dec ecx
    cmp ecx,253
    ja 1f
    inc ecx
    mov qword ptr [rsp],T_CMP_BYTE
    mov [code_end],r15
    mov eax,ecx
    emit 0x05
    call imm32
    jmp .Lte_more
1:  call t_binary_shape
    cmp r12,F32
    je .Lte_float
    cmp r12,F64
    jne 8f
.Lte_float:
    mov qword ptr [rsp],0
    xor ebx,ebx
    call t_float_binary
    mov r12,rax
    jmp .Lte_more
8:
    cmp r12,UWORD
    jne 9f
    # Never use signed flags or a signed guarded update for u64.
    mov qword ptr [rsp],0
    xor ebx,ebx
    call t_word_binary
    mov r12,rax
    jmp .Lte_more
9:  cmp r14d,3
    je 3f
    test eax,eax
    jnz need_int
3:  cmp qword ptr [arm_target],0
    jne .Lte_swap
    # Inspect exactly the saved left operand and the complete right
    # expression. Never scan backwards into an immediate or string.
    lea rax,[r15+4]
    cmp rax,[code_end]
    je .Lte_register
    add rax,4
    cmp rax,[code_end]
.ifndef MIRROR_FRAME
    jne .Lte_indexed
.else
    jne .Lte_swap
.endif
    # At multiplicative precedence only IMUL has a direct form that
    # retains our overflow guard. DIV and REM need both explicit tests.
    cmp r14d,6
    jne 1f
    cmp dword ptr [r13],42
    jne .Lte_swap
1:
    mov eax,[r15]
    cmp eax,0xc0c74850              # push rax; mov rax,sign_extended_imm32
    je .Lte_immediate
    cmp eax,0x858b4850              # push rax; mov rax,[rbp+disp32]
    je .Lte_frame
    # Also accept a promoted read followed by a literal SHR or SAR.
    # The complete saved-right sequence is exactly eight bytes here.
    cmp qword ptr [t_opt],0
    je .Lte_swap
    mov edx,[r15+4]
    and edx,0xc0efffff
    cmp edx,0xe8c148
    je .Lte_register
    jmp .Lte_swap
.ifndef MIRROR_FRAME
.Lte_indexed:
    lea rcx,[r15+14]
    cmp rcx,[code_end]
    je .Lte_offset_reg
    # A whole frame read followed by a literal right shift can use RCX.
    # Only bounded literal arithmetic below may drop its overflow edge.
    lea rcx,[r15+12]
    cmp rcx,[code_end]
    jne .Lte_index_byte
    cmp qword ptr [t_opt],0
    je .Lte_swap
    cmp dword ptr [r15],0x858b4850
    jne .Lte_swap
    mov edx,[r15+8]
    # A shift by 32 reads just the high dword on little-endian x86.
    # Extend into RCX according to the original shift. Keep the
    # original load and shift if the adjusted displacement cannot fit.
    mov eax,edx
    and eax,0xffefffff
    cmp eax,0x20e8c148
    jne .Lte_frame_shift
    mov eax,[r15+4]
    add eax,4
    jo .Lte_swap
    test edx,0x100000
    jz .Lte_high_unsigned
    mov dword ptr [r15],0x8d6348     # movsxd rcx,[rbp+disp32]
    mov [r15+3],eax
    lea rcx,[r15+7]
    jmp .Lte_high_done
.Lte_high_unsigned:
    mov word ptr [r15],0x8d8b        # mov ecx,[rbp+disp32]
    mov [r15+2],eax
    lea rcx,[r15+6]
.Lte_high_done:
    mov [code_end],rcx
    # Keep the normal checked path unless the complete left operand is
    # a signed 32-bit constant and the right is the frame high word above.
    sub r9d,7                        # unit literal or signed imm32
    cmp r9d,1
    ja .Lte_paired
    mov edi,0x418d48                 # lea rax,[rcx+disp8]
    mov edx,0x818d48                 # lea rax,[rcx+disp32]
    cmp dword ptr [r13],43
    je 1f
    cmp dword ptr [r13],42
    jne .Lte_paired
    mov edi,0xc16b48                 # imul rax,rcx,imm8
    mov edx,0xc16948                 # imul rax,rcx,imm32
1:  cmp word ptr [r15-7],0xc748
    jne .Lte_paired
    cmp byte ptr [r15-5],0xc0
    jne .Lte_paired
    # Move the high-word load over MOV RAX,imm32. It occupies six or
    # seven bytes. The following instruction overwrites the extra bytes.
    mov eax,[r15-4]
    mov rsi,[r15]
    mov [r15-7],rsi
    sub rcx,7
    # Even the largest logical high word times -2^31 fits in i64.
    # LEA and IMUL sign-extend their immediate. Keep the result wide.
    movsx esi,al
    cmp esi,eax
    je 2f
    mov [rcx],edx
    mov [rcx+3],eax
    add rcx,7
    jmp 3f
2:  shl eax,24
    or eax,edi
    mov [rcx],eax
    add rcx,4
3:  mov [code_end],rcx
    jmp .Lte_more
.Lte_frame_shift:
    and edx,0xc0efffff
    cmp edx,0xe8c148
    jne .Lte_swap
    mov byte ptr [r15+3],0x8d
    or byte ptr [r15+10],1
    mov ecx,11
    jmp .Lte_drop_push
# A checked index stays within [0, 2^29). The complete saved RHS
# here is one promoted local plus or minus a signed byte.
.Lte_offset_reg:
    # Require the original JO to the task trap. Subtracting -128
    # would require a positive displacement outside signed disp8.
    cmp qword ptr [t_opt],0
    je .Lte_swap
    cmp qword ptr [t_mirrors],0
    je .Lte_swap
    cmp byte ptr [r15],0x50
    jne .Lte_swap
    cmp word ptr [r15+8],0x800f
    jne .Lte_swap
    movsxd rdx,dword ptr [r15+10]
    add rdx,rcx
    cmp rdx,[t_error]
    jne .Lte_swap
    mov eax,[r15+4]
    and eax,0xffffff
    mov dl,[r15+7]
    cmp eax,0xc08348
    je 1f
    cmp eax,0xe88348
    jne .Lte_swap
    neg dl
    jo .Lte_swap
1:  mov eax,[r15]
    shr eax,8
    xor ecx,ecx
2:  lea esi,[rcx+rcx*2]
    mov edi,[mirror_read+rsi]
    and edi,0xffffff
    cmp eax,edi
    je 3f
    inc ecx
    cmp ecx,(mirror_write-mirror_read)/3
    jb 2b
    jmp .Lte_swap
3:  cmp qword ptr [t_bounds+rcx*8],0
    je .Lte_swap
    and al,4
    shr al,2
    or al,0x48
    mov [r15],al
    mov byte ptr [r15+1],0x8d
    mov al,[mirror_rm+rcx]
    or al,0x48
    mov [r15+2],al
    lea rdi,[r15+3]
    cmp al,0x4c
    jne 4f
    mov byte ptr [rdi],0x24
    inc rdi
4:  mov [rdi],dl
    inc rdi
    mov [code_end],rdi
    jmp .Lte_paired
.Lte_index_byte:
    add rax,2
    cmp rax,[code_end]
    je .Lte_short_byte
    # Match a complete checked register-indexed read
    # optionally followed by signed addition or subtraction of an imm8.
    cmp qword ptr [t_opt],0
    je .Lte_swap
    cmp qword ptr [t_mirrors],0
    je .Lte_frame_index
    cmp byte ptr [r15],0x50
    jne .Lte_swap
.ifndef HEAD_TEST
    cmp r8,15                       # whole computed word load
    jne 1f
    call t_index_difference
    jnc .Lte_swap
    mov qword ptr [rsp],T_WORD_SUM
    emit 0x0f,0x80
    call t_reject
    jmp .Lte_more
1:
.endif
    lea rcx,[r15+23]
    cmp rcx,[code_end]
    jne 6f
    # Equality only. Ordered comparisons can feed the vector counter.
    cmp r14d,3
    je 1f
    jmp .Lte_swap
6:  add rcx,4
    cmp rcx,[code_end]
    jne .Lte_swap
    mov eax,[r15+23]
    and eax,0xffffff
    cmp eax,0xc08348
    je 1f
    cmp eax,0xe88348
    jne .Lte_swap
1:  mov eax,[r15+1]
    and eax,0xf8fffe
    cmp eax,0xf88148
    jne .Lte_swap
    cmp word ptr [r15+8],0x830f
    jne .Lte_swap
    movsxd rax,dword ptr [r15+10]
    lea rax,[r15+rax+14]
    cmp rax,[t_error]
    jne .Lte_swap
    mov eax,[r15+14]
    and eax,0xfffffffd
    cmp eax,0x84b60f41
    jne .Lte_swap
    mov al,[r15+18]
    mov dl,[r15+14]
    mov ah,al
    and ah,0xc7
    cmp ah,7
    jne .Lte_swap
    call t_index_source
    jc .Lte_swap
    # The comparison and load must name the same live index.
    movzx eax,byte ptr [r15+18]
    shr eax,3
    or al,0xf8
    cmp al,[r15+3]
    jne .Lte_swap
    shr dl,1
    xor dl,[r15+1]
    test dl,1
    jne .Lte_swap
    # Relocate the existing trap and redirect the operand to RCX.
    inc dword ptr [r15+10]
    or byte ptr [r15+17],8
    lea rcx,[r15+23]
    cmp rcx,[code_end]
    mov ecx,22
    je .Lte_drop_push
    or byte ptr [r15+25],1
    mov ecx,26
    jmp .Lte_drop_push
.Lte_frame_index:
    # A complete checked read through an unpromoted frame index. Reuse
    # the push byte for the longer CMP RCX,imm32 so the original failure
    # edge stays in place. RAX now holds the left operand throughout.
    mov rcx,[code_end]
    sub rcx,r15
    cmp rcx,28
    je 1f
    cmp rcx,29
    je 1f
    cmp rcx,33
    jne .Lte_swap
1:  cmp dword ptr [r15],0x858b4850
    jne .Lte_swap
    cmp word ptr [r15+8],0x3d48
    jne .Lte_swap
    cmp word ptr [r15+14],0x830f
    jne .Lte_swap
    movsxd rax,dword ptr [r15+16]
    lea rax,[r15+rax+20]
    cmp rax,[t_error]
    jne .Lte_swap
    cmp ecx,28
    jne 2f
    cmp dword ptr [r15+20],0xc7848b49
    jne .Lte_swap
    mov word ptr [r15+22],0xcf8c
    jmp 4f
2:  cmp dword ptr [r15+20],0x84b60f41
    jne .Lte_swap
    cmp byte ptr [r15+24],7
    jne .Lte_swap
    cmp ecx,29
    je 3f
    cmp word ptr [r15+29],0x8348
    jne .Lte_swap
    cmp byte ptr [r15+31],0xc0
    je 5f
    cmp byte ptr [r15+31],0xe8
    jne .Lte_swap
5:  or byte ptr [r15+31],1
3:  mov word ptr [r15+23],0x0f8c
4:  mov eax,[r15+4]
    mov dword ptr [r15],0x8d8b48
    mov [r15+3],eax
    mov byte ptr [r15+7],0x48
    mov word ptr [r15+8],0xf981
    jmp .Lte_paired
.Lte_short_byte:
    # A complete push and zero-extending indexed byte read. Only the
    # checked, direct-register index path emits this form. Load ECX
    # instead, retaining the full left operand in RAX and all checks.
    cmp qword ptr [t_mirrors],0
    je .Lte_swap
    mov eax,[r15]
    and eax,0xfffffdff
    cmp eax,0xb60f4150
    jne .Lte_swap
    mov ax,[r15+4]
    and ax,0xc7ff
    cmp ax,0x0784
    jne .Lte_swap
    mov al,[r15+5]
    mov dl,[r15+1]
    call t_index_source
    jc .Lte_swap
    mov byte ptr [r15+4],0x8c
    mov ecx,9
.Lte_drop_push:
    mov rdi,r15
    lea rsi,[rdi+1]
    rep movsb
    mov [code_end],rdi
    jmp .Lte_paired
.endif
.Lte_swap:
    dual SWAP,0x48,0x89,0xc1,0x58
.Lte_paired:
    cmp r14d,4
    ja .Lte_math
    cmp qword ptr [arm_target],0
    jne 4f
    movzx ecx,byte ptr [r13+16]
    lea rsi,[r13+17]
    call append_code
    mov rbx,r13
    jmp 5f
4:  mov rsi,r13
    sub rsi,offset operators+64
    shr rsi,5
    add esi,arm_EQ
    call arm_emit
5:  mov r12d,1
    jmp .Lte_more
.Lte_math:
    cmp dword ptr [r13],43
    jne 1f
    dual TADD,0x48,0x01,0xc8,0x0f,0x80
    jmp 3f
1:  cmp dword ptr [r13],45
    jne 2f
    dual TSUB,0x48,0x29,0xc8,0x0f,0x80
    jmp 3f
2:  cmp dword ptr [r13],42
    jne .Lte_div
    dual TMUL,0x48,0x0f,0xaf,0xc1,0x0f,0x80
3:  call t_reject
    jmp .Lte_more
.Lte_div:
    dual TDIVNZ,0x48,0x85,0xc9,0x0f,0x84
    call t_reject
    cmp qword ptr [t_opt],0
    je 4f
    cmp qword ptr [arm_target],0
    jne 4f
    call t_opt_divide
    jmp .Lte_more
4:
    # Check MIN / -1 even when only the remainder was requested.
    dual TDIVOK,0x48,0x83,0xf9,0xff,0x75,0x13,0x48,0xba,0,0,0,0,0,0,0,0x80,0x48,0x39,0xd0,0x0f,0x84
    call t_reject
    cmp dword ptr [r13],47
    jne 1f
    dual QUOT,0x48,0x99,0x48,0xf7,0xf9
    jmp .Lte_more
1:  dual REM,0x48,0x99,0x48,0xf7,0xf9,0x48,0x89,0xd0
    jmp .Lte_more
.Lte_short:
    mov qword ptr [rsp],0
    xor ebx,ebx
    cmp r12,1
    jne type_error
    web task_short
    dual TEST,0x48,0x85,0xc0
    cmp r14d,1
    jne 1f
    dual JNZ,0x0f,0x85
    jmp 2f
1:  dual JZ,0x0f,0x84
2:  call t_hole
    mov r15,rax
    lea edi,[r14+1]
    call t_prec
    cmp eax,1
    jne type_error
    web end
    mov rdi,r15
    call patch
    call t_clear_bounds
    jmp .Lte_more
.Lte_done:
    # Only a final, unconditional x86 comparison owns its SETcc tail.
    pop r8
    mov rdx,rbx
    mov rax,r12
    dec qword ptr [depth]
    done

# The removed push remains charged to the conservative stack budget.
# Match the entire push plus one mirror read. Only the opcode differs
# between a MOV and the direct binary operations with RAX as destination.
.Lte_register:
    cmp qword ptr [t_mirrors],0
    je .Lte_swap
    cmp r14d,6
    jne 1f
    cmp qword ptr [t_opt],0
    je .Lte_swap
1:  cmp byte ptr [r15],0x50
    jne .Lte_swap
    mov eax,[r15]
    shr eax,8
    mov esi,offset mirror_read
1:  mov edx,[rsi]
    and edx,0xffffff
    cmp eax,edx
    je 2f
    add esi,3
    cmp esi,offset mirror_write
    jb 1b
    jmp .Lte_swap
2:  mov [r15],eax
    dec qword ptr [code_end]
    lea rdx,[r15+7]
    cmp rdx,[code_end]
    jne 4f
    # Target RCX in both the validated read and the shift.
    mov edx,[r15+4]
    or edx,0x10000
    mov [r15+3],edx
    or byte ptr [r15+2],1
    jmp .Lte_paired
4:  cmp r14d,6
    jne 5f
    # Read the complete right atom into RCX without spilling RAX.
    or byte ptr [r15+2],1
    jmp .Lte_paired
5:  cmp r14d,4
    ja 3f
    mov byte ptr [r15+1],0x39     # cmp rax,rN
    jmp .Lte_setcc
3:  mov byte ptr [r15+1],0x01     # add rax,rN
    cmp dword ptr [r13],43
    je 4f
    mov byte ptr [r15+1],0x29     # sub rax,rN
4:  emit 0x0f,0x80
    call t_reject
    jmp .Lte_more
.Lte_immediate:
    cmp qword ptr [t_opt],0
    je 1f
    cmp r9d,T_POWER_REM
    jne 2f
    cmp r14d,3
    jne 2f
    cmp dword ptr [r15+4],0
    jne 2f
    # The signed remainder is zero exactly when the low k bits
    # vanish. Keep the dividend and replace its complete bias,
    # mask and correction with TEST. Only equality observes ZF.
    mov rdx,r9
    shr rdx,32
    add rdx,offset image
    cmp rdx,r15
    jne 2f
    mov eax,[r15-7]
    lea rdi,[r15-18]
    mov byte ptr [rdi],0xa9
    mov [rdi+1],eax
    add rdi,5
    mov [code_end],rdi
    jmp .Lte_setcc
2:  movsx eax,byte ptr [r15+4]
    cmp eax,[r15+4]
    je t_opt_small
1:  mov eax,[r15+4]
    mov [code_end],r15
    cmp r14d,4
    ja 1f
    emit 0x48,0x3d                  # cmp rax,imm32
    jmp .Lte_compare
1:  cmp dword ptr [r13],43
    jne 2f
    emit 0x48,0x05                  # add rax,imm32
    jmp .Lte_checked
2:  cmp dword ptr [r13],45
    jne 3f
    emit 0x48,0x2d                  # sub rax,imm32
    jmp .Lte_checked
3:  emit 0x48,0x69,0xc0             # imul rax,rax,imm32
    jmp .Lte_checked
.Lte_frame:
    mov eax,[r15+4]
    mov [code_end],r15
    cmp r14d,4
    ja 1f
    emit 0x48,0x3b,0x85             # cmp rax,[rbp+disp32]
    jmp .Lte_compare
1:  cmp dword ptr [r13],43
    jne 2f
    emit 0x48,0x03,0x85             # add rax,[rbp+disp32]
    jmp .Lte_checked
2:  cmp dword ptr [r13],45
    jne 3f
    emit 0x48,0x2b,0x85             # sub rax,[rbp+disp32]
    jmp .Lte_checked
3:  emit 0x48,0x0f,0xaf,0x85        # imul rax,[rbp+disp32]
.Lte_checked:
    call imm32
    emit 0x0f,0x80                  # jo
    call t_reject
    jmp .Lte_more
.Lte_compare:
    call imm32
.Lte_setcc:
    lea rsi,[r13+20]                # SETcc and MOVZX from the operator table
    mov ecx,6
    call append_code
    mov rbx,r13
    mov r12d,1
    jmp .Lte_more

t_atom:
    save
    mov r12,[tok]
    cmp r12,MATCH
    je .Lta_match
    cmp r12,ID
    je .Lta_id
    cmp r12,NUM
    je .Lta_num
    cmp r12,T_ZSTDSEQ
    jb 1f
    cmp r12,T_DIRRECORD
    jbe .Lta_builtin
1:
    cmp r12,T_FINDPAIR
    je .Lta_builtin
    cmp r12,T_CRCBYTES
    je .Lta_builtin
    cmp r12,T_WORDSPANS
    je .Lta_builtin
    cmp r12,T_FINDRUN
    je .Lta_builtin
    cmp r12,T_DROPBEFORE
    je .Lta_builtin
    cmp r12,T_SADBYTES
    je .Lta_builtin
    cmp r12,T_GET32S
    je .Lta_builtin
    cmp r12,T_UTF8
    je .Lta_builtin
    cmp r12,T_PARSE64S
    je .Lta_builtin
    cmp r12,T_PARSE64
    je .Lta_builtin
    cmp r12,T_BITCAST_I64
    je .Lta_bitcast
    cmp r12,T_BITCAST_U64
    je .Lta_bitcast
    cmp r12,T_CMPBYTES
    jb 8f
    cmp r12,T_COUNT32
    jbe .Lta_builtin
8:  cmp r12,T_WRITEBATCH
    je .Lta_builtin
    cmp r12,T_CLAIMPAIR
    je .Lta_builtin
    cmp r12,T_OFFER
    je .Lta_builtin
    cmp r12,T_POLL
    je .Lta_builtin
    cmp r12,T_POOL
    je 6f
    cmp r12,T_PIPEPOOL
    je 6f
    cmp r12,T_SUMJOBS
    je 6f
    cmp r12,T_WORKERS
    je 6f
    cmp r12,T_ORDERED
    jne 7f
6:  call t_workers
    jmp .Lta_done
7:  cmp r12,T_PUTNUM
    je .Lta_builtin
    cmp r12,T_LOAD32
    je .Lta_word_load
    cmp r12,T_F32
    jb 5f
    cmp r12,T_SQRT
    ja task_syntax
    call t_float_unary
    jmp .Lta_done
5:
    cmp r12,T_LOAD64
    jne 6f
.Lta_word_load:
    call t_buffer_word
    cmp r12,T_LOAD32
    jne .Lta_done
    jmp .Lta_fits32
.Lta_wasm_u32:
    cmp qword ptr [wasm_target],0
    je .Lta_done
.Lta_fits32:
    mov r8d,T_FITS32
    done
6:  cmp r12,U_NUM
    jne 8f
    call t_word_literal
.ifdef HEAD_TEST
    jmp .Lta_done
.else
    done
.endif
8:  cmp r12,T_I64
    jb 9f
    cmp r12,T_U64
    ja 7f
    xor r15d,r15d
    call t_convert
    mov r8,r15
    done
7:  cmp r12,T_WRAP_MUL
    jbe .Lta_bit
9:
    cmp r12,45
    je .Lta_neg
    cmp r12,33
    je .Lta_not
    cmp r12,TRUE
    je .Lta_bool
    cmp r12,FALSE
    je .Lta_bool
    cmp r12,40
    je .Lta_paren
    cmp r12,LEN_FN
    je .Lta_len
    cmp r12,T_BIT
    je .Lta_bit
    cmp r12,T_SHL
    jb 1f
    cmp r12,T_USHR
    jbe .Lta_bit
1:
    cmp r12,T_ERRNO
    je .Lta_errno
    cmp r12,T_IS
    je .Lta_builtin
    cmp r12,T_PUT
    je .Lta_builtin
    cmp r12,T_FINDBYTE
    jb .Lta_io
    cmp r12,T_FINDBYTES
    jbe .Lta_builtin
.Lta_io:
    cmp r12,T_ARGC
    jb task_syntax
    cmp r12,T_READ
    ja task_syntax
.Lta_builtin:
    call t_builtin
    cmp r12,T_COUNTBYTE
    je .Lta_wasm_u32
    cmp r12,T_CMPBYTES
    jne .Lta_done
    cmp qword ptr [t_opt],0
    je .Lta_done
    mov rdx,[arm_target]
    or rdx,[wasm_target]
    jnz .Lta_done
    mov r8d,T_CMP_SIGN
    done
.Lta_bit:
    call t_word_op
    done
.Lta_errno:
    cmp qword ptr [t_errno],0
    je task_handler
    call next
    want 40
    want 41
    mov rax,[t_errno]
    call load_slot
    web negate
    dual NEG,0x48,0xf7,0xd8
    jmp .Lta_int
.Lta_match:
    call match_expr
    mov rax,[rax+SORT]
    jmp .Lta_done
.Lta_id:
    call name
    cmp qword ptr [tok],46
    jne 1f
    mov rdi,rax
    call constructor
    mov rax,[rax+SORT]
    jmp .Lta_done
1:  call t_read_source
    jc .Lta_data
    mov rbx,rax
    mov r13,[rbx+T_KIND]
    cmp r13,T_PROC
    je .Lta_user
    cmp r13,T_MAP32
    je task_map
    cmp r13,T_RECORD
    jne 2f
    call t_record_read
    jmp .Lta_done
2:  cmp r13,T_BUF
    je .Lta_get
    cmp r13,T_WORDS
    je .Lta_get
.Lta_scalar:
    cmp r13,T_GLOBAL
    jne 1f
    call t_access_read
    web task_global
    t_scalar_access LOAD,0x8b
    mov rax,[rbx+T_SORT]
    jmp .Lta_done
1:  cmp r13,LET
    jne 3f
    mov rcx,[rbx+T_STATE]
    test rcx,rcx
    jz 3f
    mov r8d,offset t_unset
    cmp byte ptr [rcx],2
    jne .Lloan_name
3:  mov rax,[rbx+F_CODE]
    call t_local_read
    mov rax,[rbx+F_CODE]
.ifndef HEAD_TEST
    test rax,rax
    jle 2f
    mov r8,rax
    shl r8,32
    or r8,9
    mov rax,[rbx+T_SORT]
    done
2:
.endif
    call t_register
    mov rax,[rbx+T_SORT]
    jae .Lta_done
    lea r8,[rcx+1]
    done
.Lta_get:
    call t_access_read
    want 91
    mov r14,[code_end]
    call t_int
    call t_checked_read
    want 93
    mov rax,[rbx+T_SORT]
.ifndef HEAD_TEST
    cmp qword ptr [rbx+T_KIND],T_WORDS
    je 1f
    cmp qword ptr [t_opt],0
    je .Lta_done
    mov r8d,13                     # zero-extended byte, including through a loan
    done
1:  test r14,r14
    jnz 2f
    cmp qword ptr [t_opt],0
    je .Lta_done
    mov r8d,15                     # whole word load with computed index
    done
2:  # Shape 11 is a whole direct word read. Retain its symbol offset
    # and signed index slot. No program data becomes an address.
    mov r8,rbx
    sub r8,offset t_symbols
    shl r8,32
    movzx edx,r14b
    shl edx,8
    or r8,rdx
    or r8,11
    done
.else
    jmp .Lta_done
.endif
.Lta_user:
    call t_user
    mov rax,[rbx+T_SORT]
    jmp .Lta_done
.Lta_data:
    mov rbx,rax
    cmp qword ptr [rbx+F_KIND],LIST_COUNT
    jne 1f
    want 40
    cmp qword ptr [tok],41
    jne arity
    jmp .Lta_length
1:  cmp qword ptr [rbx+F_KIND],LIST_READ
    jne missing
    mov ebp,93
    cmp qword ptr [tok],91
    je 2f
    cmp qword ptr [tok],40
    jne missing
    mov ebp,41
2:  call next
    cmp qword ptr [tok],41
    je arity
    call t_int
    cmp qword ptr [tok],44
    je arity
    mov edi,ebp
    call expect
    # Unsigned comparison rejects negative indices. A zero-row
    # projection always traps. Evaluate the index exactly once.
    cmp qword ptr [wasm_target],0
    je 5f
    mov r15,rbx
    mov rbx,[rbx+F_COUNT]
    web task_list
    jmp .Lta_int
5:
    mov rax,[rbx+F_COUNT]
    cmp qword ptr [arm_target],0
    jne 3f
    emit 0x48,0x3d
    call imm32
    emit 0x0f,0x83
    jmp 4f
3:  mov ecx,0xd2800003
    call arm_immediate
    arm TREAD
4:  call t_reject
    mov r15,rbx
    call list_load
    jmp .Lta_int
.Lta_num:
    mov rax,[cursor]
    cmp byte ptr [rax],46
    jne 1f
    call t_decimal
    jmp .Lta_done
1:  xor edi,edi
    call number
    cmp qword ptr [rax+LO],1
    jne .Lta_literal
    mov r8d,7
    xor eax,eax
    done
.Lta_neg:
    call next
    cmp qword ptr [tok],NUM
    jne 1f
    mov rax,[cursor]
    cmp byte ptr [rax],46
    je 1f
    mov edi,1
    call number
.Lta_literal:
.ifndef HEAD_TEST
    mov rax,[rax+LO]
    call t_int_shape
    xor eax,eax
    done
.else
    jmp .Lta_int
.endif
1:  mov edi,7
    call t_prec
    cmp rax,F32
    je 2f
    cmp rax,F64
    jne 3f
2:  mov r13,rax
    mov esi,arm_F32_NEG
    call t_float_emit
    mov rax,r13
    jmp .Lta_done
3:
    test eax,eax
    jnz need_int
    web task_neg
    dual TNEG,0x48,0xf7,0xd8,0x0f,0x80
    call t_reject
    jmp .Lta_int
.Lta_not:
    call next
    mov edi,7
    call t_prec
    cmp eax,1
    jne type_error
    web not
    dual NOT,0x48,0x83,0xf0,1
    mov eax,1
    jmp .Lta_done
.Lta_bool:
    call next
    xor eax,eax
    cmp r12,TRUE
    sete al
    call literal
    mov eax,1
    jmp .Lta_done
.Lta_paren:
    call next
    call t_expr
    mov r13,rax
    push r8
    want 41
    pop r8
    mov rax,r13
    done
.Lta_len:
    call next
    want 40
    call name
    call t_read_source
    mov rbx,rax
    jnc 2f
    cmp qword ptr [rbx+F_KIND],TABLE_KIND
    je .Lta_length
    cmp qword ptr [rbx+F_KIND],LIST_READ
    jne missing
    jmp .Lta_length
2:  cmp qword ptr [rax+T_KIND],T_MAP32
    je 1f
    cmp qword ptr [rax+T_KIND],T_RECORD
    je 1f
    cmp qword ptr [rax+T_KIND],T_BUF
    je 1f
    cmp qword ptr [rax+T_KIND],T_WORDS
    jne task_buffer
1:  call t_access_read
.Lta_length:
    mov rax,[rbx+F_COUNT]
    call literal
    want 41
.ifndef HEAD_TEST
    mov rax,[rbx+F_COUNT]
    call t_int_shape
    xor eax,eax
    done
.else
    jmp .Lta_int
.endif
.Lta_bitcast:
    # Reinterpret one integer, preserving every bit. Clear the operand
    # shape so a bitcast can never stand in for a checked conversion.
    call next
    want 40
    call t_expr
    cmp r12,T_BITCAST_I64
    je 1f
    test rax,rax
    jnz type_error
    want 41
    mov eax,UWORD
    jmp .Lta_done
1:  cmp rax,UWORD
    jne type_error
    want 41
.Lta_int:
    xor eax,eax
.Lta_done:
    xor r8d,r8d
    done

# Task bindings win over pure declarations. Only expression reads and
# len can use the fallback (carry set). Stores, borrows, I/O buffers and
# worker callbacks still resolve exclusively through the task namespace.
t_read_source:
    mov rdi,rax
    call t_find
    test rax,rax
    jz 1f
    call t_bound_name
    cmp qword ptr [rax+T_KIND],T_SECRET
    je task_secret
    mov qword ptr [rax+T_USED],1
    clc
    ret
1:  mov rdi,r9
    call find_function
    test rax,rax
    jz missing
    stc
    ret

t_user:
    save
    want 40
    mov r15,[code_end]
    xor r12d,r12d
    cmp qword ptr [tok],41
    je 2f
1:  cmp r12,[rbx+F_COUNT]
    jae arity
    call t_expr
    mov rcx,[rbx+T_PARAMS]
    test rcx,rcx
    jz 3f
    mov rcx,[rcx+r12*8]
3:  cmp rax,rcx
    je 4f
    test rcx,rcx
    jz need_int
    jmp type_error
4:  call push_result
    inc r12
    cmp qword ptr [tok],44
    jne 2f
    call next
    jmp 1b
2:  cmp r12,[rbx+F_COUNT]
    jne arity
    want 41
    call t_word_arguments
    call t_proc_call
    done

# A storage argument expands to two machine words. r reads a byte
# buffer, b needs a writable byte buffer, w needs writable words.
# Only explicit read operands may accept a shared borrow.
.section .rodata
# Adapter slot 8 is reserved for ignorepipe during task startup.
.equ TB_PARSE64,30
.equ TB_DROPBEFORE,52
.equ TA_DROPBEFORE,TB_DROPBEFORE+1
.equ TB_CHILDMETA,53
.equ TA_CHILDMETA,TB_CHILDMETA+1
.equ TB_WRITEBATCH,54
.equ TA_WRITEBATCH,TB_WRITEBATCH+1
.equ TB_FIND_SKIP,55
.equ TA_FIND_SKIP,TB_FIND_SKIP+1
.equ JS_STACK,49152
.equ TB_JSON_SPANS,56
.equ TA_JSON_SPANS,TB_JSON_SPANS+1
.equ TB_JSON_LINES,57
.equ TB_JSON_COMPACT,58
.equ TA_JSON_COMPACT,TB_JSON_COMPACT+1
.equ TB_DISKMETA,59
.equ TA_DISKMETA,TB_DISKMETA+1
.equ TB_CHILDDISK,60
.equ TA_CHILDDISK,TB_CHILDDISK+1
.equ TB_CLAIMPAIR,61
.equ TA_CLAIMPAIR,TB_CLAIMPAIR+1
.equ TB_FINDRUN,62
.equ TA_FINDRUN,TB_FINDRUN+1
.equ TB_ZSTDSEQ,63
.equ TA_ZSTDSEQ,TB_ZSTDSEQ+1
.equ TB_XXHSTRIPES,64
.equ TA_XXHSTRIPES,TB_XXHSTRIPES+1
.equ TB_HUFFREAD,65
.equ TA_HUFFREAD,TB_HUFFREAD+1
.equ TB_DIRRECORD,66
.equ TA_DIRRECORD,TB_DIRRECORD+1
.equ TB_SEARCHDIR,67
.equ TA_SEARCHDIR,TB_SEARCHDIR+1
.equ TB_WORDSPANS,69
.equ TA_WORDSPANS,TB_WORDSPANS+1
.equ TB_CRCBYTES,TB_WORDSPANS+1
.equ TA_CRCBYTES,TB_CRCBYTES+1
.equ TB_FINDPAIR,68
.equ TA_FINDPAIR,TB_FINDPAIR+1
t_compact_args: .asciz "rii"       # after out, at, work: src, start, length
t_span_args: .asciz "ririi"         # after words: paths, size, source, start, length
# P reuses the first read-only buffer with offset zero. Only the
# explicit .prefix spelling selects these signatures.
t_prefix_name: .asciz "v_prefix"
t_prefix_pair: .asciz "riPi"
t_prefix_find: .asciz "riiPi"
t_args:
    .asciz ""
    .asciz "ib"
    .asciz "ri"
    .asciz "ibii"
    .asciz "irii"
    .asciz "i"
    .asciz "in"
    .asciz "ii"
    .asciz "ris"
    .asciz "rii"
    .asciz "ib"
    .asciz "riiw"
    .asciz "rib"
    .asciz "bis"
    .asciz "obii"
    .asciz "birii"
    .asciz "riii"
    .asciz "riii"
    .asciz "riii"
    .asciz "riirii"
    .asciz "iw"
    .asciz "irii"
    .asciz ""
    .asciz "bin"
    .asciz ""                      # unsigned putnum shares the signed signature
    .asciz "ri"
    .asciz "b"
    .asciz "ririi"                 # two immutable byte slices
    .asciz "rii"                   # signed, checked reduction
    .asciz "rii"                   # unsigned, modular reduction
    .asciz "rii"                   # signed decimal field
    .asciz "biriii"                # terminated fields into a distinct byte buffer
    .asciz "biciii"                # sorted output and a distinct mutable input
    .asciz "ririi"                 # sum of absolute byte differences
    .asciz "rii"                   # end of the longest UTF-8 prefix
    .asciz "riiv"                  # spawn(spec,n,mode,ids)
    .asciz "ii"                    # reap(pid,block)
    .asciz "ii"                    # kill(pid,signal)
    .asciz "uiii"                  # waitfds(fds,n,writemask,ms)
    .asciz ""                      # monotonic()
    .asciz "rib"                   # getenv(name,n,out)
    .asciz "riii"                  # create(path,n,how,perm)
    .asciz "iii"                   # seek(fd,offset,whence)
    .asciz "i"                     # sync(fd)
    .asciz "ii"                    # lock(fd,how)
    .asciz "ii"                    # resize(fd,size)
    .asciz "riri"                  # rename(from,n,to,m)
    .asciz "ri"                    # unlink(path,n)
    .asciz "rii"                   # mkdir(path,n,perm)
    .asciz "qbvrii"                # json(rows,text,cursor,src,start,n)
    .asciz "qbvrii"                # jsonmap(rows,text,cursor,src,start,n)
    .asciz "bipir"                 # jsonwrite(out,at,rows,row,text)
    .asciz "biiii"                 # dropbefore(buf,start,n,value,next)
    .asciz "iriiw"                 # childmeta(fd,path,start,n,info)
    .asciz "ri"                    # writebatch(src,n)
    .byte 0,0,0,0                  # internal variants 55 through 58
    .asciz "riiw"                  # diskmeta(path,n,follow,info)
    .asciz "iriiw"                 # childdisk(fd,path,start,n,info)
    .asciz "ii"                    # claimpair(first,second)
    .asciz "riiri"                 # findrun(buf,start,n,bitmap,width)
    .asciz "bcrr"                  # zstdseq(history,plan,input,literals)
    .asciz "brii"                  # xxhstripes(state,input,start,n)
    .asciz "brr"                   # huffread(out,input,table)
    .asciz "rii"                   # dirrecord(packet,position,limit)
    .asciz "irii"                  # searchdir(fd,path,start,n)
    .asciz "riiiiii"               # findpair(buf,start,n,gap,left,right,mask)
    .asciz "riivi"                 # wordspans(buf,start,n,spans,limit)
    .asciz "riii"                  # crcbytes(buf,start,n,prior)
.text
t_builtin:
    save
    xor ebp,ebp
    jmp .Ltb_start
t_bearer:
    save
    cmp qword ptr [allow_net],1
    jne task_secret
    call next
    want 40
    call t_get_any
    cmp qword ptr [rax+T_KIND],T_SECRET
    jne task_secret
    mov qword ptr [rax+T_USED],1
    want 44
    # Private operation 11 cannot be spelled through the general net API.
    mov eax,11
    call literal
    call push_result
    call t_lookup
    mov rbx,rax
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne task_buffer
    call t_access_read
    call t_buf_args
    want 44
    call t_int
    call push_result
    want 41
    xor eax,eax
    call literal
    call push_result
    mov edi,15
    mov esi,5
    mov edx,1
    call t_adapter
    done
t_try_builtin:
    save
    mov ebp,1
    cmp qword ptr [tok],T_DIRMETA
    je .Ltb_fs
    cmp qword ptr [tok],T_CHILDDIR
    je .Ltb_fs
    cmp qword ptr [tok],T_CHILDMETA
    je .Ltb_fs
    cmp qword ptr [tok],T_DISKMETA
    je .Ltb_fs
    cmp qword ptr [tok],T_CHILDDISK
    je .Ltb_fs
    cmp qword ptr [tok],T_DIR
    jb .Ltb_start
    cmp qword ptr [tok],T_TARGET
    ja .Ltb_start
.Ltb_fs:
    call t_fs_init
.Ltb_start:
    mov r12,[tok]
    cmp r12,T_ZSTDSEQ
    jb 1f
    cmp r12,T_DIRRECORD
    ja 1f
    cmp qword ptr [wasm_target],0
    je 2f
    error "E09 byte decoders require a native target"
2:  cmp r12,T_DIRRECORD
    je 3f
    add qword ptr [stack_budget],128
    cmp qword ptr [stack_budget],1048576
    ja large
3:  sub r12,T_ZSTDSEQ-TB_ZSTDSEQ
    jmp .Ltb_signature
1:
    cmp r12,T_FINDPAIR
    jne 1f
    cmp qword ptr [wasm_target],0
    je 2f
    error "E09 findpair requires a native target"
2:  mov r12d,TB_FINDPAIR
    jmp .Ltb_signature
1:
    cmp r12,T_CRCBYTES
    jne 1f
    mov r12d,TB_CRCBYTES
    jmp .Ltb_signature
1:
    cmp r12,T_WORDSPANS
    jne 1f
    mov r12d,TB_WORDSPANS
    jmp .Ltb_signature
1:
    cmp r12,T_FINDRUN
    jne 1f
    mov r12d,TB_FINDRUN
    jmp .Ltb_signature
1:
    cmp r12,T_WRITEBATCH
    jne 1f
    cmp qword ptr [allow_workers],1
    jne batch_policy
    cmp qword ptr [wasm_target],0
    jne batch_policy
    mov r12d,TB_WRITEBATCH
    jmp .Ltb_signature
1:  cmp r12,T_DISKMETA
    jne 1f
    mov r12d,TB_DISKMETA
    jmp .Ltb_signature
1:  cmp r12,T_SEARCHDIR
    jne 1f
    cmp qword ptr [stream_mode],0
    jne stream_policy
    cmp qword ptr [wasm_target],0
    je 2f
    error "E09 searchdir requires a native target"
2:  mov r12d,TB_SEARCHDIR
    jmp .Ltb_signature
1:  cmp r12,T_CHILDDISK
    jne 1f
    mov r12d,TB_CHILDDISK
    jmp .Ltb_signature
1:  cmp r12,T_CHILDMETA
    jne 1f
    mov r12d,TB_CHILDMETA
    jmp .Ltb_signature
1:
    cmp r12,T_DROPBEFORE
    jne 1f
    mov r12d,TB_DROPBEFORE
    jmp .Ltb_signature
1:
    cmp qword ptr [wasm_target],0
    je 4f
    cmp r12,T_READ
    je 4f
    cmp r12,T_WRITE
    je 4f
    cmp r12,T_NUMBER
    je 4f
    cmp r12,T_BYTE
    je 4f
    cmp r12,T_PUTNUM
    je 4f
    cmp r12,T_UTF8
    je 4f
    cmp r12,T_SADBYTES
    je 4f
    cmp r12,T_PARSE64
    je 4f
    cmp r12,T_COPYBYTES
    jb stream_policy
    cmp r12,T_FINDBYTES
    jbe 4f
    cmp r12,T_CMPBYTES
    jb stream_policy
    cmp r12,T_WRAP_SUM64
    ja stream_policy
4:
    cmp r12,T_SPAWN
    jb .Ltb_classic
    cmp r12,T_GETENV
    ja .Ltb_classic
    call t_proc_init
    sub r12,T_SPAWN-35
    jmp 7f
.Ltb_classic:
    cmp r12,T_CREATE
    jb .Ltb_older
    cmp r12,T_MKDIR
    ja .Ltb_json
    call t_files_init
    sub r12,T_CREATE-41
    jmp 7f
.Ltb_json:
    cmp r12,T_JSONWRITE
    ja .Ltb_older
    # Defer schema generation until the record operand is known.
    sub r12,T_JSON-49
    jmp 7f
.Ltb_older:
    cmp r12,T_CLAIMPAIR
    jne 1f
    cmp qword ptr [allow_workers],1
    jne claim_policy
    cmp qword ptr [t_main],0
    jne claim_policy
    mov r12d,TB_CLAIMPAIR
    jmp .Ltb_signature
1:
    cmp r12,T_ARGC
    je 5f
    cmp r12,T_ARG
    jne 6f
5:  mov qword ptr [t_argv_used],1
6:
    cmp r12,T_UTF8
    jne 6f
    mov r12d,34
    jmp 7f
6:  cmp r12,T_SADBYTES
    jne 6f
    mov r12d,33
    jmp 7f
6:  cmp r12,T_RADIX64
    jne 6f
    mov r12d,32
    jmp 7f
6:  cmp r12,T_PARSE64S
    jne 1f
    mov r12d,31
    jmp 7f
1:  cmp r12,T_PARSE64
    jne 2f
    mov r12d,TB_PARSE64
    jmp 7f
2:
    cmp r12,T_CMPBYTES
    jb 8f
    cmp r12,T_WRAP_SUM64
    jbe 1f
    cmp r12,T_GET32S
    je .Ltb_map
    cmp r12,T_PUT32S
    je .Ltb_map
    cmp r12,T_RESET32
    ja task_syntax
.Ltb_map:
    call t_map_operation
    xor eax,eax
    done
1:  sub r12,T_CMPBYTES-27
    jmp 7f
8:
    cmp r12,T_OFFER
    je .Ltb_pool
    cmp r12,T_POLL
    jne .Ltb_normal
.Ltb_pool:
    cmp qword ptr [allow_workers],1
    jne workers_policy
    sub r12,T_OFFER-25
    cmp r12,25
    jne 6f
    or qword ptr [pool_seen],2
    jmp 7f
6:  or qword ptr [pool_seen],4
    jmp 7f
.Ltb_normal:
    cmp r12,T_PUTNUM
    jne 6f
    mov r12d,23
    jmp 7f
6:
    cmp r12,T_COPYBYTES
    jb .Ltb_other
    cmp r12,T_CHILDDIR
    ja task_syntax
    sub r12,T_COPYBYTES-15
    jmp 7f
.Ltb_other:
    cmp r12,T_NET
    jne 6f
    cmp qword ptr [allow_net],1
    jne task_net
    mov r12d,14
    jmp 7f
6:  cmp r12,T_PUT
    jne 8f
    mov r12d,13
    jmp 7f
8:
    sub r12,T_ARGC
7:
.Ltb_signature:
    mov r13,offset t_args
    mov rcx,r12
1:  test rcx,rcx
    jz 3f
2:  inc r13
    cmp byte ptr [r13-1],0
    jne 2b
    dec rcx
    jmp 1b
3:  call next
    cmp qword ptr [tok],46
    jne 1f
    cmp r12,T_ARG-T_ARGC
    je .Ltb_decimal_arg
    mov r13d,offset t_prefix_pair
    cmp r12,27                    # cmpbytes
    je .Ltb_prefix
    cmp r12,33                    # sadbytes
    je .Ltb_prefix
    cmp r12,T_FINDBYTES-T_COPYBYTES+15
    jne task_syntax
    mov r13d,offset t_prefix_find
.Ltb_prefix:
    call next
    call name
    mov rdi,rax
    mov esi,offset t_prefix_name
    call streq
    jne task_syntax
1:  want 40
    # Keep the start local to this argument list across nested calls.
    push [code_end]
    xor r14d,r14d
.Ltb_loop:
    movzx r15d,byte ptr [r13]
    test r15d,r15d
    jz .Ltb_end
    cmp r15d,'P'
    je .Ltb_repeat
    test r14,r14
    jz 1f
    want 44
1:  inc r13
    inc r14
    cmp r15d,111
    jne 6f
    cmp qword ptr [tok],NUM
    jne task_net
    xor edi,edi
    call number
    cmp qword ptr [rax+LO],10
    ja task_net
    mov rdx,[rax+LO]
    mov [t_net_op],rdx
    call push_result
    jmp .Ltb_loop
6:  cmp r15d,110
    jne 8f
    call t_expr
    test rax,rax
    je 9f
    cmp rax,UWORD
    jne need_int
    cmp r12,23
    jne 7f
    mov r12d,24                    # putnum(buf,i,u64)
    jmp 9f
7:
    mov r12d,TB_UNSIGNED_NUMBER
9:  call push_result
    jmp .Ltb_loop
8:  cmp r15d,105
    jne 2f
    push [code_end]
    call t_int
    pop rdi
    call t_opt_argument
    jmp .Ltb_loop
2:  inc r14
    cmp r15d,115
    je 3f
    call t_lookup
    mov rbx,rax
    # Decoder buffers retain their allocation identity through every
    # borrow. Sources may alias each other but never a mutable buffer.
    cmp r12,TB_ZSTDSEQ
    jb .Ltb_noncodec
    cmp r12,TB_HUFFREAD
    ja .Ltb_noncodec
    cmp r14,2
    jne 1f
    push qword ptr [rbx+T_STORAGE]
    jmp .Ltb_bytes
1:  mov rax,[rbx+T_STORAGE]
    cmp [rsp],rax
    je .Ltb_codec_overlap
    cmp r12,TB_ZSTDSEQ
    jne .Ltb_bytes
    cmp r14,4
    jne 2f
    push rax
    jmp .Ltb_bytes
2:  cmp [rsp+8],rax
    je .Ltb_codec_overlap
    jmp .Ltb_bytes
.Ltb_codec_overlap:
    error "E74 byte decoder requires distinct mutable buffers"
.Ltb_noncodec:
    # Compare the original allocation even through reborrows. The
    # second buffer is read-only for parse64s and writable for radix64.
    cmp r12,31
    jb .Ltb_kind
    cmp r12,32
    ja .Ltb_kind
    cmp r15d,'b'
    jne .Ltb_source
    push qword ptr [rbx+T_STORAGE]
    jmp .Ltb_kind
.Ltb_source:
    pop rax
    cmp rax,[rbx+T_STORAGE]
    jne .Ltb_kind
    cmp r12,31
    je task_overlap
    error "E74 radix64 requires distinct output and work buffers"
.Ltb_kind:
    # Keep the destination allocation across the offset expression.
    # Both forms require disjoint source and output, including reborrows.
    cmp r12,51
    jne .Ltb_compact_src
    cmp r15d,'b'
    jne 1f
    push qword ptr [rbx+T_STORAGE]
    jmp .Ltb_bytes
1:  cmp r15d,'p'
    jne .Ltb_record_arg
    cmp qword ptr [rbx+T_KIND],T_WORDS
    jne 2f
    mov r12d,TB_JSON_COMPACT
    mov r13,offset t_compact_args
    mov r15d,'v'
    jmp .Ltb_words
2:  call t_json_init
    pop [t_json_text]
    jmp .Ltb_record_arg
.Ltb_compact_src:
    cmp r12,TB_JSON_COMPACT
    jne 1f
    pop rax
    cmp rax,[rbx+T_STORAGE]
    je json_overlap
    jmp .Ltb_bytes
1:  cmp r12,49
    jb 1f
    cmp r12,50
    ja 1f
    cmp r15d,'q'
    jne 1f
    cmp qword ptr [rbx+T_KIND],T_WORDS
    jne 2f
    add r12d,TB_JSON_SPANS-49
    mov r13,offset t_span_args
    mov r15d,'v'
    jmp .Ltb_words
2:  call t_json_init
1:
.Ltb_record_arg:
    cmp r12,TB_DROPBEFORE
    jae 1f
    cmp r12,49
    jb 1f
    call t_json_operand
    cmp r15d,'p'
    je .Ltb_read
    cmp r15d,'q'
    je .Ltb_write
1:
.Ltb_bytes:
    cmp r15d,119
    je 4f
    cmp r15d,'u'
    je .Ltb_words
    cmp r15d,'v'
    je .Ltb_words
    cmp qword ptr [rbx+T_KIND],T_RECORD
    jne 6f
    cmp r12,T_READ-T_ARGC
    je 5f
    cmp r12,T_WRITE-T_ARGC
    je 5f
6:  cmp qword ptr [rbx+T_KIND],T_BUF
    jne task_buffer
    jmp 5f
4:  cmp qword ptr [rbx+T_KIND],T_WORDS
    jne type_error
    cmp qword ptr [rbx+T_SORT],0
    jne type_error
    mov eax,10
    cmp r12,TB_DISKMETA
    je .Ltb_disk_words
    cmp r12,TB_CHILDDISK
    jne .Ltb_meta_words
.Ltb_disk_words:
    mov eax,7
.Ltb_meta_words:
    cmp [rbx+F_COUNT],rax
    jb task_size
5:  cmp r12,26
    jne 6f
    cmp qword ptr [rbx+F_COUNT],8192
    jb pool_capacity
6:  cmp r15d,'r'
    je .Ltb_read
    cmp r12,14
    jne .Ltb_write
    # Only receive and TLS inspection write the supplied buffer.
    cmp qword ptr [t_net_op],3
    je .Ltb_write
    cmp qword ptr [t_net_op],10
    je .Ltb_write
.Ltb_read:
    call t_access_read
    jmp .Ltb_buffer
.Ltb_write:
    call t_access_write
.Ltb_buffer:
    call t_buf_args
    jmp .Ltb_loop
3:  xor edi,edi
    call t_string
    jmp .Ltb_loop
# Signed word arrays of any length. u reads them and v writes them.
.Ltb_words:
    cmp qword ptr [rbx+T_KIND],T_WORDS
    jne type_error
    cmp qword ptr [rbx+T_SORT],0
    jne type_error
    cmp r15d,'u'
    je .Ltb_read
    jmp .Ltb_write
# As for arg.i64, RBX retains the binding across scalar expressions,
# including nested calls. Emit the same checked read and zero offset
# as the full form, without consuming the next source operand.
.Ltb_repeat:
    call t_access_read
    call t_buf_args
    xor eax,eax
    call t_immediate_arg
    add r14,3
    inc r13
    jmp .Ltb_loop
.Ltb_end:
    cmp r12,TB_ZSTDSEQ
    jb 1f
    cmp r12,TB_HUFFREAD
    ja 1f
    pop rax
    cmp r12,TB_ZSTDSEQ
    jne 1f
    pop rax
1:
    cmp r12,TB_JSON_SPANS
    jb .Ltb_find
    cmp r12,TB_JSON_COMPACT
    ja .Ltb_find
    # Map selects lines or an array. Write selects lines and key order.
    xor eax,eax
    cmp r12,TB_JSON_SPANS
    je .Ltb_json_mode
    cmp qword ptr [tok],44
    jne 1f
    call next
    cmp qword ptr [tok],NUM
    jne task_syntax
    xor edi,edi
    call number
    mov rax,[rax+LO]
    cmp rax,3
    ja task_syntax
    cmp r12,TB_JSON_COMPACT
    je .Ltb_json_mode
    cmp rax,1
    ja task_syntax
1:  cmp r12,TB_JSON_LINES
    jne .Ltb_json_mode
    inc eax                       # internal modes: one, lines, array
    mov r12d,TB_JSON_SPANS
.Ltb_json_mode:
    call literal
    call push_result
    inc r14
.Ltb_find:
    # findbyte accepts one optional integer after its byte. Select
    # the longer adapter only when that operand is present.
    cmp r12,T_FINDBYTE-T_COPYBYTES+15
    jne 1f
    cmp qword ptr [tok],44
    jne 1f
    call next
    call t_int
    call push_result
    inc r14
    mov r12d,TB_FIND_SKIP
1:
    want 41
    pop rdi
    call t_opt_slice_args
    cmp r12,TB_DROPBEFORE
    jae .Ltb_adapter
    cmp r12,49
    jae .Ltb_record_json
.Ltb_adapter:
    mov rdi,r12
    cmp rdi,8
    jb 1f
    inc rdi
1:
.ifndef HEAD_TEST
    # Save only after all operands (including nested calls) are on the
    # private stack. None of these adapters needs the incoming argv
    # register. The adapter itself cannot recursively compile expressions.
    cmp qword ptr [t_mirrors],0
    je 2f
    cmp edi,T_READ-T_ARGC
    je 4f
    cmp edi,19                     # countbyte
    je 4f
    cmp edi,34                     # sadbytes
    jne 2f
4:  push rdi
    xor esi,esi
    call t_transfer
    pop rdi
    push [t_mirrors]
    mov qword ptr [t_mirrors],0
    mov rsi,r14
    mov edx,ebp
    call t_adapter
    pop [t_mirrors]
    mov esi,1
    call t_transfer
    jmp 3f
2:
.endif
    mov rsi,r14
    mov edx,ebp
    call t_adapter
    jmp 3f
.Ltb_record_json:
    call t_json_call
3:
    xor eax,eax
    cmp r12,29
    jne 1f
    mov eax,UWORD
    done
1:  cmp r12,8
    sete al
    done

# arg.i64(b,i) expands to parse64(b,0,arg(i,b)). The normal arg
# dispatch has checked the target and marked the entry stack in use.
.Ltb_decimal_arg:
    test ebp,ebp
    jnz task_handler              # recover the two failures separately
    call next
    want T_I64
    want 40
    call t_lookup
    mov rbx,rax
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne task_buffer
    call t_access_read
    call t_buf_args
    xor eax,eax
    call t_immediate_arg
    want 44
    push [code_end]
    call t_int
    pop rdi
    call t_opt_argument
    want 41
    call t_access_write
    call t_buf_args
    mov edi,T_ARG-T_ARGC
    mov esi,3
    call t_io_call
    call push_result
    mov r12d,TB_PARSE64
    mov r14d,4
    jmp .Ltb_adapter

# Map storage cannot escape through a scalar or a byte adapter. Check the
# effect before evaluating either scalar, then emit the hidden address.
t_map_operation:
    call next
    want 40
    call t_lookup
    mov rbx,rax
    cmp qword ptr [rbx+T_KIND],T_MAP32
    jne task_map
    cmp r12,T_GET32S
    je .Lmap_queries
    cmp r12,T_PUT32
    jae 1f
    call t_access_read
    cmp r12,T_COUNT32
    je 3f
    jmp 2f
1:  call t_access_write
    cmp r12,T_PUT32S
    je .Lmap_rows
2:  want 44
    call t_int
    cmp r12,T_GET32
    jne 5f
    cmp qword ptr [tok],44
    jne 4f
    # An explicit miss value consumes the absent-key case. A malformed
    # key must still trap. Capture the fallback only after the key.
    test ebp,ebp
    jnz task_handler
    mov r14,[code_end]
    mov r15,r8                     # key shape, independent of the fallback
    call push_result
    call next
    call t_int
    want 41
    dual TFALLBACK32,0x49,0x89,0xc2,0x5a
    cmp qword ptr [t_opt],0
    jne t_map_default
    mov ebp,1
    call t_map_call
    dual TRANGE32,0x48,0x83,0xf8,0xde,0x0f,0x84
    call t_reject
    dual TMISS32,0x48,0x83,0xf8,0xfe,0x49,0x0f,0x44,0xc2
    ret
5:  cmp r12,T_PUT32
    jne 4f
    call push_result
    want 44
    call t_int
    dual TVAL32,0x48,0x89,0xc1,0x5a
    jmp 3f
4:  dual TKEY32,0x48,0x89,0xc2
3:  want 41
    jmp t_map_call

# Pack two buffer descriptors and five checked scalars on the task
# stack. Preserve the map binding and the underlying allocation id on
# the compiler stack while compiling nested argument expressions.
.Lmap_queries:
    call t_access_read
    push rbx
    want 44
    call t_lookup
    mov rbx,rax
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne task_buffer
    call t_access_write
    push qword ptr [rbx+T_STORAGE]
    call t_buf_args
    want 44
    call t_int
    call push_result
    want 44
    call t_lookup
    mov rbx,rax
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne task_buffer
    call t_access_read
    pop rax
    cmp rax,[rbx+T_STORAGE]
    jne 1f
    error "E74 get32s requires distinct input and output buffers"
1:  call t_buf_args
    .rept 4
        want 44
        call t_int
        call push_result
    .endr
    want 41
    pop rbx
    jmp t_map_call

# Evaluate source, start, count and stride in order. The two hidden
# capacities come from declarations, including through reborrows.
.Lmap_rows:
    push rbx
    want 44
    call t_lookup
    mov rbx,rax
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne task_buffer
    call t_access_read
    call t_buf_args
    .rept 3
        want 44
        call t_int
        call push_result
    .endr
    want 41
    dual TPOP6,0x41,0x5a
    dual TPOP5,0x41,0x59
    dual TPOP4,0x41,0x58
    dual TPOP3,0x59
    dual TPOP2,0x5a
    pop rbx
    jmp t_map_call
