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
    call t_series
    call t_stride_loop
    call t_byte_count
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

.ifdef TASK_SHIFT
# Version one frame loop after its ordinary checked lowering. Both buffers
# have the same start, the output index advances by one and the input
# advances by a frame value. No loop names or extents are special.
.bss
order_args:   .quad 0
order_ready:  .quad 0
order_next:   .quad 0
order_index:  .quad 0
order_output: .long 0
order_space:  .long 0
order_bias:   .byte 0
.text

# A deferred frame index and an entire RHS of the form words[i] +/- k.
# Require the same slot, capacity, base, scale and both original trap
# targets. No call, aliasing write or second operand can intervene.
t_word_update:
    bt r14,32
    jnc t_put
    cmp qword ptr [rbx+T_KIND],T_WORDS
    jne t_put
    lea rax,[r15+37]
    cmp rax,[code_end]
    jne t_put
    mov eax,[r15]
    and eax,0xffffff
    cmp eax,0x858b48                # mov rax,[rbp+disp32]
    jne t_put
    cmp [r15+3],r14d
    jne t_put
    cmp word ptr [r15+7],0x3d48     # cmp rax,capacity
    jne t_put
    mov eax,[rbx+F_COUNT]
    cmp [r15+9],eax
    jne t_put
    cmp word ptr [r15+13],0x830f    # jae error
    jne t_put
    movsxd rax,dword ptr [r15+15]
    lea rax,[r15+rax+19]
    cmp rax,[t_error]
    jne t_put
    cmp dword ptr [r15+19],0xc7848b49
    jne t_put
    mov eax,[rbx+F_CODE]
    cmp [r15+23],eax
    jne t_put
    cmp word ptr [r15+27],0x8348
    jne t_put
    cmp byte ptr [r15+29],0xc0    # add rax,imm8
    je 1f
    cmp byte ptr [r15+29],0xe8    # sub rax,imm8
    jne t_put
1:  cmp word ptr [r15+31],0x800f  # jo error
    jne t_put
    movsxd rcx,dword ptr [r15+33]
    lea rcx,[r15+rcx+37]
    cmp rcx,[t_error]
    jne t_put
    # Keep the checked index in RAX. Read and update RCX so overflow
    # still fails before memory changes. The statement consumes the value.
    or byte ptr [r15+21],8         # mov rcx,[r15+rax*8+disp32]
    or byte ptr [r15+29],1
    emit 0x49,0x89,0x8c,0xc7       # mov [r15+rax*8+disp32],rcx
    jmp imm32

# The deferred frame read emitted no bytes. R15 must start the entire
# shared comparison, with only a byte-safe literal added to its result.
t_order_store:
    cmp r8,T_CMP_BYTE
    jne t_word_update
    cmp r15,[order_args]
    jne t_put
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne t_put
    bt r14,32
    jnc t_put
    movsx rax,r14b
    cmp eax,r14d
    jne t_put
    test eax,eax
    jns t_put
    mov [order_index],rax
    mov rdx,[code_end]
    cmp byte ptr [rdx-5],0x05    # add eax,imm32
    jne t_put
    mov eax,[rdx-4]
    mov [order_bias],al
    mov eax,[rbx+F_CODE]
    mov [order_output],eax
    mov eax,[rbx+F_COUNT]
    mov [order_space],eax
    call t_put
    mov rax,[code_end]
    mov [order_next],rax
    mov [order_ready],r15
    ret

# Recognize a complete backwards word shift after ordinary checked
# lowering. Match both reads, both failure targets and the entire body.
# No call, other write, join or index update can intervene. Only the four
# extended index mirrors use this spelling. Other shapes stay scalar.
.pushsection .rodata
# Reference and replacement offsets are relative to their own starts.
.macro shift_field name,base,back=0
    .set shift_\name,.-.Lshift_\base-\back
.endm
.macro shift_read
    # The unsigned read guard also rejects overflow of the final step.
    mov rax,r8
    sub rax,1
    .byte 0x48,0x3d
    .long 0
    .byte 0x0f,0x83
    .long 0
    mov rax,[r15+rax*8+0x10000]
.endm
.Lshift_reference:
    mov rax,r8
    cmp rax,0
    setg al
    movzx eax,al
    test rax,rax
    .byte 0x0f,0x84
    .long .Lshift_join-.-4
    shift_field first,reference
    shift_read
    cmp rax,r8
    shift_field value,reference,1
    setg al
    movzx eax,al
.Lshift_join:
    test rax,rax
    .byte 0x0f,0x84
    .long 0
.Lshift_body:
    shift_read
    shift_field dest,reference
    cmp r8,0x10000
    .byte 0x0f,0x83
    .long 0
    mov [r15+r8*8+0x10000],rax
    shift_field update,reference
    dec r8
.Lshift_limit:
    shift_field size,reference
    .set shift_body,.Lshift_body-.Lshift_reference
    .set shift_copy,shift_body-shift_first
.purgem shift_read

# Positive j implies j-1 cannot overflow. The first source check proves
# j <= count, and every taken back edge decreases j while keeping it
# positive. RAX holds the compared word until the destination check.
.Lshift_fast:
    test r8,r8
    jle .Lshift_exit
    cmp r8,0x10000
    .byte 0x0f,0x87
    .long 0
    shift_field read,fast
    mov rax,[r15+r8*8+0x10000]
    cmp rax,r8
    jle .Lshift_exit
    shift_field store,fast
    cmp r8,0x10000
    .byte 0x0f,0x83
    .long 0
    mov [r15+r8*8+0x10000],rax
    shift_field step,fast
    dec r8
    jnz .Lshift_fast+shift_read
.Lshift_exit:
    shift_field end,fast
.purgem shift_field
.popsection

t_shift_loop:
    lea rax,[r13+shift_size]
    cmp rax,[code_end]
    jne .Lord_skip
    lea rax,[r13+shift_body-4]
    cmp rax,r14
    jne .Lord_skip
    cmp qword ptr [t_mirrors],0
    je .Lord_skip
    mov rax,[arm_target]
    or rax,[wasm_target]
    jnz .Lord_skip
    cmp qword ptr [t_opt],0
    je .Lord_skip
    # Instantiate the reference from the two register fields, extents,
    # displacements and known trap address. Compare all bytes before use.
    # ModRM.reg selects R8 through R11, ModRM.rm must be RAX.
    movzx r8d,byte ptr [r13+2]
    sub r8d,0xc0
    test r8d,~0x18
    jnz .Lord_skip
    mov r9d,r8d
    shr r9d,3
    movzx edx,byte ptr [r13+shift_value]
    and edx,0x38
    mov r10,[t_error]
    sub r10,r13
    sub rsp,shift_size
    mov rdi,rsp
    mov esi,offset .Lshift_reference
    mov ecx,shift_size
    rep movsb
    .irp pos,2,shift_first+2,shift_body+2,shift_dest+16
        or [rsp+\pos],r8b
    .endr
    or [rsp+shift_value],dl
    or [rsp+shift_dest+2],r9b
    or [rsp+shift_update+2],r9b
    .irp pos,shift_first+19,shift_body+19,shift_dest+13
        lea eax,[r10-(\pos)]
        mov [rsp+\pos-4],eax
    .endr
    .irp pos,shift_first+9,shift_first+23
        mov eax,[r13+\pos]
        mov [rsp+\pos],eax
        mov [rsp+\pos+shift_copy],eax
    .endr
    .irp pos,shift_dest+3,shift_dest+17
        mov eax,[r13+\pos]
        mov [rsp+\pos],eax
    .endr
    mov rsi,rsp
    mov rdi,r13
    mov ecx,shift_size
    repe cmpsb
    lea rsp,[rsp+shift_size]
    jne .Lord_skip

    mov r11d,[r13+shift_first+9]
    mov ebx,[r13+shift_first+23]
    sub ebx,8
    jo .Lord_skip
    mov esi,offset .Lshift_fast
    mov rdi,r13
    mov ecx,shift_end
    rep movsb
    mov [code_end],rdi
    or [r13+2],r8b
    or [r13+2],r9b
    or [r13+7],r9b
    mov [r13+8],r11d
    lea eax,[r10-shift_read]
    mov [r13+14],eax
    or [r13+shift_read+3],r8b
    mov [r13+shift_read+4],ebx
    or [r13+shift_read+10],dl
    or [r13+shift_store+2],r9b
    mov eax,[r13+shift_dest+3]
    mov [r13+shift_store+3],eax
    lea eax,[r10-shift_store-13]
    mov [r13+shift_store+9],eax
    or [r13+shift_store+16],r8b
    mov eax,[r13+shift_dest+17]
    mov [r13+shift_store+17],eax
    or [r13+shift_step+2],r9b

    # Preserve statement locations on the shortened store and decrement.
    mov rdi,[map_base]
    test rdi,rdi
    jz 3f
    mov rcx,[rdi+40]
    shl rcx,4
    mov rax,r13
    sub rax,offset image
1:  test rcx,rcx
    jz 3f
    mov rdx,[rdi+rcx+32]
    sub rdx,rax
    cmp rdx,shift_update
    jne 2f
    sub qword ptr [rdi+rcx+32],shift_update-shift_step
    sub rcx,16
    jmp 1b
2:  cmp rdx,shift_body
    jne 3f
    sub qword ptr [rdi+rcx+32],shift_body-shift_store
3:  mov eax,1
    ret

.macro order_opcode addr,opcode
    mov eax,[\addr]
    and eax,0xffffff
    cmp eax,\opcode
    jne .Lord_skip
.endm

# Each update must read and write the same slot and trap on overflow.
# BASE points to MOV rax,[rbp+disp32]. END points just past ADD.
.macro order_update base,end,slot,low
    order_opcode \base,0x858b48
    cmp [\base+3],\slot
    jne .Lord_skip
    cmp word ptr [\end],0x800f
    jne .Lord_skip
    movsxd rax,dword ptr [\end+2]
    lea rax,[\end+rax+6]
    cmp rax,[t_error]
    jne .Lord_skip
    order_opcode \end+6,0x458948
    cmp [\end+9],\low
    jne .Lord_skip
.endm

# Match the complete checked frame loop after type checking. A positive
# index is the first and largest destination. The only other operation
# subtracts one from that same positive local, so it cannot overflow.
.pushsection .rodata
.Lfill_reference:
    .byte 0x48,0x8b,0x85
    .long 0
    cmp rax,0
    .byte 0x0f,0x8e
    .long 0
.Lfill_body:
    mov rax,0
    mov rcx,[rbp-8]
    cmp rcx,0x10000
    .byte 0x0f,0x83
    .long 0
    mov [r15+rcx*8+0x10000],rax
.Lfill_step:
    .byte 0x48,0x8b,0x85
    .long 0
    sub rax,1
    .byte 0x0f,0x80
    .long 0
    mov [rbp-8],rax
.set fill_size,.-.Lfill_reference

# Keep the guard and both statement offsets. REP uses the normal clear
# direction flag and leaves RCX zero. No mirrors are live in this form.
.Lfill_fast:
    mov rcx,rax
    cmp rax,0x10000
    .byte 0x0f,0x83
    .long 0
    lea rdi,[r15+0x10000]
    mov rax,0
    rep stosq
.if (.-.Lfill_fast) != (.Lfill_step-.Lfill_body)
    .error "fill statement offsets changed"
.endif
    mov [rbp-8],rcx
.set fill_length,.-.Lfill_fast
.popsection

t_descending_fill:
    lea rax,[r13+fill_size]
    cmp rax,[code_end]
    jne .Lord_skip
    lea rax,[r13+13]
    cmp rax,r14
    jne .Lord_skip
    mov rax,[t_mirrors]
    or rax,[arm_target]
    or rax,[wasm_target]
    or rax,[stream_mode]
    jnz .Lord_skip
    cmp qword ptr [t_opt],0
    je .Lord_skip
    movsx r8d,byte ptr [r13+3]
    test r8d,r8d
    jns .Lord_skip
    test r8b,7
    jnz .Lord_skip
    mov r9,[t_error]
    sub r9,r13
    sub rsp,fill_size
    mov rdi,rsp
    mov esi,offset .Lfill_reference
    mov ecx,fill_size
    rep movsb
    mov [rsp+3],r8d
    mov [rsp+27],r8b
    mov [rsp+52],r8d
    mov [rsp+69],r8b
    .irp field,20,31,45
        mov eax,[r13+\field]
        mov [rsp+\field],eax
    .endr
    .irp end,41,66
        lea eax,[r9-\end]
        mov [rsp+\end-4],eax
    .endr
    mov rdi,r13
    mov rsi,rsp
    mov ecx,fill_size
    repe cmpsb
    lea rsp,[rsp+fill_size]
    jne .Lord_skip

    # The checked words allocation bounds base+8 and the last store.
    mov r10d,[r13+20]
    mov r11d,[r13+31]
    mov edx,[r13+45]
    add edx,8
    jo .Lord_skip
    lea rdi,[r14+4]
    mov esi,offset .Lfill_fast
    mov ecx,fill_length
    rep movsb
    mov [code_end],rdi
    mov [rdi-1],r8b
    mov [r13+22],r11d
    lea eax,[r9-32]
    mov [r13+28],eax
    mov [r13+35],edx
    mov [r13+42],r10d
    mov rdi,r14
    call patch
    mov eax,1
    ret

# while a % b == 0 { a = a / b; }. The checked divide leaves the
# quotient in RAX and the remainder in RDX on all three success paths.
# Keep the first divide intact, including zero and MIN / -1 failures.
.equ quotient_size,15+(.Ldivide_end-.Ldivide_start)+4
t_quotient_loop:
    lea rax,[r13+quotient_size+9]
    cmp rax,r14
    jne .Lord_skip
    lea rax,[r14+quotient_size+7]
    cmp rax,[code_end]
    jne .Lord_skip
    mov rax,[arm_target]
    or rax,[wasm_target]
    jnz .Lord_skip
    cmp qword ptr [t_opt],0
    je .Lord_skip
    cmp qword ptr [t_mirrors],0
    je .Lord_skip
    # MOV rax,rdx; CMP rax,0; JNE exit. R14 is its displacement.
    mov rax,0x0f00f88348d08948
    cmp [r14-9],rax
    jne .Lord_skip
    cmp byte ptr [r14-1],0x85
    jne .Lord_skip
    save
    # Both sequences start with identical operands. A is read and
    # written in the same register. B is a scalar read into RCX.
    mov rax,[r13]
    cmp rax,[r14+4]
    jne .Lquotient_skip
    mov edx,[r14+quotient_size+3]
    shr edx,8
    mov r12d,-1
    call t_mirror_pair
    cmp ecx,30
    je .Lquotient_skip
    mov ebx,edx
    mov eax,[r13+3]
    xor eax,0x10000
    xor ecx,ecx
1:  mov edx,[mirror_read+rcx]
    xor edx,eax
    test edx,0xffffff
    jz 2f
    add ecx,3
    cmp ecx,30
    jb 1b
.Lquotient_skip:
    xor eax,eax
    done
2:  mov rsi,r13
3:  cmp dword ptr [rsi+6],0x0fc98548
    jne .Lquotient_skip
    cmp byte ptr [rsi+10],0x84
    jne .Lquotient_skip
    movsxd rax,dword ptr [rsi+11]
    lea rax,[rax+rsi+15]
    cmp rax,[t_error]
    jne .Lquotient_skip
    lea rdi,[rsi+15]
    mov esi,offset .Ldivide_start
    mov ecx,.Ldivide_end-.Ldivide_start
    repe cmpsb
    jne .Lquotient_skip
    movsxd rax,dword ptr [rdi]
    lea rax,[rax+rdi+4]
    cmp rax,[t_error]
    jne .Lquotient_skip
    lea rsi,[r14+4]
    cmp rdi,r14
    jb 3b

    # TEST rdx,rdx; JNE exit; MOV a,rax; JMP guard.
    lea rdi,[r14-9]
    mov dword ptr [rdi],0x75d28548
    mov byte ptr [rdi+4],5
    mov [rdi+5],ebx
    mov byte ptr [rdi+8],0xeb
    mov byte ptr [rdi+9],-(quotient_size+10)
    lea rax,[rdi+10]
    mov [code_end],rax
    # The only body instruction starts eight bytes earlier. A same-line
    # body has no separate map row. The guard and both traps stay put.
    mov rsi,[map_base]
    test rsi,rsi
    jz 4f
    mov rcx,[rsi+40]
    shl rcx,4
    jz 4f
    lea rax,[r14+4]
    sub rax,offset image
    cmp [rsi+rcx+32],rax
    jne 4f
    sub qword ptr [rsi+rcx+32],8
4:  mov eax,1
    done

# R13 starts the complete signed <= guard. R14 points at its exit.
t_order_loop:
    call t_quotient_loop
    test eax,eax
    jnz .Lrows_applied
    call t_descending_fill
    test eax,eax
    jnz .Lrows_applied
    call t_select_rows
    test eax,eax
    jnz .Lrows_applied
    cmp qword ptr [order_ready],0
    je t_shift_loop
    lea rdx,[r14+4]
    cmp rdx,[order_ready]
    jne .Lord_skip
    cmp rdx,[order_args]
    jne .Lord_skip
    lea rcx,[r13+20]
    cmp rcx,rdx
    jne .Lord_skip
    order_opcode r13,0x858b48
    order_opcode r13+7,0x853b48
    cmp word ptr [r13+14],0x8f0f
    jne .Lord_skip
    movsx r8,byte ptr [r13+3]
    cmp r8d,[r13+3]
    jne .Lord_skip
    test r8d,r8d
    jns .Lord_skip
    movsx r9,byte ptr [r13+10]
    cmp r9d,[r13+10]
    jne .Lord_skip
    # Exact 27-byte argument list, with the minimum extent in ESI.
    order_opcode rdx,0xbf8d49
    cmp byte ptr [rdx+7],0xbe
    jne .Lord_skip
    order_opcode rdx+12,0x558b48
    cmp byte ptr [rdx+15],r8b
    jne .Lord_skip
    order_opcode rdx+16,0x8f8d49
    order_opcode rdx+23,0x558b4c
    movsx r10,byte ptr [rdx+26]
    mov r11,[order_index]
    cmp r8,r11
    je .Lord_skip
    # Only these two updates can follow the store, in either order.
    mov rsi,[order_next]
    lea rcx,[rsi+45]
    cmp rcx,[code_end]
    jne .Lord_skip
    lea rdi,[rsi+24]
    cmp [rsi+3],r8d
    je 1f
    mov rdi,rsi
    add rsi,21
1:  order_update rsi,rsi+14,r8d,r8b
    order_update rdi,rdi+11,r11d,r11b
    cmp dword ptr [rdi+7],0x01c08348
    jne .Lord_skip
    order_opcode rsi+7,0x850348
    movsx r12,byte ptr [rsi+10]
    cmp [rsi+10],r12d
    jne .Lord_skip
    # Neither induction variable may supply the limit, width or stride.
    .irp slot,r9,r10,r12
        cmp r8,\slot
        je .Lord_skip
        cmp r11,\slot
        je .Lord_skip
    .endr
    cmp qword ptr [t_dispatch],0
    je .Lord_skip
    cmp qword ptr [code_end],offset image_end-(.Lord_end-.Lord_begin)-12
    ja .Lord_skip
.purgem order_update
.purgem order_opcode

    # Move the first load to the scalar back edge. Enter through a
    # single jump to the new checks. The original exit skips both paths.
    mov rbx,[code_end]
    mov ecx,7
    mov rsi,r13
    call append_code
    lea rax,[r13+7]
    call t_jump
    mov rax,[code_end]
    sub rax,r13
    sub eax,5
    mov byte ptr [r13],0xe9
    mov [r13+1],eax
    mov word ptr [r13+5],0x9066
    mov rsi,offset .Lord_begin
    mov ecx,.Lord_end-.Lord_begin
    call append_code
    sub rdi,.Lord_end-.Lord_begin
    mov [rdi+.Lord_pos-.Lord_begin-1],r8b
    mov [rdi+.Lord_limit-.Lord_begin-1],r9b
    mov [rdi+.Lord_length-.Lord_begin-1],r10b
    mov [rdi+.Lord_count-.Lord_begin-1],r11b
    mov [rdi+.Lord_step-.Lord_begin-1],r12b
    .irp path,ord,medium,reverse
        mov [rdi+.L\path\()_reload-.Lord_begin-1],r10b
    .endr
    mov [rdi+.Lord_write_pos-.Lord_begin-1],r8b
    mov [rdi+.Lord_write_count-.Lord_begin-1],r11b
    mov rsi,[order_ready]
    # Each path uses the same two bases, output and bias.
    mov r8d,[rsi+3]
    mov r9d,[rsi+19]
    mov r10d,[order_output]
    mov r11b,[order_bias]
    .irp path,ord,block,medium,reverse,packed
        mov [rdi+.L\path\()_left-.Lord_begin-4],r8d
        mov [rdi+.L\path\()_right-.Lord_begin-4],r9d
        mov [rdi+.L\path\()_emit-.Lord_begin-4],r10d
        mov [rdi+.L\path\()_bias-.Lord_begin-1],r11b
    .endr
    mov eax,[rsi+8]
    mov [rdi+.Lord_cap-.Lord_begin-4],eax
    mov eax,[order_space]
    mov [rdi+.Lord_space-.Lord_begin-4],eax
    mov eax,[t_dispatch]
    mov [rdi+.Lord_feature-.Lord_begin-4],eax
    mov [rdi+.Lmedium_feature-.Lord_begin-4],eax
    mov rax,[t_cmpbytes]
    add rax,tx_cmpbytes_valid-tx_cmpbytes
    sub rax,rdi
    sub eax,.Lord_call-.Lord_begin
    mov [rdi+.Lord_call-.Lord_begin-4],eax
    add eax,.Lord_call-.Lmedium_call
    mov [rdi+.Lmedium_call-.Lord_begin-4],eax
    sub rbx,rdi
    sub ebx,.Lord_return-.Lord_begin
    mov [rdi+.Lord_return-.Lord_begin-4],ebx
    mov rdi,r14
    call patch
    mov eax,1
    ret
.Lord_skip:
    xor eax,eax
.Lrows_applied:
    ret

.pushsection .rodata
# All displacements and extents below are patched in the copy. Force
# the long form for each buffer. Fail before any store, including for
# an empty range. Unsigned comparisons also exclude negative offsets.
.macro order_inputs path,reload=1
    lea rdi,[r15+rbx+0x1000000]
.L\path\()_left:
    lea rsi,[r15+rbx+0x1000000]
.L\path\()_right:
    .if \reload
    mov r10,[rbp-8]
.L\path\()_reload:
    .endif
.endm

.macro order_output_byte path
    add al,1
.L\path\()_bias:
    mov [r15+r12+0x1000000],al
.L\path\()_emit:
    add rbx,r13
    inc r12
    cmp rbx,r14
.endm

.Lord_begin:
    mov r8,[rbp-8]
.Lord_pos:
    mov r9,[rbp-8]
.Lord_limit:
    mov r10,[rbp-8]
.Lord_length:
    mov rdx,[rbp-8]
.Lord_count:
    mov rax,[rbp-8]
.Lord_step:
    cmp r8,r9
    ja .Lord_fail
    mov esi,0x1000000
.Lord_cap:
    sub rsi,r9
    jb .Lord_fail
    cmp r10,rsi
    ja .Lord_fail
    test rax,rax
    jle .Lord_fail
    mov rcx,r9
    add rcx,rax
    jo .Lord_fail
    # Positive stride needs at most last - start + 1 output bytes.
    mov ecx,0x1000000
.Lord_space:
    sub rcx,rdx
    jb .Lord_fail
    mov rsi,r9
    sub rsi,r8
    cmp rsi,rcx
    jb .Lord_enter
.Lord_fail:
    .byte 0xe9
    .long 0
.Lord_return:
.Lord_enter:
    # The original seven argument pushes already charged 56 bytes.
    # Keep only the two counters, stride and limit across helper calls.
    push rbx
    push r12
    push r13
    push r14
    mov rbx,r8
    mov r12,rdx
    mov r13,rax
    mov r14,r9
    lea rcx,[r10-17]
    cmp rcx,48
    ja .Lmedium_check
# Compare all but the final byte using overlapping 16 or 32 byte
# windows. An unequal prefix hands this record and all remaining ones
# to the ordered helper. No output is written for this record twice.
.Lblock_each:
    order_inputs block,0
    movups xmm0,[rdi]
    movups xmm1,[rsi]
    movups xmm2,[rdi+r10-17]
    movups xmm3,[rsi+r10-17]
    pcmpeqb xmm0,xmm1
    pcmpeqb xmm2,xmm3
    pand xmm0,xmm2
    cmp r10d,33
    jbe .Lblock_test
    movups xmm4,[rdi+16]
    movups xmm5,[rsi+16]
    movups xmm6,[rdi+r10-33]
    movups xmm7,[rsi+r10-33]
    pcmpeqb xmm4,xmm5
    pcmpeqb xmm6,xmm7
    pand xmm4,xmm6
    pand xmm0,xmm4
.Lblock_test:
    pmovmskb eax,xmm0
    inc ax
    jnz .Lord_each
    movzx eax,byte ptr [rdi+r10-1]
    cmp al,[rsi+r10-1]
    seta al
    sbb al,0
    order_output_byte block
    jbe .Lblock_each
    jmp .Lorder_exit
# The helper can change R10. Reload the invariant width every time.
# Do not move a load across an output store, even for aliased buffers.
.Lord_each:
    order_inputs ord
    lea r11,[r15+0x1000000]
.Lord_feature:
    .byte 0xe8
    .long 0
.Lord_call:
    order_output_byte ord
    jbe .Lord_each
.Lorder_exit:
    jmp .Lblock_done
.Lmedium_check:
    # The sample mask holds 64 bins of 16 bytes. Full scans still
    # stop at twelve groups. Larger records can use prefixes only.
    lea rcx,[r10-128]
    cmp rcx,1024-128
    ja .Lord_each

# The helper preserves R11 and the low halves of XMM8 through XMM11.
# Keep counts, occupied bins, width and the left base in those vectors.
# CMP sets carry exactly for equality. CH counts the first 32 real
# outputs and CL counts equal records. No speculative reads or stores.
    movd xmm10,r10d
    pxor xmm8,xmm8
    pxor xmm9,xmm9
.Lmedium_begin:
    order_inputs medium
    movd xmm11,edi
.Lsample_call:
    lea r11,[r15+0x1000000]
.Lmedium_feature:
    .byte 0xe8
    .long 0
.Lmedium_call:
    # CH reaches 32 only once. Calls after that point retry a wide
    # record whose prefix matched. XMM8 survives the helper.
    movd r8d,xmm8
    cmp r8d,32*256
    jae .Lwide_answer
    # The wide helper returns its left vector in RDI and the first
    # unequal lane in ECX. Bin their sum relative to the record base.
    # Ignore equal records. Only the choice of scan uses this mask.
    add edi,ecx
    movq rcx,xmm9
    mov rdx,rcx
    movd r8d,xmm11
    sub edi,r8d
    shr edi,4
    bts rcx,rdi
    test al,al
    cmovz rcx,rdx
    movq xmm9,rcx
    movd ecx,xmm8
    cmp al,1
    adc ecx,256
    movd xmm8,ecx
    order_output_byte medium
    ja .Lblock_done
    cmp ch,32
    jne .Lmedium_begin
    # At least twelve mismatches must contribute to the mask.
    cmp cl,20
    ja .Lord_each
    # Require 257 remaining records before choosing an inline scan.
    # This bounds both lookaheads well inside the position type.
    mov rdx,r14
    sub rdx,rbx
    shr rdx,8
    cmp rdx,r13
    jb .Lord_each
    movq rcx,xmm9
    movd edi,xmm10
    # Both low bins fit in 32 bytes. SSE2 is sufficient here.
    # Try just 24 and leave a matching prefix to the ordered helper.
    cmp rcx,3
    jbe .Lcompact
    # A positive R8D reloads the full scan. Use -1 for the AVX2
    # prefix (-2 remembers a wide equality). EDX counts how many
    # occupied bins to discard.
    mov r8d,33
    mov edx,3
    # Require every one of the four head bins before scanning
    # the first group alone. A few fixed positions favor the helper.
    cmp rcx,16
    jae .Lreverse_late
    mov r8d,-1
    jmp .Lreverse_bins
.Lreverse_late:
    # Require four bins anywhere below width 384, four from byte
    # 192 through width 512. On wider records require both a
    # mismatch in the middle and eight bins from byte 320. This
    # leaves separated clusters near the ends to the helper.
    cmp edi,384
    jb .Lreverse_bins
    cmp edi,512
    ja .Lreverse_wide
    shr rcx,12
    jmp .Lreverse_bins
.Lreverse_wide:
    cmp edi,768
    ja .Lord_each
    test ecx,0xfff00
    jz .Lord_each
    shr rcx,20
    mov dl,7
.Lreverse_bins:
    lea rax,[rcx-1]
    and rcx,rax
    jz .Lord_each
    dec edx
    jnz .Lreverse_bins
    # The helper may already have confirmed AVX2 for this task.
    cmp byte ptr [r11],2
    je .Lreverse_ready
    push rbx
    tx_require_avx .Lreverse_plain
    tx_require_avx2 .Lreverse_plain
    pop rbx
.Lreverse_ready:
    mov edx,32

# The full scan starts with the last byte as a safe candidate.
# While more than 64 bytes remain, a subtraction cannot underflow.
# Finish with the head at offset zero, allowing overlap. Each earlier
# mismatch supersedes any later one. Only the head can run alone.
.Lreverse_each:
    order_inputs reverse
    # Hint only the first byte of a future record inside the checked
    # range. Always load the actual bytes after the preceding store.
    lea rax,[rbx+r13*8]
    cmp rax,r14
    ja .Lorder_current
    prefetcht0 [rdi+r13*8]
    prefetcht0 [rsi+r13*8]
.Lorder_current:
    mov r11d,r8d
    test r8d,r8d
    js .Lreverse_head
    mov ecx,edx
    mov al,[rdi]
    cmp al,[rsi]
    jne .Lreverse_sign
.Lreverse_tail:
    lea r11,[r10-1]
.macro order_group base
    vmovdqu ymm0,[rdi+\base]
    vpcmpeqb ymm0,ymm0,[rsi+\base]
    vmovdqu ymm1,[rdi+\base+32]
    vpcmpeqb ymm1,ymm1,[rsi+\base+32]
    vpmovmskb ecx,ymm0
    vpmovmskb eax,ymm1
    shl rax,32
    or rcx,rax
    # Increment carries to the first unequal lane. BSF sets ZF on
    # wraparound. LEA preserves ZF, so the unspecified position for
    # a zero input is never selected as an address.
    inc rcx
    bsf rcx,rcx
    .ifnc \base,0
    lea rcx,[rcx+\base]
    .endif
    cmovnz r11,rcx
.endm
.Lreverse_loop:
    sub r10,64
    order_group r10
    cmp r10,64
    ja .Lreverse_loop
    # A single retry already established equality through byte 63.
    # The last reverse group starts at or before 64. No gap remains.
    # Resume the prefix path even when a late mismatch was found.
    cmp r8d,35
    jne .Lreverse_head
    mov r8d,-1
    mov ecx,edx
    jmp .Lafter_head
.Lreverse_head:
    order_group 0
.purgem order_group
    # A matching head in prefix mode leaves a negative sentinel.
    # Resolve the remaining bytes before storing the result.
    mov ecx,edx
    test r11d,r11d
    js .Lreverse_missed
    cmp r11d,64
    cmovae ecx,r8d
.Lafter_head:
    mov al,[rdi+r11]
    cmp al,[rsi+r11]
.Lreverse_sign:
    # Only a mismatch outside the head resets the countdown.
    # The byte-zero shortcut keeps ECX equal to EDX and leaves a
    # value below 64 in R11D, also an early result.
    cmovne edx,ecx
.Lorder_sign:
    seta al
    sbb al,0
.Lall_write:
    order_output_byte reverse
    ja .Lreverse_done
    dec edx
    jnz .Lreverse_each
    # At expiry a head mismatch selects the prefix scan. Equality
    # leaves the final byte as the candidate and selects the helper.
    cmp r11d,64
    jae .Lreverse_plain_done
    mov r8d,-1
    jmp .Lreverse_ready
.Lcompact:
    # At least 256 strides fit. Guard both the 16-step hints and
    # the optional five-step probe with the last safe 16-step start.
    imul r11,r13,16
    mov r10,r14
    sub r10,r11
    order_inputs packed,0
    # Keep the usual two endpoint hints unless a sampled mismatch
    # fell in the first 16 bytes and the two operands always start
    # at the same offset within a line. At offsets 41 through 48
    # only the third word can need a second line.
    xor edx,edx
    test cl,1
    jz .Lpacked_again
    mov eax,edi
    xor eax,esi
    or eax,r13d
    test al,63
    jnz .Lpacked_again
    lea eax,[rdi-41]
    and al,63
    cmp al,7
    ja .Lpacked_again
    imul rdx,r13,5
.Lpacked_again:
    cmp rbx,r10
    ja .Lpacked_begin
    prefetchnta [rdi+r11]
    prefetchnta [rsi+r11]
    lea rax,[r11+23]
    test edx,edx
    jnz .Lpacked_split
.Lpacked_tail:
    prefetchnta [rdi+rax]
    prefetchnta [rsi+rax]
.Lpacked_begin:
    # The equality mask has 16 bits. Adding one in ECX selects
    # the first unequal byte or lane 16 when every byte matches.
    # Round down to its eight-byte group. Earlier groups match.
    movups xmm0,[rdi]
    movups xmm1,[rsi]
    pcmpeqb xmm0,xmm1
    pmovmskb ecx,xmm0
    inc ecx
    bsf ecx,ecx
    and ecx,-8
    # Read the chosen word in byte order. Equality is possible
    # only for the final group, with all 24 prefix bytes equal.
    mov rax,[rdi+rcx]
    mov r9,[rsi+rcx]
    bswap rax
    bswap r9
    cmp rax,r9
    je .Lord_each
    seta al
    sbb al,0
    add rdi,r13
    add rsi,r13
    order_output_byte packed
    jbe .Lpacked_again
    jmp .Lblock_done
.Lpacked_split:
    # The first hint leads by 16 strides. Look five strides ahead to
    # choose the other hint. A 16-byte match needs the third word,
    # otherwise repeat the hint for the first line. Never carry data
    # from this probe into a result. Outputs can alias later inputs.
    movups xmm2,[rdi+rdx]
    movups xmm3,[rsi+rdx]
    pcmpeqb xmm2,xmm3
    pmovmskb eax,xmm2
    cmp ax,-1
    lea rax,[rdx+23]
    cmovb eax,edx
    jmp .Lpacked_tail
.Lwide_answer:
    # AL is -1, 0 or 1. Carry marks equality, so -2 remembers
    # that all bytes matched and -1 means a late difference.
    mov r8d,-1
    mov edx,35
    cmp al,1
    sbb r8d,0
    jmp .Lall_write
.Lreverse_missed:
    cmp r10d,768
    ja .Lwide_miss
    # An isolated miss checks the suffix once. The common decrement
    # leaves 34, so two early decisions restore the usual budget.
    cmp edx,32
    ja .Lretry_full
    mov edx,35
    mov r8d,edx
    jmp .Lreverse_tail
.Lwide_miss:
    # Beyond twelve groups, compare just the unchecked suffix with
    # the helper. A second close miss after equality ends this scan.
    cmp edx,32
    jbe .Lwide_suffix
    cmp r8d,-2
    je .Lreverse_plain_done
.Lwide_suffix:
    vzeroupper
    add rdi,64
    add rsi,64
    sub r10,64
    jmp .Lsample_call
.Lretry_full:
    # Two close misses switch back to full scans. Charge one
    # result against the countdown for the previous retry. A late
    # mismatch here still reloads the entire budget before decrement.
    cmp r10d,256
    sbb r8d,r8d
    and r8d,6
    add r8d,3
    lea edx,[r8-1]
    jmp .Lreverse_tail
.Lreverse_plain_done:
    vzeroupper
    jmp .Lord_each
.Lreverse_plain:
    pop rbx
    jmp .Lord_each
.Lreverse_done:
    vzeroupper
.Lblock_done:
    mov [rbp-8],rbx
.Lord_write_pos:
    mov [rbp-8],r12
.Lord_write_count:
    pop r14
    pop r13
    pop r12
    pop rbx
.Lord_end:
.purgem order_inputs
.purgem order_output_byte
.popsection
.endif
