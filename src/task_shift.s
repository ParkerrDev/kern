# Checked left shifts in the optimized task backend. Keep all ten
# promoted register slots intact, including RSI on x86-64.
.ifdef TASK_SHIFT
.text
t_shift_promoted:
    cmp qword ptr [t_opt],0
    je t_clobber
    cmp qword ptr [arm_target],0
    jne .Lshift_arm
    # CL is already in range. Test a copy in RDX by undoing the shift.
    # Keep RAX independent of the dependency chain for the reverse test.
    emit 0x48,0x89,0xc2,0x48,0xd3,0xe2,0x48,0xd3,0xfa
    cmp r13,UWORD
    jne 1f
    mov byte ptr [rdi-1],0xea       # logical right for unsigned data
1:  emit 0x48,0x39,0xc2,0x0f,0x85
    call t_reject
    emit 0x48,0xd3,0xe0
    jmp .Lword_return
.Lshift_arm:
    # The existing templates use only X0 through X3.
    cmp r13,UWORD
    je 1f
    arm TSHL
    jmp 2f
1:  arm USHL
2:  call t_reject
    jmp .Lword_return

# R8 describes the complete left operand. A power of two with exponent k
# needs exactly one unsigned test on the count n. Reject n >= width - k
# before computing the effective count. Width is 63 for positive i64
# and 64 for u64 or negative i64, since -2^63 is representable.
t_shift_power:
    cmp r8d,10
    je 3f
    cmp r8,7
    jne 1f
    mov r8d,10                       # signed literal one
    jmp 3f
1:  cmp r8d,8
    jne .Lshift_skip
    mov rax,r8
    sar rax,32
    xor edx,edx
    test rax,rax
    jns 2f
    neg rax
    mov edx,256
2:  call t_power_shape
    test r8,r8
    jz .Lshift_skip
3:  save
    shr r8,32
    mov r15,r8
    movzx r14d,r8b
    mov ebx,64
    cmp r13,UWORD
    je 4f
    test r15d,256
    jnz 4f
    dec ebx
4:  sub ebx,r14d
    # Retain the ordinary source stack budget. The only removed code
    # materializes a constant, so evaluating the count still happens once.
    call push_result
    mov [code_end],rbp
    want 44
    call t_int
    want 41
    cmp qword ptr [arm_target],0
    jne .Lpower_shift_arm
    emit 0x48,0x83,0xf8,0,0x0f,0x83
    mov [rdi-3],bl
    call t_reject
    emit 0x8d,0x48,0                 # lea ecx,[rax+k]
    mov [rdi-1],r14b
    test r15d,256
    jnz 5f
    emit 0xb8,1,0,0,0
    jmp 6f
5:  emit 0x48,0xc7,0xc0,255,255,255,255
6:  emit 0x48,0xd3,0xe0
    jmp .Lshift_yes
.Lpower_shift_arm:
    shl ebx,10
    mov eax,0xf100001f              # cmp x0,#limit
    or eax,ebx
    call imm32
    mov eax,0x54000043              # b.lo .+8
    call imm32
    call t_reject
    test r14d,r14d
    jz 1f
    shl r14d,10
    mov eax,0x91000000              # add x0,x0,#k
    or eax,r14d
    call imm32
1:  mov eax,0xd2800021              # mov x1,#1
    test r15d,256
    jz 2f
    mov eax,0x92800001              # mov x1,#-1
2:  call imm32
    mov eax,0x9ac02020              # lsl x0,x1,x0
    call imm32
.Lshift_yes:
    mov eax,1
    done
.Lshift_skip:
    xor eax,eax
    ret
.endif
