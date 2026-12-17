# A loop in a task procedure can carry local values in volatile registers.
# R8 through R11, RDI, RSI on x86 and X9 through X14 on ARM do not overlap
# the expression temporaries, buffer base or private stack. Registers
# are authoritative for promoted locals. Keep a write-through control.
.bss
t_mirrors: .quad 0
t_argv_used: .quad 0
.ifndef MIRROR_FRAME
# Each bucket stores the end cursor of the last identifier with that hash.
# Collisions can only prolong lifetimes. Only the first ten entries are
# needed in the allocation tables, regardless of procedure length.
t_last_id: .skip 256*8
t_release: .skip 10*8
t_level: .skip 10*8
.text
t_name_bucket:
    xor edx,edx
1:  movzx ecx,byte ptr [rsi]
    test ecx,ecx
    jz 2f
    imul edx,edx,33
    add edx,ecx
    inc rsi
    jmp 1b
2:  movzx edx,dl
    ret

# Only a declaration can acquire a register. R13 names the new binding,
# RAX its unique frame offset. Evaluate the initializer first, including
# any use of the retiring value. A deeper block can run several times
# per declaration of an outer local, even after its last lexical read.
t_place:
    cmp qword ptr [t_mirrors],2
    jne 5f
    call t_register
    cmp ecx,10
    jb 3f
    xor ecx,ecx
1:  mov rdx,[nesting]
    cmp [t_level+rcx*8],rdx
    jb 2f
    mov rdx,[cursor]
    cmp rdx,[t_release+rcx*8]
    ja 3f
2:  inc ecx
    cmp ecx,10
    jb 1b
    ret
3:  mov rdi,rcx
    mov rsi,r13
    call t_name_bucket
    mov rdx,[t_last_id+rdx*8]
    mov [t_release+rdi*8],rdx
    mov rdx,[nesting]
    mov [t_level+rdi*8],rdx
    lea rax,[rdi*8+8]
    neg rax
5:  ret
.endif
.text

# Use the lexer itself for balanced braces, comments, and call boundaries.
# No speculative parse or byte search. Stop at the first disqualifying
# token and restore the scanner, including the identifier arena.
t_classify:
    cmp qword ptr [wasm_target],0
    je 8f
    mov qword ptr [t_mirrors],0
    ret
8:
.ifdef FRAME_ONLY
    # Internal differential build. Keep the original checked frame lowering.
    ret
.endif
    mov qword ptr [t_mirrors],0
    cmp qword ptr [tok],123
    jne 9f
    save
    push [cursor]
    push [tok]
    push [lexeme]
    push [line]
    push [here]
    push [last_line]
.ifndef MIRROR_FRAME
    mov edi,offset t_last_id
    xor eax,eax
    mov ecx,256
    rep stosq
.endif
    mov r12,[heap]
    mov ebx,1
    xor r13d,r13d
    xor r15d,r15d
1:  mov r14,[tok]
    mov [heap],r12
    call next
    mov rax,[tok]
    test eax,eax
    jz 8f
.ifndef HEAD_TEST
.ifndef ARGUMENT_SCALAR_FILL
    # A descending frame loop can become a checked REP store. Record
    # a possible countdown (while ID > ...) without consuming tokens.
    btr r13d,4
    jnc .Lhead_id
    cmp eax,62
    jne .Lhead_id
    or r13d,32
.Lhead_id:
    cmp r14,T_WHILE
    jne .Lhead_done
    cmp eax,ID
    jne .Lhead_done
    or r13d,16
.Lhead_done:
.endif
.endif
.ifndef MIRROR_FRAME
    cmp eax,ID
    jne .Lnot_name
    mov rsi,[lexeme]
    call t_name_bucket
    mov rax,[cursor]
    mov [t_last_id+rdx*8],rax
    jmp 1b
.Lnot_name:
.endif
    cmp eax,T_WHILE
    jne 2f
    # Bit zero records a loop. Bit one records another loop in a block.
    test r13d,1
    jz .Lfirst_while
    cmp ebx,1
    jbe .Lfirst_while
    or r13d,2
.Lfirst_while:
    or r13d,1
    jmp 1b
2:  cmp eax,LET
    je 6f
    cmp eax,T_VAR
    jne 7f
    cmp r14,ID                      # borrow var needs no register
    je 1b
6:  inc r15d
    jmp 1b
7:  cmp eax,T_BIT
    je 1b
    cmp eax,T_BITCAST_I64
    je 1b
    cmp eax,T_BITCAST_U64
    je 1b
    cmp eax,T_LOAD32
    je 1b
    cmp eax,T_STORE32
    je 1b
    cmp eax,T_SHR
    je 1b
    cmp eax,T_USHR
    jb 5f
    cmp eax,T_SQRT
    jbe 1b
5:
.ifdef TASK_SHIFT
    # The optimized left shift uses only expression scratch registers.
    cmp eax,T_SHL
    jne 6f
    cmp qword ptr [t_opt],0
    jne 1b
6:
.endif
.ifndef HEAD_TEST
    # Only adapters with matching transfers qualify.
    cmp qword ptr [t_opt],0
    je 6f
    cmp eax,T_ARGC
    je .Luse_argv
    cmp eax,T_ARG
    jne .Ltry_line
.Luse_argv:
    or r13d,4
    jmp 1b
.Ltry_line:
    cmp eax,T_NUMBER
    je .Luse_line
    cmp eax,T_BYTE
    je .Luse_line
    cmp eax,T_SAY
    jne .Lother_io
.Luse_line:
    or r13d,8
    jmp 1b
.Lother_io:
    cmp eax,T_READ
    je 1b
    cmp eax,T_COUNTBYTE
    je 1b
    cmp eax,T_SADBYTES
    je 1b
6:
.endif
    # Other adapter calls, try, inline I/O and the direct x86 shift using RSI.
    cmp eax,T_ARGC
    jae 8f
.ifdef LEAF_ONLY
    cmp eax,40
    jne 3f
    cmp r14,ID
    je 8f
    jmp 1b
.endif
3:  cmp eax,123
    jne 4f
    inc ebx
    jmp 1b
4:  cmp eax,125
    jne 1b
    dec ebx
    jnz 1b
    test r13d,1
    jz 8f
    test r13d,12
    jz .Lbanks
    # Require argv and a second loop below the outermost block.
    # R13 and R14 must stay available for the original entry stack.
    test r13d,32
    jz .Largument_bank
    cmp qword ptr [arm_target],0
    je 8f
.Largument_bank:
    and r13d,6
    cmp r13d,6
    jne 8f
    mov r13d,1
    jmp 6f
.Lbanks:
    mov r13d,1
.ifndef BASE_LOOPS
    cmp r15d,6
    jbe 6f
    # The second x86 bank borrows R13 and R14. A call to an earlier
    # procedure may need the network adapter or the original argv, even
    # through other callees. Keep both registers intact in that case.
    cmp qword ptr [arm_target],0
    jne 5f
    cmp qword ptr [t_argv_used],0
    jne 6f
    cmp qword ptr [allow_net],0
    jne 6f
5:  inc r13d
.endif
6:  mov [t_mirrors],r13
8:  mov [heap],r12
    pop [last_line]
    pop [here]
    pop [line]
    pop [lexeme]
    pop [tok]
    pop [cursor]
    done
9:  ret

# A second bank is useful only when more than six locals occur. The
# private ARM task ABI has four more scratch registers. On x86 keep
# the incoming callee-saved values below the whole frame until return.
t_bank_enter:
    cmp qword ptr [t_mirrors],2
    jne 1f
    cmp qword ptr [arm_target],0
    jne 1f
    add qword ptr [stack_budget],32
    emit 0x53,0x41,0x54,0x41,0x55,0x41,0x56
1:  ret
t_bank_leave:
    cmp qword ptr [t_mirrors],2
    jne 1f
    cmp qword ptr [arm_target],0
    jne 1f
    emit 0x41,0x5e,0x41,0x5d,0x41,0x5c,0x5b
1:  ret

# A new producer of calls or implicit scratch registers must also be
# excluded by the classifier. Fail closed if the two paths disagree.
t_clobber:
    cmp qword ptr [t_mirrors],0
    jne .Lbad_mirrors
    ret
.Lbad_mirrors:
    error "E88 invalid register lifetime in task lowering"

# Input RAX is a signed slot offset. Return the index in RCX and
# carry for the six registers allowed in compact expression shapes.
t_register:
    mov rcx,rax
    neg rcx
    shr rcx,3
    dec rcx
    cmp rcx,6
    ret

.section .rodata
# Each row holds one complete three-byte instruction.
mirror_read:
    .byte 0x4c,0x89,0xc0, 0x4c,0x89,0xc8, 0x4c,0x89,0xd0
    .byte 0x4c,0x89,0xd8, 0x48,0x89,0xf8, 0x48,0x89,0xf0
    .byte 0x48,0x89,0xd8, 0x4c,0x89,0xe0, 0x4c,0x89,0xe8, 0x4c,0x89,0xf0
mirror_write:
    .byte 0x49,0x89,0xc0, 0x49,0x89,0xc1, 0x49,0x89,0xc2
    .byte 0x49,0x89,0xc3, 0x48,0x89,0xc7, 0x48,0x89,0xc6
    .byte 0x48,0x89,0xc3, 0x49,0x89,0xc4, 0x49,0x89,0xc5, 0x49,0x89,0xc6
mirror_arm: .byte 9,10,11,12,13,14,4,5,6,7
.text
.ifndef LEAF_ONLY
# Every promoted slot still owns eight bytes of private frame space.
# Spill only after all arguments (including nested calls) are complete.
# Neither the arguments nor the return register overlap these transfers.
# ESI is zero for save and one for restore. Slot count is unchanged by
# the call itself. A recycled name uses its register's original slot.
t_transfer:
    cmp qword ptr [t_mirrors],0
    je 5f
    mov ecx,6
    cmp qword ptr [t_mirrors],2
    jne 1f
    mov ecx,10
1:  mov rdx,[framesize]
    shr rdx,3
    cmp rcx,rdx
    cmova rcx,rdx
    xor r8d,r8d
2:  cmp r8,rcx
    jae 5f
    lea eax,[r8*8+8]
    neg eax
    cmp qword ptr [arm_target],0
    jne 3f
    # mov [rbp+disp8],rN or mov rN,[rbp+disp8]
    shl eax,24
    lea rdx,[r8+r8*2+mirror_read]
    movzx r9d,byte ptr [rdx+2]
    and r9d,56
    or r9d,0x45
    shl r9d,16
    or eax,r9d
    mov al,[rdx]
    mov ah,0x89
    test esi,esi
    jz 4f
    mov ah,0x8b
    jmp 4f
3:  and eax,511
    shl eax,12
    or eax,0xf80003a0              # stur xN,[x29,#disp9]
    or al,[mirror_arm+r8]
    test esi,esi
    jz 4f
    bts eax,22                     # ldur
4:  call imm32
    inc r8
    jmp 2b
5:  ret
.endif
# Compact expression tags use the first six slots.
# Extended indices are recognized from complete native reads separately.
t_live_slot:
    call t_register
    jb 1f
    cmp qword ptr [t_mirrors],2
    jne 2f
    cmp rcx,10
1:  ret
2:  clc
    ret
t_local_read:
    cmp qword ptr [t_mirrors],0
    je t_opt_load
    call t_live_slot
    jae t_opt_load
    cmp qword ptr [arm_target],0
    jne 1f
    lea rsi,[rcx+rcx*2+mirror_read]
    mov ecx,3
    jmp append_code
1:  movzx eax,byte ptr [mirror_arm+rcx]
    shl eax,16
    or eax,0xaa0003e0             # mov x0,xN
    jmp imm32

# Extended locals have no atomic expression tag. Recognize only the
# complete optimized RHS, including the branch to this task's error
# handler. Keep the ordinary assignment on any mismatch or long edge.
# RAX, RCX, RDI, RSI and R8 must survive a failed match.
.ifndef LEAF_ONLY
.ifndef MIRROR_FRAME
.Lextended_step:
    cmp qword ptr [t_opt],0
    je t_bind_write
    cmp qword ptr [t_mirrors],2
    jne t_bind_write
    cmp rcx,10
    jae t_bind_write
    mov r9,[code_end]
    sub r9,rdi
    mov edx,43*256+7
    cmp qword ptr [arm_target],0
    jne .Larm_step
    cmp r9,13
    jne t_bind_write
    mov r9d,[mirror_read+rcx*2+rcx]
    xor r9d,[rdi]
    test r9d,0xffffff
    jnz t_bind_write
    cmp word ptr [rdi+7],0x800f    # jo
    jne t_bind_write
    movsxd r9,dword ptr [rdi+9]
    add r9,[code_end]
    cmp r9,[t_error]
    jne t_bind_write
    cmp dword ptr [rdi+3],0x01c08348  # add rax,1
    je .Lextended_match
    cmp dword ptr [rdi+3],0x01e88348  # sub rax,1
    jne t_bind_write
    jmp .Lextended_down
.Larm_step:
    cmp r9,28
    jne t_bind_write
    movzx r9d,byte ptr [mirror_arm+rcx]
    shl r9d,16
    or r9d,0xaa0003e0              # mov x0,xN
    cmp [rdi],r9d
    jne t_bind_write
    mov r9,0xd2800020f81f8f80      # save x0 and load one
    cmp [rdi+4],r9
    jne t_bind_write
    mov r9,0xf8408780aa0003e1      # mov x1,x0 and restore x0
    cmp [rdi+12],r9
    jne t_bind_write
    mov r9d,[rdi+24]
    and r9d,0xff00001f
    cmp r9d,0x54000006             # b.vs
    jne t_bind_write
    mov r9d,[rdi+24]
    shl r9d,8
    sar r9d,13                    # signed imm19 in words
    movsxd r9,r9d
    lea r9,[rdi+24+r9*4]
    cmp r9,[t_error]
    jne t_bind_write
    cmp dword ptr [rdi+20],0xab010000  # adds x0,x0,x1
    je .Lextended_match
    cmp dword ptr [rdi+20],0xeb010000  # subs x0,x0,x1
    jne t_bind_write
.Lextended_down:
    mov edx,45*256+7
.Lextended_match:
    mov [extended_step],edx
    xor r9d,r9d                    # always check overflow in this bank
    jmp .Lwrite_step
.endif
.endif

# Only a signed self-update by exactly one can use this form. The
# expression shape rules exclude calls, conversions and composite RHSs.
# A successful access proves 0 <= i < capacity <= 2^29, hence either
# step fits i64. Otherwise branch on overflow as in the original code.
t_assign_write:
.ifndef LEAF_ONLY
.ifndef MIRROR_FRAME
    mov dword ptr [extended_step],0
.endif
    test rsi,rsi
    jnz t_bind_write
    cmp qword ptr [t_mirrors],0
    je t_bind_write
    call t_register
.ifdef MIRROR_FRAME
    jae t_bind_write
.else
    jae .Lextended_step
.endif
    lea edx,[rcx+1]
    cmp dl,r8b
    jne t_bind_write
    mov rdx,r8
    shr rdx,8
    cmp rdx,43*256+7
    je 1f
    cmp rdx,45*256+7
    jne t_bind_write
1:  mov r9,[t_bounds+rcx*8]
.Lwrite_step:
    mov [code_end],rdi
    mov qword ptr [t_bounds+rcx*8],0
    cmp qword ptr [arm_target],0
    jne 4f
    movzx eax,byte ptr [mirror_rm+rcx]
    or al,0xc0
    cmp edx,43*256+7
    je 2f
    or al,8
2:  mov r8,rcx
    emit 0x48,0xff,0               # inc or dec rN
    cmp r8,4
    jb 8f
    cmp r8,7
    jb 3f
8:  or byte ptr [rdi-3],1
3:  mov [rdi-1],al
    test r9,r9
    jnz 7f
    emit 0x0f,0x80                 # jo
    jmp t_reject
4:  movzx eax,byte ptr [mirror_arm+rcx]
    mov ecx,eax
    shl ecx,5
    or eax,ecx
    or eax,0x91000400              # add xN,xN,#1
    cmp edx,43*256+7
    je 5f
    bts eax,30                     # sub
5:  test r9,r9
    jnz imm32
    bts eax,29                     # set flags
    call imm32
    mov eax,0x54000047             # b.vc .+8
    call imm32
    jmp t_reject
7:  ret
.endif

# Retarget a complete register-only word expression. The first MOV
# initializes the destination. Each later source must be independent of
# the destination, since the old binding is still visible in the RHS.
# RDI marks the start. RSI is the validated sort. RAX is the slot.
t_bind_write:
    cmp qword ptr [t_opt],0
    je 1f
    call t_opt_bind
    jnc 1f
    ret
1:
.ifndef MIRROR_FRAME
    cmp rsi,UWORD
    jne t_local_write
    cmp qword ptr [arm_target],0
    jne t_local_write
    cmp qword ptr [t_mirrors],0
    je t_local_write
    call t_live_slot
    jae t_local_write
    lea rsi,[rcx+rcx*2+mirror_write]
    movzx r8d,byte ptr [rsi]
    and r8d,1
    movzx r9d,byte ptr [rsi+2]
    and r9d,7
    # Destination as a source would have these REX.R and ModRM.reg bits.
    lea r10d,[r9+r8*8]
    mov rsi,rdi
    mov r11,[code_end]
    sub r11,3
    cmp rsi,r11
    jae t_local_write
    cmp byte ptr [rsi+1],0x89
    jne t_local_write
    jmp .Lchain_mov
.Lchain_next:
    cmp rsi,r11
    ja t_local_write
    cmp word ptr [rsi],0xf748
    jne 1f
    cmp byte ptr [rsi+2],0xd0        # not rax
    je .Lchain_advance
    jmp t_local_write
1:  mov dl,[rsi+1]
    cmp dl,0x01
    je .Lchain_mov
    cmp dl,0x29
    je .Lchain_mov
    cmp dl,0x31
    je .Lchain_mov
    cmp dl,0x21
    je .Lchain_mov
    cmp dl,0x09
    jne t_local_write
.Lchain_mov:
    movzx edx,byte ptr [rsi]
    sub edx,0x48
    test edx,-5
    jnz t_local_write
    add edx,edx
    mov cl,[rsi+2]
    and cl,0xc7
    cmp cl,0xc0
    jne t_local_write
    movzx ecx,byte ptr [rsi+2]
    shr ecx,3
    and ecx,7
    add edx,ecx
    jz t_local_write
    cmp rsi,rdi
    je .Lchain_advance
    cmp edx,r10d
    je t_local_write
.Lchain_advance:
    add rsi,3
    cmp rsi,[code_end]
    jne .Lchain_next
    call t_register
    mov qword ptr [t_bounds+rcx*8],0
1:  or [rdi],r8b
    or [rdi+2],r9b
    add rdi,3
    cmp rdi,rsi
    jb 1b
    ret
.endif
t_local_write:
    cmp qword ptr [t_mirrors],0
    je t_opt_store
    call t_live_slot
    jae t_opt_store
    mov qword ptr [t_bounds+rcx*8],0
    cmp qword ptr [arm_target],0
    jne 1f
.ifdef MIRROR_FRAME
    shl eax,24
    or eax,0x458948               # mov [rbp+disp8],rax
    call imm32
.endif
    lea rsi,[rcx+rcx*2+mirror_write]
    mov ecx,3
    jmp append_code
1:
.ifdef MIRROR_FRAME
    and eax,511
    shl eax,12
    or eax,0xf80003a0             # stur x0,[x29,#disp9]
    call imm32
.endif
    movzx eax,byte ptr [mirror_arm+rcx]
    or eax,0xaa0003e0             # mov xN,x0
    jmp imm32

# Expression shapes use one-based mirror numbers, 7 for a literal one,
# and zero for unknown. A binary shape packs [operator, right, left].
# Only two atomic operands survive. Never reassociate checked arithmetic.
# R9 returns the original left shape for high-word arithmetic.
.equ T_BYTE_COMPARE,25
t_binary_shape:
    mov r9,[rsp+8]
    mov qword ptr [rsp+8],0
.ifndef HEAD_TEST
    # Tag 17 carries the scalar multiplier only to choose a correction
    # strategy in t_power_div. It conveys no range or overflow guarantee.
    cmp dword ptr [r13],42
    jne 2f
    cmp r8d,8
    jne 2f
    mov rdx,r8
    mov dl,17
    mov [rsp+8],rdx
    ret
2:
.endif
    cmp r8,13
    jne 1f
.ifndef MIRROR_FRAME
    cmp r14d,4
    ja 2f
    # Preserve the end of this exact zero-extended right operand.
    # A later rewrite of the pair cannot qualify by its suffix alone.
    mov rcx,[code_end]
    shl rcx,8
    or rcx,T_BYTE_COMPARE
    mov [rsp+8],rcx
    ret
2:
.endif
    cmp dword ptr [r13],43
    jne 1f
    # A complete signed sum with a zero-extended byte on the right.
    mov qword ptr [rsp+8],14
    ret
1:  lea rcx,[r9-1]
    cmp rcx,6
    jae 1f
.ifndef HEAD_TEST
    # A parameter or signed literal can be a loop bound. Only an
    # atomic comparison retains its payload above the operator bits.
    cmp r14d,4
    ja 2f
    cmp r8d,8
    je 3f
    cmp r8d,9
    jne 2f
3:  inc rcx
    mov edx,[r13]
    shl edx,16
    or edx,ecx
    mov ecx,r8d
    shl ecx,8
    or edx,ecx
    shr r8,32
    shl r8,32
    or rdx,r8
    mov [rsp+8],rdx
    ret
2:
.endif
    dec r8
    cmp r8,7
    jae 1f
    inc rcx
    inc r8
    mov edx,[r13]
    shl edx,16
    shl r8d,8
    or edx,r8d
    or edx,ecx
    mov [rsp+8],rdx
1:  ret

.bss
choice_start: .quad 0
update_begin: .quad 0
update_end: .quad 0
update_shape: .quad 0
update_slot: .quad 0
extended_step: .long 0
.section .rodata
# Encoding of each register in the low three bits of ModRM.r/m.
mirror_rm: .byte 0,1,2,3,7,6,3,4,5,6
.text

# R14 points at the unpatched false edge. R15 is the typed condition
# shape and RBP the final x86 comparison, or zero for a value branch.
# Check the exact boundaries of the single assignment before removing
# any code. No extra statement, else, call, index or other effect may
# be swallowed. All original type and scope checks have already run.
t_fold_update:
    save
    lea rax,[r14+4]
    cmp rax,[update_begin]
    jne .Lkeep_if
    mov rax,[code_end]
    cmp rax,[update_end]
    jne .Lkeep_if
    # RBX points at the six bounds saved before this condition.
    # Both edges preserve all locals except the assignment target.
    # Never publish a fact learned only on the taken path.
    mov rax,[update_slot]
    call t_register
    jae 1f
    mov qword ptr [rbx+rcx*8],0
1:  mov rsi,rbx
    mov edi,offset t_bounds
    mov ecx,6
    rep movsq
    call t_reuse_choice
    jnc 8f
    done
8:
    mov rax,[update_slot]
    call t_register
    mov rbx,rcx
.ifndef MIRROR_FRAME
    jb .Lcompact_update
    cmp dword ptr [extended_step],0
    je .Lkeep_if
    mov r12,rbx
    xor r13d,r13d
    cmp dword ptr [extended_step],45*256+7
    sete r13b
    jmp .Lstep_condition
.Lcompact_update:
.else
    jae .Lkeep_if
.endif
.ifndef MIRROR_FRAME
    lea rax,[r14+19]
    cmp rax,[code_end]
    je .Ltry_flip
    lea rax,[r14+24]
    cmp rax,[code_end]
    je .Lframe_step
.Lafter_flip:
.endif
    mov rax,[update_shape]
    movzx r12d,al
    dec r12d
    cmp r12d,6
    jae .Lkeep_if
    shr eax,8
    xor r13d,r13d
    cmp eax,43*256+7               # local + 1
    je .Lstep_condition
    cmp eax,45*256+7               # local - 1
    jne .Lkeep_if
    inc r13d
.Lstep_condition:
    cmp qword ptr [arm_target],0
    jne 2f
    test rbp,rbp
    jz .Lkeep_if
2:  cmp rbx,r12
    je .Lcount_update
    # x < y implies x+1 fits. Symmetrically x > y implies x-1 fits.
    # The unselected temporary may wrap but cannot reach the result.
    lea eax,[r13*2+60]
    shl eax,16
    lea ecx,[rbx+1]
    shl ecx,8
    or eax,ecx
    lea eax,[rax+r12+1]
    cmp rax,r15
    jne .Lkeep_if
    call t_select_step
    jmp .Lwrite_update
.ifndef MIRROR_FRAME
# A spilled signed source can still feed the flag-preserving step.
# Match the whole condition and body, including the same disp32 load,
# the destination on both sides and the absolute overflow exit.
.Lframe_step:
    cmp qword ptr [t_opt],0
    je .Lafter_flip
    cmp qword ptr [arm_target],0
    jne .Lafter_flip
    test rbp,rbp
    jz .Lafter_flip
    lea rsi,[r14-12]
    cmp rsi,[choice_start]
    jne .Lafter_flip
    cmp word ptr [rsi],0x8b48
    jne .Lafter_flip
    cmp byte ptr [rsi+2],0x85
    jne .Lafter_flip
    mov rax,[rsi]
    xor rax,[r14+4]
    shl rax,8
    jnz .Lafter_flip
    lea rdx,[rbx+rbx*2]
    mov eax,[mirror_read+rdx]
    mov ah,0x39                   # cmp rax,rN
    xor eax,[r14-5]
    test eax,0xffffff
    jnz .Lafter_flip
    mov eax,[r14+20]
    shr eax,8
    xor eax,[mirror_write+rdx]
    test eax,0xffffff
    jnz .Lafter_flip
    cmp word ptr [r14+15],0x800f
    jne .Lafter_flip
    movsxd rax,dword ptr [r14+17]
    lea rax,[r14+rax+21]
    cmp rax,[t_error]
    jne .Lafter_flip
    xor r13d,r13d
    cmp word ptr [r14-2],0x8d0f   # jge skips source + 1
    jne 1f
    cmp dword ptr [r14+11],0x01c08348
    jne .Lafter_flip
    jmp 2f
1:  cmp word ptr [r14-2],0x8e0f   # jle skips source - 1
    jne .Lafter_flip
    cmp dword ptr [r14+11],0x01e88348
    jne .Lafter_flip
    inc r13d
2:  call t_select_step
    jmp .Lwrite_update
# A single checked x = -x. Require the exact read, NEG, overflow
# exit and write to the same promoted register. A false condition
# must leave even INT64_MIN unchanged without raising an error.
.Ltry_flip:
    cmp qword ptr [t_opt],0
    je .Lafter_flip
    cmp qword ptr [arm_target],0
    jne .Lafter_flip
    test rbp,rbp
    jz .Lafter_flip
    lea rdx,[rbx+rbx*2]
    mov eax,[mirror_read+rdx]
    xor eax,[r14+4]
    test eax,0xffffff
    jnz .Lafter_flip
    cmp dword ptr [r14+7],0x0fd8f748
    jne .Lafter_flip
    cmp byte ptr [r14+11],0x80
    jne .Lafter_flip
    movsxd rax,dword ptr [r14+12]
    lea rax,[r14+rax+16]
    cmp rax,[t_error]
    jne .Lafter_flip
    mov eax,[mirror_write+rdx]
    xor eax,[r14+16]
    test eax,0xffffff
    jnz .Lafter_flip
    call .Lfast_flags
    # For Boolean p the mask m = -p is zero or all ones. The signed
    # result (x XOR m) - m traps exactly on a selected minimum word.
    emit 0x48,0xf7,0xd8            # neg rax
    lea rsi,[rbx+rbx*2+mirror_write]
    mov ecx,3
    call append_code
    mov byte ptr [rdi-2],0x31      # xor rN,rax
    lea rsi,[rbx+rbx*2+mirror_write]
    mov ecx,3
    call append_code
    mov byte ptr [rdi-2],0x29      # sub rN,rax
    emit 0x0f,0x80
    call t_reject
    jmp .Lcount_written
.endif
.Lcount_update:
# Preserve evaluation of the entire condition. Add or subtract its
# canonical Boolean value, retaining the checked overflow edge.
    cmp qword ptr [arm_target],0
    jne 3f
    call .Lfast_flags
.ifndef MIRROR_FRAME
    cmp qword ptr [t_opt],0
    je 5f
    # Only the promoted destination changes. Failure exits the task,
    # so no successor observes a wrapped value. Its bound was cleared
    # at the join before this fold. Keep the checked branch adjacent.
    lea rsi,[rbx+rbx*2+mirror_write]
    mov ecx,3
    call append_code
    mov byte ptr [rdi-2],0x01      # add rN,rax
    test r13,r13
    jz 2f
    mov byte ptr [rdi-2],0x29      # sub rN,rax
2:  emit 0x0f,0x80
    call t_reject
    jmp .Lcount_written
5:
.endif
    test r13,r13
    jz 1f
    emit 0x48,0xf7,0xd8            # negate 0 or 1
1:  lea rsi,[rbx+rbx*2+mirror_read]
    mov ecx,3
    call append_code
    mov byte ptr [rdi-2],0x01      # add rax,rN
    emit 0x0f,0x80
    call t_reject
    jmp .Lwrite_update
3:  lea rax,[r14-8]
    mov [code_end],rax
    mov r10d,12                    # replace the AArch64 false edge
    call .Lmove_row
    movzx eax,byte ptr [mirror_arm+rbx]
    mov edx,eax
    shl eax,5
    or eax,0xab000000              # adds x0,xN,x0
    cmp ebx,6
    jb 6f
    or eax,edx                     # extended step writes xN directly
6:
    test r13,r13
    jz 4f
    bts eax,30                     # subs x0,xN,x0
4:  call imm32
    mov eax,0x54000047             # b.vc .+8
    call imm32
    call t_reject
    cmp ebx,6
    jae .Lcount_written
.Lwrite_update:
    mov rax,[update_slot]
    call t_local_write
.Lcount_written:
    mov qword ptr [update_begin],0
    done
.Lkeep_if:
    mov rdi,r14
    call patch
    done

# Restore the Boolean from the live flags. For a complete promoted
# comparison, zero EAX before CMP and let SETcc write just AL. Neither
# source may be RAX. Keep the operand order for signed comparisons.
.Lfast_flags:
.ifndef MIRROR_FRAME
    cmp qword ptr [t_opt],0
    je .Lflags_original
    # Keep the first bank scalar template for the vector loop matcher.
    cmp ebx,6
    jb .Lflags_register
    # For a byte RHS, restore the left operand into RCX. CMP RCX,RAX
    # preserves operand order. SETcc AL leaves the upper 56 bits zero.
    lea rsi,[r14-9]
    mov rax,rsi
    shl rax,8
    or rax,T_BYTE_COMPARE
    cmp r15,rax
    jne .Lflags_register
    cmp dword ptr [rsi],0x58c18948  # mov rcx,rax and pop rax
    jne .Lflags_original
    cmp dword ptr [rsi+4],0x0fc83948  # cmp rax,rcx and Jcc prefix
    jne .Lflags_original
    mov dword ptr [rsi],0xc1394859  # pop rcx and cmp rcx,rax
    add rsi,4
    mov [code_end],rsi
    lea rsi,[rbp+20]
    mov ecx,3
    call append_code
    jmp t_update_line
.Lflags_register:
    mov rsi,[choice_start]
    mov rdi,r14
    sub rdi,rsi
    cmp rdi,9
    je 1f
    cmp rdi,8
    jne .Lflags_original
1:  mov edx,offset mirror_read
2:  mov eax,[rdx]
    xor eax,[rsi]
    test eax,0xffffff
    jz 3f
    add edx,3
    cmp edx,offset mirror_write
    jb 2b
    jmp .Lflags_original
3:  cmp rdi,8
    je .Lflags_pair
    mov ecx,[rsi+3]
    and ecx,0xffffff
    cmp ecx,0xf88348               # cmp rax,imm8
    jne .Lflags_original
    jmp .Lflags_emit
.Lflags_pair:
    mov edx,offset mirror_read
1:  mov eax,[rdx]
    mov ah,0x39                    # cmp rax,rN
    xor eax,[rsi+3]
    test eax,0xffffff
    jz .Lflags_emit
    add edx,3
    cmp edx,offset mirror_write
    jb 1b
    jmp .Lflags_original
.Lflags_emit:
    # Move the left source from REX.R and ModRM.reg into REX.B
    # and ModRM.r/m, then slide the comparison left by one byte.
    mov al,[rsi]
    and al,4
    shr al,2
    or [rsi+3],al
    mov al,[rsi+2]
    shr al,3
    and al,7
    or [rsi+5],al
    mov word ptr [rsi],0xc031      # xor eax,eax
    lea rdi,[rsi+2]
    add rsi,3
    lea rcx,[r14-2]
    sub rcx,rsi
    rep movsb
    mov [code_end],rdi
    lea rsi,[rbp+20]
    mov ecx,3
    call append_code
    mov r10d,4                     # saved MOV byte and omitted MOVZX
    jmp .Lmove_row
.endif
.Lflags_original:
    lea rax,[r14-2]
    mov [code_end],rax
    lea rsi,[rbp+20]
    mov ecx,6
    jmp append_code
# A signed comparison chooses either the single-step candidate or the
# prior destination. LEA preserves flags. CSEL reads the original Boolean.
t_select_step:
    cmp qword ptr [arm_target],0
    jne 5f
    lea rax,[r14-2]
    mov [code_end],rax
    call t_update_line
1:  test r13,r13
    jnz 2f
    emit 0x48,0x8d,0x40,0x01       # lea rax,[rax+1]
    mov eax,0x004d0f48             # cmovge rax,rN
    jmp 3f
2:  emit 0x48,0x8d,0x40,0xff
    mov eax,0x004e0f48             # cmovle rax,rN
3:  cmp ebx,4
    jae 4f
    inc eax
4:  movzx ecx,byte ptr [mirror_rm+rbx]
    or ecx,0xc0
    shl ecx,24
    or eax,ecx
    jmp imm32
5:  lea rax,[r14-4]                # keep cmp x0,#0
    mov [code_end],rax
    lea eax,[r12+9]
    shl eax,5
    or eax,0x91000401              # add x1,xN,#1
    test r13,r13
    jz 6f
    bts eax,30                     # sub x1,xN,#1
6:  call imm32
    lea eax,[rbx+9]
    shl eax,5
    or eax,0x9a810000              # csel x0,xN,x1,eq
    jmp imm32

# Reuse a checked value already in RAX when the comparison's true
# arm would compute it again and store it to the other operand.
# Only accept a register read followed by checked constant steps and
# checked indexed word reads. Compare every byte except trap offsets,
# whose absolute targets must both be the task error stub.
t_reuse_choice:
    cmp qword ptr [t_opt],0
    je .Lchoice_no
    cmp qword ptr [t_mirrors],0
    je .Lchoice_no
    cmp qword ptr [arm_target],0
    jne .Lchoice_no
    test rbp,rbp
    jz .Lchoice_no
    lea rax,[r14+7]
    cmp [code_end],rax
    jbe .Lchoice_zero
    mov rsi,[choice_start]
    lea r8,[r14-5]                  # cmp rax,rN followed by jcc
    mov rax,r8
    sub rax,rsi
    cmp rax,3
    jb .Lchoice_no
    cmp rax,128
    ja .Lchoice_no
    lea rdi,[r14+4]
    lea rdx,[rdi+rax+3]
    cmp rdx,[code_end]
    jne .Lchoice_no
    mov rax,[update_slot]
    call t_live_slot
    jae .Lchoice_no
    lea r9,[rcx+rcx*2]
    mov eax,[mirror_read+r9]
    and eax,0xffffff
    mov ah,0x39
    mov edx,[r8]
    and edx,0xffffff
    cmp eax,edx
    jne .Lchoice_no
    mov rdx,[code_end]
    mov eax,[rdx-4]
    shr eax,8
    xor eax,[mirror_write+r9]
    test eax,0xffffff
    jnz .Lchoice_no
    movzx eax,byte ptr [r14-1]
    and al,0xfe
    cmp al,0x8c
    je 1f
    cmp al,0x8e
    jne .Lchoice_no
1:  mov edx,offset mirror_read
2:  mov eax,[rdx]
    xor eax,[rsi]
    test eax,0xffffff
    jz 3f
    add edx,3
    cmp edx,offset mirror_write
    jb 2b
    jmp .Lchoice_no
3:  mov ecx,3
    repe cmpsb
    jne .Lchoice_no
.Lchoice_more:
    cmp rsi,r8
    je .Lchoice_apply
    lea rax,[rsi+10]
    cmp rax,r8
    ja .Lchoice_no
    mov eax,[rsi]
    and eax,0xffffff
    cmp eax,0xc08348
    je 1f
    cmp eax,0xe88348
    je 1f
    cmp ax,0x3d48
    jne .Lchoice_no
    lea rax,[rsi+20]
    cmp rax,r8
    ja .Lchoice_no
    cmp word ptr [rsi+6],0x830f
    jne .Lchoice_no
    cmp dword ptr [rsi+12],0xc7848b49
    jne .Lchoice_no
    mov ecx,8
    mov edx,8
    jmp 2f
1:  cmp word ptr [rsi+4],0x3d48
    jne 3f
    # The next iteration must match the complete unsigned word guard.
    mov ecx,4
    repe cmpsb
    jne .Lchoice_no
    jmp .Lchoice_more
3:  cmp word ptr [rsi+4],0x800f
    jne .Lchoice_no
    mov ecx,6
    xor edx,edx
2:  repe cmpsb
    jne .Lchoice_no
    lodsd
    cdqe
    add rax,rsi
    cmp rax,[t_error]
    jne .Lchoice_no
    movsxd rax,dword ptr [rdi]
    add rdi,4
    add rax,rdi
    cmp rax,[t_error]
    jne .Lchoice_no
    mov ecx,edx
    repe cmpsb
    jne .Lchoice_no
    jmp .Lchoice_more
.Lchoice_apply:
    # For a bare register the same ModRM byte serves both instructions.
    # CMP reads source minus destination, CMOVcc writes destination.
    # The old MOV supplied REX.R, which becomes REX.B for the source.
    lea rax,[r14-8]
    cmp rax,[choice_start]
    jne .Lchoice_computed
    mov r10d,9
    call .Lmove_row
    mov al,[r14-8]
    and eax,4
    shr eax,2
    or al,[mirror_read+r9]
    mov dl,[r14-6]
    shr dl,3
    and dl,7
    or dl,[mirror_read+r9+2]
    mov [r14-8],al
    mov byte ptr [r14-7],0x39
    mov [r14-6],dl
    mov [r14-5],al
    mov byte ptr [r14-4],0x0f
    mov al,[rbp+21]
    sub al,0x50
    mov [r14-3],al
    mov [r14-2],dl
    lea rax,[r14-1]
    jmp .Lchoice_finish
.Lchoice_computed:
    call t_update_line
    mov al,[mirror_read+r9]
    mov ah,0x0f
    mov [r14-2],ax
    mov al,[rbp+21]
    sub al,0x50
    mov [r14],al
    mov al,[mirror_read+r9+2]
    mov [r14+1],al
    lea rax,[r14+2]
.Lchoice_finish:
    mov [code_end],rax
    mov qword ptr [update_begin],0
    stc
    ret
# A bare zero assignment to a promoted local is XOR r32,r32. Match
# the entire body and the destination, including both extension bits.
# MOV eax,0 leaves the original condition flags intact for CMOVcc.
.Lchoice_zero:
    mov rax,[update_slot]
    call t_live_slot
    jae .Lchoice_no
    lea r9,[rcx+rcx*2]
    lea rdi,[r14+4]
    mov rdx,[code_end]
    sub rdx,rdi
    test byte ptr [mirror_write+r9],1
    jz 1f
    cmp rdx,3
    jne .Lchoice_no
    cmp byte ptr [rdi],0x45
    jne .Lchoice_no
    inc rdi
    dec edx
1:  cmp edx,2
    jne .Lchoice_no
    movzx eax,byte ptr [mirror_write+r9+2]
    and eax,7
    lea eax,[rax+rax*8+0xc0]
    mov ah,al
    mov al,0x31
    cmp [rdi],ax
    jne .Lchoice_no
    call t_update_line
    lea rax,[r14-2]
    mov [code_end],rax
    push r9
    emit 0xb8,0,0,0,0
    pop r9
    mov al,[mirror_read+r9+2]
    shl eax,8
    mov al,[rbp+21]
    sub al,0x50
    shl eax,16
    mov ah,0x0f
    mov al,[mirror_read+r9]
    call imm32
    mov qword ptr [update_begin],0
    stc
    ret

.Lchoice_no:
    clc
    ret

t_update_line:
    mov r10d,6
.Lmove_row:
    # Move a distinct source row to the replacement instruction boundary.
    mov r8,[map_base]
    test r8,r8
    jz 1f
    mov rcx,[r8+40]
    test rcx,rcx
    jz 1f
    shl rcx,4
    lea rdx,[r14+4]
    sub rdx,offset image
    cmp [r8+rcx+32],rdx
    jne 1f
    sub qword ptr [r8+rcx+32],r10
1:  ret
