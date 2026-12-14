# A loop with a complete, effect-free guard can start by jumping to
# its test. After the first visit, only the conditional edge remains.
# The ordinary expression parser still resolves every symbol, checks
# types and charges stack space. Shapes never cross a short-circuit join.
.ifndef HEAD_TEST
.section .rodata
# Same order as the six scalar comparisons in operators.
repeat_arm_cc: .byte 0,1,11,12,13,10
.text
# R8 is the entire condition shape. Accept only a live register on
# the left and a register, small signed literal or parameter on the
# right. The body cannot recycle registers declared at a lower depth.
t_repeat_guard:
    cmp qword ptr [t_mirrors],0
    je .Lrepeat_skip
    movzx ecx,r8b
    dec ecx
    cmp ecx,6
    jae .Lrepeat_skip
    mov eax,r8d
    shr eax,16
    mov edi,offset operators+64
1:  cmp eax,[rdi]
    je 2f
    add rdi,32
    cmp rdi,offset operators+256
    jb 1b
.Lrepeat_skip:
    xor eax,eax
    ret
2:  mov rax,r8
    shr rax,8
    cmp al,1
    jb .Lrepeat_skip
    cmp al,9
    ja .Lrepeat_skip
    mov rbx,rdi
    mov r15,r8
    mov [code_end],r13
    dual JMP,0xe9
    jmp t_hole

# RBX identifies the comparison. R14 points to the entry jump's last
# four bytes, immediately before the body. The entry jump keeps the while row.
# As before, the nontrapping back edge belongs to the last body row.
t_repeat_end:
    mov rdi,r14
.ifdef TASK_VECTOR
    cmp r14,[vec_entry]
    jne .Lrepeat_scalar
    mov qword ptr [vec_entry],0
    cmp qword ptr [vec_done],1
    jne .Lrepeat_scalar
    call t_vec_prefix
.Lrepeat_scalar:
.endif
.ifdef TASK_SHIFT
    cmp rdi,r14
    jne 1f
    call t_stream_loop
1:
.endif
.ifdef TASK_VECTOR
    call t_stride_loop
    call t_gcd_range
.endif
    call t_try_remainder
    call patch
    add r14,4
    movzx r12d,r15b
    dec r12d
    mov r13d,r15d
    shr r13d,8
    and r13d,255
    shr r15,32
    cmp r13d,7
    jne 1f
    mov r15d,1
1:  cmp qword ptr [arm_target],0
    jne .Lrepeat_arm
    cmp r13d,6
    ja .Lrepeat_x_other
    # cmp lhs,rhs
    emit 0x48,0x3b,0xc0
    cmp r13d,4
    ja 1f
    or byte ptr [rdi-3],1
1:  mov dl,[mirror_rm+r13-1]
    or [rdi-1],dl
    jmp .Lrepeat_x_left
.Lrepeat_x_other:
    cmp r13d,9
    jne .Lrepeat_x_literal
    # cmp lhs,[rbp+disp]. All parameter displacements are positive.
    cmp r15d,127
    ja 1f
    emit 0x48,0x3b,0x45,0
    mov [rdi-1],r15b
    dec rdi
    jmp .Lrepeat_x_left
1:  emit 0x48,0x3b,0x85
    mov rax,r15
    call imm32
.Lrepeat_x_left:
    cmp r12d,4
    jae 1f
    or byte ptr [rdi-3],4
1:  mov dl,[mirror_rm+r12]
    shl dl,3
    or [rdi-1],dl
    jmp .Lrepeat_x_branch
.Lrepeat_x_literal:
    movsx eax,r15b
    cmp eax,r15d
    jne 1f
    emit 0x48,0x83,0xf8,0
    mov [rdi-1],r15b
    dec rdi
    jmp 2f
1:  emit 0x48,0x81,0xf8
    mov rax,r15
    call imm32
2:  cmp r12d,4
    jae 3f
    or byte ptr [rdi-3],1
3:  mov dl,[mirror_rm+r12]
    or [rdi-1],dl
.Lrepeat_x_branch:
    mov rax,r14
    sub rax,[code_end]
    sub rax,2
    cmp rax,-128
    jl 1f
    emit 0,0
    mov dl,[rbx+21]
    sub dl,0x20                    # SETcc to short Jcc
    mov [rdi-2],dl
    mov [rdi-1],al
    ret
1:  emit 0x0f,0
    mov dl,[rbx+21]
    sub dl,0x10
    mov [rdi-1],dl
    mov rax,r14
    jmp t_relative

.Lrepeat_arm:
    add r12d,9
    shl r12d,5
    cmp r13d,6
    ja 1f
    lea eax,[r13+8]
    shl eax,16
    or eax,0xeb00001f              # cmp xL,xR
    jmp 4f
1:  cmp r13d,9
    jne 2f
    mov eax,r15d
    shl eax,7
    or eax,0xf94003a1              # ldr x1,[x29,#disp]
    call imm32
    jmp 3f
2:  cmp r15d,4095
    ja 5f
    mov eax,r15d
    shl eax,10
    or eax,0xf100001f              # cmp xL,#imm12
    jmp 4f
5:  movsxd rax,r15d
    mov ecx,0xd2800001
    call arm_immediate
3:  mov eax,0xeb01001f
4:  or eax,r12d
    call imm32
    sub rbx,offset operators+64
    shr ebx,5
    movzx ecx,byte ptr [repeat_arm_cc+rbx]
    mov rax,r14
    sub rax,[code_end]
    cmp rax,-1048576
    jl 1f
    shl eax,3                      # imm19 in bits 23 through 5
    and eax,0xffffe0
    or eax,0x54000000
    or eax,ecx
    jmp imm32
1:  xor ecx,1
    mov eax,0x54000040
    or eax,ecx
    call imm32
    mov rax,r14
    jmp t_relative

# Require the complete checked rotation t=a%b, a=b, b=t, guarded
# by b!=0. Preserve the scalar loop in full for zero or negative inputs.
# The register holding t can be read after the loop.
t_try_remainder:
    cmp rdi,r14
    jne .Lrem_out
    mov rax,r15
    shr rax,8
    cmp rax,(K_NE<<8)+8
    jne .Lrem_out
    cmp qword ptr [arm_target],0
    jne .Lrem_out
    cmp qword ptr [t_opt],0
    je .Lrem_out
    mov rax,[code_end]
    sub rax,r14
    # Branch displacement, two loads, zero check, checked DIV template,
    # overflow displacement and six three-byte register transfers.
    cmp rax,4+6+9+(.Ldivide_end-.Ldivide_start)+4+18
    je .Lrem_check
.Lrem_out:
    ret
.Lrem_skip:
    mov rdi,r14
    done
.Lrem_check:
    save
    lea rbp,[r14+4]
    # t_repeat_guard already checked the one-based B slot in 1..6.
    movzx r12d,r15b
    dec r12d
    imul r12d,r12d,3
    mov eax,[rbp+3]
    xor eax,[mirror_read+r12]
    and eax,0xffffff
    cmp eax,0x10000              # MOV rcx,B in place of MOV rax,B
    jne .Lrem_skip
    mov eax,[rbp+6]
    cmp eax,0x0fc98548           # TEST rcx,rcx and JE rel32
    jne .Lrem_skip
    cmp byte ptr [rbp+10],0x84
    jne .Lrem_skip
    movsxd rax,dword ptr [rbp+11]
    lea rax,[rax+rbp+15]
    cmp rax,[t_error]
    jne .Lrem_skip
    lea rdi,[rbp+15]
    mov esi,offset .Ldivide_start
    mov ecx,.Ldivide_end-.Ldivide_start
    repe cmpsb
    jne .Lrem_skip
    movsxd rax,dword ptr [rdi]
    lea rax,[rdi+rax+4]
    cmp rax,[t_error]
    jne .Lrem_skip
    # Advance past the checked overflow displacement.
    lea rsi,[rdi+4]
    mov eax,[rsi]
    and eax,0xffffff
    cmp eax,0xd08948            # MOV rax,rdx
    jne .Lrem_skip
    # t=rax, read b, write a, read t, write b. A, B and T are distinct.
    mov eax,[rsi+6]
    xor eax,[mirror_read+r12]
    test eax,0xffffff
    jnz .Lrem_skip
    mov eax,[rsi+14]
    shr eax,8
    xor eax,[mirror_write+r12]
    test eax,0xffffff
    jnz .Lrem_skip
    mov eax,[rbp]
    mov edx,[rsi+9]
    call t_mirror_pair
    cmp ecx,30
    je .Lrem_skip
    mov r13d,ecx
    mov eax,[rsi+12]
    mov edx,[rsi+3]
    call t_mirror_pair
    cmp ecx,30
    je .Lrem_skip
    cmp ecx,r13d
    je .Lrem_skip
    mov ebx,ecx
    # Scalar iterations jump over the new entry to the usual comparison.
    # Redirect only the initial edge. Copy the already verified A,B loads.
    emit 0xe9
    call t_hole
    mov r15,rax
    mov rdi,r14
    call patch
    mov rsi,rbp
    mov ecx,6
    call append_code
    mov esi,offset .Lrem_fast
    mov ecx,.Lrem_done-.Lrem_fast
    call append_code
    lea rsi,[mirror_write+r13]
    mov ecx,3
    call append_code
    emit 0x31,0xc0
    lea rsi,[mirror_write+rbx]
    mov ecx,3
    call append_code
    lea rsi,[mirror_write+r12]
    mov ecx,3
    call append_code
    mov rdi,r15
.ifdef TASK_VECTOR
    mov [gcd_entry],r14
    mov rax,[code_end]
    mov [gcd_test],rax
    mov [gcd_a],r13
    mov [gcd_b],r12
    mov [gcd_t],rbx
.endif
    done

# Match a complete MOV pair excluding the guard slot in R12D. Return
# its table byte offset or 30 if the register or direction mismatches.
t_mirror_pair:
    xor ecx,ecx
1:  cmp ecx,r12d
    je 2f
    mov edi,[mirror_read+rcx]
    xor edi,eax
    test edi,0xffffff
    jne 2f
    mov edi,[mirror_write+rcx]
    xor edi,edx
    test edi,0xffffff
    jz 3f
2:  add ecx,3
    cmp ecx,30
    jb 1b
3:  ret
.pushsection .rodata
.Lrem_fast:
    test rcx,rcx
    jle .Lrem_back
    test rax,rax
    jle .Lrem_back
    # For a ratio of at least 64, reduce the larger input once.
    # This also ends exact multiples immediately, including division by 1.
    mov rdx,rax
    shr rdx,6
    cmp rdx,rcx
    jae .Lrem_reduce
    mov rdx,rcx
    shr rdx,6
    cmp rdx,rax
    jb .Lrem_binary
    mov rdx,rax
    mov rax,rcx
    mov rcx,rdx
.Lrem_reduce:
    xor edx,edx
    div rcx
    mov rax,rcx
    test rdx,rdx
    jz .Lrem_done
    mov rcx,rdx
.Lrem_binary:
    # Binary GCD. Save the common shift and keep RAX odd. REP BSF
    # (TZCNT on BMI1) only sees nonzero inputs. Its flags are unused.
    # R8 may itself be a live mirror. XMM0 and XMM1 are scratch.
    movq xmm1,r8
    mov rdx,rcx
    or rcx,rax
    rep bsf rcx,rcx
    movd xmm0,ecx
    rep bsf rcx,rax
    shr rax,cl
    rep bsf rcx,rdx
    # At each subtraction both inputs are odd. Keep the smaller one
    # in RAX. The two differences have equal trailing zero counts.
    # Equality exits before BSF, and every other step reduces the sum.
1:  shr rdx,cl
    mov r8,rax
    sub r8,rdx
    jz 2f
    mov rcx,rdx
    sub rdx,rax
    cmovb rax,rcx
    cmovae r8,rdx
    rep bsf rcx,rdx
    mov rdx,r8
    jmp 1b
2:  movd ecx,xmm0
    shl rax,cl
    movq r8,xmm1
.Lrem_done:
# Three MOVs and XOR eax,eax update the complete observed state.
.set .Lrem_back,.+11
.popsection
.endif
