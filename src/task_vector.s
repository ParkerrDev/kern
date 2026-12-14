# Vector prefixes for counted loops. Classify only complete, typed
# statements in the ordinary compiler. An inner loop supersedes its
# enclosing candidate. The entry hole identifies the unique owner.
.ifdef TASK_VECTOR
.bss
vec_entry: .quad 0
vec_pending: .quad 0
vec_done: .quad 0
vec_index: .quad 0
vec_bound: .quad 0
vec_acc: .quad 0
vec_count: .quad 0
vec_array: .skip 16
vec_value: .skip 16
.text
t_vec_begin:
    mov qword ptr [vec_entry],0
    cmp qword ptr [t_opt],0
    je 1f
    cmp dword ptr [rbx],60          # strictly increasing, signed <
    jne 1f
    movzx eax,r15b
    mov [vec_index],rax
    mov rax,r15
    shr eax,8
    movzx eax,al
    cmp rax,[vec_index]
    je 1f
    cmp eax,7                      # literal one
    je 1f
    cmp eax,8
    jne 2f
    mov rdx,r15
    sar rdx,32
    cmp rdx,4
    jl 1f
2:  mov [vec_bound],rax
    mov [vec_entry],r14
    xor eax,eax
    mov [vec_pending],rax
    mov [vec_count],rax
    mov [vec_acc],rax
    mov [vec_done],rax
1:  ret

t_vec_statement:
    cmp qword ptr [tok],ID
    jne .Lvec_cancel
    cmp qword ptr [vec_done],0
    jne .Lvec_cancel
    cmp qword ptr [vec_pending],0
    jne .Lvec_cancel
    mov qword ptr [vec_pending],1
    ret
.Lvec_cancel:
    mov qword ptr [vec_entry],0
    ret

# A reduction is a signed register followed by one or two additions
# or subtractions of full word reads through the same induction slot.
# Shape 16 packs the accumulator, signs and source symbol offsets.
# Each offset divided by eight fits 16 bits (4096 entries of 88 bytes).
# R8 is the right atom. The caller owns the left shape at [rsp+8].
t_vec_term:
    mov rax,[rsp+8]
    mov qword ptr [rsp+8],0
    cmp qword ptr [vec_entry],0
    je .Lvec_other
    mov edx,[r13]
    sub edx,43
    test edx,-3                    # only '+' and '-'
    jnz .Lvec_other
    shr edx,1
    mov ecx,r8d
    movsx ecx,ch
    test ecx,ecx
    jns 1f
    neg ecx
1:  cmp rcx,[vec_index]
    jne .Lvec_other
    mov rcx,r8
    shr rcx,35
    cmp al,16
    je 2f
    dec rax
    cmp rax,6
    jae .Lvec_other
    inc eax
    shl eax,8
    or eax,16
    shl edx,16
    shl rcx,32
    jmp 3f
2:  bt eax,18
    jc .Lvec_other
    bts rax,18
    shl edx,17
    shl rcx,48
3:  or rax,rdx
    or rax,rcx
    mov [rsp+8],rax
.Lvec_other:
    ret

# A final i=i+1 is mandatory. The accumulator must differ from both
# the induction variable and the bound, and cannot be a spilled slot.
t_vec_assign:
    cmp qword ptr [rbx+T_SORT],0
    jne .Lvec_cancel
    call t_register
    jae .Lvec_cancel
    inc rcx
    cmp rcx,[vec_index]
    jne 1f
    or ecx,43*65536+7*256
    cmp rcx,r8
    jne .Lvec_cancel
    cmp qword ptr [vec_count],0
    je .Lvec_cancel
    mov qword ptr [vec_pending],0
    mov qword ptr [vec_done],1
    ret
1:  cmp qword ptr [vec_count],0
    jne .Lvec_cancel
    cmp rcx,[vec_bound]
    je .Lvec_cancel
    cmp r8b,16
    jne .Lvec_cancel
    mov eax,r8d
    movzx eax,ah
    cmp eax,ecx
    jne .Lvec_cancel
    mov [vec_acc],rcx
    mov rax,r8
    shr rax,32
    movzx ecx,ax
    lea rcx,[t_symbols+rcx*8]
    mov [vec_array],rcx
    mov ecx,r8d
    shr ecx,16
    mov edx,ecx
    and edx,1
    mov [vec_value],rdx
    mov qword ptr [vec_count],1
    test ecx,4
    jz 2f
    shr eax,16
    lea rax,[t_symbols+rax*8]
    mov [vec_array+8],rax
    shr ecx,1
    and ecx,1
    mov [vec_value+8],rcx
    mov qword ptr [vec_count],2
2:  mov qword ptr [vec_pending],0
    ret

# The index has already been classified as exactly one register read.
# Require a complete, side-effect-free immediate RHS. No byte truncation.
t_vec_store:
    cmp qword ptr [rbx+T_KIND],T_WORDS
    jne .Lvec_cancel
    cmp qword ptr [vec_acc],0
    jne .Lvec_cancel
    mov rcx,[vec_count]
    cmp rcx,2
    jae .Lvec_cancel
    mov rax,r14
    test rax,rax
    jns 1f
    neg rax
1:  cmp rax,[vec_index]
    jne .Lvec_cancel
    mov rdx,[code_end]
    sub rdx,r15
    cmp qword ptr [arm_target],0
    jne 2f
    cmp rdx,7
    jne .Lvec_cancel
    mov eax,[r15]
    and eax,0xffffff
    cmp eax,0xc0c748
    jne .Lvec_cancel
    movsxd rax,dword ptr [r15+3]
    jmp 3f
2:  cmp rdx,4
    jne .Lvec_cancel
    mov eax,[r15]
    and eax,0xffe0001f
    cmp eax,0xd2800000
    jne .Lvec_cancel
    mov eax,[r15]
    shr eax,5
    movzx eax,ax
3:  mov [vec_value+rcx*8],rax
    mov [vec_array+rcx*8],rbx
    inc qword ptr [vec_count]
    mov qword ptr [vec_pending],0
    ret

# Load the bound into RAX or X0. R15 is the validated guard shape.
t_vec_limit:
    mov rax,[vec_bound]
    cmp eax,7
    jb 1f
    mov rax,r15
    sar rax,32
    cmp qword ptr [vec_bound],9
    je t_opt_load
    jmp literal
1:  shl rax,3
    neg rax
    jmp t_local_read

# Slot numbers are one based. Read into RCX/X1 or RDX/X2.
t_vec_read:
    dec eax
    cmp qword ptr [arm_target],0
    jne 1f
    push rdx
    lea rsi,[rax+rax*2+mirror_read]
    mov ecx,3
    call append_code
    pop rdx
    or [rdi-1],dl
    ret
1:  add eax,9
    shl eax,16
    or eax,0xaa0003e0
    or eax,edx
    jmp imm32

# The complete scalar loop remains available. A jump after the scalar
# body skips the prefix. Entry guards branch back to this same jump.
# A prefix consumes a multiple of four. Only scalar code handles tails.
t_vec_prefix:
    # Skip code growth when no full group can pass the entry guard.
    mov rax,[vec_array]
    mov rax,[rax+F_COUNT]
    cmp qword ptr [vec_count],2
    jne 1f
    mov rdx,[vec_array+8]
    cmp rax,[rdx+F_COUNT]
    cmova rax,[rdx+F_COUNT]
1:  cmp rax,4
    jb .Lvec_tiny
    cmp qword ptr [vec_bound],8
    jne 2f
    mov rdx,r15
    shr rdx,32
    cmp rdx,rax
    ja .Lvec_tiny
2:  save
    mov rbp,rax
    dual JMP,0xe9
    call t_hole
    mov r12,rax
    mov rdi,r14
    call patch
    mov r13,r12
    cmp qword ptr [arm_target],0
    jne 1f
    dec r13
1:  call t_vec_limit
    mov rax,rbp
    cmp qword ptr [arm_target],0
    jne 3f
    emit 0x48,0x3d                 # cmp rax,capacity
    call imm32
    emit 0x0f,0x87
    jmp 4f
3:  mov ecx,0xd2800002
    call arm_immediate
    arm VBOUND
4:  mov rax,r13
    call t_relative
    mov rax,[vec_index]
    mov edx,1
    call t_vec_read
    dual VINDEX,0x48,0x39,0xc1,0x0f,0x83
    mov rax,r13
    call t_relative
    dual VCOUNT,0x48,0x29,0xc8,0x48,0x83,0xe0,0xfc,0x0f,0x84
    mov rax,r13
    call t_relative
    dual VEND,0x48,0x01,0xc8
    cmp qword ptr [vec_acc],0
    je .Lvec_fill
    # A successful signed doubling proves the initial sum is in
    # [-2^62,2^62). No sum is committed until the high-bit test.
    mov rax,[vec_acc]
    mov edx,2
    call t_vec_read
    dual VRANGE,0x48,0x01,0xd2,0x0f,0x80
    mov rax,r13
    call t_relative
    dual VZERO,0x66,0x0f,0xef,0xc0,0x66,0x0f,0xef,0xc9
    jmp .Lvec_addresses
.Lvec_fill:
    xor ebx,ebx
1:  mov rax,[vec_value+rbx*8]
    cmp qword ptr [arm_target],0
    jne 2f
    emit 0x48,0xc7,0xc2
    call imm32
    test ebx,ebx
    jnz 3f
    emit 0x66,0x48,0x0f,0x6e,0xc2,0x66,0x0f,0x6c,0xc0
    jmp 4f
3:  emit 0x66,0x48,0x0f,0x6e,0xca,0x66,0x0f,0x6c,0xc9
    jmp 4f
2:  mov ecx,0xd2800002
    call arm_immediate
    lea esi,[rbx+arm_VDUP0]
    call arm_emit
4:  inc ebx
    cmp rbx,[vec_count]
    jb 1b

.Lvec_addresses:
    cmp qword ptr [arm_target],0
    je .Lvec_body
    xor ebx,ebx
1:  mov rax,[vec_array+rbx*8]
    mov rax,[rax+F_CODE]
    lea ecx,[rbx+0xd2800002]
    call arm_immediate
    lea esi,[rbx+arm_VADDR0]
    call arm_emit
    inc ebx
    cmp rbx,[vec_count]
    jb 1b
.Lvec_body:
    mov r14,[code_end]
    xor ebx,ebx
1:  cmp qword ptr [arm_target],0
    jne 2f
    call t_vec_x86
    jmp 3f
2:  lea esi,[rbx+arm_VSTORE0]
    cmp qword ptr [vec_acc],0
    je 4f
    lea esi,[rbx+arm_VLOAD0]
    call arm_emit
    mov esi,arm_VADD
    add esi,[vec_value+rbx*8]
4:  call arm_emit
3:  inc ebx
    cmp rbx,[vec_count]
    jb 1b
    dual VNEXT,0x48,0x83,0xc1,4,0x48,0x39,0xc1,0x0f,0x85
    mov rax,r14
    call t_relative
    cmp qword ptr [vec_acc],0
    je .Lvec_commit
    # OR every input lane together. A nonzero high half includes
    # negative signed operands and out-of-range u64 conversions.
    dual VFIT,0x0f,0x12,0xd1,0x66,0x0f,0xeb,0xca,0x66,0x48,0x0f,0x7e,0xca,0x48,0xc1,0xea,32,0x0f,0x85
    mov rax,r13
    call t_relative
    dual VFOLD,0x0f,0x12,0xd0,0x66,0x0f,0xd4,0xc2,0x66,0x48,0x0f,0x7e,0xc2
    mov rax,[vec_acc]
    dec eax
    cmp qword ptr [arm_target],0
    jne 1f
    lea rsi,[rax+rax*2+mirror_write]
    mov ecx,3
    call append_code
    mov byte ptr [rdi-2],1          # add rN,rdx
    or byte ptr [rdi-1],16
    jmp .Lvec_commit
1:  add eax,9
    imul eax,eax,33
    or eax,0x8b020000
    call imm32
.Lvec_commit:
    mov rax,[vec_index]
    dec eax
    cmp qword ptr [arm_target],0
    jne 1f
    lea rsi,[rax+rax*2+mirror_write]
    mov ecx,3
    call append_code
    or byte ptr [rdi-1],8           # mov rN,rcx
    jmp 2f
1:  add eax,9
    or eax,0xaa0103e0
    call imm32
2:  mov rdi,r12
    done
.Lvec_tiny:
    ret

# Two unaligned SSE2 transfers cover four adjacent words. In a fill,
# each vector is a broadcast constant. In a reduction, XMM0 holds the
# modular sum and XMM1 the bitwise union of the original inputs.
t_vec_x86:
    mov r15,[vec_array+rbx*8]
    mov r15,[r15+F_CODE]
    xor ebp,ebp
1:  cmp qword ptr [vec_acc],0
    je 3f
    emit 0xf3,0x41,0x0f,0x6f,0x94,0xcf  # movdqu xmm2,[r15+rcx*8+disp]
    lea rax,[r15+rbp]
    call imm32
    emit 0x66,0x0f,0xeb,0xca            # por xmm1,xmm2
    cmp qword ptr [vec_value+rbx*8],0
    jne 2f
    emit 0x66,0x0f,0xd4,0xc2            # paddq xmm0,xmm2
    jmp 4f
2:  emit 0x66,0x0f,0xfb,0xc2            # psubq xmm0,xmm2
    jmp 4f
3:  emit 0xf3,0x41,0x0f,0x7f,0x84,0xcf
    test ebx,ebx
    jz 5f
    or byte ptr [rdi-2],8
5:  lea rax,[r15+rbp]
    call imm32
4:  add ebp,16
    cmp ebp,32
    jb 1b
    ret

# Match x=x*m%(2^k-1); i=i+1. Only the exact two-register body
# qualifies, including both overflow exits and the entire reduction.
t_stride_loop:
    cmp rdi,r14
    jne .Lstride_out
    cmp dword ptr [rbx],60
    jne .Lstride_out
    cmp qword ptr [t_opt],0
    je .Lstride_out
    cmp qword ptr [arm_target],0
    jne .Lstride_out
    # The guard must compare the counter with a literal or a parameter.
    # A register bound could alias the recurrence state.
    mov eax,r15d
    cmp ah,9
    je 1f
    cmp ah,8
    jne .Lstride_out
    mov rax,r15
    sar rax,32
    cmp eax,4096
    jl .Lstride_out
1:  mov rax,[code_end]
    sub rax,r14
    sub rax,4+3+4+6+5+(.Lrare_end-.Lrare_start)+3+3+6
    # IMUL has a one- or four-byte immediate. The two remainder
    # templates differ by one byte. Check exact boundaries below.
    cmp rax,3+(.Lmask_end-.Lmask_start)-(.Lrare_end-.Lrare_start)
    jbe .Lstride_check
.Lstride_out:
    ret
.Lstride_skip:
    mov rdi,r14
    done
.Lstride_check:
    save
    lea rsi,[r14+7]
    mov eax,[rsi]
    and eax,0xffffff
    cmp eax,0xc06948
    je 1f
    cmp eax,0xc06b48
    jne .Lstride_skip
    movsx r8d,byte ptr [rsi+3]
    add rsi,4
    jmp 2f
1:  mov r8d,[rsi+3]
    add rsi,7
2:  test r8d,r8d
    jle .Lstride_skip
    mov rbp,rsi
    call .Lstride_overflow
    jne .Lstride_skip
    cmp byte ptr [rbp+6],0xb9
    jne .Lstride_skip
    mov r9d,[rbp+7]
    cmp r9d,3
    jl .Lstride_skip
    lea eax,[r9+1]
    test eax,r9d
    jnz .Lstride_skip
    bsf r10d,eax
    lea rdi,[rbp+11]
    mov rcx,[code_end]
    sub rcx,rdi
    sub rcx,12
    mov esi,offset .Lrare_start
    cmp rcx,.Lrare_end-.Lrare_start
    je 1f
    mov esi,offset .Lmask_start
    cmp rcx,.Lmask_end-.Lmask_start
    jne .Lstride_skip
1:  mov rdx,rcx
    mov ecx,.Lrare_shift-.Lrare_start
    sub rdx,rcx
    repe cmpsb
    jne .Lstride_skip
    cmp [rdi],r10b
    jne .Lstride_skip
    inc rsi
    inc rdi
    lea rcx,[rdx-1]
    repe cmpsb
    jne .Lstride_skip
    movzx r12d,r15b
    dec r12d
    imul r12d,r12d,3
    mov eax,[rdi+3]
    xor eax,[mirror_write+r12]
    and eax,0xffffff
    cmp eax,0x7600                # INC i in place of MOV i,RAX
    jne .Lstride_skip
    lea rsi,[rdi+6]
    call .Lstride_overflow
    jne .Lstride_skip
    mov eax,[r14+4]
    mov edx,[rdi]
    call t_mirror_pair
    cmp ecx,30
    je .Lstride_skip
    cmp qword ptr [stack_budget],1048576-256
    ja .Lstride_skip
    add qword ptr [stack_budget],256
    mov r13d,ecx
    push r8
    push r9
    push r10
    emit 0xe9
    call t_hole
    mov rbx,rax
    mov rdi,r14
    call patch
    mov rax,r15
    sar rax,32
    mov edx,r15d
    cmp dh,9
    je 1f
    call literal
    jmp 2f
1:  call t_opt_load
2:  movzx eax,r15b
    mov edx,1
    call t_vec_read
    lea rsi,[r14+4]
    mov ecx,3
    call append_code
    or byte ptr [rdi-1],2         # MOV RDX,x
    mov esi,offset .Lstride_start
    mov ecx,.Lstride_end-.Lstride_start
    call append_code
    pop r10
    pop r9
    pop r8
    sub rdi,.Lstride_end-.Lstride_start
    # Patch the constant shift directly into all eight VPSRLQs.
    mov [rdi+.Lstride_mask-.Lstride_start],r9d
    .irp n,0,1,2,3,4,5,6,7
        mov [rdi+.Lstride_shift\n-.Lstride_start],r10b
    .endr
    mov [rdi+.Lstride_mul-.Lstride_start],r8d
    # Multipliers for positions 1..32. This table is independent of
    # the runtime seed and trip count. Use the smaller signed residue
    # for the stride. It will be applied an even number of times.
    mov eax,1
    xor ecx,ecx
1:  imul rax,r8
    xor edx,edx
    div r9
    mov [rdi+rcx*4+.Lstride_powers-.Lstride_start],edx
    mov eax,edx
    inc ecx
    cmp ecx,32
    jb 1b
    sub r9d,eax
    cmp eax,r9d
    cmova eax,r9d
    mov [rdi+.Lstride_factor-.Lstride_start],eax
    lea rsi,[mirror_write+r13]
    mov ecx,3
    call append_code
    emit 0x48,0x89,0xd0
    lea rsi,[mirror_write+r12]
    mov ecx,3
    call append_code
    mov rdi,rbx
    done

.Lstride_overflow:
    cmp word ptr [rsi],0x800f
    jne 1f
    movsxd rax,dword ptr [rsi+2]
    lea rax,[rax+rsi+6]
    cmp rax,[t_error]
1:  ret

.pushsection .rodata
.Lstride_start:
    jmp .Lstride_begin
.Lstride_powers: .zero 128
.Lstride_mask: .quad 0
.Lstride_mul: .quad 0
.Lstride_factor: .quad 0
.Lstride_begin:
    # RAX=limit, RCX=index, RDX=seed. Reject negative or wrapped counts.
    test rcx,rcx
    js .Lstride_back
    cmp rax,rcx
    jle .Lstride_back
    sub rax,rcx
    cmp rax,4096
    jb .Lstride_back
    cmp rdx,[rip+.Lstride_mask]
    jae .Lstride_back
    # An odd number of complete blocks leaves a tail of 0..63 steps.
    sub rax,32
    and rax,-64
    lea rcx,[rcx+rax+32]
    shr rax,5
    movq xmm13,rcx
    movq xmm12,rax
    movq xmm11,rdx
    movq xmm14,rbx
    tx_classify eax
    movq rbx,xmm14
    cmp eax,2
    jne .Lstride_back
    movq rcx,xmm12
    vpbroadcastq ymm8,xmm11
    vpbroadcastq ymm9,[rip+.Lstride_mask]
    .irp n,0,1,2,3,4,5,6,7
        vpmovzxdq ymm\n,[rip+.Lstride_powers+16*\n]
        vpmuludq ymm\n,ymm8,ymm\n
    .endr
    vpbroadcastq ymm8,[rip+.Lstride_factor]
    jmp .Lstride_fold
.Lstride_step:
    .irp n,0,1,2,3,4,5,6,7
        vpmuludq ymm\n,ymm8,ymm\n
    .endr
.Lstride_fold:
    # A state is below 2*d, the stride at most d/2. The product
    # stays below d*d and the folded value fits the low 32 bits.
    .irp n,0,1,2,3,4,5,6,7
        vpsrlq ymm11,ymm\n,31
        .set .Lstride_shift\n,.-1
        vpand ymm\n,ymm9,ymm\n
        vpaddd ymm\n,ymm11,ymm\n
    .endr
    dec rcx
    jns .Lstride_step
    # Check all 31 adjacent pairs before committing either register.
    # Re-enter the original scalar loop on any disagreement.
    sub rsp,256
    .irp n,0,1,2,3,4,5,6,7
        vmovdqu [rsp+32*\n],ymm\n
    .endr
    vzeroupper
    xor ecx,ecx
    mov rax,[rsp]
1:  imul rax,[rip+.Lstride_mul]
    xor edx,edx
    div qword ptr [rip+.Lstride_mask]
    mov rax,[rsp+rcx+8]
    cmp rax,[rip+.Lstride_mask]
    jb 2f
    sub rax,[rip+.Lstride_mask]
2:  cmp rax,rdx
    jne 3f
    add ecx,8
    cmp ecx,248
    jne 1b
    movq rdx,xmm13
    add rsp,256
    jmp .Lstride_end
3:  add rsp,256
    jmp .Lstride_back
.Lstride_end:
# Skip the three register moves that commit x and i.
.set .Lstride_back,.+9
.popsection
.endif
