# Additional typed atom shapes. Keep the unit step (7) unchanged.
# 8 = signed literal in the high dword, 9 = parameter displacement,
# 10 = unsigned or wide signed power of two, with signed exponent tag
# bit 8 indicating a negative divisor. Other wide values stay opaque.
.ifndef HEAD_TEST
.text
t_int_shape:
    movsxd rdx,eax
    cmp rax,rdx
    jne 1f
    mov r8,rax
    shl r8,32
    or r8,8
    ret
1:  xor edx,edx
    test rax,rax
    jns t_power_shape
    neg rax
    mov edx,256
t_power_shape:
    xor r8d,r8d
    lea rcx,[rax-1]
    test rcx,rax
    jnz 2f
    bsf rcx,rax
    jz 2f
    or ecx,edx
    mov r8,rcx
    shl r8,32
    or r8,10
2:  ret

# R15 marks the push preceding the complete right operand. Only a
# literal can qualify. Zero and signed -1 retain the general trap path.
t_power_div:
    cmp dword ptr [r13],42
    je .Lpower_skip
    cmp r8d,10
    je 2f
    cmp r8d,7
    je .Lpower_unit
    cmp r8d,8
    jne .Lpower_skip
    mov rax,r8
    sar rax,32
    cmp rax,-1
    je .Lpower_skip
    cmp rax,3
    jl 4f
    cmp dword ptr [r13],47
    je .Lpower_positive
    # Signed i64 remainder by a positive 2^k-1, 2 <= k <= 31.
    lea rcx,[rax+1]
    test rcx,rax
    jnz .Lpower_positive
    cmp dword ptr [r13],37
    jne 4f
    cmp qword ptr [t_opt],0
    je 4f
    cmp qword ptr [arm_target],0
    je .Lpower_mask
4:
.Lpower_regular:
    xor edx,edx
    test rax,rax
    jns 1f
    neg rax
    mov edx,256
1:  call t_power_shape
    test r8,r8
    jz .Lpower_skip
2:  shr r8,32
    test r8b,r8b
    jz .Lpower_unit
    save
    mov [code_end],r15
    movzx r14d,r8b
    mov r15,r8
    mov ebx,64
    sub ebx,r14d
    cmp qword ptr [arm_target],0
    jne .Lpower_arm
    # For a negative dividend add 2^k - 1 before shifting. RDX
    # retains that bias for remainder reconstruction. No sum wraps.
    test r12,r12
    jnz 3f
    emit 0x48,0x99,0x48,0xc1,0xea,0,0x48,0x01,0xd0
    mov [rdi-4],bl
3:  cmp dword ptr [r13],47
    jne .Lpower_x_rem
    emit 0x48,0xc1,0xe8,0          # shr or sar rax,k
    mov [rdi-1],r14b
    test r12,r12
    jnz .Lpower_done
    or byte ptr [rdi-2],16
    test r15d,256
    jz .Lpower_done
    emit 0x48,0xf7,0xd8
    jmp .Lpower_done
.Lpower_x_rem:
    cmp r14d,31
    ja 1f
    emit 0x48,0x25
    mov eax,1
    mov ecx,r14d
    shl eax,cl
    dec eax
    call imm32
    jmp 2f
1:  emit 0x48,0xc1,0xe0,0,0x48,0xc1,0xe8,0
    mov [rdi-5],bl
    mov [rdi-1],bl
2:  test r12,r12
    jnz .Lpower_done
    emit 0x48,0x29,0xd0            # sub rax,rdx
    cmp r14d,31
    ja .Lpower_done
    # Only this 18-byte sequence ends in a mask followed by SUB.
    # Return its end offset with the tag to bind it to this operand.
    mov rax,[code_end]
    sub rax,offset image
    shl rax,32
    or rax,T_POWER_REM
    done
.Lpower_arm:
    test r12,r12
    jnz 3f
    mov eax,0x937ffc01             # asr x1,x0,#63
    call imm32
    mov eax,ebx
    shl eax,16
    or eax,0xd340fc21              # lsr x1,x1,#(64-k)
    call imm32
    mov eax,0x8b010000             # add x0,x0,x1
    call imm32
3:  cmp dword ptr [r13],47
    jne .Lpower_arm_rem
    mov eax,r14d
    shl eax,16
    or eax,0x9340fc00              # asr x0,x0,#k
    test r12,r12
    jz 4f
    bts eax,30                     # lsr
4:  call imm32
    test r15d,256
    jz .Lpower_done
    arm NEG
    jmp .Lpower_done
.Lpower_arm_rem:
    lea eax,[r14-1]
    shl eax,10
    or eax,0x92400000              # and x0,x0,#(2^k-1)
    call imm32
    test r12,r12
    jnz .Lpower_done
    mov eax,0xcb010000             # sub x0,x0,x1
    call imm32
.Lpower_done:
    mov eax,1
    done
.Lpower_unit:
    mov [code_end],r15
    cmp dword ptr [r13],47
    je 1f
    xor eax,eax
    call literal
1:  mov eax,1
    ret
# Write n = hi * 2^k + lo. When hi < d, hi + lo is at most
# 2*d-1, fits u32 and needs at most one subtraction. The logical
# shift sends negative and large dividends to ordinary signed IDIV.
.Lpower_mask:
    mov [code_end],r15
    bsf rcx,rcx
    mov r8,rcx
    # After multiplication by a small positive literal, an input in
    # [0,d) has a small high part. Prefer a branch for the correction.
    # This heuristic never changes the guards, even for arbitrary input.
    emit 0xb9                      # mov ecx,d
    call imm32
    mov edx,eax
    shr edx,8
    cmp dword ptr [rsp+8],17
    jne 1f
    mov ecx,[rsp+12]
    dec ecx
    cmp ecx,edx
    jae 1f
    mov esi,offset .Lrare_start
    mov ecx,.Lrare_end-.Lrare_start
    call append_code
    mov [rdi-(.Lrare_end-.Lrare_shift)],r8b
    mov eax,1
    ret
1:  mov esi,offset .Lmask_start
    mov ecx,.Lmask_end-.Lmask_start
    call append_code
    mov [rdi-(.Lmask_end-.Lmask_shift)],r8b
    mov eax,1
    ret
.pushsection .rodata
.macro mask_remainder label,rare
\label\()_start:
    mov rdx,rax
    shr rdx,31
.set \label\()_shift,.-1
    cmp rdx,rcx
    jae 1f
    and eax,ecx
    add eax,edx
    .if \rare
    cmp eax,ecx
    jb 2f
    sub eax,ecx
    .else
    mov edx,eax
    sub edx,ecx
    cmovae eax,edx
    .endif
    jmp 2f
1:
    cqo
    idiv rcx
    mov rax,rdx
2:
\label\()_end:
.endm
mask_remainder .Lmask,0
mask_remainder .Lrare,1
.popsection
.Lpower_skip:
    xor eax,eax
    ret

# Signed division by a positive non-power literal. Require the
# complete saved push and literal before replacing either.
.Lpower_positive:
    cmp dword ptr [r13],47
    je 1f
    cmp dword ptr [r13],37
    jne .Lpower_regular
1:
    lea rcx,[rax-1]
    test rcx,rax
    jz .Lpower_regular
    test r12,r12
    jnz .Lpower_regular
    cmp qword ptr [t_opt],0
    je .Lpower_regular
    cmp qword ptr [arm_target],0
    jne .Lpower_regular
    lea rcx,[r15+8]
    cmp rcx,[code_end]
    jne .Lpower_regular
    cmp dword ptr [r15],0xc0c74850
    jne .Lpower_regular
    cmp [r15+4],eax
    jne .Lpower_regular
    mov [code_end],r15
    cmp dword ptr [r13],47
    je .Lpositive_reciprocal
    # Sums of locals or indexed words often combine residues. The shape
    # chooses the implementation only. Both handle all signed inputs.
    cmp qword ptr [rsp+8],T_WORD_SUM
    je 1f
    cmp word ptr [rsp+10],43
    jne .Lpositive_reciprocal
1:  emit 0xb9
    call imm32
    mov esi,offset .Lsub_start
    mov ecx,.Lsub_end-.Lsub_start
    call append_code
    mov eax,1
    ret

.pushsection .rodata
.Lsub_start:
    mov rdx,rax
    sub rdx,rcx
    cmovb rdx,rax
    cmp rdx,rcx
    jb 1f
    cqo
    idiv rcx
1:  mov rax,rdx
.Lsub_end:
.popsection

.Lpositive_reciprocal:
    save
    mov rbx,rax
    # k=floor(log2 d), m=floor(2^(64+k)/d)+1. The positive
    # non-power divisor is strictly greater than 2^k, so DIV fits.
    bsr r12d,ebx
    mov ecx,r12d
    mov edx,1
    shl rdx,cl
    xor eax,eax
    div rbx
    inc rax
    mov rbp,rax
    emit 0x48,0x89,0xc1,0x48,0xba
    mov rax,rbp
    call imm32
    mov rax,rbp
    shr rax,32
    call imm32
    mov esi,offset .Lpositive_start
    mov ecx,.Lpositive_quotient-.Lpositive_start
    call append_code
    mov [rdi+.Lpositive_shift-.Lpositive_quotient-1],r12b
    cmp dword ptr [r13],47
    jne 1f
    emit 0x48,0x89,0xd0            # mov rax,rdx
    mov eax,1
    done
1:  mov esi,offset .Lpositive_quotient
    mov ecx,.Lpositive_end-.Lpositive_quotient
    call append_code
    mov [rdi+.Lpositive_mult-.Lpositive_end-4],ebx
    mov eax,1
    done

.pushsection .rodata
.Lpositive_start:
    # m has its sign bit set. Correct the signed high product by
    # adding the original input. Negative dividends round toward zero.
    imul rdx
    add rdx,rcx
    sar rdx,13
.Lpositive_shift:
    mov rax,rcx
    shr rax,63
    add rdx,rax
.Lpositive_quotient:
    imul rdx,rdx,65536
.Lpositive_mult:
    mov rax,rcx
    sub rax,rdx
.Lpositive_end:
.popsection
.endif
