# Pair consecutive rows of a pure scalar kernel. The caller explicitly
# selects SIMD. Refuse any instruction without a lane-wise equivalent.
w_simd_usage:
    error "E08 --simd requires --target wasm32 --batch and a straight-line integer kernel without calls, remaining division or variable shifts"

w_vector_locals:
    test rbp,rbp
    jz w_simd_usage
    wb 2,2,0x7f
    mov rax,r15
    shl rax,4
    mov eax,[w_meta+rax+12]
    add rax,rbp
    call w_unsigned
    wb 0x7b
    ret

# Keep the interleaved map ABI. Read both complete rows before writing
# any lanes. The preflight in w_map applies to the entire region.
w_vector_loop:
    wb 0x02,0x40,0x03,0x40
    wb 0x20,0,0x41,2,0x49,0x0d,1  # exit at zero or one row
    call wm_plan
    jnc .Lpair_generic
    call wm_emit
    jmp .Lpair_store
.Lpair_generic:
    xor ebx,ebx
1:  wb 0x20,1
    cmp rbp,1
    jne 2f
    wb 0xfd,0,3,0                 # contiguous unary v128.load
    jmp 3f
2:  wb 0x20,1,0xfd,0x0a,3
    lea rax,[rbx*8]
    call w_unsigned
    wb 0xfd,0x57,3
    lea rax,[rbx+rbp]
    shl rax,3
    call w_unsigned
    wb 1                          # second row into high lane
3:  wb 0x21
    lea rax,[rbx+3]
    call w_unsigned
    inc ebx
    cmp rbx,rbp
    jb 1b
    wb 0x20,2
    call w_vector_body
    jnc w_simd_usage
.Lpair_store:
    wb 0xfd,0x0b,3,0              # v128.store
    wb 0x20,1,0x41
    mov rax,rbp
    shl rax,4
    call w_signed
    wb 0x6a,0x21,1
    wb 0x20,2,0x41,16,0x6a,0x21,2
    wb 0x20,0,0x41,2,0x6b,0x21,0
    wb 0x0c,0,0x0b,0x0b
    wb 0x20,0,0x45,0x04,0x40,0x0f,0x0b
    ret

.section .rodata
# Scalar opcode and corresponding SIMD subopcode. Comparisons produce
# masks. Normalize only at i64.extend_i32_u, never before bitselect.
w_lanes:
    .byte 0x51,0xd6, 0x52,0xd7, 0x53,0xd8, 0x55,0xd9
    .byte 0x57,0xda, 0x59,0xdb, 0x7c,0xce, 0x7d,0xd1
    .byte 0x7e,0xd5, 0x83,0x4e, 0x84,0x50, 0x85,0x51
    .byte 0x71,0x4e, 0x72,0x50, 0x1b,0x52
w_lanes_end:
.text
w_vector_body:
    mov rax,r15
    shl rax,4
    mov r9,[w_meta+rax]
    mov r10,[w_meta+rax+16]
    dec r10                       # exclude the function end
.Llane_step:
    cmp r9,r10
    ja .Llane_invalid
    je .Llane_done
    mov al,[r9]
    inc r9
    cmp al,0x42
    je .Llane_constant
    cmp al,0xad
    je .Llane_normalize
    cmp al,0x50
    je .Llane_zero
    cmp al,0x20
    jb .Llane_opcode
    cmp al,0x22
    jbe .Llane_local
.Llane_opcode:
    mov esi,offset w_lanes
1:  cmp al,[rsi]
    je 2f
    add rsi,2
    cmp rsi,offset w_lanes_end
    jb 1b
    jmp .Llane_invalid
2:  movzx eax,byte ptr [rsi+1]
    wb 0xfd
    call w_unsigned
    jmp .Llane_step
.Llane_normalize:
    wb 0x42,1,0xfd,0x12,0xfd,0x4e
    jmp .Llane_step
.Llane_zero:
    wb 0x42,0,0xfd,0x12,0xfd,0xd6,1
    jmp .Llane_step
.Llane_done:
    stc
    ret
.Llane_invalid:
    clc
    ret

.Llane_constant:
    lea rsi,[r9-1]
1:  cmp r9,r10
    jae .Llane_invalid
    inc r9
    test byte ptr [r9-1],128
    jnz 1b
    mov rcx,r9
    sub rcx,rsi
    # Constant right shifts take one scalar i32 count for both lanes.
    # All compiler-emitted shifts have counts in [0,63].
    cmp rcx,2
    jne 2f
    cmp byte ptr [rsi+1],63
    ja 2f
    cmp r9,r10
    jae 2f
    cmp byte ptr [r9],0x87
    je 3f
    cmp byte ptr [r9],0x88
    jne 2f
3:  mov al,[rsi+1]
    wb 0x41
    call w_byte
    wb 0xfd
    mov al,[r9]
    add al,0x45                   # shr_s -> 0xcc, shr_u -> 0xcd
    call w_byte
    wb 1
    inc r9
    jmp .Llane_step
2:
    call w_copy
    wb 0xfd,0x12                  # i64x2.splat
    jmp .Llane_step

# Frame and arity limits keep scalar local numbers below 16384.
# Skip count and two i32 cursors in the vector map function.
.Llane_local:
    call w_byte
    cmp r9,r10
    jae .Llane_invalid
    movzx eax,byte ptr [r9]
    inc r9
    test al,128
    jz 1f
    cmp r9,r10
    jae .Llane_invalid
    movzx edx,byte ptr [r9]
    inc r9
    test dl,128
    jnz .Llane_invalid
    and eax,127
    shl edx,7
    or eax,edx
1:  add eax,3
    call w_unsigned
    jmp .Llane_step

# Pixel output observes only the low 32 bits. Compute four such values
# together when every comparison and shift observes its full input.
# Dependency bits are row (1) and column (2). Zero means uniform,
# three means both. The expressions never trap or access host state.
.equ WR_LIMIT,256
.equ WR_STEADY,WG_LEN
.equ WR_VARYING,536870912
.bss
.balign 8
wr_count: .quad 0
wr_stop: .quad 0
wr_result: .quad 0
wr_cells: .quad 0
wr_saved: .long 0
wr_prefix: .long 0
wr_lines: .long 0
.text
wr_plan:
    mov dword ptr [wbr_count],0
    mov qword ptr [wr_count],0
    mov qword ptr [wr_cells],0
    mov dword ptr [wr_saved],0
    mov dword ptr [wr_prefix],0
    mov dword ptr [wr_lines],0
    cmp qword ptr [w_simd],0
    je 1f
    # Reserve space for the ordinary renderer and any pending named maps.
    mov rax,[w_rows]
    shl rax,10
    lea rax,[rdi+rax+WR_LIMIT*32+4096]
    cmp rax,[w_bound]
    jbe 2f
1:  ret
2:  save
    push rdi
    mov rax,r15
    shl rax,4
    lea rbp,[w_meta+rax]
    mov r12,[rbp]
    mov r13,[rbp+16]
    dec r13                       # omit function end
    call wg_parse
    jnc .Lwr_leave
    cmp r14,offset wg_nodes+WR_LIMIT*WG_SIZE
    ja .Lwr_leave
    mov [wr_result],rdx
    mov [wr_stop],r14
    mov r15d,[rbp+8]
    add r15d,4
    mov ebx,offset wg_nodes
.Lwr_plan_node:
    mov [rbx+WR_SLOT],r15d
    call wr_node
    jnc .Lwr_leave
    inc r15d
    add rbx,WG_SIZE
    cmp rbx,r14
    jb .Lwr_plan_node
    sub r15d,[rbp+8]
    sub r15d,4
    mov [wr_count],r15
    mov edx,offset wg_nodes+WG_SIZE
    call wr_extent
    inc eax                      # include the first steady row
    cmp eax,WR_VARYING
    jae 4f
    mov [wr_lines],eax
4:  mov edx,offset wg_nodes
    call wr_extent
    add eax,4                    # round x+1 up to a full vector
    and eax,-4
    cmp eax,WR_VARYING
    jae 3f
    mov [wr_prefix],eax
3:
    mov ebx,offset wg_nodes
1:  cmp byte ptr [rbx+WG_OP],0x83
    jne 2f
    call wr_bias
2:  add rbx,WG_SIZE
    cmp rbx,r14
    jb 1b
    mov rdi,[rsp]
    call wr_columns
    call wq_plan
    call wp_plan
    call wbr_plan
.Lwr_leave:
    pop rdi
    done

# Find the first steady coordinate for one axis. The other coordinate
# stays fixed for this pass. Both scans visit at most WR_LIMIT nodes.
wr_extent:
    mov ebx,offset wg_nodes
1:  call wr_steady
    add rbx,WG_SIZE
    cmp rbx,[wr_stop]
    jb 1b
    mov rax,[wr_result]
    mov eax,[rax+WR_STEADY]
    ret

# Recognize signed min(axis,b) in either order, including forwarded
# aliases. Return the coordinate in r8 and the other input in r9.
wr_column_min:
    mov edx,offset wg_nodes
wr_axis_min:
    cmp byte ptr [rbx+WR_CODE],0xb6
    jne wr_reject
    mov ecx,[rdx+WR_SLOT]
    mov r8,[rbx+WG_LEFT]
    mov r9,[rbx+WG_RIGHT]
    cmp ecx,[r8+WR_SLOT]
    je 1f
    xchg r8,r9
    cmp ecx,[r8+WR_SLOT]
    jne wr_reject
1:  stc
    ret

# wr_begin_rows limits y to wr_lines-1 inside guarded vector paths.
# The minimum of the bound must cover the entire computed interval.
wr_row_min:
    mov eax,[wr_lines]
    test eax,eax
    jz wr_reject
    mov edx,offset wg_nodes+WG_SIZE
    call wr_axis_min
    jnc wr_reject
    dec eax
    cmp rax,[r9+WR_MIN]
    jg wr_reject
    stc
    ret

# Reuse the decoded byte length after parsing. From WR_STEADY on,
# the node stays constant along the selected axis.
# The sentinel exceeds every coordinate in a checked frame.
wr_steady:
    xor eax,eax
    cmp byte ptr [rbx+WG_OP],0x42
    je .Lsteady_set
    cmp rbx,rdx
    jne 1f
    mov eax,WR_VARYING
    jmp .Lsteady_set
1:  call wr_axis_min
    jnc .Lsteady_merge
    # min(x,b) is b once x reaches both the upper bound on b and
    # the point where b stops changing.
    mov eax,[r9+WR_STEADY]
    cmp eax,[r9+WR_MAX]           # wr_select has proved signed i32
    cmovl eax,[r9+WR_MAX]
    jmp .Lsteady_set
.Lsteady_merge:
    .irp field,WG_LEFT,WG_RIGHT,WG_TEST
        mov r8,[rbx+\field]
        test r8,r8
        jz 1f
        cmp eax,[r8+WR_STEADY]
        cmovb eax,[r8+WR_STEADY]
1:
    .endr
.Lsteady_set:
    mov [rbx+WR_STEADY],eax
    ret

# rbx is a node in topological order. Its range describes the original
# i64 value. Unknown high bits are harmless to modular arithmetic and
# bitwise operations, but prevent narrowing a later comparison or shift.
wr_node:
    mov byte ptr [rbx+WR_STAGE],0
    mov byte ptr [rbx+WR_CODE],0
    mov byte ptr [rbx+WR_BIAS],0
    movzx eax,byte ptr [rbx+WG_OP]
    test al,al
    jz .Lwr_arg
    cmp al,0x42
    je .Lwr_const
    mov r8,[rbx+WG_LEFT]
    mov r9,[rbx+WG_RIGHT]
    movzx ecx,byte ptr [r8+WR_STAGE]
    test r9,r9
    jz 1f
    or cl,[r9+WR_STAGE]
1:  mov [rbx+WR_STAGE],cl
    cmp al,0x1b
    je wr_select
    cmp al,0x50
    je .Lwr_zero
    cmp al,0xad
    je .Lwr_normalize
    mov esi,offset wr_ops
2:  cmp al,[rsi]
    je 3f
    add rsi,2
    cmp rsi,offset wr_ops_end
    jb 2b
    jmp wr_reject
3:  mov dl,[rsi+1]
    mov [rbx+WR_CODE],dl
    cmp al,0x72
    jbe .Lwr_compare
    cmp al,0x87
    jae wr_shift
    cmp al,0x83
    je .Lwr_mask
    cmp al,0x7e
    ja wr_unknown
    jne 4f
    # Doubling as an add saves a vector constant and a multiply.
    cmp byte ptr [r9+WG_OP],0x42
    jne 4f
    cmp qword ptr [r9+WG_BITS],2
    jne 4f
    dec dword ptr [r9+WG_USES]
    # Only liveness matters here. The left input is already live or forwarded.
    mov r9,r8
    mov [rbx+WG_RIGHT],r8
    mov byte ptr [rbx+WR_CODE],0xae
    mov al,0x7c
4:  mov r10,[r8+WR_MIN]
    mov r11,[r8+WR_MAX]
    cmp al,0x7e
    je wr_multiply
    cmp al,0x7d
    je 4f
    add r10,[r9+WR_MIN]
    jo wr_unknown
    add r11,[r9+WR_MAX]
    jo wr_unknown
    jmp wr_bounds
4:  sub r10,[r9+WR_MAX]
    jo wr_unknown
    sub r11,[r9+WR_MIN]
    jo wr_unknown
    jmp wr_bounds
.Lwr_arg:
    mov r10,-2147483648
    mov r11d,2147483647
    mov eax,[rbx+WG_LOCAL]
    cmp eax,2
    jae wr_bounds                # guarded uniforms
    mov ecx,2
    sub ecx,eax
    mov [rbx+WR_STAGE],cl
    xor r10d,r10d
    mov r11d,536870911           # nonempty frame fits below 2 GiB
    jmp wr_bounds
.Lwr_const:
    mov r10,[rbx+WG_BITS]
    mov r11,r10
    jmp wr_bounds
.Lwr_mask:
    cmp byte ptr [r9+WG_OP],0x42
    jne wr_unknown
    mov r11,[r9+WG_BITS]
    test r11,r11
    js wr_unknown
    xor r10d,r10d
    jmp wr_bounds
.Lwr_zero:
    mov r9,r8
.Lwr_compare:
    call wr_pair32
    jnc wr_reject
.Lwr_normalize:
    xor r10d,r10d
    mov r11d,1
    jmp wr_bounds

.section .rodata
wr_ops:
    .byte 0x51,0x37, 0x52,0x38, 0x53,0x39, 0x55,0x3b
    .byte 0x57,0x3d, 0x59,0x3f, 0x71,0x4e, 0x72,0x50
    .byte 0x7c,0xae, 0x7d,0xb1, 0x7e,0xb5, 0x83,0x4e
    .byte 0x84,0x50, 0x85,0x51, 0x87,0xac, 0x88,0xad
wr_ops_end:
.text

# A product of two signed 32-bit inputs fits i64.
wr_pair32:
    .irp arg,r8,r9
        cmp qword ptr [\arg+WR_MIN],-2147483648
        jl wr_reject
        cmp qword ptr [\arg+WR_MAX],2147483647
        jg wr_reject
    .endr
    stc
    ret
wr_reject:
    clc
    ret
wr_unknown:
    mov r10,0x8000000000000000
    mov r11,0x7fffffffffffffff
wr_bounds:
    mov [rbx+WR_MIN],r10
    mov [rbx+WR_MAX],r11
    stc
    ret

# Bound the four corners. Equal operands also prove nonnegativity.
wr_multiply:
    call wr_pair32
    jnc wr_unknown
    imul r10,[r9+WR_MIN]
    mov r11,r10
    .irp corner,1,2,3
        mov rcx,[r8+WR_MIN+(\corner&1)*8]
        imul rcx,[r9+WR_MIN+(\corner&2)*4]
        cmp rcx,r10
        cmovl r10,rcx
        cmp rcx,r11
        cmovg r11,rcx
    .endr
    cmp r8,r9
    jne wr_bounds
    xor r10d,r10d
    jmp wr_bounds

wr_shift:
    cmp byte ptr [r9+WG_OP],0x42
    jne wr_reject
    mov rcx,[r9+WG_BITS]
    cmp rcx,63
    ja wr_reject
    dec dword ptr [r9+WG_USES]    # shift counts are scalar immediates
    mov r10,[r8+WR_MIN]
    mov r11,[r8+WR_MAX]
    test r10,r10
    js 1f
    # Nonnegative i64 inputs use a logical shift even if bit 31 is set.
    # A shift past the proved high bit is always zero. In particular
    # the bias in a signed division of a masked word vanishes.
    mov rdx,r11
    shr r11,cl
    test r11,r11
    jz .Lwr_shift_zero
    mov eax,0xffffffff
    cmp rdx,rax
    ja wr_reject
    mov byte ptr [rbx+WR_CODE],0xad
    shr r10,cl
    jmp wr_bounds
.Lwr_shift_zero:
    mov dword ptr [rbx+WG_OP],0x42
    mov qword ptr [rbx+WG_BITS],0
    mov byte ptr [rbx+WR_STAGE],0
    xor r10d,r10d
    jmp wr_bounds
1:  cmp al,0x87
    jne wr_reject
    cmp rcx,31
    ja wr_reject
    call wr_pair32
    jnc wr_reject
    sar r10,cl
    sar r11,cl
    jmp wr_bounds

# Constant interning can miss when a second literal hashes to the
# same slot. Compare the decoded i64 bits in that case. Nonliterals
# still have to be the same node.
.macro wr_alternative arg,field
    mov rax,[rdx+\field]
    cmp rax,\arg
    je 1f
    test rax,rax
    jz .Lwr_union
    cmp byte ptr [rax+WG_OP],0x42
    jne .Lwr_union
    cmp byte ptr [\arg+WG_OP],0x42
    jne .Lwr_union
    mov rax,[rax+WG_BITS]
    cmp rax,[\arg+WG_BITS]
    jne .Lwr_union
1:
.endm

# Recognize only selects comparing exactly their ordered alternatives.
# The comparison was already checked for full signed 32-bit operands.
wr_select:
    mov rdx,[rbx+WG_TEST]
    mov al,[rdx+WR_STAGE]
    or [rbx+WR_STAGE],al
    mov r10,[r8+WR_MIN]
    mov r11,[r8+WR_MAX]
    wr_alternative r8,WG_LEFT
    wr_alternative r9,WG_RIGHT
    mov al,[rdx+WG_OP]
    cmp al,0x53
    je .Lwr_min
    cmp al,0x57
    je .Lwr_min
    cmp al,0x55
    je .Lwr_max
    cmp al,0x59
    jne .Lwr_union
.Lwr_max:
    cmp r10,[r9+WR_MAX]
    jge .Lwr_forward
    mov byte ptr [rbx+WR_CODE],0xb8
    call wr_saturate
    cmp r10,[r9+WR_MIN]
    cmovl r10,[r9+WR_MIN]
    cmp r11,[r9+WR_MAX]
    cmovl r11,[r9+WR_MAX]
    jmp 2f
.Lwr_forward:
    # A proven redundant clamp (e.g. max(x,0) on a coordinate).
    mov al,[r8+WR_STAGE]
    mov [rbx+WR_STAGE],al
    mov eax,[r8+WR_SLOT]
    mov [rbx+WR_SLOT],eax
    mov dword ptr [rbx+WG_USES],0
    jmp 2f
.Lwr_min:
    cmp r11,[r9+WR_MIN]
    jle .Lwr_forward
    mov byte ptr [rbx+WR_CODE],0xb6
    cmp r10,[r9+WR_MIN]
    cmovg r10,[r9+WR_MIN]
    cmp r11,[r9+WR_MAX]
    cmovg r11,[r9+WR_MAX]
2:  dec dword ptr [rdx+WG_USES]
    mov [rbx+WG_BYTES],rdx       # remember the comparison for later liveness checks
    mov qword ptr [rbx+WG_TEST],0
    jmp wr_bounds
.Lwr_union:
    mov byte ptr [rbx+WR_CODE],0x52
    cmp r10,[r9+WR_MIN]
    cmovg r10,[r9+WR_MIN]
    cmp r11,[r9+WR_MAX]
    cmovl r11,[r9+WR_MAX]
    jmp wr_bounds

# Unsigned saturating subtraction computes max(0,a-b) for two u16
# values per word. Each high half is zero, so the i32 result is exact.
# Only fold a subtraction used by this select and its own comparison.
wr_saturate:
    cmp dword ptr [rdx+WG_USES],1
    jne .Lsat_stop
    mov rax,r8
    mov rcx,r9
    cmp byte ptr [rax+WG_OP],0x42
    je 1f
    xchg rax,rcx
    cmp byte ptr [rax+WG_OP],0x42
    jne .Lsat_stop
1:  cmp qword ptr [rax+WG_BITS],0
    jne .Lsat_stop
    cmp byte ptr [rcx+WG_OP],0x7d
    jne .Lsat_stop
    cmp dword ptr [rcx+WG_USES],2
    jne .Lsat_stop
    mov rax,[rcx+WG_LEFT]
    mov rsi,[rcx+WG_RIGHT]
    .irp input,rax,rsi
        cmp qword ptr [\input+WR_MIN],0
        jl .Lsat_stop
        cmp qword ptr [\input+WR_MAX],65535
        jg .Lsat_stop
    .endr
    mov [rbx+WG_LEFT],rax
    mov [rbx+WG_RIGHT],rsi
    mov byte ptr [rbx+WR_CODE],0x93
    mov dword ptr [rcx+WG_USES],0
.Lsat_stop:
    ret

# Move a row offset through a constant shift when an outer mask discards
# all bits that could change on overflow. For k < 32, both forms of
# (((x+y) >> k) + t) & m agree modulo 2^(32-k). Reuse the old add's
# slot to hold y+(t<<k), which is evaluated before any column work.
# Never change an intermediate that is also used outside the mask.
wr_bias:
    mov r8,[rbx+WG_RIGHT]
    cmp byte ptr [r8+WG_OP],0x42
    jne .Lbias_stop
    mov r9,[rbx+WG_LEFT]
    cmp byte ptr [r9+WG_OP],0x7c
    jne .Lbias_stop
    cmp dword ptr [r9+WG_USES],1
    jne .Lbias_stop
    mov r10,[r9+WG_LEFT]
    cmp byte ptr [r10+WG_OP],0x88
    jne .Lbias_stop
    cmp dword ptr [r10+WG_USES],1
    jne .Lbias_stop
    mov r11,[r10+WG_LEFT]
    cmp byte ptr [r11+WG_OP],0x7c
    jne .Lbias_stop
    cmp dword ptr [r11+WG_USES],1
    jne .Lbias_stop
    mov rax,[r10+WG_RIGHT]
    mov ecx,[rax+WG_BITS]
    test ecx,ecx
    jz .Lbias_stop
    mov eax,0xffffffff
    shr eax,cl
    cmp [r8+WG_BITS],rax
    ja .Lbias_stop
    mov rax,[r9+WG_RIGHT]
    cmp byte ptr [rax+WR_STAGE],1
    ja .Lbias_stop
    mov rdx,[r11+WG_RIGHT]
    cmp byte ptr [rdx+WR_STAGE],1
    jne .Lbias_stop
    mov rax,[r11+WG_LEFT]
    cmp byte ptr [rax+WR_STAGE],2
    jne .Lbias_stop
    mov [r9+WG_LEFT],rdx
    mov [r9+WR_BIAS],cl
    mov byte ptr [r9+WR_STAGE],1
    mov [r11+WG_RIGHT],r9
    mov [rbx+WG_LEFT],r10
.Lbias_stop:
    ret

# Identify up to two column-only values consumed by mixed expressions.
# Count slots, not nodes, because redundant clamps can forward a slot.
# Select this pass only when each load replaces more than two operations
# on average. Leave the ordinary loop intact for all other graphs.
wr_columns:
    mov rax,[wr_result]
    cmp byte ptr [rax+WR_STAGE],3
    jne .Lwc_stop
    mov rax,[w_rows]
    shl rax,10
    lea rax,[rdi+rax+WR_LIMIT*48+4096]
    cmp rax,[w_bound]
    ja .Lwc_stop
    xor esi,esi
    xor ecx,ecx
    xor r9d,r9d                   # independent work on the first value
    xor r10d,r10d                 # independent work on the second value
    mov ebx,offset wg_nodes
.Lwc_node:
    mov byte ptr [rbx+WR_INPUTS],3  # leave aliases in the original order
    cmp dword ptr [rbx+WG_USES],0
    je .Lwc_next
    cmp byte ptr [rbx+WR_STAGE],3
    je .Lwc_mixed
    cmp byte ptr [rbx+WR_STAGE],2
    jne .Lwc_next
    cmp byte ptr [rbx+WG_OP],0
    je .Lwc_next
    inc esi
    jmp .Lwc_next
.Lwc_mixed:
    xor r8d,r8d
    xor edx,edx
.Lwc_input:
    mov rax,[rbx+WG_LEFT+rdx*8]
    test rax,rax
    jz .Lwc_skip
    cmp byte ptr [rax+WR_STAGE],2
    jb .Lwc_skip
    je 1f
    or r8b,[rax+WR_INPUTS]
    jmp .Lwc_skip
1:  mov eax,[rax+WR_SLOT]
    cmp eax,[wr_cells]
    je 2f
    cmp eax,[wr_cells+4]
    je 3f
    cmp ecx,2
    jae .Lwc_stop
    mov [wr_cells+rcx*4],eax
    inc ecx
    cmp ecx,2
    je 3f
2:  or r8b,1
    jmp .Lwc_skip
3:  or r8b,2
.Lwc_skip:
    inc edx
    cmp edx,3
    jb .Lwc_input
    mov [rbx+WR_INPUTS],r8b
    cmp r8b,1
    jne 1f
    inc r9d
    jmp .Lwc_next
1:  cmp r8b,2
    jne .Lwc_next
    inc r10d
.Lwc_next:
    add rbx,WG_SIZE
    cmp rbx,[wr_stop]
    jb .Lwc_node
    lea eax,[rcx+rcx]
    cmp esi,eax
    jbe .Lwc_stop
    mov [wr_saved],ecx
    # Start the longer independent chain first. Preserve topological
    # order within both sets. Anything using both values stays last.
    cmp r10d,r9d
    jbe .Lwc_stop
    mov ebx,offset wg_nodes
1:  cmp byte ptr [rbx+WR_INPUTS],2
    jne 2f
    mov byte ptr [rbx+WR_STAGE],5
2:  add rbx,WG_SIZE
    cmp rbx,[wr_stop]
    jb 1b
.Lwc_stop:
    ret

# Move bounded division of a column plus a row out of the cached loop.
# For D < B = 2^k, encode t = q*D+r as P(t) = t + q*(B-D).
# The sum of the residues plus B-D carries at B exactly when it
# reaches D before the bias. See proofs/WasmDivision.lean.
# Each accepted chain owns a different one of the two cache slots.
.equ WQ_COL,0
.equ WQ_ROW,8
.equ WQ_SUM,16
.equ WQ_MUL,24
.equ WQ_DIV,32
.equ WQ_OUT,40
.equ WQ_SHIFT,48
.equ WQ_GAP,52
.equ WQ_SIZE,56
.bss
.balign 8
wq_plans: .skip WQ_SIZE*2
wq_end: .quad 0
.text
wq_plan:
    mov r12d,offset wq_plans
    cmp dword ptr [wr_saved],0
    je .Lwq_finish
    mov ebx,offset wg_nodes
1:  cmp byte ptr [rbx+WG_OP],0x88
    jne 2f
    cmp byte ptr [rbx+WR_STAGE],3
    jb 2f
    call wq_match
    jnc 2f
    add r12,WQ_SIZE
    cmp r12,offset wq_plans+2*WQ_SIZE
    je .Lwq_finish
2:  add rbx,WG_SIZE
    cmp rbx,[wr_stop]
    jb 1b
.Lwq_finish:
    mov [wq_end],r12
    ret

# Match ((x+y) >> p) * m >> s, allowing p = 0 with no first shift.
# wr_shift proved that both shifted inputs fit unsigned lanes. Reject
# shared intermediates, forwarded column slots and signed summands.
wq_match:
    mov r10,[rbx+WG_LEFT]
    cmp byte ptr [r10+WR_CODE],0xb5
    jne wr_reject
    cmp dword ptr [r10+WG_USES],1
    jne wr_reject
    mov r11,[r10+WG_LEFT]
    xor r9d,r9d
    cmp byte ptr [r11+WG_OP],0x88
    jne 1f
    cmp dword ptr [r11+WG_USES],1
    jne wr_reject
    mov r9,[r11+WG_RIGHT]
    mov r9d,[r9+WG_BITS]
    mov r11,[r11+WG_LEFT]
1:  cmp byte ptr [r11+WG_OP],0x7c
    jne wr_reject
    cmp dword ptr [r11+WG_USES],1
    jne wr_reject
    mov rax,[r11+WG_LEFT]
    mov rdx,[r11+WG_RIGHT]
    cmp byte ptr [rax+WR_STAGE],2
    je 2f
    xchg rax,rdx
2:  cmp byte ptr [rax+WR_STAGE],2
    jne wr_reject
    cmp byte ptr [rdx+WR_STAGE],1
    jne wr_reject
    cmp dword ptr [rax+WG_USES],1
    jne wr_reject
    cmp qword ptr [rax+WR_MIN],0
    jl wr_reject
    cmp qword ptr [rdx+WR_MIN],0
    jl wr_reject
    mov [r12+WQ_COL],rax
    mov [r12+WQ_ROW],rdx
    mov [r12+WQ_SUM],r11
    mov [r12+WQ_MUL],r10
    mov [r12+WQ_DIV],rbx

# Recover d = ceil(2^s/m) and recheck the reciprocal on the actual
# lane bounds. The two strict inequalities on e imply m = floor(2^s/d)+1.
# s and p are below 32, m fits signed i32, and e < d <= 2^s.
    mov r8,[r10+WG_RIGHT]
    cmp byte ptr [r8+WG_OP],0x42
    jne wr_reject
    mov r8,[r8+WG_BITS]
    cmp r8,2
    jle wr_reject
    mov rcx,[rbx+WG_RIGHT]
    mov ecx,[rcx+WG_BITS]
    mov esi,1
    shl rsi,cl
    lea rax,[rsi-1]
    xor edx,edx
    div r8
    inc rax
    imul r8,rax
    sub r8,rsi
    jbe wr_reject
    cmp r8,rax
    jae wr_reject
    mov rdx,[r10+WG_LEFT]
    imul r8,[rdx+WR_MAX]
    cmp r8,rsi
    jae wr_reject
    mov ecx,r9d
    shl rax,cl                    # D = d << p
    lea rdx,[rax-1]
    bsr rcx,rdx
    inc ecx
    cmp ecx,32
    jae wr_reject
    mov edx,1
    shl edx,cl
    sub edx,eax
    mov [r12+WQ_GAP],edx
    mov [r12+WQ_SHIFT],ecx
    mov eax,0xffffffff
    shr eax,cl
    cmp [rbx+WR_MAX],rax          # packed sum plus bias fits before phase
    ja wr_reject
    call wq_offset
    mov [r12+WQ_OUT],rdx
    # Stage 6 runs only in the direct path, which still consumes
    # unmodified values. The old sum slot holds packed y during reuse.
    mov rax,[r12+WQ_MUL]
1:  mov byte ptr [rax+WR_STAGE],6
    cmp rax,[r12+WQ_SUM]
    je 2f
    mov rax,[rax+WG_LEFT]
    jmp 1b
2:  cmp rdx,rbx
    je 3f
    mov byte ptr [rbx+WR_STAGE],6
3:  stc
    ret

# Fold an optional row offset only when a mask removes every bit
# affected by wrap. Otherwise compute the full quotient as usual.
wq_offset:
    mov rdx,rbx
    cmp dword ptr [rbx+WG_USES],1
    jne .Lwq_done
    mov rsi,rbx
1:  add rsi,WG_SIZE
    cmp rsi,[wr_stop]
    jae .Lwq_done
    cmp byte ptr [rsi+WG_OP],0x83
    jne 1b
    mov r8,[rsi+WG_RIGHT]
    cmp byte ptr [r8+WG_OP],0x42
    jne 1b
    cmp [r8+WG_BITS],rax
    ja 1b
    mov r8,[rsi+WG_LEFT]
    cmp [r8+WG_LEFT],rbx
    jne 1b
    cmp dword ptr [r8+WG_USES],1
    jne .Lwq_done
    mov cl,[r8+WG_OP]
    and cl,0xfe
    cmp cl,0x7c                   # add or subtract
    jne .Lwq_done
    mov r9,[r8+WG_RIGHT]
    cmp byte ptr [r9+WR_STAGE],1
    ja .Lwq_done
    mov rdx,r8
.Lwq_done:
    ret

# Emit P(t) for a saved column or for a row. Reuse the original
# multiplier and shifts. Prefer a shift when B-D is a power of two.
# The same reciprocal, residue correction and optional offset are
# used for vectors and for scalar rows. The scalar form reads lane
# zero of each broadcast input and keeps the same low 32 bits.
.macro wq_arith op,scalar,vector
    .if \op
        wb \scalar
    .else
        wb 0xfd,\vector,1
    .endif
.endm
.macro wq_emit prefix,get,scalar
\prefix\()_pack:
    call \get
    call \get
    mov r9,[r12+WQ_MUL]
    mov r8,[r9+WG_LEFT]
    cmp r8,[r12+WQ_SUM]
    je 1f
    call \prefix\()_shr
1:  mov r8,[r9+WG_RIGHT]
    call \get
    wq_arith \scalar,0x6c,0xb5
    mov r8,[r12+WQ_DIV]
    call \prefix\()_shr
    mov r9d,[r12+WQ_GAP]
    lea eax,[r9-1]
    test eax,r9d
    jnz 2f
    cmp r9d,1
    je 3f
    wb 0x41
    bsf eax,r9d
    call w_byte
    wq_arith \scalar,0x74,0xab
    jmp 3f
2:  call \prefix\()_gap
    wq_arith \scalar,0x6c,0xb5
3:  wq_arith \scalar,0x6a,0xae
    ret
\prefix\()_gap:
    wb 0x41
    mov eax,[r12+WQ_GAP]
    call w_signed
    .if !\scalar
        wb 0xfd,0x11
    .endif
    ret
\prefix\()_shr:
    wb 0x41
    mov r8,[r8+WG_RIGHT]
    mov eax,[r8+WG_BITS]
    call w_byte
    wq_arith \scalar,0x76,0xad
    ret
\prefix\()_quotient:
    mov r8,[r12+WQ_ROW]
    call \prefix\()_pack
    call \prefix\()_gap
    wq_arith \scalar,0x6a,0xae
    mov r9,[r12+WQ_OUT]
    cmp r9,[r12+WQ_DIV]
    je 4f
    mov r8,[r9+WG_RIGHT]
    call \get
    wb 0x41
    mov eax,[r12+WQ_SHIFT]
    call w_byte
    wq_arith \scalar,0x74,0xab
    .if \scalar
        cmp byte ptr [r9+WR_CODE],0xb1
        sete al
        add al,0x6a
        call w_byte
    .else
        wb 0xfd
        movzx eax,byte ptr [r9+WR_CODE]
        call w_unsigned
    .endif
4:  ret
.endm
wq_emit wq,wr_get,0
wq_emit wbr,wbr_get,1

wq_store:
    mov r12d,offset wq_plans
1:  cmp r12,[wq_end]
    jae 2f
    mov r8,[r12+WQ_COL]
    cmp [r8+WR_SLOT],eax
    je wq_pack
    add r12,WQ_SIZE
    jmp 1b
2:  wb 0x20
    jmp w_unsigned

wq_rows:
    mov r12d,offset wq_plans
1:  cmp r12,[wq_end]
    jae 3f
    call wq_quotient
    wb 0x21
    mov r8,[r12+WQ_SUM]
    mov eax,[r8+WR_SLOT]
    call w_unsigned
    add r12,WQ_SIZE
    jmp 1b
3:  ret

wq_group:
    mov r8,[r12+WQ_COL]
    call wr_get
    mov r8,[r12+WQ_SUM]
    call wr_get
    wb 0xfd,0xae,1,0x41
    mov eax,[r12+WQ_SHIFT]
    call w_byte
    wb 0xfd,0xad,1
    jmp .Lwr_set

# Extra locals follow the vector slots. A cache is enabled only for
# frames with at least eight rows, at most 128 KiB of temporary values
# and a nonempty vector prefix. The checked frame owns all those bytes.
.equ WC_ROWS,0
.equ WC_STRIDE,1
.equ WC_BASE,2
.equ WC_CURSOR,3
.equ WC_END,4
.macro wc_local op,n
    wb \op
    lea rax,[rbp+4+\n]
    add rax,[wr_count]
    call w_unsigned
.endm

.include "src/wasm_lanes.s"

wr_begin_lanes:
    wb 0xfd,0x0c,0,0,0,0,1,0,0,0,2,0,0,0,3,0,0,0
    w_pixel_local 0x21,4
    ret
wr_next_lanes:
    w_pixel_local 0x20,4
    wb 0x41,4,0xfd,0x11,0xfd,0xae,1
    w_pixel_local 0x21,4
    ret

# Count only complete vectors in the computed prefix against the
# scratch limit. The stride between saved rows is still the full width.
wr_prepare_columns:
    wb 0x20,1,0x41,8,0x4f           # height >= 8
    w_pixel_local 0x20,3
    wb 0x41
    mov eax,32768
    cmp dword ptr [wr_saved],1
    je 1f
    shr eax,1
1:  call w_signed
    wb 0x4d,0x71
    w_pixel_local 0x20,3
    wb 0x45,0x45,0x71,0x04,0x40
    wb 0x20,0,0x41,2,0x74
    wc_local 0x22,WC_STRIDE
    wb 0x20,1,0x41
    mov eax,[wr_saved]
    call w_byte
    wb 0x6b
    wc_local 0x22,WC_ROWS
    wb 0x6c
    wc_local 0x22,WC_BASE
    wc_local 0x22,WC_CURSOR
    w_pixel_local 0x20,3
    wb 0x41,2,0x74,0x6a
    wc_local 0x21,WC_END
    call wp_constants
    call wr_begin_lanes
    wb 0x03,0x40
    mov r13d,2
    call wr_stage
    call wr_transfer
    call wr_next_lanes
    call wr_step
    cmp qword ptr [wp_result],0
    je 2f
    call wp_render
2:  wb 0x0b
    ret

# r13d is 2 during setup (store) and 3 during reuse (load).
wr_transfer:
    cmp qword ptr [wp_result],0
    jne wp_store
    xor ebx,ebx
1:  wc_local 0x20,WC_CURSOR
    test ebx,ebx
    jz 2f
    wc_local 0x20,WC_STRIDE
    wb 0x6a
2:  cmp r13d,2
    jne 3f
    mov eax,[wr_cells+rbx*4]
    call wq_store
    wb 0xfd,0x0b,2,0
    jmp 4f
3:  wb 0xfd,0,2,0,0x21
    mov eax,[wr_cells+rbx*4]
    call w_unsigned
4:  inc ebx
    cmp ebx,[wr_saved]
    jb 1b
    ret

wr_step:
    wc_local 0x20,WC_CURSOR
    wb 0x41,16,0x6a
    wc_local 0x22,WC_CURSOR
    wc_local 0x20,WC_END
    wb 0x49,0x0d,0,0x0b
    ret

wr_cached_row:
    w_pixel_local 0x20,1
    wc_local 0x20,WC_ROWS
    wb 0x49,0x04,0x40
    call wq_rows
    call wr_reuse
    wb 0x05
    ret

wr_reuse:
    wc_local 0x20,WC_BASE
    wc_local 0x21,WC_CURSOR
    cmp qword ptr [wp_result],0
    je 1f
    call wp_batch
    jmp 2f
1:  call wr_remainder
2:  w_pixel_local 0x20,3
    w_pixel_local 0x21,0
    ret

wr_remainder:
    xor r14d,r14d
    wb 0x03,0x40
    call wr_mixed
    call wr_advance
    jmp wr_step

# r14d is the fixed byte displacement for both the load and store.
wr_mixed:
    mov rbx,[wp_top]
    test rbx,rbx
    jnz wp_stack
    mov r13d,3
    call wr_transfer
    mov r13d,5
    call wr_stage
    mov r13d,3
wr_color:
    call wr_stage
    w_pixel_local 0x20,2
    mov r8,[wr_result]
    call wr_get
    wb 0xfd,0x0b,2
    mov eax,r14d
    jmp w_byte

wr_draw:
    xor r14d,r14d
    call wr_color
wr_advance:
    w_pixel_local 0x20,2
    wb 0x41,16,0x6a
    w_pixel_local 0x21,2
    ret

# Set the vector end to zero on a wide uniform. The scalar loop then
# renders the complete frame from the unmodified i64 parameters.
wr_frame:
    cmp dword ptr [wr_count],0
    je 1f
    save
    wb 0x20,0,0x41,0x7c,0x71       # width & -4
    cmp dword ptr [wr_prefix],0
    je 4f
    wb 0x41
    mov eax,[wr_prefix]
    call w_signed
    wb 0x20,0,0x41
    mov eax,[wr_prefix]
    call w_signed
    wb 0x49,0x1b                   # min(width & -4, prefix)
4:
    mov ebx,2
2:  cmp rbx,rbp
    jae 3f
    wb 0x41,0,0x20
    mov eax,ebx
    call w_byte
    wb 0xa7,0xac,0x20
    call w_byte
    wb 0x51,0x1b                    # select(end, 0, signed32(value) == value)
    inc ebx
    jmp 2b
3:  w_pixel_local 0x21,3
    call wr_begin_rows
    xor r13d,r13d
    call wr_stage
    cmp dword ptr [wr_saved],0
    je 4f
    call wr_prepare_columns
4:  done
1:  ret

# The whole original frame passed the widened capacity check. Preserve
# its byte length below the block, then limit the height only for a
# nonempty guarded vector prefix. Cache setup sees the shorter height.
wr_begin_rows:
    cmp dword ptr [wr_lines],0
    je 1f
    wb 0x20,0,0x20,1,0x6c,0x41,2,0x74,0x02,0x40
    wb 0x20,1,0x41
    mov eax,[wr_lines]
    call w_signed
    wb 0x4b,0x04,0x40              # height > steady + 1
    wb 0x41
    mov eax,[wr_lines]
    call w_signed
    wb 0x20,1
    w_pixel_local 0x20,3
    wb 0x1b,0x21,1,0x0b
1:  ret

# Both paths leave destination at the first unwritten row. The final
# computed row (including any scalar tail) begins one stride earlier.
# Copy min(available, remaining) from this fixed source each time.
# The initialized span doubles until the final copy, in at most 29 steps.
wr_finish_rows:
    cmp dword ptr [wr_lines],0
    je 1f
    wb 0x0b,0x21,1                 # end block, reuse height for end
    w_pixel_local 0x20,2
    wb 0x20,1,0x49,0x04,0x40
    w_pixel_local 0x20,2
    wb 0x20,0,0x41,2,0x74,0x6b
    w_pixel_local 0x21,0           # x = source
    wb 0x03,0x40
    w_pixel_local 0x20,2
    w_pixel_local 0x20,0
    w_pixel_local 0x20,2
    w_pixel_local 0x20,0
    wb 0x6b
    w_pixel_local 0x22,1           # y = available
    wb 0x20,1
    w_pixel_local 0x20,2
    wb 0x6b,0x22,0                 # width = remaining
    w_pixel_local 0x20,1
    wb 0x20,0,0x49,0x1b,0x22,0    # width = smaller count
    wb 0xfc,10,0,0                 # memory.copy
    w_pixel_local 0x20,2
    wb 0x20,0,0x6a
    w_pixel_local 0x22,2
    wb 0x20,1,0x47,0x0d,0,0x0b,0x0b
1:  ret

# The last lane is already in the steady part of the row. Use x as
# the exclusive end byte address. Both loops advance by the exact
# number of bytes stored, including for one to three trailing words.
wr_repeat:
    wb 0x20,0,0x41
    mov eax,[wr_prefix]
    inc eax
    call w_signed
    wb 0x4f,0x04,0x40              # width >= prefix+1
    mov r8,[wr_result]
    call wr_get
    wb 0xfd,0x1b,3,0xfd,0x11
    w_pixel_local 0x21,4
    w_pixel_local 0x20,2
    wb 0x20,0
    w_pixel_local 0x20,3
    wb 0x6b,0x41,2,0x74,0x6a
    w_pixel_local 0x21,0
    # The checked memory limit leaves room for the lookahead.
    w_pixel_local 0x20,2
    wb 0x41,32,0x6a
    w_pixel_local 0x20,0
    wb 0x4d,0x04,0x40,0x03,0x40   # cursor + 32 <= end
    .irp off,0,16
        w_pixel_local 0x20,2
        w_pixel_local 0x20,4
        wb 0xfd,0x0b,2,\off
    .endr
    w_pixel_local 0x20,2
    wb 0x41,32,0x6a
    w_pixel_local 0x22,2
    wb 0x41,32,0x6a
    w_pixel_local 0x20,0
    wb 0x4d,0x0d,0,0x0b,0x0b
    # At most seven words remain. Lane zero holds the broadcast color.
    w_pixel_local 0x20,2
    w_pixel_local 0x20,0
    wb 0x49,0x04,0x40,0x03,0x40
    w_pixel_local 0x20,2
    w_pixel_local 0x20,4
    wb 0xfd,0x5a,2,0,0            # v128.store32_lane 0
    w_pixel_local 0x20,2
    wb 0x41,4,0x6a
    w_pixel_local 0x22,2
    w_pixel_local 0x20,0
    wb 0x47,0x0d,0,0x0b,0x0b
    wb 0x20,0
    w_pixel_local 0x21,0
    wb 0x0b
    ret

wr_row:
    cmp dword ptr [wr_count],0
    je 1f
    save
    w_pixel_local 0x20,3
    wb 0x04,0x40
    mov r13d,1
    call wr_stage
    cmp dword ptr [wr_saved],0
    je 4f
    cmp qword ptr [wp_result],0
    jne 4f
    call wr_cached_row
4:  cmp dword ptr [wg_nodes+WG_USES],0
    je 2f
    call wr_begin_lanes
2:  wb 0x03,0x40
    mov r13d,4                   # direct loop includes both column and mixed work
    call wr_draw
    cmp dword ptr [wg_nodes+WG_USES],0
    je 3f
    call wr_next_lanes
3:  w_pixel_local 0x20,0
    wb 0x41,4,0x6a
    w_pixel_local 0x22,0
    w_pixel_local 0x20,3
    wb 0x49,0x0d,0,0x0b
    cmp dword ptr [wr_saved],0
    je 4f
    cmp qword ptr [wp_result],0
    jne 4f
    wb 0x0b
4:  cmp dword ptr [wr_prefix],0
    je 5f
    call wr_repeat
5:  wb 0x0b
    call wr_suffix
    done
wr_suffix:
    w_pixel_local 0x20,0
    wb 0x20,0,0x49,0x04,0x40      # scalar suffix, possibly the whole row
1:  ret

wr_get:
    wb 0x20
    mov eax,[r8+WR_SLOT]
    jmp w_unsigned

# Each stage visits at most WR_LIMIT nodes. Dependencies live in an
# earlier stage or precede the use in this one, including shared values.
wr_stage:
    mov ebx,offset wg_nodes
wr_stage_nodes:
.Lwr_next:
    cmp [rbx+WR_STAGE],r13b
    je 1f
    cmp r13d,4
    jne .Lwr_advance
    cmp byte ptr [rbx+WR_STAGE],2
    jb .Lwr_advance
1:  cmp dword ptr [rbx+WG_USES],0
    je .Lwr_advance
    movzx eax,byte ptr [rbx+WG_OP]
    test al,al
    je .Lwr_input
    cmp al,0x42
    je .Lwr_literal
    cmp r13d,3
    je .Lwr_lookup
    cmp r13d,5
    jne .Lwr_normal
.Lwr_lookup:
    cmp rbx,[wp_result]
    je wp_group
    mov r12d,offset wq_plans
3:  cmp r12,[wq_end]
    jae .Lwr_normal
    cmp [r12+WQ_OUT],rbx
    je wq_group
    add r12,WQ_SIZE
    jmp 3b
.Lwr_normal:
    cmp r13d,1
    jne 3f
    call wr_row_min
    jnc 2f
    call wr_get
    jmp .Lwr_set
3:
    # A completed vector never passes prefix-1. Drop min(x,b) here
    # only if b is at least that large throughout the prefix. Keep
    # the result slot so cache transfers and aliases still work.
    mov eax,[wr_prefix]
    test eax,eax
    jz 2f
    call wr_column_min
    jnc 2f
    dec eax
    cmp rax,[r9+WR_MIN]
    jg 2f
    call wr_get
    jmp .Lwr_set
2:  mov r8,[rbx+WG_LEFT]
    call wr_get
    mov al,[rbx+WG_OP]
    cmp al,0xad
    je .Lwr_one
    cmp al,0x50
    je .Lwr_eqz
    mov r8,[rbx+WG_RIGHT]
    cmp al,0x87
    jae .Lwr_count
    call wr_get
    cmp byte ptr [rbx+WR_BIAS],0
    je 1f
    wb 0x41
    movzx eax,byte ptr [rbx+WR_BIAS]
    call w_byte
    wb 0xfd,0xab,1                # i32x4.shl
1:  mov r8,[rbx+WG_TEST]
    test r8,r8
    jz .Lwr_emit
    call wr_get
    jmp .Lwr_emit
.Lwr_count:
    wb 0x41
    mov eax,[r8+WG_BITS]
    call w_byte
.Lwr_emit:
    wb 0xfd
    movzx eax,byte ptr [rbx+WR_CODE]
    call w_unsigned
    jmp .Lwr_set
.Lwr_input:
    mov eax,[rbx+WG_LOCAL]
    cmp eax,2
    jb .Lwr_coordinate
    wb 0x20
    call w_byte
    wb 0xa7,0xfd,0x11
    jmp .Lwr_set
.Lwr_coordinate:
    test eax,eax
    jz .Lwr_advance              # x is maintained by wr_row
    w_pixel_local 0x20,1
    wb 0xfd,0x11
    jmp .Lwr_set
.Lwr_literal:
    wb 0x41
    movsxd rax,dword ptr [rbx+WG_BITS]
    call w_signed
    wb 0xfd,0x11
    jmp .Lwr_set
.Lwr_one:
    wb 0x41,1,0xfd,0x11,0xfd,0x4e  # all-ones mask to integer one
    jmp .Lwr_set
.Lwr_eqz:
    wb 0x41,0,0xfd,0x11,0xfd,0x37
.Lwr_set:
    wb 0x21
    mov eax,[rbx+WR_SLOT]
    call w_unsigned
.Lwr_advance:
    add rbx,WG_SIZE
    cmp rbx,[wr_stop]
    jb .Lwr_next
    ret

# Pure named batches. The public index in r15 may name a checked i32
# adapter. Decode its original i64 function, keeping r15 for the tail.
.bss
.balign 8
wn_used: .quad 0
wn_slots: .quad 0
wn_result: .quad 0
wn_byte: .byte 0
wn_lanes: .byte 0
.text
wn_try:
    cmp qword ptr [w_state],0
    jne .Lwn_no
    cmp qword ptr [w_simd],0
    je .Lwn_no
    test rbp,rbp
    jz .Lwn_no
    # Leave room for all remaining scalar maps and this bounded rewrite.
    mov rax,[w_rows]
    sub rax,rbx
    shl rax,10
    lea rax,[rdi+rax+32768]
    cmp rax,[w_bound]
    ja .Lwn_no
    cmp r12d,8
    je .Lwn_pair
    cmp r12d,1
    sete byte ptr [wn_byte]
    call wn_plan
    jnc .Lwn_no
    call wn_map
    jmp .Lwn_yes
.Lwn_pair:
    mov rax,r15
    shl rax,4
    mov rdx,[w_meta+rax+16]
    sub rdx,[w_meta+rax]
    cmp rdx,WG_LIMIT
    ja .Lwn_no
    # Try the same lane decoder as main without committing its output.
    push rdi
    call w_vector_body
    pop rdi
    jnc .Lwn_no
    mov r13d,1
    call w_map
    xor r13d,r13d
.Lwn_yes:
    mov qword ptr [wn_used],1
    stc
    ret
.Lwn_no:
    clc
    ret

# Use the pixel planner's signed range checks and min/max recognizer.
# All arguments have the public element range, including the first two.
# The public adapter checks its result, so prove it fits before replacing
# any calls. Unknown bounds on intermediate low bits are handled as in
# the renderer. Comparisons and right shifts require exact operands.
wn_plan:
    save
    push rdi
    mov rax,[r8+F_CODE]
    shl rax,4
    lea rbp,[w_meta+rax]
    mov r12,[rbp]
    mov r13,[rbp+16]
    dec r13
    call wg_parse
    jnc .Lwn_skip
    cmp r14,offset wg_nodes+WR_LIMIT*WG_SIZE
    ja .Lwn_skip
    mov [wn_result],rdx
    mov [wr_stop],r14
    mov dword ptr [wr_prefix],0
    mov ebx,offset wg_nodes
    mov r15d,3
.Lwn_node:
    mov [rbx+WR_SLOT],r15d
    cmp byte ptr [rbx+WG_OP],0
    jne .Lwn_expr
    mov dword ptr [rbx+WR_STAGE],0
    cmp byte ptr [wn_byte],0
    je .Lwn_signed
.Lwn_unsigned:
    mov qword ptr [rbx+WR_MIN],0
    mov qword ptr [rbx+WR_MAX],255
    jmp .Lwn_next
.Lwn_expr:
    call wr_node
    jnc .Lwn_skip
    # AND, OR and XOR of two sign-extended words preserve sign extension.
    cmp byte ptr [rbx+WG_OP],0x83
    jb .Lwn_next
    cmp byte ptr [rbx+WG_OP],0x85
    ja .Lwn_next
    mov r8,[rbx+WG_LEFT]
    mov r9,[rbx+WG_RIGHT]
    call wr_pair32
    jnc .Lwn_next
    cmp byte ptr [wn_byte],0
    je 1f
    cmp qword ptr [rbx+WR_MIN],0
    jge 1f                       # preserve a tighter mask
    .irp arg,r8,r9
        cmp qword ptr [\arg+WR_MIN],0
        jl 1f
        cmp qword ptr [\arg+WR_MAX],255
        jg 1f
    .endr
    jmp .Lwn_unsigned
1:  cmp qword ptr [rbx+WR_MIN],-2147483648
    jge .Lwn_next                 # keep a tighter nonnegative mask
.Lwn_signed:
    mov qword ptr [rbx+WR_MIN],-2147483648
    mov qword ptr [rbx+WR_MAX],2147483647
.Lwn_next:
    inc r15d
    add rbx,WG_SIZE
    cmp rbx,r14
    jb .Lwn_node
    sub r15d,3
    mov [wn_slots],r15
    mov r8,[wn_result]
    cmp byte ptr [wn_byte],0
    je 1f
    cmp qword ptr [r8+WR_MIN],0
    jl .Lwn_skip
    cmp qword ptr [r8+WR_MAX],255
    jg .Lwn_skip
1:  mov r9,r8
    call wr_pair32
    jmp .Lwn_done
.Lwn_skip:
    clc
.Lwn_done:
    pop rdi
    done

# Check the whole buffer, then consume four words or sixteen bytes per field.
# Local 0 counts remaining rows. Locals 1 and 2 are byte cursors.
wn_map:
    mov byte ptr [wn_lanes],4
    cmp r12d,1
    jne .Lwn_words
    call wu_plan
    jnc .Lwn_words
    mov byte ptr [wn_lanes],16
    jmp .Lwn_open
.Lwn_words:
    call wd_plan
.Lwn_open:
    w_open
    wb 2,2,0x7f
    mov rax,[wn_slots]
    cmp byte ptr [wn_lanes],16
    jne 1f
    cmp ebp,3
    jne 1f
    # Local 6 holds a partial column until the group is assembled.
    # Keep the two invariant masks beyond all expression locals.
    mov ecx,4
    cmp rax,rcx
    cmovb rax,rcx
    mov [wn_slots],rax
    add eax,2
1:  call w_unsigned
    wb 0x7b
    call w_map_region
    cmp byte ptr [wn_lanes],16
    jne 1f
    cmp ebp,3
    jne 2f
    call wu_masks
2:
    wb 0x02,0x40,0x03,0x40
    wb 0x20,0,0x41,16,0x49,0x0d,1
    call wu_group
    jmp .Lwn_advance
1:  cmp byte ptr [wd_ready],2
    jne 2f
    mov byte ptr [wn_lanes],16
    call wd_bytes
    jmp .Lwn_advance
2:  call wd_prepare
    wb 0x02,0x40,0x03,0x40
    wb 0x20,0,0x41,4,0x49,0x0d,1
    cmp byte ptr [wd_ready],0
    je .Lwn_regular
    call wd_group
    jmp .Lwn_store
.Lwn_regular:
    call wn_load
    # All expressions belong to stage zero. Inputs already occupy
    # the first arity slots. No pixel coordinates or cache are used.
    imul ebx,ebp,WG_SIZE
    add ebx,offset wg_nodes
    cmp rbx,[wr_stop]
    jae 1f
    call wr_stage_nodes
1:  wb 0x20,2
    mov r8,[wn_result]
    call wr_get
.Lwn_store:
    cmp r12d,1
    jne 1f
    # Every output is already proved to fit a byte. Gather the low
    # bytes in the first word and store just those four bytes.
    wb 0x22,3,0x20,3,0xfd,13,0,4,8,12,0,0,0,0,0,0,0,0,0,0,0,0
    wb 0xfd,0x5a,0,0,0
    jmp .Lwn_advance
1:  wb 0xfd,0x0b,2,0
.Lwn_advance:
    movzx r8d,byte ptr [wn_lanes]
    imul r8,r12
    wb 0x20,1,0x41
    mov rax,rbp
    imul rax,r8
    call w_signed
    wb 0x6a,0x21,1
    wb 0x20,2,0x41
    mov eax,r8d
    call w_byte
    wb 0x6a,0x21,2
    wb 0x20,0,0x41
    mov al,[wn_lanes]
    call w_byte
    wb 0x6b,0x21,0
    wb 0x0c,0,0x0b,0x0b
    wb 0x20,0,0x45,0x04,0x40,0x0f,0x0b
    jmp .Lmap_tail

# A sum of three weighted clamped bytes and an optional bias.
# wn_plan has already proved that each comparison and the final
# conversion are exact. Match the decoded tree before writing bytes.
.bss
.balign 8
wd_weights: .skip 8             # signed halfwords for a, b, c and 1
wd_shift: .byte 0
wd_count: .byte 0
wd_ready: .byte 0
.text
wd_plan:
    mov byte ptr [wd_ready],0
    cmp rbp,3
    jne .Lwd_skip
    mov qword ptr [wd_weights],0
    mov byte ptr [wd_shift],0
    mov rdx,[wn_result]
    mov al,[rdx+WG_OP]
    cmp al,0x87
    je 1f
    cmp al,0x88
    jne 2f
1:  mov al,[rdx+WR_CODE]          # shift kind chosen from the proved range
    mov [wd_shift],al
    mov rax,[rdx+WG_RIGHT]
    mov rax,[rax+WG_BITS]
    cmp rax,31
    ja .Lwd_skip
    mov [wd_count],al
    mov rdx,[rdx+WG_LEFT]
2:  call wd_sum
    jnc .Lwd_skip
    mov byte ptr [wd_ready],1
    cmp r12d,1
    jne .Lwd_skip
    cmp byte ptr [wd_shift],0
    je .Lwd_skip
    cmp byte ptr [wd_count],8
    ja .Lwd_skip
    # For nonnegative weights and bias, bounding the maximum also
    # bounds each partial sum. wn_plan checked the shifted byte result.
    mov rax,[wd_weights]
    movabs rcx,0x8000800080008000
    test rax,rcx
    jnz .Lwd_skip
    movzx eax,word ptr [wd_weights]
    movzx ecx,word ptr [wd_weights+2]
    add eax,ecx
    movzx ecx,word ptr [wd_weights+4]
    add eax,ecx
    imul eax,eax,255
    movzx ecx,word ptr [wd_weights+6]
    add eax,ecx
    cmp eax,65535
    ja .Lwd_skip
    mov byte ptr [wd_ready],2
    # Locals 3 through 13, including the masks for the last load.
    cmp qword ptr [wn_slots],11
    jae .Lwd_skip
    mov qword ptr [wn_slots],11
    ret

wd_prepare:
    cmp byte ptr [wd_ready],0
    je .Lwd_skip
    # The original expression needs at least four vector locals.
    # Seed, weight pairs and the packed inputs reuse its slots.
    cmp r12d,1
    jne 1f
    wb 0x41,1,0xfd,0x11,0x21,4  # final word survives the 12-byte load
    jmp 2f
1:  wb 0x42,1,0xfd,0x12,0x21,4  # i64x2.splat 1 gives i32 lanes 1,0,1,0
2:
    .irp slot,5,6
        wb 0x41
        movsxd rax,dword ptr [wd_weights+4*(\slot-5)]
        call w_signed
        wb 0xfd,0x11,0x21,\slot
    .endr
.Lwd_skip:
    ret

# At most three adds separating four terms. Reuse the decoder stack
# as a seven-node queue. Bits 0..2 track columns, bit 3 the bias.
wd_sum:
    mov [wg_stack],rdx
    xor esi,esi
    mov ecx,1
    xor r11d,r11d
.Lwd_next:
    mov rdx,[wg_stack+rsi*8]
    inc esi
    cmp byte ptr [rdx+WG_OP],0x7c
    jne 1f
    cmp ecx,5
    ja wr_reject
    mov rax,[rdx+WG_LEFT]
    mov [wg_stack+rcx*8],rax
    mov rax,[rdx+WG_RIGHT]
    mov [wg_stack+rcx*8+8],rax
    add ecx,2
    jmp .Lwd_more
1:  cmp byte ptr [rdx+WG_OP],0x42
    jne 2f
    mov r9,[rdx+WG_BITS]
    mov eax,3
    jmp .Lwd_record
2:  call wd_term
    jnc wr_reject
.Lwd_record:
    movsx r8,r9w
    cmp r8,r9
    jne wr_reject
    bts r11d,eax
    jc wr_reject
    mov [wd_weights+rax*2],r9w
.Lwd_more:
    cmp esi,ecx
    jb .Lwd_next
    and r11d,7
    cmp r11d,7
    jne wr_reject
    stc
    ret

# Return the column in eax and its coefficient in r9. Multiplication
# by two can already be an add of the same input to itself.
wd_term:
    mov r9d,1
    cmp byte ptr [rdx+WG_OP],0x7e
    jne .Lwd_clamp
    mov al,[rdx+WR_CODE]
    mov r8,[rdx+WG_RIGHT]
    mov rdx,[rdx+WG_LEFT]
    mov r9d,2
    cmp rdx,r8
    je .Lwd_double
    cmp byte ptr [r8+WG_OP],0x42
    jne wr_reject
    mov r9,[r8+WG_BITS]
    jmp .Lwd_clamp
.Lwd_double:
    # Repeated inputs can also mean squaring. Only the rewritten
    # multiply whose parent emits an add denotes a double.
    cmp al,0xae
    jne wr_reject
.Lwd_clamp:
    cmp byte ptr [wn_byte],0
    je 1f
    # Byte inputs and redundant clamps forwarded to an input slot.
    mov eax,[rdx+WR_SLOT]
    sub eax,3
    cmp eax,3
    jb .Lwd_column
1:  # min(255,max(0,x)) and max(0,min(255,x)), either operand order.
    xor r10d,r10d
    .rept 2
        cmp byte ptr [rdx+WG_OP],0x1b
        jne wr_reject
        mov al,[rdx+WR_CODE]
        mov r8,[rdx+WG_RIGHT]
        mov rdx,[rdx+WG_LEFT]
        cmp byte ptr [r8+WG_OP],0x42
        je 1f
        xchg r8,rdx
        cmp byte ptr [r8+WG_OP],0x42
        jne wr_reject
1:      cmp al,0xb6
        jne 2f
        cmp qword ptr [r8+WG_BITS],255
        jne wr_reject
        or r10d,1
        jmp 3f
2:      cmp al,0xb8
        jne wr_reject
        cmp qword ptr [r8+WG_BITS],0
        jne wr_reject
        or r10d,2
3:
    .endr
    cmp r10d,3
    jne wr_reject
    cmp byte ptr [rdx+WG_OP],0
    jne wr_reject
    mov eax,[rdx+WG_LOCAL]
.Lwd_column:
    cmp eax,3
    ret

# Sixteen triples occupy 48 bytes. Load at 0, 12, 24 and 32.
# The last pair of masks selects bytes 4..15 instead of reading past
# the group. Swizzle indices of 128 zero the high byte of each word.
wd_bytes:
    wb 0xfd,12,0,128,1,128,3,128,4,128,6,128,7,128,9,128,10,128,0x21,7
    wb 0xfd,12,2,128,128,128,5,128,128,128,8,128,128,128,11,128,128,128,0x21,8
    wb 0x41
    movzx eax,word ptr [wd_weights+6]
    call w_signed
    wb 0xfd,0x10,0x21,9
    wb 0x41
    mov eax,dword ptr [wd_weights]
    call w_signed
    wb 0xfd,0x11,0x21,10
    wb 0x41
    movzx eax,word ptr [wd_weights+4]
    call w_signed
    wb 0xfd,0x11,0x21,11
    wb 0xfd,12,4,128,5,128,7,128,8,128,10,128,11,128,13,128,14,128,0x21,12
    wb 0xfd,12,6,128,128,128,9,128,128,128,12,128,128,128,15,128,128,128,0x21,13
    wb 0x02,0x40,0x03,0x40
    wb 0x20,0,0x41,16,0x49,0x0d,1
    wb 0x20,2
    .irp off,0,12,24,32
        wb 0x20,1,0xfd,0,0,\off,0x22,6
        .if \off == 32
            wb 0x20,12
        .else
            wb 0x20,7
        .endif
        wb 0xfd,14,0x20,10,0xfd,0xba,1  # dot (a,b)
        wb 0x20,6
        .if \off == 32
            wb 0x20,13
        .else
            wb 0x20,8
        .endif
        wb 0xfd,14,0x20,11,0xfd,0xba,1  # dot (c,0)
        wb 0xfd,0xae,1
        .if (\off == 12) || (\off == 32)
            # Narrow eight sums, add the bias and shift in halfwords.
            wb 0xfd,0x86,1,0x20,9,0xfd,0x8e,1,0x41
            mov al,[wd_count]
            call w_byte
            wb 0xfd,0x8d,1
        .endif
    .endr
    wb 0xfd,0x66,0xfd,0x0b,0,0
    ret

# Three loads exactly cover four triples. First saturate to signed
# halfwords, then to unsigned bytes. Bytes 12 and 13 hold 1 and 0.
wd_group:
    cmp r12d,1
    jne 1f
    # The region check covers twelve bytes, even for the final group.
    wb 0x20,1,0x20,1,0x20,4,0xfd,0x57,0,0,0,0xfd,0x56,0,8,2,0x21,3
    jmp 2f
1:  wb 0x20,1,0xfd,0,2,0,0x20,1,0xfd,0,2,16,0xfd,0x85,1
    wb 0x20,1,0xfd,0,2,32,0x20,4,0xfd,0x85,1,0xfd,0x66,0x21,3
2:  wb 0x20,2
    wb 0x20,3,0x20,3,0xfd,0x0d,0,13,1,13,3,13,4,13,6,13,7,13,9,13,10,13
    wb 0x20,5,0xfd,0xba,1        # dot (a,b)
    wb 0x20,3,0x20,3,0xfd,0x0d,2,13,12,13,5,13,12,13,8,13,12,13,11,13,12,13
    wb 0x20,6,0xfd,0xba,1        # dot (c,1)
    wb 0xfd,0xae,1
    cmp byte ptr [wd_shift],0
    je 1f
    wb 0x41
    mov al,[wd_count]
    call w_byte
    wb 0xfd
    movzx eax,byte ptr [wd_shift]
    call w_unsigned
1:  ret

# A byte map may use all sixteen lanes when every live instruction
# operates on bytes. Ignore comparisons eliminated by wr_select.
# Signed word extrema then agree with unsigned byte extrema.
wu_plan:
    cmp ebp,3
    ja wr_reject
    mov edx,offset wg_nodes
1:  cmp dword ptr [rdx+WG_USES],0
    je 2f
    cmp qword ptr [rdx+WR_MIN],0
    jl wr_reject
    cmp qword ptr [rdx+WR_MAX],255
    jg wr_reject
    mov al,[rdx+WG_OP]
    test al,al
    je 2f
    cmp al,0x42
    je 2f
    cmp al,0x50                   # eqz
    je 2f
    cmp al,0xad                   # normalize a mask to a number
    je 2f
    mov al,[rdx+WR_CODE]
    .irp code,0xb6,0xb8,0x4e,0x50,0x51,0x37,0x38,0x39,0x3b,0x3d,0x3f
        cmp al,\code
        je 2f
    .endr
    jmp wr_reject
2:  add edx,WG_SIZE
    cmp rdx,[wr_stop]
    jb 1b
    stc
    ret

# Each load starts one field later than the previous load (16 mod 3).
# Permuting byte i to read (3*i) mod 16 groups the fields in runs of
# six, five and five. Keep the order and the final run mask in locals.
wu_masks:
    wb 0xfd,12,0,0,0,0,0,0,0,0,0,0,0,255,255,255,255,255,0x21
    mov rax,[wn_slots]
    add eax,3
    call w_unsigned
    wb 0xfd,12,0,3,6,9,12,15,2,5,8,11,14,1,4,7,10,13,0x21
    mov rax,[wn_slots]
    add eax,4
    jmp w_unsigned

# Complete groups use exactly arity loads. Keep the deinterleaved
# columns on the operand stack until all source locals have been read.
wu_load:
    wb 0x20,1,0xfd,0,0,0,0x21,3
    cmp ebp,1
    je .Lwu_loaded
    wb 0x20,1,0xfd,0,0,16,0x21,4
    cmp ebp,2
    jne .Lwu_three
    wb 0x20,3,0x20,4,0xfd,13,0,2,4,6,8,10,12,14,16,18,20,22,24,26,28,30
    wb 0x20,3,0x20,4,0xfd,13,1,3,5,7,9,11,13,15,17,19,21,23,25,27,29,31
    jmp .Lwu_pair
.Lwu_three:
    wb 0x20,1,0xfd,0,0,32,0x21,5
    .irp slot,3,4,5
        wb 0x20,\slot,0x20
        mov rax,[wn_slots]
        add eax,4
        call w_unsigned
        wb 0xfd,14,0x21,\slot
    .endr
    # X = a0..5 c0..4 b0..4, Y = b5..10 a6..10 c5..9,
    # Z = c10..15 b11..15 a11..15. Split at six on a word boundary.
    wb 0x20,3,0x20,4,0xfd,13,0,1,2,3,4,5,22,23,24,25,26,27,28,29,30,31
    wb 0x21,6,0x20,5,0x20,6,0x20
    mov rax,[wn_slots]
    add eax,3
    call w_unsigned
    wb 0xfd,0x52                 # a = X prefix, Y middle, Z suffix
    wb 0x20,3,0x20,4,0x20,5,0xfd,13,0,1,2,3,4,5,22,23,24,25,26,27,28,29,30,31
    wb 0xfd,13,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26
    wb 0x20,4,0x20,3,0x20
    mov rax,[wn_slots]
    add eax,3
    call w_unsigned
    wb 0xfd,0x52,0x20,5,0xfd,13,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21
    wb 0x21,5
.Lwu_pair:
    wb 0x21,4,0x21,3
.Lwu_loaded:
    ret

wu_group:
    call wu_load
    imul ebx,ebp,WG_SIZE
    add ebx,offset wg_nodes
.Lwu_node:
    cmp rbx,[wr_stop]
    jae .Lwu_output
    cmp dword ptr [rbx+WG_USES],0
    je .Lwu_next
    cmp byte ptr [rbx+WG_OP],0x42
    jne 1f
    wb 0x41
    mov rax,[rbx+WG_BITS]
    call w_signed
    wb 0xfd,0x0f                  # i8x16.splat
    jmp .Lwu_save
1:  mov r8,[rbx+WG_LEFT]
    call wr_get
    cmp byte ptr [rbx+WG_OP],0x50
    je .Lwu_zero
    cmp byte ptr [rbx+WG_OP],0xad
    je .Lwu_one
    mov r8,[rbx+WG_RIGHT]
    call wr_get
    wb 0xfd
    mov al,[rbx+WR_CODE]
    cmp al,0x3f
    jbe .Lwu_compare
    cmp al,0xb6
    jb .Lwu_op                   # bitwise operation
    sub al,0x3f                  # i32x4.min_s/max_s to i8x16.min_u/max_u
    jmp .Lwu_op
.Lwu_compare:
    # Only unsigned comparisons preserve ordering above 127. Equality
    # and inequality have one encoding each, independent of signedness.
    cmp al,0x39
    sbb al,0x13
.Lwu_op:
    call w_byte
    jmp .Lwu_save
.Lwu_zero:
    wb 0x41,0,0xfd,0x0f,0xfd,0x23
    jmp .Lwu_save
.Lwu_one:
    wb 0x41,1,0xfd,0x0f,0xfd,0x4e
.Lwu_save:
    wb 0x21
    mov eax,[rbx+WR_SLOT]
    call w_unsigned
.Lwu_next:
    add ebx,WG_SIZE
    jmp .Lwu_node
.Lwu_output:
    wb 0x20,2
    mov r8,[wn_result]
    call wr_get
    wb 0xfd,0x0b,0,0
    ret

# For general expressions retain the i32x4 planner. Four unsigned
# lane loads per live field cannot reach beyond the last input byte.
wu_words:
    mov ebx,offset wg_nodes
1:  cmp dword ptr [rbx+WG_USES],0
    je 2f
    mov r8d,[rbx+WG_LOCAL]
    .irp lane,0,1,2,3
        wb 0x20,1,0x2d,0
        imul eax,ebp,\lane
        add eax,r8d
        call w_unsigned
        .if \lane==0
            wb 0xfd,0x11
        .else
            wb 0xfd,0x1c,\lane
        .endif
    .endr
    wb 0x21
    mov eax,[rbx+WR_SLOT]
    call w_unsigned
2:  add ebx,WG_SIZE
    imul eax,ebp,WG_SIZE
    add eax,offset wg_nodes
    cmp ebx,eax
    jb 1b
    ret

wn_load:
    cmp r12d,1
    je wu_words
    cmp ebp,1
    jne 1f
    wb 0x20,1,0xfd,0,2,0,0x21,3
    ret
1:  cmp ebp,2
    jne .Lwn_gather
    wb 0x20,1,0xfd,0,2,0,0x21,3
    wb 0x20,1,0xfd,0,2,16,0x21,4
    wb 0x20,3,0x20,4,0xfd,0x0d
    wb 0,1,2,3,8,9,10,11,16,17,18,19,24,25,26,27
    wb 0x20,3,0x20,4,0xfd,0x0d
    wb 4,5,6,7,12,13,14,15,20,21,22,23,28,29,30,31
    wb 0x21,4,0x21,3
    ret
.Lwn_gather:
    xor ebx,ebx
1:  cmp dword ptr [wg_nodes+rbx+WG_USES],0
    je 2f
    mov r8d,[wg_nodes+rbx+WG_LOCAL]
    cmp ebp,3
    jne .Lwn_lanes
    # In triples, each column is exactly three words apart. Two loads
    # start on this column in rows 0 and 2. Their last words are the
    # same column in rows 1 and 3. Even the final load ends by byte 48.
    .irp base,0,24
        wb 0x20,1,0xfd,0,2
        lea eax,[r8*4+\base]
        call w_byte
    .endr
    wb 0xfd,0x0d,0,1,2,3,12,13,14,15,16,17,18,19,28,29,30,31
    jmp .Lwn_bind
.Lwn_lanes:
    wb 0x20,1,0x20,1,0x20,1,0x20,1
    wb 0xfd,0x5c,2                 # v128.load32_zero
    lea rax,[r8*4]
    call w_unsigned
    .irp lane,1,2,3
        wb 0xfd,0x56,2             # v128.load32_lane
        imul eax,ebp,\lane
        add eax,r8d
        shl eax,2
        call w_unsigned
        wb \lane
    .endr
.Lwn_bind:
    wb 0x21
    lea eax,[r8+3]
    call w_byte
2:  add ebx,WG_SIZE
    imul eax,ebp,WG_SIZE
    cmp ebx,eax
    jb 1b
    ret

# A signed three-input median is either
#   max(min(a,b),min(max(a,b),c))
# or its min/max dual, with operands in either order. Match the
# decoded expression, including the exact values tested by each select.
# No name, argument order or compiler scratch slot is significant.
wm_plan:
    cmp rbp,3
    jne wm_no
    save
    push rdi
    mov rax,r15
    shl rax,4
    lea rbp,[w_meta+rax]
    cmp dword ptr [rbp+12],1       # need one scratch vector for a < b
    jb .Lwm_skip
    mov r12,[rbp]
    mov r13,[rbp+16]
    dec r13
    call wg_parse
    jnc .Lwm_skip
    cmp r14,offset wg_nodes+11*WG_SIZE  # three arguments and four compare/select pairs
    jne .Lwm_skip
    call wm_extreme
    jnc .Lwm_skip
    mov r12b,al
    mov r13,r9
    mov rdx,r8
    call wm_branch
    jnc .Lwm_skip
    mov r14d,eax
    mov rdx,r13
    call wm_branch
    jnc .Lwm_skip
    xor eax,r14d                   # same pair, exactly one nested branch
    cmp eax,8
    jne .Lwm_skip
    stc
    jmp .Lwm_done
.Lwm_skip:
    clc
.Lwm_done:
    pop rdi
    done

# An opposite extremum of two arguments returns their bit mask.
# If it instead combines the third argument with a nested extremum
# of the same kind as the root, also set bit 3.
wm_branch:
    call wm_extreme
    jnc wm_no
    cmp al,r12b
    je wm_no
    cmp byte ptr [r8+WG_OP],0
    je 1f
    xchg r8,r9
    cmp byte ptr [r8+WG_OP],0
    jne wm_no
1:  cmp byte ptr [r9+WG_OP],0
    je wm_mask
    mov r10d,[r8+WG_LOCAL]
    mov rdx,r9
    call wm_extreme
    jnc wm_no
    cmp al,r12b
    jne wm_no
    call wm_mask
    jnc wm_no
    bt eax,r10d
    jc wm_no
    or eax,8
    stc
    ret
wm_mask:
    cmp byte ptr [r8+WG_OP],0
    jne wm_no
    cmp byte ptr [r9+WG_OP],0
    jne wm_no
    xor eax,eax
    mov ecx,[r8+WG_LOCAL]
    bts eax,ecx
    mov ecx,[r9+WG_LOCAL]
    bts eax,ecx
    jc wm_no
    stc
    ret

# Only a signed comparison of the select arms in that order qualifies.
# Strict and inclusive tests yield identical results on equal words.
wm_extreme:
    cmp byte ptr [rdx+WG_OP],0x1b
    jne wm_no
    mov r8,[rdx+WG_LEFT]
    mov r9,[rdx+WG_RIGHT]
    mov rcx,[rdx+WG_TEST]
    cmp [rcx+WG_LEFT],r8
    jne wm_no
    cmp [rcx+WG_RIGHT],r9
    jne wm_no
    mov al,[rcx+WG_OP]
    cmp al,0x57
    jb 1f
    sub al,4
1:  cmp al,0x53
    je 2f
    cmp al,0x55
    jne wm_no
2:  stc
    ret
wm_no:
    clc
    ret

# Read [a0,b0] [c0,a1] [b1,c1] before compacting the two results.
# Each comparison yields an all-ones or all-zero mask per lane.
# Take a when (a<b) differs from (a<c). Otherwise take c when
# (a<b) differs from (b<c), and b in the remaining cases.
wm_emit:
    wb 0x20,1,0xfd,0,3,0,0x21,3
    wb 0x20,1,0xfd,0,3,16,0x21,4
    wb 0x20,1,0xfd,0,3,32,0x21,5
    wb 0x20,3,0x20,4,0xfd,0x0d
    wb 0,1,2,3,4,5,6,7,24,25,26,27,28,29,30,31
    wb 0x20,3,0x20,5,0xfd,0x0d
    wb 8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23
    wb 0x20,4,0x20,5,0xfd,0x0d
    wb 0,1,2,3,4,5,6,7,24,25,26,27,28,29,30,31
    wb 0x21,5,0x21,4,0x21,3
    wb 0x20,2,0x20,3,0x20,5,0x20,4
    wb 0x20,3,0x20,4,0xfd,0xd8,1,0x22,6
    wb 0x20,4,0x20,5,0xfd,0xd8,1,0xfd,0x51,0xfd,0x52
    wb 0x20,6,0x20,3,0x20,5,0xfd,0xd8,1,0xfd,0x51,0xfd,0x52
    ret
