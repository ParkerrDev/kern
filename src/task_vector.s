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
    mov qword ptr [gcd_entry],0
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

# A checked arithmetic progression. Require the complete register body
# s=s+i*m; i=i+1 with a positive immediate and a fixed or parameter bound.
# Failure falls through to the original guard with both locals intact.
t_series:
    cmp rdi,r14
    jne .Lseries_out
    cmp dword ptr [rbx],60
    jne .Lseries_out
    cmp qword ptr [t_opt],0
    je .Lseries_out
    cmp qword ptr [arm_target],0
    jne .Lseries_out
    mov eax,r15d
    cmp ah,9
    je 1f
    cmp ah,8
    jne .Lseries_out
    mov rax,r15
    sar rax,32
    cmp eax,32
    jl .Lseries_out
1:  mov rax,[code_end]
    sub rax,r14
    lea rsi,[r14+15]
    cmp rax,46
    jne 2f
    mov eax,[rsi-4]
    and eax,0xffffff
    cmp eax,0xc06b48
    jne .Lseries_out
    movsx r8d,byte ptr [rsi-1]
    jmp 3f
2:  cmp rax,49
    jne .Lseries_out
    mov eax,[rsi-4]
    and eax,0xffffff
    cmp eax,0xc06948
    jne .Lseries_out
    add rsi,3
    mov r8d,[rsi-4]
3:  test r8d,r8d
    jle .Lseries_out
    cmp byte ptr [r14+7],0x50
    jne .Lseries_out
    cmp dword ptr [rsi+6],0x58c18948
    jne .Lseries_out
    cmp dword ptr [rsi+10],0x0fc80148
    jne .Lseries_out
    call .Lstride_overflow
    jne .Lseries_out
    add rsi,13
    call .Lstride_overflow
    jne .Lseries_out
    add rsi,12
    call .Lstride_overflow
    jne .Lseries_out
    jmp .Lseries_check
.Lseries_out:
    ret
.Lseries_check:
    save
    movzx r12d,r15b
    dec r12d
    imul r12d,r12d,3
    mov eax,[r14+8]
    xor eax,[mirror_read+r12]
    test eax,0xffffff
    jne .Lstride_skip
    mov eax,[rsi-3]
    xor eax,[mirror_write+r12]
    and eax,0xffffff
    cmp eax,0x7600
    jne .Lstride_skip
    mov eax,[r14+4]
    mov edx,[rsi-6]
    call t_mirror_pair
    cmp ecx,30
    je .Lstride_skip
    mov r13d,ecx
    push r8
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
    mov esi,offset .Lseries_start
    mov ecx,.Lseries_end-.Lseries_start
    call append_code
    pop rax
    mov [rdi+.Lseries_factor-.Lseries_end],eax
    mov eax,[mirror_read+r13]
    or eax,0x020000
    mov [rdi+.Lseries_read-.Lseries_end],ax
    shr eax,16
    mov [rdi+.Lseries_read-.Lseries_end+2],al
    mov eax,[mirror_write+r12]
    mov [rdi-6],ax
    shr eax,16
    mov [rdi-4],al
    mov eax,[mirror_write+r13]
    or eax,0x100000
    mov [rdi-3],ax
    shr eax,16
    mov [rdi-1],al
    mov rdi,rbx
    done

.pushsection .rodata
.Lseries_start:
    cmp rax,2147483647
    ja .Lseries_end
    cmp rcx,rax
    jae .Lseries_end
    mov rdx,rax
    sub rdx,rcx
    lea rcx,[rax+rcx-1]
    imul rcx,rdx
    shr rcx,1
    .byte 0x48,0x69,0xc9
.Lseries_factor:
    .long 0
    jo .Lseries_end
.Lseries_read:
    mov rdx,r8
    add rdx,rcx
    jo .Lseries_end
    mov r8,rax
    mov r9,rdx
.Lseries_end:
.popsection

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

# Sum gcd(k,i+offset) over a counted range. Only a complete, already
# checked remainder rotation can seed a range. Its three registers must
# differ from both the counter and the accumulator. Always leave a final
# iteration to the original code, including all its observable writes.
.bss
gcd_entry: .quad 0
gcd_test: .quad 0
gcd_a: .quad 0
gcd_b: .quad 0
gcd_t: .quad 0
gcd_period: .skip 3*4
# A 16-lane load can start at residue 126.
.equ GCD_WORDS,127+15
.equ GCD_BYTES,2*GCD_WORDS
gcd_table: .skip 3*GCD_BYTES
.text
t_gcd_range:
    cmp rdi,r14
    jne .Lgcd_out
    mov rax,[gcd_entry]
    sub rax,r14
    cmp rax,4+7+3+3+1
    je 1f
    cmp rax,4+7+3+7+6+3+1
    jne .Lgcd_out
1:
    mov rax,[code_end]
    sub rax,[gcd_test]
    cmp rax,10+3+3+6+3+3+6
    jne .Lgcd_out
    cmp qword ptr [arm_target],0
    jne .Lgcd_out
    cmp qword ptr [t_opt],0
    je .Lgcd_out
    cmp dword ptr [rbx],60
    je 1f
    cmp dword ptr [rbx],K_LE
    jne .Lgcd_out
1:  mov eax,r15d
    cmp ah,9
    je .Lgcd_check
    cmp ah,8
    jne .Lgcd_out
    mov rax,r15
    sar rax,32
    cmp eax,256
    jge .Lgcd_check
.Lgcd_out:
    ret
.Lgcd_skip:
    mov rdi,r14
    done
.Lgcd_check:
    save
    movzx r12d,r15b
    dec r12d
    imul r12d,r12d,3
    mov r8,[gcd_a]
    mov r9,[gcd_b]
    cmp r12,r8
    je .Lgcd_skip
    cmp r12,r9
    je .Lgcd_skip
    cmp r12,[gcd_t]
    je .Lgcd_skip
    # A = literal, B = I or I + parameter, then the inner entry jump.
    mov eax,[r14+4]
    xor eax,[mirror_write+r8]
    and eax,0xffffff
    cmp eax,0x4e00
    jne .Lgcd_skip
    mov eax,[r14+11]
    xor eax,[mirror_read+r12]
    test eax,0xffffff
    jnz .Lgcd_skip
    lea rax,[r14+18]
    cmp rax,[gcd_entry]
    je 1f
    mov eax,[r14+14]
    and eax,0xffffff
    cmp eax,0x850348
    jne .Lgcd_skip
    mov eax,[r14+17]
    test eax,7
    jnz .Lgcd_skip
    cmp eax,16
    jl .Lgcd_skip
    lea rsi,[r14+21]
    call .Lstride_overflow
    jne .Lgcd_skip
1:  mov rax,[gcd_entry]
    cmp byte ptr [rax-1],0xe9
    jne .Lgcd_skip
    mov eax,[rax-4]
    xor eax,[mirror_write+r9]
    test eax,0xffffff
    jnz .Lgcd_skip
    # The zero guard on B always has a long back edge. Match the whole
    # suffix including both original overflow branches.
    mov rbp,[gcd_test]
    mov eax,[rbp]
    xor eax,[mirror_write+r9]
    and eax,0xffffff
    cmp eax,0x380a00
    jne .Lgcd_skip
    cmp byte ptr [rbp+3],0
    jne .Lgcd_skip
    cmp word ptr [rbp+4],0x850f
    jne .Lgcd_skip
    movsxd rax,dword ptr [rbp+6]
    lea rax,[rax+rbp+10]
    sub rax,4
    cmp rax,[gcd_entry]
    jne .Lgcd_skip
    mov eax,[rbp+13]
    xor eax,[mirror_read+r8]
    and eax,0xffffff
    cmp eax,0x8800
    jne .Lgcd_skip
    lea rsi,[rbp+16]
    call .Lstride_overflow
    jne .Lgcd_skip
    mov eax,[rbp+25]
    xor eax,[mirror_write+r12]
    and eax,0xffffff
    cmp eax,0x7600
    jne .Lgcd_skip
    lea rsi,[rbp+28]
    call .Lstride_overflow
    jne .Lgcd_skip
    mov eax,[rbp+10]
    mov edx,[rbp+22]
    call t_mirror_pair
    cmp ecx,30
    je .Lgcd_skip
    cmp rcx,r8
    je .Lgcd_skip
    cmp rcx,r9
    je .Lgcd_skip
    cmp rcx,[gcd_t]
    je .Lgcd_skip
    mov r13d,ecx
    mov r8d,[r14+7]
    cmp r8d,2
    jl .Lgcd_skip
    call .Lgcd_split
    jnc .Lgcd_skip
    emit 0xe9
    call t_hole
    mov rbp,rax
    # Neither entry nor the scalar back edge can fall into the tables.
    # Pack them before the vector code so all its exits stay local.
    call .Lgcd_fill
    mov ecx,esi
    sub ecx,offset gcd_table
    mov esi,offset gcd_table
    call append_code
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
2:  cmp dword ptr [rbx],60
    jne 1f
    emit 0x48,0xff,0xc8,0x0f,0x80
    call t_hole
    mov rbx,rax
    jmp 2f
1:  xor ebx,ebx
2:  movzx eax,r15b
    mov edx,1
    call t_vec_read
    lea rax,[r14+18]
    cmp rax,[gcd_entry]
    jne 1f
    emit 0x31,0xd2
    jmp 2f
1:  emit 0x48,0x8b,0x95
    mov eax,[r14+17]
    call imm32
2:
    # Load the accumulator after saving the limit in an XMM register.
    emit 0x66,0x48,0x0f,0x6e,0xd0
    lea rsi,[mirror_read+r13]
    mov ecx,3
    call append_code
    mov esi,offset .Lgcd_start
    mov ecx,.Lgcd_done-.Lgcd_start
    call append_code
    sub rdi,.Lgcd_done-.Lgcd_start
    # The LEAs in the template point to its start. Shift each target
    # back to the corresponding table, starting after the rel32 slot.
    lea rdx,[rbp+4]
    sub rdx,rdi
    .irp j,0,1,2
        add [rdi+.Lgcd_base\j-.Lgcd_start],edx
        mov eax,[gcd_period+4*\j]
        lea edx,[rdx+rax*2+30]
        mov [rdi+.Lgcd_div\j-.Lgcd_start],eax
        sub eax,16
        mov [rdi+.Lgcd_delta\j-.Lgcd_start],al
    .endr
    lea rsi,[mirror_write+r13]
    mov ecx,3
    call append_code
    emit 0x48,0x89,0xc8
    lea rsi,[mirror_write+r12]
    mov ecx,3
    call append_code
    test rbx,rbx
    jz 1f
    mov rdi,rbx
    call patch
1:  mov rdi,rbp
    done

# Find at most three pairwise coprime factors. A short period can be
# repeated without changing any value. This keeps the rollover step
# to one subtraction, including the identity period for unused slots.
.Lgcd_split:
    xor r9d,r9d
    mov ecx,127
.Lgcd_try:
    mov eax,r8d
    xor edx,edx
    div ecx
    test edx,edx
    jnz .Lgcd_next
    mov r10d,eax
    mov edi,ecx
    call .Lgcd_euclid
    cmp eax,1
    jne .Lgcd_next
    mov r8d,r10d
    mov [gcd_period+r9*4],ecx
    inc r9d
    cmp r8d,1
    je .Lgcd_ready
    cmp r9d,3
    je .Lgcd_no
.Lgcd_next:
    dec ecx
    cmp ecx,2
    jae .Lgcd_try
.Lgcd_no:
    clc
    ret
.Lgcd_ready:
    stc
    ret
.Lgcd_euclid:
1:  xor edx,edx
    div edi
    mov eax,edi
    mov edi,edx
    test edi,edi
    jnz 1b
    ret
.Lgcd_fill:
    xor r8d,r8d
    mov esi,offset gcd_table
1:  mov r10d,1
    cmp r8d,r9d
    jae 2f
    mov r10d,[gcd_period+r8*4]
2:  mov ecx,r10d
5:  cmp ecx,16
    jae 3f
    shl ecx,1
    jmp 5b
3:  mov [gcd_period+r8*4],ecx
    # The last possible load starts at period-1 and reads 16 words.
    lea r11d,[rcx+15]
    # Visit the divisors in increasing order. Each write replaces a
    # smaller common divisor. The last write at j is gcd(piece,j).
    mov rdi,rsi
    mov ecx,r11d
    mov eax,1
    rep stosw
    mov ecx,2
4:  cmp ecx,r10d
    ja 7f
    mov eax,r10d
    xor edx,edx
    div ecx
    test edx,edx
    jnz 6f
5:  mov [rsi+rdx*2],cx
    add edx,ecx
    cmp edx,r11d
    jb 5b
6:  inc ecx
    jmp 4b
7:  lea rsi,[rsi+r11*2]
    inc r8d
    cmp r8d,3
    jb 1b
    ret

.pushsection .rodata
.Lgcd_start:
    movq xmm3,rax
    movq rax,xmm2
    test rcx,rcx
    js .Lgcd_back
    cmp rax,2147483647
    jg .Lgcd_back
    cmp rax,rcx
    jle .Lgcd_back
    sub rax,rcx
    cmp rax,256
    jb .Lgcd_back
    and rax,-16
    add rdx,rcx
    jo .Lgcd_back
    test rdx,rdx
    jle .Lgcd_back
    add rcx,rax
    movq xmm4,rcx
    mov rcx,rdx
    add rdx,rax
    jo .Lgcd_back
    shr eax,4
    movq xmm5,rax
    movq xmm12,rbx
    movq xmm0,rcx
    tx_classify eax
    movq rbx,xmm12
    cmp eax,2
    jne .Lgcd_back
    movq rcx,xmm0
    movq xmm6,r8
    movq xmm7,r9
    movq xmm8,r10
    movq xmm9,r11
    movq xmm10,rdi
    movq xmm11,rsi
    .irp j,0,1,2
        mov rax,rcx
        xor edx,edx
        mov r11d,127
        .set .Lgcd_div\j,.-4
        div r11
        .if \j==0
            mov r8d,edx
        .elseif \j==1
            mov r9d,edx
        .else
            mov r10d,edx
        .endif
    .endr
    lea rdi,[rip+.Lgcd_start]
    .set .Lgcd_base0,.-4
    lea rsi,[rip+.Lgcd_start]
    .set .Lgcd_base1,.-4
    lea rbx,[rip+.Lgcd_start]
    .set .Lgcd_base2,.-4
    movq rcx,xmm5
    vpxor ymm2,ymm2,ymm2
    vpxor ymm5,ymm5,ymm5
    # Two factors fit signed words. The pair sums fit signed dwords.
    # Accumulate at most 512 blocks before widening 32-bit pair sums.
    # Each lane stays below 512 * 2 * 128^3 = 2^31.
2:  mov eax,512
    cmp ecx,eax
    cmovb eax,ecx
    sub ecx,eax
    vpxor ymm14,ymm14,ymm14
1:  vmovdqu ymm0,[rdi+r8*2]
    vpmullw ymm0,ymm0,[rsi+r9*2]
    vpmaddwd ymm0,ymm0,[rbx+r10*2]
    vpaddd ymm14,ymm14,ymm0
    # Advance by 16, wrapping once at the end of each period.
    .macro gcd_advance j,reg,base
        lea r11d,[\base+16]
        sub \reg,111
        .set .Lgcd_delta\j,.-1
        cmovb \reg,r11d
    .endm
    gcd_advance 0,r8d,r8
    gcd_advance 1,r9d,r9
    gcd_advance 2,r10d,r10
    .purgem gcd_advance
    dec eax
    jnz 1b
    vpunpckldq ymm1,ymm14,ymm5
    vpunpckhdq ymm0,ymm14,ymm5
    vpaddq ymm0,ymm1,ymm0
    vpaddq ymm2,ymm2,ymm0
    test ecx,ecx
    jnz 2b
    vextracti128 xmm0,ymm2,1
    vpaddq xmm2,xmm0,xmm2
    vzeroupper
    movq r8,xmm6
    movq r9,xmm7
    movq r10,xmm8
    movq r11,xmm9
    movq rdi,xmm10
    movq rsi,xmm11
    movq rbx,xmm12
    movq rcx,xmm4
    movq rax,xmm3
    movdqa xmm0,xmm2
    psrldq xmm0,8
    paddq xmm2,xmm0
    movq rdx,xmm2
    add rax,rdx
    jo .Lgcd_back
.Lgcd_done:
.set .Lgcd_back,.+9
.popsection
.endif
