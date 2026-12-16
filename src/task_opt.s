.equ T_INDEX_OFFSET,22             # final checked signed imm8 add or subtract
# Optional task backend. The direct backend remains the reference.
# All transformations run on compiler-owned instructions or typed shapes.
.bss
t_opt: .quad 0
.text

# Signed offsets into the private frame. AArch64 can reach all arguments
# with scaled LDR and the first 32 locals with unscaled LDUR/STUR.
t_opt_load:
    cmp qword ptr [t_opt],0
    je load_slot
    cmp qword ptr [arm_target],0
    je load_slot
    cmp rax,-256
    jl load_slot
    test rax,rax
    js 1f
    shl eax,7
    or eax,0xf94003a0
    jmp imm32
1:  mov edx,0xf84003a0
    jmp .Lopt_frame
t_opt_store:
    cmp qword ptr [t_opt],0
    je store_slot
    cmp qword ptr [arm_target],0
    je 1f
    cmp rax,-256
    jl store_slot
    mov edx,0xf80003a0
.Lopt_frame:
    and eax,511
    shl eax,12
    or eax,edx
    jmp imm32
1:  movsx rdx,al
    cmp rdx,rax
    jne store_slot
    shl eax,24
    or eax,0x458948
    jmp imm32

# Every task error edge ends in an inverse conditional skip of exactly
# eight bytes followed by a B to the same error handler. Relax it only
# when the handler is in range of the original conditional instruction.
t_opt_reject:
    mov rdi,[code_end]
    sub rdi,4
    mov rax,[t_error]
    sub rax,rdi
    cmp rax,-1048576
    jl t_long_reject
    push rdx
    mov edx,[rdi]
    and edx,-16
    cmp edx,0x54000040             # b.cond .+8
    jne 1f
    mov edx,[rdi]
    and edx,15
    cmp edx,14
    jae 4f
    xor edx,1
    or edx,0x54000000
    jmp 3f
1:  mov edx,[rdi]
    and edx,0x7effffe0
    cmp edx,0x34000040             # cbz or cbnz .+8
    jne 2f
    mov edx,[rdi]
    and edx,0xff00001f
    xor edx,0x01000000
3:  shl eax,3
    and eax,0x00ffffe0
5:  or eax,edx
    mov [rdi],eax
    pop rdx
    ret
2:  cmp rax,-32768
    jl 4f
    and edx,0x7e07ffe0
    cmp edx,0x36000040             # tbz or tbnz .+8
    jne 4f
    mov edx,[rdi]
    and edx,0xfff8001f
    xor edx,0x01000000
    shl eax,3
    and eax,0x0007ffe0
    jmp 5b
4:  pop rdx
    jmp t_long_reject

# A signed sum a + byte cannot underflow. Any positive signed overflow
# sets the high bit, so the unsigned capacity test at the same read must
# reject it. A store could run an effectful RHS before its capacity test.
# Never apply this rule to a store or to an intermediate calculation.
t_opt_index_sum:
    mov rdi,[code_end]
    cmp qword ptr [arm_target],0
    jne 1f
    cmp word ptr [rdi-6],0x800f
    jne 3f
    movsxd rax,dword ptr [rdi-4]
    add rax,rdi
    cmp rax,[t_error]
    jne 3f
    sub qword ptr [code_end],6
    ret
1:  cmp dword ptr [rdi-8],0xab010000  # adds x0,x0,x1
    jne 3f
    mov eax,[rdi-4]
    and eax,0xff00001f
    cmp eax,0x54000006                # b.vs
    jne 3f
    sub qword ptr [code_end],4
3:  ret

# The previous typed atom was a sign-extended literal. Use exactly the
# same signed 8-bit extension for compact x86 arithmetic and compares.
t_opt_small:
    mov [code_end],r15
    shl eax,24
    cmp r14d,4
    ja 1f
    or eax,0xf88348
    call imm32
    jmp .Lte_setcc
1:  cmp dword ptr [r13],43
    jne 2f
    or eax,0xc08348
    jmp .Lsmall_offset
2:  cmp dword ptr [r13],45
    jne 3f
    or eax,0xe88348
    jmp .Lsmall_offset
3:  or eax,0xc06b48
    jmp .Lsmall_checked
.Lsmall_offset:
    # Tag a complete signed add or subtract by an imm8. Retain
    # existing unit-step shapes for assignment and loop recognition.
    cmp r9,13
    je .Lsmall_checked
    cmp qword ptr [rsp],0
    jne .Lsmall_checked
    mov qword ptr [rsp],T_INDEX_OFFSET
.Lsmall_checked:
    # A byte times a signed imm8, or their sum or difference, fits i64.
    cmp r9,13
    jne .Lte_checked
    call imm32
    jmp .Lte_more

# AArch64 can combine a right register read with the operation itself.
# Match the complete push and one MOV from a live register bank. The left
# expression has already completed, even on a checked or effectful path.
.section .rodata
.balign 4
opt_arm_words: .long 0xaa000000,0xca000000,0,0x8b000000,0xcb000000,0x9b007c00
.text
t_opt_word:
    lea rdx,[r14+8]
    cmp rdx,[code_end]
    jne 5f
    cmp dword ptr [r14],0xf81f8f80
    jne 5f
    mov ecx,[r14+4]
    and ecx,0xffe0ffff
    cmp ecx,0xaa0003e0
    jne 5f
    movzx ecx,byte ptr [r14+6]
    sub ecx,4
    cmp ecx,10
    ja 5f
    cmp ecx,4
    je 5f                          # x8 is outside the register bank
    mov eax,0x8a000000
    cmp r12,T_BIT
    je 1f
    lea rdx,[r12-T_BOR]
    cmp rdx,T_WRAP_MUL-T_BOR
    ja 5f
    mov eax,[opt_arm_words+rdx*4]
    test eax,eax
    jz 5f
1:  movzx edx,byte ptr [r14+6]
    shl edx,16
    or eax,edx
    mov [code_end],r14
    # A complete left register read can supply Rn as well.
    lea rdx,[rbp+4]
    cmp rdx,r14
    jne 2f
    mov ecx,[rbp]
    and ecx,0xffe0ffff
    cmp ecx,0xaa0003e0
    jne 2f
    movzx ecx,byte ptr [rbp+2]
    shl ecx,5
    or eax,ecx
    mov [code_end],rbp
2:  call imm32
    mov eax,1
    ret
5:  xor eax,eax
    ret

# A complete scalar assignment may name its final register directly.
# Invalidate the old binding's range even when the new value is zero.
# Preserve the direct path's inputs on failure. Carry signals success.
t_opt_bind:
    cmp qword ptr [t_mirrors],0
    je .Lopt_no
    call t_live_slot
    jae .Lopt_no
    cmp r8b,11
    je .Lopt_word_load
    cmp r8,15
    je .Lopt_word_load
    cmp r8,13
    je .Lopt_byte_load
    mov r8,[code_end]
    sub r8,rdi
    cmp qword ptr [arm_target],0
    jne .Lopt_arm_bind
    lea rdx,[rcx+rcx*2+mirror_write]
    movzx r9d,byte ptr [rdx]
    and r9d,1
    movzx r10d,byte ptr [rdx+2]
    and r10d,7
    cmp r8,39
    je .Lopt_self
    cmp r8,16
    je .Lopt_self
    cmp r8,23
    je .Lopt_self
    cmp r8,7
    jne .Lopt_double
    mov edx,[rdi]
    and edx,0xffffff
    cmp edx,0x858b48
    je .Lopt_reload
    cmp edx,0xc0c748
    jne .Lopt_no
    cmp dword ptr [rdi+3],0
    je .Lopt_zero
    or [rdi],r9b
    or [rdi+2],r10b
    jmp .Lopt_yes
.Lopt_zero:
    test r9d,r9d
    jz 1f
    mov byte ptr [rdi],0x45
    inc rdi
1:  lea edx,[r10+r10*8+0xc0]
    mov byte ptr [rdi],0x31       # xor r32,r32 zero-extends
    mov [rdi+1],dl
    lea rdx,[rdi+2]
    mov [code_end],rdx
    jmp .Lopt_yes
.Lopt_reload:
    shl r9d,2
    shl r10d,3
    or [rdi],r9b
    or [rdi+2],r10b
    movsx edx,byte ptr [rdi+3]
    cmp edx,[rdi+3]
    jne .Lopt_yes
    xor byte ptr [rdi+2],0xc0     # disp32 to disp8
    sub qword ptr [code_end],3
    jmp .Lopt_yes

# These reductions require the complete signed expression to begin
# with MOV RAX,destination. Keep the old range invalidation on success.
.Lopt_self:
    test rsi,rsi
    jnz .Lopt_no
    lea rdx,[rcx+rcx*2]
    mov r11d,[mirror_read+rdx]
    xor r11d,[rdi]
    test r11d,0xffffff
    jnz .Lopt_no
    cmp r8,39
    je .Lopt_acc_byte
    cmp r8,23
    je .Lopt_affine
    # Match all 13 bytes of CQO, SHR RDX,63, ADD RAX,RDX, SAR RAX,1.
    # The two overlapping reads agree on the three shared bytes.
    movabs r11,0x01483feac1489948
    cmp [rdi+3],r11
    jne .Lopt_no
    movabs r11,0x01f8c148d001483f
    cmp [rdi+8],r11
    jne .Lopt_no
    # Subtract the sign word (0 or -1) before the arithmetic shift.
    or r9b,0x48
    mov [rdi+5],r9b
    mov byte ptr [rdi+6],0x29
    or r10b,0xd0
    mov [rdi+7],r10b
    mov [rdi+8],r9b
    mov byte ptr [rdi+9],0xd1
    or r10b,0x28
    mov [rdi+10],r10b
    add rdi,11
    mov [code_end],rdi
    jmp .Lopt_yes

# x += bytes[i] or x -= bytes[i]. The old x is live until after the
# checked byte load, even if x itself supplies the index. The task
# overflow exit is terminal, so it cannot observe the wrapped register.
.Lopt_acc_byte:
    cmp byte ptr [rdi+3],0x50
    jne .Lopt_no
    mov edx,[rdi+4]
    and edx,0xf8fffe
    cmp edx,0xf88148
    jne .Lopt_no
    cmp word ptr [rdi+11],0x830f
    jne .Lopt_no
    movsxd rdx,dword ptr [rdi+13]
    lea rdx,[rdi+rdx+17]
    cmp rdx,[t_error]
    jne .Lopt_no
    mov edx,[rdi+17]
    and edx,0xfffffffd
    cmp edx,0x84b60f41
    jne .Lopt_no
    # Reconstruct the guarded register and match both SIB and REX.X.
    movzx edx,byte ptr [rdi+6]
    and edx,7
    test byte ptr [rdi+4],1
    jz 1f
    add edx,8
1:  mov r11d,0x7fc8                # RBX, RSI, RDI and R8 through R14
    bt r11d,edx
    jnc .Lopt_no
    shl edx,3
    and dl,0x38
    or dl,7
    cmp dl,[rdi+21]
    jne .Lopt_no
    mov dl,[rdi+4]
    add dl,dl
    xor dl,[rdi+17]
    test dl,2
    jne .Lopt_no
    cmp dword ptr [rdi+26],0x58c18948
    jne .Lopt_no
    mov edx,[rdi+30]
    cmp edx,0x0fc82948
    je 1f
    cmp edx,0x0fc80148
    jne .Lopt_no
1:  cmp byte ptr [rdi+34],0x80
    jne .Lopt_no
    movsxd rdx,dword ptr [rdi+35]
    lea rdx,[rdi+rdx+39]
    cmp rdx,[t_error]
    jne .Lopt_no
    # Drop MOV/PUSH before the guard and MOV/POP before the operation.
    # Adjust each relative branch by the bytes removed before its end.
    add dword ptr [rdi+13],4
    add dword ptr [rdi+35],8
    or r9b,0x48
    mov [rdi+30],r9b
    or r10b,0xc0
    mov [rdi+32],r10b
    mov qword ptr [t_bounds+rcx*8],0
    lea rsi,[rdi+4]
    mov ecx,22
    rep movsb
    add rsi,4
    mov ecx,9
    rep movsb
    mov [code_end],rdi
    stc
    ret

# x = x*k + b with positive imm8 operands and both overflow branches
# targeting the original error handler. Keep the product check first.
.Lopt_affine:
    mov r11d,[rdi+3]
    and r11d,0xffffff
    cmp r11d,0xc06b48
    jne .Lopt_no
    cmp word ptr [rdi+7],0x800f
    jne .Lopt_no
    mov r11d,[rdi+13]
    and r11d,0xffffff
    cmp r11d,0xc08348
    jne .Lopt_no
    cmp word ptr [rdi+17],0x800f
    jne .Lopt_no
    movsxd r11,dword ptr [rdi+9]
    lea r11,[rdi+r11+13]
    cmp r11,[t_error]
    jne .Lopt_no
    movsxd r11,dword ptr [rdi+19]
    lea r11,[rdi+r11+23]
    cmp r11,[t_error]
    jne .Lopt_no
    movsx r11d,byte ptr [rdi+6]
    cmp r11d,2
    jl .Lopt_no
    cmp byte ptr [rdi+16],0
    jle .Lopt_no
    # Every successful product is at most MAX - MAX % k.
    push rax
    movabs rax,0x7fffffffffffffff
    xor edx,edx
    div r11
    pop rax
    cmp dl,[rdi+16]
    jb .Lopt_no
    mov byte ptr [rdi],0x48
    test r9d,r9d
    jz 1f
    mov byte ptr [rdi],0x4d
1:  mov byte ptr [rdi+1],0x6b
    lea edx,[r10+r10*8+0xc0]
    mov [rdi+2],dl
    mov [rdi+3],r11b
    mov word ptr [rdi+4],0x800f
    mov edx,[rdi+9]
    add edx,3                      # JO moves three bytes earlier
    mov [rdi+6],edx
    or r9b,0x48
    mov [rdi+10],r9b
    or r10b,0xc0
    mov [rdi+12],r10b
    mov byte ptr [rdi+11],0xff     # inc rN
    add rdi,13
    cmp byte ptr [rdi+3],1
    je 2f
    mov byte ptr [rdi-2],0x83      # add rN,imm8
    mov dl,[rdi+3]
    mov [rdi],dl
    inc rdi
2:  mov [code_end],rdi
    jmp .Lopt_yes

# Complete wrapping double followed by a commutative merge with a
# register or an already checked memory operand. LEA computes 2*x in
# Z/(2^64). A zero displacement also covers R13 as the SIB base.
.Lopt_double:
    cmp rsi,UWORD
    jne .Lopt_no
    cmp r8,9
    je 1f
    cmp r8,14
    jne .Lopt_no
1:  mov edx,[rdi]
    and edx,0xc7ffff
    cmp edx,0xc08948
    je 2f
    cmp edx,0xc0894c
    jne .Lopt_no
2:  mov edx,[rdi]
    xor edx,[rdi+3]
    and edx,0xffffff
    cmp edx,0x8800                # mov then add, same source
    jne .Lopt_no
    movzx r11d,byte ptr [rdi+2]
    shr r11d,3
    and r11d,7
    mov edx,0x48
    test byte ptr [rdi],4
    jz 3f
    or dl,3                       # REX.X and REX.B
3:  cmp r8,9
    jne .Lopt_memory
    mov r8b,[rdi+7]
    cmp r8b,9
    je 4f
    cmp r8b,0x21
    je 4f
    cmp r8b,0x31
    je 4f
    cmp r8b,1
    jne .Lopt_no
4:  mov r8d,r9d
    shl r8d,2
    or r8b,0x48
    cmp r8b,[rdi+6]
    jne .Lopt_no
    lea r8d,[r10*8+0xc0]
    cmp r8b,[rdi+8]
    jne .Lopt_no
    # The old destination is used by the last operation. Double in
    # scratch and merge into that register without a final copy.
    or r9b,0x48
    mov [rdi+6],r9b
    or r10b,0xc0
    mov [rdi+8],r10b
    xor r10d,r10d
    jmp .Lopt_lea
.Lopt_memory:
    mov r8d,[rdi+6]
    and r8d,0xc7ff00fd
    cmp r8d,0xc7840049
    jne .Lopt_no
    mov r8b,[rdi+7]
    cmp r8b,0x0b
    je 1f
    cmp r8b,0x23
    je 1f
    cmp r8b,0x33
    je 1f
    cmp r8b,0x03
    jne .Lopt_no
1:  mov r8b,[rdi+9]
    shr r8b,3
    and r8b,7
    cmp r8b,r10b
    jne 2f
    mov r8b,[rdi+6]
    shr r8b,1
    and r8b,1
    cmp r8b,r9b
    je .Lopt_no                   # old destination still indexes the load
2:  shl r9d,2
    shl r10d,3
    or [rdi+6],r9b
    or [rdi+8],r10b
    or dl,r9b
.Lopt_lea:
    mov [rdi],dl
    mov byte ptr [rdi+1],0x8d
    or r10b,0x44
    mov [rdi+2],r10b
    lea edx,[r11+r11*8]
    mov [rdi+3],dl
    mov byte ptr [rdi+4],0
    lea rsi,[rdi+6]
    add rdi,5
    mov qword ptr [t_bounds+rcx*8],0
    mov rcx,[code_end]
    sub rcx,rsi
    rep movsb
    mov [code_end],rdi
    stc
    ret

.Lopt_arm_bind:
    cmp r8,4
    jne .Lopt_no
    mov edx,[rdi]
    test edx,31
    jnz .Lopt_no
    mov r9d,edx
    and r9d,0xffe00000
    cmp r9d,0xd2800000             # movz x0,#imm16
    je 3f
    and edx,0xffe0fc00
    cmp edx,0xaa000000
    je 3f
    cmp edx,0x8a000000
    je 3f
    cmp edx,0xca000000
    je 3f
    cmp edx,0x8b000000
    je 3f
    cmp edx,0xcb000000
    je 3f
    cmp edx,0x9b007c00
    jne .Lopt_no
3:  mov dl,[mirror_arm+rcx]
    or [rdi],dl
.Lopt_yes:
    mov qword ptr [t_bounds+rcx*8],0
    stc
    ret
.Lopt_no:
    clc
    ret

# The shape identifies a complete, checked read. Only change the final
# instruction's destination. The old index is read before writeback, even
# when the register allocator recycles its slot for the result.
.Lopt_word_load:
    mov r8,[code_end]
    cmp qword ptr [arm_target],0
    jne 1f
    lea rdx,[r8-8]
    jmp .Lopt_loaded
1:  mov edx,[r8-4]
    and edx,0xffe0ffff
    cmp edx,0xf8607840
    jne .Lopt_no
    jmp .Lopt_arm_loaded
.Lopt_byte_load:
    mov r8,[code_end]
    cmp qword ptr [arm_target],0
    jne 1f
    lea rdx,[r8-9]
    jmp .Lopt_loaded
1:  mov edx,[r8-4]
    and edx,0xffe0ffff
    cmp edx,0x38606840
    jne .Lopt_no
.Lopt_arm_loaded:
    mov dl,[mirror_arm+rcx]
    or [r8-4],dl
    jmp .Lopt_yes
.Lopt_loaded:
    cmp rdx,rdi
    jb .Lopt_no
    lea r9,[rcx+rcx*2+mirror_write]
    movzx r10d,byte ptr [r9]
    and r10d,1
    shl r10d,2
    or [rdx],r10b
    mov dl,[r9+2]
    shl dl,3
    or [r8-6],dl
    jmp .Lopt_yes

# A store with a single, literal RHS cannot perform an effect or
# trap before the destination check. Match the complete RHS. Reuse the
# ordinary late guard and the same index encoding as a variable store.
t_opt_constant_store:
.ifndef LEAF_ONLY
    cmp qword ptr [arm_target],0
    jne 2f
    lea rax,[r15+7]
    cmp rax,[code_end]
    jne 3f
    cmp word ptr [r15],0xc748
    jne 3f
    cmp byte ptr [r15+2],0xc0
    jne 3f
    mov eax,[r15+3]
    cmp qword ptr [rbx+T_KIND],T_WORDS
    je 1f
    cmp eax,255
    ja 3f                           # keep the ordinary checked failure
    push rax
    mov [code_end],r15
    call t_index_guard
    emit 0x41,0xc6,0x84,0x07        # mov byte ptr [r15+index+disp32],imm8
    call .Lindex_word
    pop rax
    emit 0
    mov [rdi-1],al
    stc
    ret
1:  push rax
    mov [code_end],r15
    call t_index_guard
    emit 0x49,0xc7,0x84,0xc7
    call .Lindex_word
    pop rax
    call imm32
    stc
    ret
2:  cmp qword ptr [rbx+T_KIND],T_WORDS
    jne 3f
    lea rax,[r15+4]
    cmp rax,[code_end]
    jne 3f
    cmp dword ptr [r15],0xd2800000 # movz x0,#0
    jne 3f
    mov [code_end],r15
    call t_index_guard
    call t_address
    mov eax,0xf820785f             # str xzr,[x2,xN,lsl #3]
    call .Larm_index_finish
    stc
    ret
.endif
3:  clc
    ret


# The zero check has already passed. DIV on nonnegative u32 inputs
# returns the signed result in EAX and EDX, both zero extended. Clear
# EDX again to break the dependency on the width test. Only MIN / -1
# can overflow IDIV. Negation detects it for both quotient and remainder.
t_opt_divide:
    mov esi,offset .Ldivide_start
    mov ecx,.Ldivide_end-.Ldivide_start
    call append_code
    call t_reject
    cmp dword ptr [r13],47
    je 1f
    emit 0x48,0x89,0xd0            # mov rax,rdx
1:  ret

.pushsection .rodata
.Ldivide_start:
    mov rdx,rax
    or rdx,rcx
    shr rdx,32
    jnz .Ldivide_wide
    xor edx,edx
    div ecx
    jmp .Ldivide_done
.Ldivide_wide:
    cmp rcx,-1
    je .Ldivide_neg
    cqo
    idiv rcx
    jmp .Ldivide_done
.Ldivide_neg:
    xor edx,edx
    neg rax
    .byte 0x0f,0x80                # jo task error
.Ldivide_end:
.set .Ldivide_done,.+4
.popsection

# A complete signed literal or static length can go straight onto the
# private argument stack. Require one entire sign-extended MOV, never
# an instruction suffix. An adapter consumes arguments from memory.
t_opt_argument:
    cmp qword ptr [wasm_target],0
    jne ws_argument
    cmp qword ptr [t_opt],0
    je push_result
    cmp qword ptr [arm_target],0
    jne push_result
    cmp r8,7
    je 1f
    cmp r8d,8
    jne push_result
1:  lea rax,[rdi+7]
    cmp rax,[code_end]
    jne push_result
    mov eax,[rdi]
    and eax,0xffffff
    cmp eax,0xc0c748
    jne push_result
    mov [code_end],rdi
    mov eax,[rdi+3]
t_push_constant:
    add qword ptr [stack_budget],8
    movsx ecx,al
    cmp ecx,eax
    jne 1f
    emit 0x6a,0
    mov [rdi-1],al
    ret
1:  emit 0x68
    jmp imm32

# Optimized x86-64 slice calls can prepare arguments in their final
# registers. Match the entire argument sequence before replacing any
# bytes, including the compiler-owned address and extent arguments.
.section .rodata
# RDI, RSI, RDX, RCX, R8, R9, R10. Low three bytes are the prefix
# of LEA reg,[r15+disp32]. High byte is the MOV reg32,imm32 opcode.
.Lslice_regs:
    .long 0xbfbf8d49,0xbeb78d49,0xba978d49,0xb98f8d49
    .long 0xb8878d4d,0xb98f8d4d,0xba978d4d
.text
t_opt_slice_args:
.ifdef TASK_SHIFT
    mov qword ptr [order_args],0
.endif
    cmp qword ptr [t_opt],0
    je .Lslice_arg_skip
    mov rax,[arm_target]
    or rax,[wasm_target]
    or rax,[t_mirrors]
    or rax,[stream_mode]
    jnz .Lslice_arg_skip
    # Copy and search, comparison and word reductions, SAD and UTF-8.
    cmp r12,15
    jb .Lslice_arg_skip
    cmp r12,18
    jbe .Lslice_arg_try
    cmp r12,27
    jb .Lslice_arg_skip
    cmp r12,30
    jbe .Lslice_arg_try
    cmp r12,33
    jb .Lslice_arg_skip
    cmp r12,34
    ja .Lslice_arg_skip
.Lslice_arg_try:
    test r14,r14
    jz .Lslice_arg_skip
    cmp r14,7
    ja .Lslice_arg_skip
    # At most seven arguments and seven output bytes apiece.
    sub rsp,56
    xor r9d,r9d
    xor r11d,r11d
    mov r10,rdi
    mov rsi,rdi
    mov rdi,rsp
    xor ecx,ecx
.Lslice_arg_next:
    mov r8,[code_end]
    sub r8,rsi
    jb .Lslice_arg_fail
    cmp r8,2
    jb .Lslice_arg_fail
    mov eax,[.Lslice_regs+rcx*4]
    cmp byte ptr [rsi],0x6a
    je .Lslice_arg_small
    cmp r8,5
    jb .Lslice_arg_fail
    cmp byte ptr [rsi],0x68
    je .Lslice_arg_large
    cmp r8,8
    jb .Lslice_arg_fail
    mov edx,[rsi]
    and edx,0xffffff
    cmp edx,0x858b48             # mov rax,[rbp+disp32]
    jne .Lslice_arg_base
    cmp byte ptr [rsi+7],0x50
    jne .Lslice_arg_fail
    # cmpbytes arguments 2 and 5 are the two starts. Require
    # identical eight-byte frame reads in this effect-free list.
    cmp ecx,2
    jne 1f
    mov r11,[rsi]
1:  cmp ecx,5
    jne 2f
    cmp r12,27
    jne 2f
    cmp r11,[rsi]
    jne 2f
    # t_buf_args gives each address an immediate extent. Verify
    # the first LEA and both extent encodings in the scratch list.
    # Keep the smaller extent in ESI. Drop the R8D write and skip
    # the second frame read. Commit the entry change only on success.
    cmp word ptr [rsp],0x8d49
    jne 2f
    cmp byte ptr [rsp+2],0xbf
    jne 2f
    cmp byte ptr [rsp+7],0xbe
    jne 2f
    cmp word ptr [rdi-6],0xb841
    jne 2f
    mov r9d,1
    mov edx,[rdi-4]
    cmp edx,[rsp+8]
    jae 1f
    mov [rsp+8],edx
1:  sub rdi,6
    add rsi,8
    jmp .Lslice_arg_done
2:  mov edx,[rsi+3]
    add rsi,8
    sub eax,0x020201             # LEA form to MOV reg,[rbp+disp32]
    movsx r8d,dl
    cmp r8d,edx
    jne .Lslice_arg_disp
    sub eax,0x400000             # use the same slot with signed disp8
    mov [rdi],eax
    mov [rdi+3],dl
    add rdi,4
    jmp .Lslice_arg_done
.Lslice_arg_base:
    cmp r8,11
    jb .Lslice_arg_fail
    cmp edx,0x978d49             # lea rdx,[r15+disp32]
    jne .Lslice_arg_fail
    cmp dword ptr [rsi+7],0x50d08948 # mov rax,rdx then push rax
    jne .Lslice_arg_fail
    mov edx,[rsi+3]
    add rsi,11
.Lslice_arg_disp:
    mov [rdi],eax
    add rdi,3
    jmp .Lslice_arg_word
.Lslice_arg_small:
    movsx edx,byte ptr [rsi+1]
    add rsi,2
    jmp .Lslice_arg_const
.Lslice_arg_large:
    mov edx,[rsi+1]
    add rsi,5
.Lslice_arg_const:
    # PUSH sign extends. A 32-bit MOV can only replace a nonnegative value.
    test edx,edx
    js .Lslice_arg_fail
    cmp ecx,4
    jb 1f
    mov byte ptr [rdi],0x41
    inc rdi
1:  shr eax,24
    stosb
.Lslice_arg_word:
    mov [rdi],edx
    add rdi,4
.Lslice_arg_done:
    inc ecx
    cmp rcx,r14
    jb .Lslice_arg_next
    cmp rsi,[code_end]
    jne .Lslice_arg_fail
    mov rcx,rdi
    sub rcx,rsp
    sub rsi,r10
    # Keep the original argument space and conservative stack charge.
    cmp rcx,rsi
    ja .Lslice_arg_fail
    mov rdi,r10
    mov rsi,rsp
    rep movsb
    mov [code_end],rdi
    xor r14d,r14d                # adapter has no remaining pops
    test r9d,r9d
    jz .Lslice_arg_fail
.ifdef TASK_SHIFT
    # Both frame reads must use the short form for loop versioning.
    lea rax,[r10+27]
    cmp rdi,rax
    jne 1f
    mov [order_args],r10
1:
.endif
    mov r12d,TB_CMP_SHARED
.Lslice_arg_fail:
    add rsp,56
.Lslice_arg_skip:
    ret
