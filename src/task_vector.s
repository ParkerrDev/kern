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

.ifdef TASK_VECTOR
# Four records per iteration for a counted map of contiguous u32 fields
# through a pure selection function. Recognize the complete checked scalar
# loop, with exactly one induction slot, two temporary slots and one call.
# Nothing in the output image changes until both recognizers succeed.
.pushsection .rodata
.Lrows_head:
    .byte 0x48,0x8b,0x85
    .long 0                         # induction variable
    .byte 0x48,0x3d
    .long 0                         # exclusive limit
    .byte 0x0f,0x8d
    .long 0
    mov rax,0
    .byte 0x48,0x0f,0xaf,0x85
    .long 0
    .byte 0x0f,0x80
    .long 0
    mov [rbp-8],rax
    .byte 0x48,0x8b,0x85
    .long 0
    .byte 0x48,0x3d
    .long 0                         # grouped read limit
    .byte 0x0f,0x83
    .long 0
.Lrows_tail:
    .byte 0xe8
    .long 0
    .byte 0x48,0x81,0xc4
    .long 0
    mov [rbp-8],rax
    mov rax,4
    .byte 0x48,0x0f,0xaf,0x85
    .long 0
    .byte 0x0f,0x80
    .long 0
    push rax
    .byte 0x48,0x8b,0x85
    .long 0
    mov edx,eax
    cmp rax,rdx
    .byte 0x0f,0x85
    .long 0
    pop rcx
    .byte 0x48,0x81,0xf9
    .long 0                         # output limit
    .byte 0x0f,0x83
    .long 0
    mov [r15+rcx+0x10000],eax
    .byte 0x48,0x8b,0x85
    .long 0
    add rax,1
    .byte 0x0f,0x80
    .long 0
    mov [rbp-8],rax
.Lrows_end:
.set ROW_HEAD,.Lrows_tail-.Lrows_head
.set ROW_TAIL,.Lrows_end-.Lrows_tail

# Enter here only once per loop invocation. All fallback paths rejoin
# the displaced induction read. CPUID clobbers no live frame bindings.
.Lrows_dispatch:
    cmp qword ptr [rbp-8],0
.Lrows_index_test:
    .byte 0x0f,0x85
    .long -(12+.-.Lrows_dispatch+4)
    push rbx
    mov eax,1
    cpuid
    pop rbx
    bt ecx,19                       # SSE4.1
    .byte 0x0f,0x83
    .long -(12+.-.Lrows_dispatch+4)
.Lrows_pointers:
    lea rsi,[r15+0x10000]
.Lrows_source:
    lea rdi,[r15+0x10000]
.Lrows_output:
    mov edx,0
.Lrows_body:
.Lrows_median:
    movdqa xmm3,xmm0
    pminud xmm3,xmm1
    pmaxud xmm0,xmm1
    pminud xmm0,xmm2
    pmaxud xmm0,xmm3
.Lrows_median_end:
.Lrows_commit:
    movdqu [rdi],xmm0
    .byte 0x48,0x81,0xc6
    .long 0
.Lrows_stride:
    add rdi,16
    dec edx
    .byte 0x0f,0x85
    .long 0
.Lrows_next:
    mov qword ptr [rbp-8],0
.Lrows_done:
.popsection
.text

t_select_rows:
    mov rax,[code_end]
    sub rax,r13
    cmp rax,ROW_HEAD+ROW_TAIL+18
    jb .Lrows_skip
    cmp rax,ROW_HEAD+ROW_TAIL+72
    ja .Lrows_skip
    lea rax,[r13+15]
    cmp r14,rax
    jne .Lrows_skip
    mov rax,[t_mirrors]
    or rax,[arm_target]
    or rax,[wasm_target]
    or rax,[stream_mode]
    jnz .Lrows_skip
    cmp qword ptr [t_opt],0
    je .Lrows_skip
    cmp qword ptr [code_end],offset image_end-4096
    ja .Lrows_skip
    save
    sub rsp,192
    mov rbx,[code_end]
    sub rbx,ROW_TAIL
    mov ebp,[r13+22]
    test ebp,3
    jnz .Lrows_no
    mov r12d,ebp
    shr r12d,2
    cmp r12d,2
    jb .Lrows_no
    cmp r12d,8
    ja .Lrows_no
    lea rax,[r12+r12*8+ROW_HEAD]
    add rax,r13
    cmp rax,rbx
    jne .Lrows_no

    # Compare both fixed sections against templates instantiated with
    # the actual slots, branch targets, capacities and call displacement.
    mov rdi,rsp
    mov esi,offset .Lrows_head
    mov ecx,ROW_HEAD+ROW_TAIL
    rep movsb
    movsx eax,byte ptr [r13+3]
    test eax,eax
    jns .Lrows_no
    test al,7
    jnz .Lrows_no
    .irp field,3,30,ROW_HEAD+27,ROW_HEAD+81
        mov [rsp+\field],eax
    .endr
    mov [rsp+ROW_HEAD+98],al
    .macro row_temp base,slot,read,section
        movsx ecx,byte ptr [\base+\slot]
        mov [rsp+\section+\read],ecx
        cmp eax,ecx
        je .Lrows_no
        test ecx,ecx
        jns .Lrows_no
        test cl,7
        jnz .Lrows_no
        mov [rsp+\section+\slot],cl
    .endm
    row_temp r13,43,47,0
    row_temp rbx,15,41,ROW_HEAD
    .purgem row_temp
    .irp field,9,22,53
        mov eax,[r13+\field]
        mov [rsp+\field],eax
    .endr
    .irp field,1,60,74
        mov eax,[rbx+\field]
        mov [rsp+ROW_HEAD+\field],eax
    .endr
    lea eax,[rbp+rbp]
    mov [rsp+ROW_HEAD+8],eax
    mov rax,[t_error]
    sub rax,r13
    .irp edge,40,63
        lea ecx,[rax-\edge]
        mov [rsp+\edge-4],ecx
    .endr
    mov rax,[t_error]
    sub rax,rbx
    .irp edge,37,56,70,95
        lea ecx,[rax-\edge]
        mov [rsp+ROW_HEAD+\edge-4],ecx
    .endr
    mov rsi,rsp
    mov rdi,r13
    mov ecx,ROW_HEAD
    repe cmpsb
    jne .Lrows_no
    mov rdi,rbx
    mov ecx,ROW_TAIL
    repe cmpsb
    jne .Lrows_no

    # Check the last record using wide arithmetic. Check every pushed
    # field and reject overlap between the full input and output spans.
    mov eax,[r13+9]
    cmp eax,8
    jl .Lrows_no
    dec eax
    mov rdx,rax
    imul rdx,rbp
    mov ecx,[r13+53]
    cmp rdx,rcx
    jae .Lrows_no
    shl rax,2
    mov ecx,[rbx+60]
    cmp rax,rcx
    jae .Lrows_no
    mov r8d,[r13+ROW_HEAD+4]
    mov r9d,[rbx+74]
    lea rdx,[rdx+rbp]
    add rdx,r8
    lea rax,[rax+r9+4]
    cmp rdx,0x20000000
    ja .Lrows_no
    cmp rax,0x20000000
    ja .Lrows_no
    cmp rdx,r9
    jbe 1f
    cmp rax,r8
    ja .Lrows_no
1:  lea rsi,[r13+ROW_HEAD]
    mov eax,r8d
2:  cmp dword ptr [rsi],0x078c8b41
    jne .Lrows_no
    cmp [rsi+4],eax
    jne .Lrows_no
    cmp byte ptr [rsi+8],0x51
    jne .Lrows_no
    add eax,4
    add rsi,9
    cmp rsi,rbx
    jb 2b

    # The direct call must enter an earlier pure frame. Limit the
    # decoder to the region before the task adapters.
    movsxd r10,dword ptr [rbx+1]
    lea r10,[rbx+r10+5]
    cmp r10,offset image
    jb .Lrows_no
    lea rax,[r10+11]
    cmp rax,[t_io]
    ja .Lrows_no
    cmp dword ptr [r10],0xe5894855
    jne .Lrows_no
    # Frame allocation is not part of the arithmetic expression.
    mov eax,[r10+4]
    and eax,0xffffff
    cmp eax,0xec8148
    jne .Lrows_no
    add r10,11

    # Construct the prefix in unused output space, with the original
    # code_end as the rollback point. The scalar loop falls through to
    # the displaced read and jumps back to its original comparison.
    mov rdi,[code_end]
    mov rsi,r13
    mov ecx,7
    rep movsb
    mov byte ptr [rdi],0xe9
    mov rax,r13
    sub rax,rdi
    add eax,2
    mov [rdi+1],eax
    add rdi,5
    mov esi,offset .Lrows_dispatch
    mov ecx,.Lrows_body-.Lrows_dispatch
    rep movsb
    mov dl,[r13+3]
    mov [rdi+.Lrows_index_test-.Lrows_body-2],dl
    mov [rdi+.Lrows_source-.Lrows_body-4],r8d
    mov [rdi+.Lrows_output-.Lrows_body-4],r9d
    mov eax,[r13+9]
    dec eax
    shr eax,2
    mov [rdi-4],eax
    mov r11,rdi
    xor r8d,r8d                     # depth in XMM4..7
    xor r9d,r9d                     # initialized local slots in XMM8..15

# Accept only complete accumulator expressions. A stack or local slot
# represents four independent unsigned words. No machine pointer is
# copied from the callee into the generated prefix.
.Lrows_start:
    xor edx,edx
    jmp .Lrows_load
.Lrows_have:
    lea rax,[r10+2]
    cmp rax,[t_io]
    ja .Lrows_no
    cmp word ptr [r10],0xc3c9
    je .Lrows_finish
    cmp byte ptr [r10],0x50
    je .Lrows_push
    mov eax,[r10]
    and eax,0xffffff
    cmp eax,0x858948
    je .Lrows_local
    mov edx,1
    jmp .Lrows_operand
.Lrows_push:
    cmp r8d,4
    jae .Lrows_no
    mov eax,r8d
    shl eax,27
    or eax,0xe06f0f66                # movdqa xmm4+depth,xmm0
    stosd
    inc r8d
    inc r10
    jmp .Lrows_start
.Lrows_local:
    mov eax,[r10+3]
    neg eax
    sub eax,8
    test eax,~56
    jnz .Lrows_no
    mov ecx,eax
    shr ecx,3
    bts r9d,ecx
    mov dword ptr [rdi],0x6f0f4466
    or al,0xc0
    mov [rdi+4],al
    add rdi,5
    add r10,7
    jmp .Lrows_start

.Lrows_operand:
    movzx eax,byte ptr [r10]
    sub eax,0x58
    cmp eax,edx
    jne .Lrows_load
    test r8d,r8d
    jz .Lrows_no
    dec r8d
    lea eax,[r8+rdx*8+0xc4]
    shl eax,24
    or eax,0x6f0f66
    stosd
    inc r10
    jmp .Lrow_inputs
.Lrows_load:
    mov eax,[r10]
    mov ecx,eax
    and eax,0xffffff
    imul esi,edx,0x80000
    add esi,0x458b48
    cmp eax,esi
    jne 1f
    sar ecx,24
    add r10,4
    jmp 2f
1:  add esi,0x400000
    cmp eax,esi
    jne .Lrows_no
    mov ecx,[r10+3]
    add r10,7
2:  test ecx,7
    jnz .Lrows_no
    test ecx,ecx
    jns .Lrows_field
    neg ecx
    sub ecx,8
    cmp ecx,56
    ja .Lrows_no
    shr ecx,3
    bt r9d,ecx
    jnc .Lrows_no
    mov dword ptr [rdi],0x6f0f4166
    lea eax,[rcx+rdx*8+0xc0]
    mov [rdi+4],al
    add rdi,5
    jmp .Lrow_inputs
.Lrows_field:
    # Formal 0 is highest in the caller's argument stack. Offsets
    # across four records fit disp8 for up to eight fields.
    sub ecx,16
    shr ecx,3
    cmp ecx,r12d
    jae .Lrows_no
    mov eax,r12d
    sub eax,ecx
    lea ecx,[rax*4-4]
    lea eax,[rdx*8+0x46]
    mov dword ptr [rdi],0x006e0f66
    mov [rdi+3],al
    mov [rdi+4],cl
    add rdi,5
    .irp lane,1,2,3
        add ecx,ebp
        mov dword ptr [rdi],0x223a0f66
        mov [rdi+4],al
        mov [rdi+5],cl
        mov byte ptr [rdi+6],\lane
        add rdi,7
    .endr

.Lrow_inputs:
    # A consumed instruction advances R10 and emits at most 26 bytes.
    # Leave room for one operation, the loop trailer and scalar reentry.
    mov rax,rdi
    sub rax,[code_end]
    cmp eax,3900
    ja .Lrows_no
    cmp r10,[t_io]
    jae .Lrows_no
    test edx,edx
    jz .Lrows_have
    cmp edx,2
    je .Lrows_middle
    cmp dword ptr [r10],0x48c83948
    jne 1f
    mov eax,[r10+3]
    cmp eax,0xc14f0f48
    je 2f
    cmp eax,0xc14c0f48
    jne .Lrows_no
    mov eax,0x3f380f66             # pmaxud xmm0,xmm1
    jmp 3f
2:  mov eax,0x3b380f66             # pminud xmm0,xmm1
3:  stosd
    mov al,0xc1
    stosb
    add r10,7
    jmp .Lrows_have
1:  mov edx,2
    jmp .Lrows_operand
.Lrows_middle:
    mov rsi,r10
    mov ecx,median_word_end-median_word
    mov rax,rdi
    mov edi,offset median_word
    repe cmpsb
    jne .Lrows_no
    mov r10,rsi
    mov rdi,rax
    mov esi,offset .Lrows_median
    mov ecx,.Lrows_median_end-.Lrows_median
    rep movsb
    jmp .Lrows_have

.Lrows_finish:
    test r8d,r8d
    jnz .Lrows_no
    mov esi,offset .Lrows_commit
    mov ecx,.Lrows_done-.Lrows_commit
    rep movsb
    shl ebp,2
    mov [rdi+.Lrows_stride-.Lrows_done-4],ebp
    sub r11,rdi
    add r11d,.Lrows_done-.Lrows_next
    mov [rdi+.Lrows_next-.Lrows_done-4],r11d
    mov al,[r13+3]
    mov [rdi-5],al
    mov eax,[r13+9]
    dec eax
    and eax,-4
    mov [rdi-4],eax
    # Leave one to four iterations for the original body. This restores
    # both temporaries and the induction variable exactly on loop exit.
    mov rax,[code_end]
    mov byte ptr [rdi],0xe9
    mov rcx,rax
    sub rcx,rdi
    sub ecx,5
    mov [rdi+1],ecx
    add rdi,5
    mov [code_end],rdi
    sub rax,r13
    add eax,7
    mov byte ptr [r13],0xe9
    mov [r13+1],eax
    mov word ptr [r13+5],0x9066
    mov rdi,r14
    call patch
    mov eax,1
    jmp .Lrows_return
.Lrows_no:
    xor eax,eax
.Lrows_return:
    add rsp,192
    done
.Lrows_skip:
    xor eax,eax
    ret
.endif

.ifdef TASK_VECTOR
.pushsection .rodata
# Count byte comparisons against a loop-invariant pivot. Process a
# partial group by reloading the last 16 bytes of the validated span
# and masking all lanes already counted. Short spans stay scalar.
.Lbc_scalar:
    cmp r10,256
    .byte 0x0f,0x83
    .long 0
    movzx eax,byte ptr [r15+r10+0x10000]
    push rax
    cmp r9,256
    .byte 0x0f,0x83
    .long 0
    movzx eax,byte ptr [r15+r9+0x10000]
    mov rcx,rax
    pop rax
    cmp rax,rcx
.Lbc_predicate:
    setl al
    movzx eax,al
    add rax,r8
    .byte 0x0f,0x80
    .long 0
    mov r8,rax
    inc r10
    .byte 0x0f,0x80
    .long 0
.Lbc_end:
    .if .Lbc_end-.Lbc_scalar != 79
        .error "byte count scalar layout changed"
    .endif
.Lbc_loop:
    movdqu xmm1,[r15+rax+0x10000]
.Lbc_src:
    .macro bc_compare
        movdqa xmm2,xmm0
        psubusb xmm2,xmm1
        pcmpeqb xmm2,xmm3
        paddb xmm2,xmm4
    .endm
    bc_compare
    .if .-.Lbc_src != 16
        .error "byte comparison encoding changed"
    .endif
    psadbw xmm2,xmm3
    paddq xmm5,xmm2
    add rax,16
    sub rcx,16
    cmp rcx,16
    jae .Lbc_loop
    test ecx,ecx
    je .Lbc_sum
    add rax,rcx
    movdqu xmm1,[r15+rax+0x10000]
.Lbc_tail:
    bc_compare
    .purgem bc_compare
    imul ecx,ecx,0x01010101
    movd xmm1,ecx
    pshufd xmm1,xmm1,0
    movdqu xmm0,[rip+.Lbc_lanes]
    pcmpgtb xmm1,xmm0
    pand xmm2,xmm1
    psadbw xmm2,xmm3
    paddq xmm5,xmm2
    jmp .Lbc_sum
.Lbc_lanes:
    .byte 15,14,13,12,11,10,9,8,7,6,5,4,3,2,1,0
.Lbc_sum:
    movdqa xmm1,xmm5
    psrldq xmm1,8
    paddq xmm5,xmm1
    movq rcx,xmm5
.Lbc_done:
.Lbc_broadcast:
    imul edx,edx,0x01010101
    movd xmm0,edx
    pshufd xmm0,xmm0,0
    pxor xmm3,xmm3
    pcmpeqb xmm4,xmm4
    psubb xmm3,xmm4
    movdqa xmm4,xmm3
    pxor xmm3,xmm3
    pxor xmm5,xmm5
.Lbc_ready:
.popsection
.text
t_byte_count:
    cmp rdi,r14
    jne .Lbc_skip
    cmp qword ptr [arm_target],0
    jne .Lbc_skip
    cmp qword ptr [t_opt],0
    je .Lbc_skip
    cmp dword ptr [rbx],60
    jne .Lbc_skip
    mov rax,[code_end]
    sub rax,r14
    cmp rax,4+.Lbc_end-.Lbc_scalar
    jne .Lbc_skip
    save
    sub rsp,80
    mov rdi,rsp
    mov esi,offset .Lbc_scalar
    mov ecx,.Lbc_end-.Lbc_scalar
    rep movsb
    lea r12,[r14+4]
    movzx ebx,r15b
    mov ebp,r15d
    shr ebp,8
    and ebp,255
    test ebp,ebp
    jz .Lbc_no
    cmp ebp,6
    ja .Lbc_no
    cmp ebx,ebp
    je .Lbc_no
    dec ebx
    dec ebp
    # Instantiate both CMP/JAE/MOVZX groups with the loop registers
    # and actual capacity and storage displacements. The accumulator
    # must be a third distinct register and all four exits must trap.
    .macro bc_field off,idx
        cmp \idx,4
        jb 1f
        sub byte ptr [rsp+\off],1
        sub byte ptr [rsp+\off+13],2
1:      mov al,[mirror_rm+\idx]
        or al,0xf8
        mov [rsp+\off+2],al
        and al,7
        shl al,3
        or al,7
        mov [rsp+\off+17],al
        mov eax,[r12+\off+3]
        mov [rsp+\off+3],eax
        mov eax,[r12+\off+18]
        mov [rsp+\off+18],eax
    .endm
    bc_field 0,rbx
    bc_field 23,rbp
    .purgem bc_field
    mov al,[rsp]
    mov [rsp+70],al
    mov al,[mirror_rm+rbx]
    or al,0xc0
    mov [rsp+72],al
    mov rax,[t_error]
    sub rax,r12
    .irp edge,13,36,67,79
        lea ecx,[rax-\edge]
        mov [rsp+\edge-4],ecx
    .endr
    xor r13d,r13d
1:  cmp r13,rbx
    je 2f
    cmp r13,rbp
    je 2f
    lea rdx,[r13+r13*2]
    mov eax,[mirror_read+rdx]
    mov ah,1
    xor eax,[r12+58]
    test eax,0xffffff
    jz 3f
2:  inc r13
    cmp r13,6
    jb 1b
    jmp .Lbc_no
3:  mov eax,[mirror_read+rdx]
    mov ah,1
    mov [rsp+58],ax
    shr eax,16
    mov [rsp+60],al
    mov eax,[mirror_write+rdx]
    mov [rsp+67],ax
    shr eax,16
    mov [rsp+69],al
    # Only signed comparisons of the two zero-extended bytes qualify.
    mov al,[r12+.Lbc_predicate-.Lbc_scalar+1]
    mov [rsp+.Lbc_predicate-.Lbc_scalar+1],al
    and al,0xfe
    cmp al,0x94
    je 1f
    cmp al,0x9c
    je 1f
    cmp al,0x9e
    jne .Lbc_no
1:  mov rdi,rsp
    mov rsi,r12
    mov ecx,.Lbc_end-.Lbc_scalar
    repe cmpsb
    jne .Lbc_no
    # The exclusive limit is also the pivot index. Its unsigned
    # guard checks pivot < capacity and pivot <= input capacity.
    mov eax,[r12+26]
    cmp eax,[r12+3]
    jbe 1f
    mov eax,[r12+3]
    inc eax
1:  cmp eax,16
    jbe .Lbc_no
    mov r15d,eax
    emit 0xe9
    call t_hole
    mov [rsp],rax
    mov rdi,r14
    call patch
    lea eax,[rbx+1]
    xor edx,edx
    call t_vec_read
    lea eax,[rbp+1]
    mov edx,1
    call t_vec_read
    emit 0x48,0x81,0xf9
    mov eax,r15d
    call imm32
    emit 0x0f,0x83
    mov rax,[rsp]
    dec rax
    call t_relative
    emit 0x48,0x39,0xc8,0x0f,0x83
    mov rax,[rsp]
    dec rax
    call t_relative
    emit 0x41,0x0f,0xb6,0x94,0x0f
    mov eax,[r12+41]
    call imm32
    emit 0x48,0x29,0xc1,0x48,0x83,0xf9,16,0x0f,0x82
    mov rax,[rsp]
    dec rax
    call t_relative
    mov esi,offset .Lbc_broadcast
    mov ecx,.Lbc_ready-.Lbc_broadcast
    call append_code
    mov esi,offset .Lbc_loop
    mov ecx,.Lbc_done-.Lbc_loop
    call append_code
    mov eax,[r12+18]
    mov [rdi+.Lbc_src-.Lbc_done-4],eax
    sub eax,16
    mov [rdi+.Lbc_tail-.Lbc_done-4],eax
    # Saturated pivot minus data is zero iff data >= pivot. Reverse
    # operands for > or <=. Select 1 with AND, invert with wrapping
    # byte addition. Equality needs just a direct byte comparison.
    mov al,[r12+.Lbc_predicate-.Lbc_scalar+1]
    .irp pos,.Lbc_src,.Lbc_tail
        cmp al,0x95
        ja 1f
        mov dword ptr [rdi+\pos-.Lbc_done+4],0xd1740f66
        mov dword ptr [rdi+\pos-.Lbc_done+8],0x00401f0f
        jmp 2f
1:      cmp al,0x9e
        jb 2f
        mov byte ptr [rdi+\pos-.Lbc_done+3],0xd1
        mov byte ptr [rdi+\pos-.Lbc_done+7],0xd0
2:      cmp al,0x94
        je 3f
        cmp al,0x9d
        je 3f
        cmp al,0x9e
        jne 4f
3:      mov byte ptr [rdi+\pos-.Lbc_done+14],0xdb
4:
    .endr
    lea eax,[r13+1]
    mov edx,2
    call t_vec_read
    # Commit neither register on overflow. The original loop then
    # traps at precisely the first increment that would overflow.
    emit 0x48,0x01,0xca,0x0f,0x80
    mov rax,[rsp]
    dec rax
    call t_relative
    lea rsi,[r13+r13*2+mirror_write]
    mov ecx,3
    call append_code
    or byte ptr [rdi-1],0x10
    lea rsi,[rbx+rbx*2+mirror_write]
    mov ecx,3
    call append_code
    mov rdi,[rsp]
    jmp .Lbc_return
.Lbc_no:
    mov rdi,r14
.Lbc_return:
    add rsp,80
    done
.Lbc_skip:
    ret
.endif
