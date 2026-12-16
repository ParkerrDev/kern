# A successful unsigned index test proves 0 <= slot < capacity. Reuse
# that fact for a wider or equal array in the same straight-line path.
# Only direct, signed local reads qualify. No expression can rebind a
# caller local. A local write kills its fact, a join kills all facts.
.bss
t_bounds: .skip 80
t_shift_counts: .quad 0
.text
t_clear_bounds:
    mov qword ptr [t_shift_counts],0
    .irp n,0,1,2,3,4,5,6,7,8,9
        mov qword ptr [t_bounds+8*\n],0
    .endr
    ret

# Shape 13 is a complete zero-extended byte read. Its own guard and
# any index effects have already run. Only a full word table can use
# this path. Keep byte-to-byte lookup loops in their original layout.
# Carry means the outer word access is safe for every possible byte.
t_byte_table:
    cmp r8,13
    jne 1f
    cmp qword ptr [t_opt],0
    je 1f
    cmp qword ptr [wasm_target],0
    jne 1f
    cmp qword ptr [arm_target],0
    jne 1f
    cmp qword ptr [rbx+T_KIND],T_WORDS
    jne 1f
    cmp qword ptr [rbx+F_COUNT],256
    jb 1f
    stc
    ret
1:  clc
    ret

# R14 is the beginning of the index expression and R8 its shape.
# A direct register read returns a one-based slot. Computed byte
# indices keep the existing stack copy and mark it with a separate tag.
# A negative slot still needs a guard at the actual access. In particular
# do not publish a store's bound or trap until its RHS has completed.
t_checked_store:
    call t_byte_table
    jnc 1f
    # Preserve the actual byte across the RHS, even if an alias changes
    # its source. Bit 33 is distinct from the deferred frame tag (32).
    xor r14d,r14d
    bts r14,T_SAVED_BYTE_BIT
    jmp push_result
1:
    # A complete RBP-relative scalar read has no effects. A task
    # expression cannot update its caller's frame, so reload the index
    # after evaluating the value. Preserve the signed disp32 bits and
    # a positive tag distinct from zero, byte indices and mirror slots.
    cmp qword ptr [t_opt],0
    je 1f
    mov rax,[t_mirrors]
    or rax,[wasm_target]
    or rax,[arm_target]
    jnz 1f
    lea rax,[r14+7]
    cmp rax,[code_end]
    jne 1f
    cmp word ptr [r14],0x8b48
    jne 1f
    cmp byte ptr [r14+2],0x85
    jne 1f
    mov [code_end],r14
    mov r14d,[r14+3]
    bts r14,32
    ret
1:  xor edx,edx
    jmp t_index_check
.ifndef HEAD_TEST
# Require a complete signed sum of two promoted local reads. A prior
# successful index guard on either operand rules out negative overflow.
# Positive overflow sets the sign bit, so the following unsigned bound
# check still traps. Never defer a check across a store RHS.
t_index_pair:
    cmp qword ptr [t_opt],0
    je .Lpair_keep
    mov rax,[arm_target]
    or rax,[wasm_target]
    jnz .Lpair_keep
    cmp qword ptr [t_mirrors],0
    je .Lpair_keep
    lea rdi,[r14+12]
    cmp rdi,[code_end]
    jne .Lpair_keep
    movzx ecx,r8b
    dec ecx
    cmp ecx,6
    jae .Lpair_keep
    mov rdx,r8
    shr rdx,8
    movzx edx,dl
    dec edx
    cmp edx,6
    jae .Lpair_keep
    mov rax,[t_bounds+rcx*8]
    or rax,[t_bounds+rdx*8]
    jz .Lpair_keep
    lea r9,[rcx+rcx*2]
    mov eax,[mirror_read+r9]
    xor eax,[r14]
    test eax,0xffffff
    jnz .Lpair_keep
    lea r9,[rdx+rdx*2]
    mov eax,[mirror_read+r9]
    mov ah,1
    xor eax,[r14+3]
    test eax,0xffffff
    jnz .Lpair_keep
    cmp word ptr [r14+6],0x800f
    jne .Lpair_keep
    movsxd rax,dword ptr [r14+8]
    add rax,rdi
    cmp rax,[t_error]
    jne .Lpair_keep
    # First six slots are r8 through r11, rdi and rsi. No SIB escape.
    movzx eax,byte ptr [mirror_rm+rdx]
    shl eax,3
    or al,[mirror_rm+rcx]
    shl eax,24
    or eax,0x048d48
    cmp ecx,4
    adc al,0
    cmp edx,4
    jae 1f
    or al,2
1:  mov [r14],eax
    lea rax,[r14+4]
    mov [code_end],rax
.Lpair_keep:
    ret
.endif

t_checked_read:
.ifndef HEAD_TEST
    mov rax,r8
    shr rax,16
    cmp rax,43
    jne 1f
    call t_index_pair
1:
.endif
    # A final imm8 offset cannot wrap into a valid unsigned index.
    # A read immediately checks the resulting word. Keep all earlier
    # guards and never defer a check across a store's right operand.
    cmp r8,T_INDEX_OFFSET
    je .Lindex_step
    # Unit steps on promoted locals keep their existing packed shape.
    # Use those only on words. Changing compact byte comparisons can
    # slow down short-circuit loops.
    cmp qword ptr [rbx+T_KIND],T_WORDS
    jne .Lindex_ordinary
    mov rax,r8
    shr rax,8
    cmp rax,43*256+7
    je .Lindex_step
    cmp rax,45*256+7
    jne .Lindex_ordinary
.Lindex_step:
    cmp qword ptr [t_opt],0
    je .Lindex_ordinary
    mov rax,[arm_target]
    or rax,[wasm_target]
    jnz .Lindex_ordinary
    mov rdi,[code_end]
    lea rax,[r14+10]
    cmp rax,rdi
    ja .Lindex_ordinary
    mov eax,[rdi-10]
    and eax,0xffffff
    cmp eax,0xc08348
    je 2f
    cmp eax,0xe88348
    jne .Lindex_ordinary
2:  call t_opt_index_sum
    jmp 1f
.Lindex_ordinary:
    cmp r8,14
    jne 1f
    call t_opt_index_sum
1:  mov edx,1
    call t_index_check
    test r14,r14
    jz t_get
.ifdef HEAD_TEST
    jmp t_index_load
.else
    push r14
    call t_index_load
    pop r14                         # preserve whether this read needed a guard
    ret
.endif
t_index_check:
.ifdef BASE_LOOPS
    jmp .Lindex_slow
.endif
    cmp qword ptr [t_mirrors],0
    je .Lindex_slow
    lea rcx,[r8-1]
    cmp rcx,6
    jb .Lindex_compact
.ifndef HEAD_TEST
    # Tags 7 through 10 already have expression meanings. Only recover
    # a slot locally from a complete untagged, promoted x86 register read.
    test r8,r8
    jnz .Lindex_slow
    cmp qword ptr [t_opt],0
    je .Lindex_slow
    cmp qword ptr [t_mirrors],2
    jne .Lindex_slow
    cmp qword ptr [arm_target],0
    jne .Lindex_slow
    lea rax,[r14+3]
    cmp rax,[code_end]
    jne .Lindex_slow
    mov ecx,6
.Lindex_extended:
    lea rdi,[rcx+rcx*2]
    movzx eax,word ptr [mirror_read+rdi]
    cmp ax,[r14]
    jne 3f
    mov al,[mirror_read+rdi+2]
    cmp al,[r14+2]
    je 4f
3:  inc ecx
    cmp ecx,10
    jb .Lindex_extended
    jmp .Lindex_slow
4:  lea r8,[rcx+1]
    jmp 2f
.else
    jmp .Lindex_slow
.endif
.Lindex_compact:
    mov rax,[code_end]
    sub rax,r14
    cmp qword ptr [arm_target],0
    jne 1f
    cmp rax,3
    jne .Lindex_slow
    jmp 2f
1:  cmp rax,4
    jne .Lindex_slow
2:  mov rax,[t_bounds+rcx*8]
    test rax,rax
    jz 3f
    cmp rax,[rbx+F_COUNT]
    ja 3f
    mov [code_end],r14
    mov r14,r8
    ret
3:
.ifndef LEAF_ONLY
    mov [code_end],r14
    mov r14,r8
    neg r14
    ret
.else
    test edx,edx
    jz .Lindex_slow
    # A read emits its guard immediately. A store only checks after
    # its RHS, so it never establishes a fact here.
    mov rax,[rbx+F_COUNT]
    mov [t_bounds+rcx*8],rax
.endif
.Lindex_slow:
    xor r14d,r14d
    ret

.ifndef LEAF_ONLY
# An expression cannot rebind a local. A call restores its registers.
# Compare the same register used by the memory operand, unsigned, so
# negative indices still fail. Keep the store value in RAX or X0.
t_index_guard:
    test r14,r14
    jns 5f
    neg r14
    mov rax,[rbx+F_COUNT]
    mov rcx,[t_bounds+r14*8-8]
    test rcx,rcx
    jz 1f
    cmp rcx,rax
    jbe 5f
1:  mov [t_bounds+r14*8-8],rax
    cmp qword ptr [arm_target],0
    jne 3f
    emit 0x48,0x81,0xf8             # cmp rN,imm32
    cmp r14,4
    jbe 7f
    cmp r14,7
    jbe 2f
7:  or byte ptr [rdi-3],1
2:  mov dl,[mirror_rm+r14-1]
    or [rdi-1],dl
    call imm32
    emit 0x0f,0x83                 # jae
    jmp t_reject
3:  cmp eax,4095
    ja 4f
    shl eax,10
    or eax,0xf100001f              # cmp xN,#capacity
    jmp 6f
4:  mov ecx,0xd2800003
    call arm_immediate
    mov eax,0xeb03001f             # cmp xN,x3
6:  lea ecx,[r14+8]
    shl ecx,5
    or eax,ecx
    call imm32
    mov eax,0x54000043             # b.lo .+8
    call imm32
    jmp t_reject
5:  ret
.endif
t_index_load:
.ifndef LEAF_ONLY
    call t_index_guard
.endif
    cmp qword ptr [arm_target],0
    jne .Larm_index
    cmp qword ptr [rbx+T_KIND],T_BUF
    je 1f
    emit 0x49,0x8b,0x84,0xc7
    jmp .Lindex_word
1:  emit 0x41,0x0f,0xb6,0x84,0x07
    lea rsi,[rdi-5]
    jmp .Lindex_sib
t_index_store:
.ifndef LEAF_ONLY
    call t_index_guard
.endif
    cmp qword ptr [arm_target],0
    jne .Larm_store
    cmp qword ptr [rbx+T_KIND],T_BUF
    je 1f
    emit 0x49,0x89,0x84,0xc7
    jmp .Lindex_word
1:  emit 0x48,0x3d,255,0,0,0,0x0f,0x87
    call t_reject
    emit 0x41,0x88,0x84,0x07
.Lindex_word:
    lea rsi,[rdi-4]
.Lindex_sib:
    cmp r14,4
    jbe 7f
    cmp r14,7
    jbe 1f
7:  or byte ptr [rsi],2
1:  mov al,[mirror_rm+r14-1]
    shl al,3
    or byte ptr [rdi-1],al
    mov rax,[rbx+F_CODE]
    jmp imm32
.Larm_index:
    call t_address
    mov eax,0xf8607840
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne .Larm_index_finish
    mov eax,0x38606840
    jmp .Larm_index_finish
.Larm_store:
    call t_address
    mov eax,0xf8207840
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne .Larm_index_finish
    arm TU8
    call t_reject
    mov eax,0x38206840
.Larm_index_finish:
    lea ecx,[r14+8]
    shl ecx,16
    or eax,ecx
    jmp imm32

.ifndef MIRROR_FRAME
# AL is SIB, DL is REX. Accept only the ten promoted registers.
# With REX.X, index 4 is R12. Without it, index 4 means no index.
t_index_source:
    and al,0x38
    test dl,2
    jz 1f
    cmp al,56                      # R8 through R14
    cmc
    ret
1:  cmp al,24                      # RBX
    je 2f
    cmp al,48                      # RSI or RDI
2:  ret
.endif

.ifndef HEAD_TEST
# The left operand is already in RAX or X0. Re-emit a complete
# register-indexed RHS in RCX or X1, rebuilding relative branches.
# The index check only uses the source register and scratch X3. The
# ARM address uses X2. Neither path touches the left operand.
t_index_operand:
    save
    mov [code_end],r15
    movzx r12d,r8b
    mov r14,r8
    shr r14,8
    movsx r14,r14b
    mov rbx,r8
    shr rbx,32
    add rbx,offset t_symbols
    test r14,r14
    jns 1f
    # This load established its own bound. Discard that fact so
    # t_index_guard cannot use it to justify deleting its own check.
    mov rdx,r14
    neg rdx
    mov qword ptr [t_bounds+rdx*8-8],0
1:  call t_index_load
    cmp qword ptr [arm_target],0
    jne 2f
    or byte ptr [rdi-2],8          # mov rcx,[r15+index*8+disp32]
    cmp r12d,12
    jne 3f
    emit 0x48,0x85,0xc9,0x0f,0x88 # test rcx,rcx / js
    call t_reject
    jmp 3f
2:  or byte ptr [rdi],1            # ldr x1,[x2,xN,lsl #3]
    cmp r12d,12
    jne 3f
    mov eax,0xb6f80041             # tbz x1,#63,.+8
    call imm32
    call t_reject
3:  done
.endif

.ifndef HEAD_TEST
.ifndef MIRROR_FRAME
# RAX holds a checked words[j] and R15 starts the saved right operand.
# Recognize words[j] + other[j-i] on two promoted registers. The first
# read proved j nonnegative. Subtraction cannot underflow, and overflow
# wraps to a negative word rejected by the immediately following guard.
# Nothing between the two reads can change the register or have effects.
t_index_difference:
    cmp r9b,11
    jne .Ldiff_keep
    cmp dword ptr [r13],43
    jne .Ldiff_keep
    lea rax,[r15+33]
    cmp rax,[code_end]
    jne .Ldiff_keep
    # The signed slot records whether the first load emitted its guard.
    movzx eax,r9w
    sar ax,8
    jns 1f
    neg ax
1:  dec eax
    cmp eax,10
    jae .Ldiff_keep
    lea eax,[rax+rax*2]
    mov eax,[mirror_read+rax]
    xor eax,[r15+1]
    test eax,0xffffff
    jnz .Ldiff_keep
    # SUB RAX,reg. Use REX.R as the extension bit of the source.
    mov eax,[r15+4]
    and eax,0xc7fffb
    cmp eax,0xc02948
    jne .Ldiff_keep
    mov dl,[r15+4]
    shr dl,1
    mov al,[r15+6]
    call t_index_source
    jc .Ldiff_keep
    cmp word ptr [r15+7],0x800f
    jne .Ldiff_keep
    movsxd rax,dword ptr [r15+9]
    lea rax,[r15+rax+13]
    cmp rax,[t_error]
    jne .Ldiff_keep
    cmp word ptr [r15+13],0x3d48
    jne .Ldiff_keep
    cmp word ptr [r15+19],0x830f
    jne .Ldiff_keep
    movsxd rax,dword ptr [r15+21]
    lea rax,[r15+rax+25]
    cmp rax,[t_error]
    jne .Ldiff_keep
    cmp dword ptr [r15+25],0xc7848b49
    jne .Ldiff_keep
    # Preserve the original capacity, trap target and table displacement.
    # Move the index computation to RCX. ADD still needs its own JO.
    mov rdi,r15
    lea rsi,[r15+1]
    mov ecx,6
    rep movsb
    or byte ptr [r15+2],1
    or byte ptr [r15+5],1
    mov dword ptr [r15+6],0xf98148
    lea rdi,[r15+9]
    lea rsi,[r15+15]
    mov ecx,18
    rep movsb
    add dword ptr [r15+15],6
    mov dword ptr [r15+19],0xcf840349    # add rax,[r15+rcx*8+disp32]
    mov [code_end],rdi
    stc
    ret
.Ldiff_keep:
    clc
    ret
.endif
.endif
