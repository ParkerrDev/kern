# Pair periodic triangular functions in the column cache. Each has
#   v = ((column + row) >> k) & (period-1)
#   value = weight * max(0, radius - min(v,period-v)).
# The terms may use different shifts, radii and weights. A signed
# shift and absolute value give both distances on the circle. Each
# unsigned saturating subtraction yields a nonnegative signed height.
# Only replace private intermediate values in the cached path.
.equ WP_COL,0
.equ WP_ROW,8
.equ WP_SHIFT,16
.equ WP_PERIOD,20
.equ WP_RADIUS,24
.equ WP_WEIGHT,28
.equ WP_SCALE,32
.equ WP_HEIGHT,40
.equ WP_MIN,48
.equ WP_SUB,56
.equ WP_MASK,64
.equ WP_INDEX,72
.equ WP_SUM,80
.equ WP_SIZE,88
.bss
.balign 8
wp_result: .quad 0
wp_top: .quad 0
wp_steps: .skip 7*16             # at most seven operations after the dot
wp_low: .skip WP_SIZE
wp_high: .skip WP_SIZE
wp_extract: .long 0
wp_left: .long 0
wp_right: .long 0
wp_table: .long 0
wp_cap: .long 0
wp_color: .long 0
.text
wp_plan:
    mov dword ptr [wp_table],0
    mov dword ptr [wp_cap],0
    mov qword ptr [wp_top],0
    mov qword ptr [wp_result],0
    cmp dword ptr [wr_saved],2
    jne .Lwp_done
    mov ebx,offset wg_nodes
.Lwp_try:
    cmp byte ptr [rbx+WG_OP],0x7c
    jne .Lwp_next
    cmp byte ptr [rbx+WR_STAGE],3
    jne .Lwp_next
    mov r8,[rbx+WG_LEFT]
    mov r12d,offset wp_low
    call wp_term
    jnc .Lwp_next
    mov r8,[rbx+WG_RIGHT]
    mov r12d,offset wp_high
    call wp_term
    jnc .Lwp_next
    mov eax,[wp_low+WP_PERIOD]
    cmp eax,[wp_high+WP_PERIOD]    # shared shift count
    jne .Lwp_next
    mov r8,[wp_low+WP_COL]
    mov r9,[wp_high+WP_COL]
    mov eax,[r8+WR_SLOT]
    cmp eax,[r9+WR_SLOT]
    je .Lwp_next
    # Left-align each k+n bit field in its own halfword. Addition
    # wraps independently in each half, so no carry bit is needed.
    bsf eax,dword ptr [wp_low+WP_PERIOD]
    mov ecx,16
    sub ecx,eax
    mov [wp_extract],ecx
    mov edx,ecx
    sub ecx,[wp_low+WP_SHIFT]
    jb .Lwp_next
    sub edx,[wp_high+WP_SHIFT]
    jb .Lwp_next
    mov [wp_left],ecx
    add edx,16
    mov [wp_right],edx
    mov [wp_result],rbx
    mov dword ptr [wr_saved],1
    add qword ptr [wr_count],3     # radii or table, weights, row
    call wp_lookup
    mov esi,offset wp_low+WP_SCALE
1:  mov r8,[rsi]
    mov byte ptr [r8+WR_STAGE],6
    add rsi,8
    cmp rsi,offset wp_high
    jne 2f
    add rsi,WP_SCALE
2:  cmp rsi,offset wp_high+WP_SIZE
    jb 1b
    call wp_chain
    jmp wp_palette
.Lwp_next:
    add rbx,WG_SIZE
    cmp rbx,[wr_stop]
    jb .Lwp_try
.Lwp_done:
    ret

# The rotated lookup is useful when relaxed SIMD permits one byte
# shuffle. Both halves must share a table and the peak must fit.
wp_lookup:
    cmp qword ptr [w_relaxed],0
    je .Lwp_done
    mov eax,[wp_low+WP_PERIOD]
    cmp eax,32
    ja .Lwp_done
    mov edx,[wp_low+WP_RADIUS]
    cmp edx,[wp_high+WP_RADIUS]
    jne .Lwp_done
    cmp edx,8
    ja .Lwp_done
    add edx,edx
    cmp edx,eax
    ja .Lwp_done
    mov dword ptr [wp_table],1
    ret

# An unscaled term and a multiply by two both reuse the original
# use counts. wr_node emits the latter as a vector add.
wp_term:
    mov [r12+WP_SCALE],r8
    cmp dword ptr [r8+WG_USES],1
    jne wr_reject
    mov eax,1
    cmp byte ptr [r8+WG_OP],0x7e
    jne 2f
    mov r9,[r8+WG_RIGHT]
    mov r8,[r8+WG_LEFT]
    mov eax,2
    mov r10,[r12+WP_SCALE]
    cmp byte ptr [r10+WR_CODE],0xae
    je 2f
    cmp byte ptr [r9+WG_OP],0x42
    jne wr_reject
    mov rax,[r9+WG_BITS]
    dec rax
    cmp rax,32766
    ja wr_reject
    inc eax
2:  mov [r12+WP_WEIGHT],eax
    cmp byte ptr [r8+WR_CODE],0x93
    jne wr_reject
    cmp dword ptr [r8+WG_USES],1
    jne wr_reject
    mov [r12+WP_HEIGHT],r8
    mov r9,[r8+WG_LEFT]
    cmp byte ptr [r9+WG_OP],0x42
    jne wr_reject
    mov rax,[r9+WG_BITS]
    dec rax
    cmp rax,32766
    ja wr_reject
    inc eax
    mov [r12+WP_RADIUS],eax
    mov r8,[r8+WG_RIGHT]
    cmp byte ptr [r8+WR_CODE],0xb6
    jne wr_reject
    cmp dword ptr [r8+WG_USES],1
    jne wr_reject
    # If another expression still reads the original comparison, it
    # still needs both of the operands we are about to replace.
    mov r9,[r8+WG_BYTES]
    cmp dword ptr [r9+WG_USES],0
    jne wr_reject
    mov [r12+WP_MIN],r8
    mov r9,[r8+WG_RIGHT]
    mov r8,[r8+WG_LEFT]
    cmp byte ptr [r8+WG_OP],0x83
    je 3f
    xchg r8,r9
    cmp byte ptr [r8+WG_OP],0x83
    jne wr_reject
3:  cmp byte ptr [r9+WG_OP],0x7d
    jne wr_reject
    cmp [r9+WG_RIGHT],r8
    jne wr_reject
    # min's original select and comparison each used both operands.
    # The subtraction used the masked index a third time.
    cmp dword ptr [r9+WG_USES],2
    jne wr_reject
    cmp dword ptr [r8+WG_USES],3
    jne wr_reject
    mov [r12+WP_SUB],r9
    mov [r12+WP_MASK],r8
    mov r9,[r9+WG_LEFT]
    cmp byte ptr [r9+WG_OP],0x42
    jne wr_reject
    mov rax,[r9+WG_BITS]
    cmp rax,32768                 # at most 15 signed index bits
    ja wr_reject
    cmp eax,2
    jb wr_reject
    mov [r12+WP_PERIOD],eax
    lea edx,[rax-1]
    test edx,eax
    jnz wr_reject
    mov r9,[r8+WG_RIGHT]
    cmp byte ptr [r9+WG_OP],0x42
    jne wr_reject
    cmp [r9+WG_BITS],rdx
    jne wr_reject
    mov r8,[r8+WG_LEFT]
    cmp dword ptr [r8+WG_USES],1
    jne wr_reject
    mov [r12+WP_INDEX],r8

# A previously verified packed quotient has the same form as a shift
# after wq_rows. Its old sum slot supplies the scaled row.
    mov esi,offset wq_plans
1:  cmp rsi,[wq_end]
    jae .Lwp_shift
    cmp r8,[rsi+WQ_OUT]
    je 2f
    add rsi,WQ_SIZE
    jmp 1b
2:  mov eax,[rsi+WQ_SHIFT]
    mov [r12+WP_SHIFT],eax
    mov rax,[rsi+WQ_SUM]
    mov [r12+WP_ROW],rax
    mov [r12+WP_SUM],rax
    mov rax,[rsi+WQ_COL]
    mov [r12+WP_COL],rax
    stc
    ret
.Lwp_shift:
    cmp byte ptr [r8+WG_OP],0x88
    jne wr_reject
    mov r9,[r8+WG_RIGHT]
    mov eax,[r9+WG_BITS]
    mov [r12+WP_SHIFT],eax
    mov r8,[r8+WG_LEFT]
    cmp byte ptr [r8+WG_OP],0x7c
    jne wr_reject
    cmp dword ptr [r8+WG_USES],1
    jne wr_reject
    mov [r12+WP_SUM],r8
    mov r9,[r8+WG_RIGHT]
    mov r8,[r8+WG_LEFT]
    cmp byte ptr [r8+WR_STAGE],2
    je 1f
    xchg r8,r9
1:  cmp byte ptr [r8+WR_STAGE],2
    jne wr_reject
    cmp dword ptr [r8+WG_USES],1
    jne wr_reject
    cmp byte ptr [r9+WR_STAGE],1
    jne wr_reject
    mov [r12+WP_COL],r8
    mov [r12+WP_ROW],r9
    stc
    ret

# With signed distances, the first operand is a pair of radii.
# The relaxed lookup instead takes a triangular table starting at
# zero. The high byte of every index selects zero or is out of range.
wp_constants:
    cmp qword ptr [wp_result],0
    je .Lwp_done
    cmp dword ptr [wp_table],0
    jne .Lwp_heights
    wb 0x41
    mov eax,[wp_high+WP_RADIUS]
    shl eax,16
    or eax,[wp_low+WP_RADIUS]
    call w_signed
    wb 0xfd,0x11
    jmp .Lwp_ready
.Lwp_heights:
    wb 0xfd,0x0c
    mov r8d,[wp_low+WP_RADIUS]
    xor ecx,ecx
1:  lea eax,[r8+r8]
    sub eax,ecx
    mov edx,0
    cmovb eax,edx
    cmp eax,ecx
    cmova eax,ecx
    call w_byte
    inc ecx
    cmp ecx,16
    jb 1b
.Lwp_ready:
    wc_local 0x21,-3
    wb 0x41
    mov eax,[wp_high+WP_WEIGHT]
    shl eax,16
    or eax,[wp_low+WP_WEIGHT]
    call w_signed
    wb 0xfd,0x11
    wc_local 0x21,-2
    cmp dword ptr [wp_cap],0
    je .Lwp_done
    wb 0x41
    movsxd rax,dword ptr [wp_cap]
    call w_signed
    wb 0xfd,0x11
    wc_local 0x21,-5
    wb 0x41
    movsxd rax,dword ptr [wp_color]
    call w_signed
    wb 0xfd,0x11
    wc_local 0x21,-4
    ret

# Rotate by the radius before masking. This centers the peak at r
# instead of zero and combines the two sides into one table.
.macro wp_column part
    mov r8,[\part+WP_COL]
    mov eax,[r8+WR_SLOT]
    call wq_store
    cmp dword ptr [wp_table],0
    je .Lwp_plain\@
    wb 0x41
    mov eax,[\part+WP_RADIUS]
    mov ecx,[\part+WP_SHIFT]
    shl eax,cl
    call w_signed
    wb 0xfd,0x11,0xfd,0xae,1
.Lwp_plain\@:
.endm
.macro wp_keep_low
    mov eax,[wp_left]
    test eax,eax
    jz .Lwp_mask\@
    wb 0x41
    call w_byte
    wb 0xfd,0xab,1
.Lwp_mask\@:
    wb 0x41,0xff,0xff,3,0xfd,0x11,0xfd,0x4e   # & 65535
.endm
wp_store:
    cmp r13d,2
    jne .Lwp_done                # load folded into wp_group
    wc_local 0x20,WC_CURSOR
    wp_column wp_low
    wp_keep_low
    wp_column wp_high
    call wp_combine
    wb 0xfd,0x0b,2,0
    ret
# Keep the direct path out of this loop. Every cached group consumes
# its word before writing it, even when the last row aliases the cache.
wp_render:
    wb 0x03,0x40
    cmp dword ptr [wbr_count],0
    je 3f
    call wbr_rows
    jmp 4f
3:
    mov r13d,1
    call wr_stage
    call wq_rows
    mov r8,[wp_low+WP_ROW]
    call wr_get
    wp_keep_low
    mov r8,[wp_high+WP_ROW]
    call wr_get
    call wp_combine
4:  wc_local 0x21,-1
    call wr_reuse
    cmp dword ptr [wr_prefix],0
    je 1f
    call wr_repeat
1:  call wr_suffix
    call w_render_tail
    cmp dword ptr [wr_lines],0
    je 2f
    wb 0x0c,1                     # leave cache guard and render block
    ret
2:  wb 0x0f
    ret
wp_combine:
    wb 0x41
    mov eax,[wp_right]
    call w_byte
    wb 0xfd,0xab,1,0xfd,0x50
    ret
wp_group:
    call wp_value
    jmp .Lwr_set
wp_value:
    wc_local 0x20,-3
    wc_local 0x20,WC_CURSOR
    wb 0xfd,0,2
    mov eax,r14d
    call w_byte
    wc_local 0x20,-1
    wb 0xfd,0x8e,1,0x41          # i16x8.add
    mov eax,[wp_extract]
    call w_byte
    # Relaxed swizzle is exact at byte indices 0..15 and 128..255.
    # For a period of 32, sign-extend the top five bits. Indices
    # 16..31 become 240..255, and the high byte is zero or 255.
    # For smaller periods keep the unsigned shift to retain all peaks.
    cmp dword ptr [wp_table],0
    je .Lwp_distance
    cmp dword ptr [wp_low+WP_PERIOD],32
    jb .Lwp_small
    wb 0xfd,0x8c,1                # i16x8.shr_s
    jmp .Lwp_relaxed
.Lwp_small:
    wb 0xfd,0x8d,1                # i16x8.shr_u
.Lwp_relaxed:
    wb 0xfd,0x80,2                # i8x16.relaxed_swizzle
    jmp .Lwp_dot
.Lwp_distance:
    # A signed n-bit index represents v below the midpoint and
    # v-period from the midpoint onwards. Its absolute value is
    # min(v,period-v), including the exact halfway point.
    wb 0xfd,0x8c,1,0xfd,0x80,1   # i16x8.shr_s, i16x8.abs
    wb 0xfd,0x93,1                # i16x8.sub_sat_u
.Lwp_dot:
    wc_local 0x20,-2
    wb 0xfd,0xba,1
    ret

# Work back from the stored color to the dot. A commutative binary
# operation with one frame or row operand can consume the previous
# result straight from the Wasm stack. Reject aliases, forks, biased
# masks and noncommuting operations before emitting any instructions.
wp_chain:
    mov rbx,[wr_result]
    mov edx,offset wp_steps
1:  cmp rbx,[wp_result]
    je 4f
    cmp edx,offset wp_steps+7*16
    jae .Lwp_done
    cmp byte ptr [rbx+WR_STAGE],3
    jne .Lwp_done
    cmp dword ptr [rbx+WG_USES],0
    je .Lwp_done
    cmp byte ptr [rbx+WR_BIAS],0
    jne .Lwp_done
    mov al,[rbx+WR_CODE]
    .irp op,0xae,0xb5,0xb6,0xb8,0x4e,0x50,0x51  # add, mul, min, max, and, or, xor
        cmp al,\op
        je 2f
    .endr
    ret
2:  mov r8,[rbx+WG_LEFT]
    mov r9,[rbx+WG_RIGHT]
    cmp byte ptr [r8+WR_STAGE],1
    jbe 3f
    xchg r8,r9
    cmp byte ptr [r8+WR_STAGE],1
    ja .Lwp_done
3:  mov [rdx],r8
    mov [rdx+8],al
    add edx,16
    mov rbx,r9
    jmp 1b
4:  mov [wp_top],rdx
    ret

# For base + scale * min(cap, sum), factor scale = f*a and base = -g*b.
# Scale both positive dot weights by f. If f*sum and f*cap fit signed
# halfwords, the first dot produces [f*sum, 0] in every word. A signed
# halfword minimum with [f*cap, -g] then supplies the bias for free.
# A second dot with [a, b] gives the original low 32 bits.
wp_palette:
    cmp qword ptr [wp_top],offset wp_steps+3*16
    jne .Lwp_done
    cmp byte ptr [wp_steps+8],0xae
    jne .Lwp_done
    cmp byte ptr [wp_steps+16+8],0xb5
    jne .Lwp_done
    cmp byte ptr [wp_steps+32+8],0xb6
    jne .Lwp_done
    .irp step,0,16,32
        mov rax,[wp_steps+\step]
        cmp byte ptr [rax+WG_OP],0x42
        jne .Lwp_done
    .endr
    mov rdx,[rax+WG_BITS]          # cap
    cmp rdx,32767
    ja .Lwp_done
    mov ecx,[wp_low+WP_WEIGHT]
    imul ecx,[wp_low+WP_RADIUS]
    mov eax,[wp_high+WP_WEIGHT]
    imul eax,[wp_high+WP_RADIUS]
    add ecx,eax                    # 2 through 2 * 32767^2
    cmp ecx,edx
    cmovb ecx,edx
    mov eax,32767
    xor edx,edx
    div ecx
    mov r8d,eax
    mov rax,[wp_steps+16]
    mov eax,[rax+WG_BITS]
    call wp_factor
    jnc .Lwp_done
    mov ebx,ecx                    # f
    movzx r11d,ax                 # a
    mov r8d,32767
    mov rax,[wp_steps]
    mov eax,[rax+WG_BITS]
    call wp_factor
    jnc .Lwp_done
    neg eax
    shl eax,16
    or eax,r11d
    mov [wp_color],eax
    neg ecx
    shl ecx,16
    mov rax,[wp_steps+32]
    mov eax,[rax+WG_BITS]
    imul eax,ebx
    or ecx,eax
    mov [wp_cap],ecx
    .irp part,wp_low,wp_high
        mov eax,[\part+WP_WEIGHT]
        imul eax,ebx
        mov [\part+WP_WEIGHT],eax
    .endr
    add qword ptr [wr_count],2
    ret

# Split signed eax into positive ecx <= r8d and signed eax. Try only
# divisors up to the square root, with at most 32767 candidates.
wp_factor:
    cdq
    mov r10d,edx
    xor eax,edx
    sub eax,edx                    # unsigned magnitude, including INT_MIN
    mov r9d,eax
    mov ecx,1
1:  cmp ecx,r8d
    ja wr_reject
    mov eax,r9d
    xor edx,edx
    div ecx
    test edx,edx
    jne 2f
    cmp eax,32767
    jbe 3f
2:  inc ecx
    cmp ecx,eax
    jbe 1b
    jmp wr_reject
3:  xor eax,r10d
    sub eax,r10d
    stc
    ret

wp_stack:
    w_pixel_local 0x20,2
    call wp_value
    cmp dword ptr [wp_cap],0
    je 1f
    wc_local 0x20,-5
    wb 0xfd,0x96,1                # i16x8.min_s
    wc_local 0x20,-4
    wb 0xfd,0xba,1                # i32x4.dot_i16x8_s
    jmp 2f
1:  cmp ebx,offset wp_steps
    je 2f
    sub ebx,16
    mov r8,[rbx]
    call wr_get
    wb 0xfd
    movzx eax,byte ptr [rbx+8]
    call w_unsigned
    jmp 1b
    # Only the last vector of a complete batch or remainder can
    # supply the repeated suffix. Preserve it without a reload.
2:  cmp dword ptr [wr_prefix],0
    je 3f
    cmp r14d,r13d
    jne 3f
    wb 0x22
    mov r8,[wr_result]
    mov eax,[r8+WR_SLOT]
    call w_unsigned
3:  wb 0xfd,0x0b,2
    mov eax,r14d
    jmp w_byte

# Bound code growth. Only short mixed expressions qualify for four
# independent groups. Larger ones keep a single vector per iteration.
wp_batch:
    xor r13d,r13d                 # default to one vector
    mov ebx,offset wg_nodes
    xor ecx,ecx
1:  cmp dword ptr [rbx+WG_USES],0
    je 3f
    movzx eax,byte ptr [rbx+WR_STAGE]
    cmp eax,3
    je 2f
    cmp eax,5
    jne 3f
2:  inc ecx
    cmp ecx,8
    ja wr_remainder
3:  add rbx,WG_SIZE
    cmp rbx,[wr_stop]
    jb 1b
    call wp_room
    wb 0x04,0x40,0x03,0x40
    mov r13d,48                   # last displacement for wp_stack
    xor r14d,r14d
4:  call wr_mixed
    add r14d,16
    cmp r14d,64
    jb 4b
    w_pixel_local 0x20,2
    wb 0x41,0xc0,0,0x6a
    w_pixel_local 0x21,2
    wc_local 0x20,WC_CURSOR
    wb 0x41,0xc0,0,0x6a
    wc_local 0x21,WC_CURSOR
    call wp_room
    wb 0x0d,0,0x0b,0x0b
    wc_local 0x20,WC_CURSOR
    wc_local 0x20,WC_END
    wb 0x49,0x04,0x40
    xor r13d,r13d                 # one vector per iteration
    call wr_remainder
    wb 0x0b
    ret

wp_room:
    wc_local 0x20,WC_END
    wc_local 0x20,WC_CURSOR
    wb 0x6b,0x41,0xc0,0,0x4f
    ret

# Every lane of a row value is identical. For a cached dot with no
# further row consumers, evaluate the row in i32 and splat the packed
# word once. Keep vector slots for the direct path and frame values.
.section .bss
wbr_count: .long 0
.section .rodata
wbr_ops:
    .byte 0xae,0x6a, 0xb1,0x6b, 0xb5,0x6c, 0x4e,0x71
    .byte 0x50,0x72, 0x51,0x73, 0xac,0x75, 0xad,0x76
wbr_end:
.text

# WR_STEADY and WR_INPUTS are dead after extent and column planning.
# Reuse them for the scalar local index and opcode. Ignore any partial
# plan on rejection. At most seven steps and WR_LIMIT nodes are scanned.
wbr_plan:
    cmp qword ptr [wp_top],0
    je .Lwbr_done
    mov esi,offset wp_steps
1:  cmp rsi,[wp_top]
    jae 2f
    mov r8,[rsi]
    cmp byte ptr [r8+WR_STAGE],0
    jne .Lwbr_done
    add esi,16
    jmp 1b
2:  xor r15d,r15d
    mov ebx,offset wg_nodes
.Lwbr_node:
    cmp byte ptr [rbx+WR_STAGE],1
    jne .Lwbr_next
    cmp dword ptr [rbx+WG_USES],0
    je .Lwbr_next
    mov byte ptr [rbx+WR_INPUTS],0
    cmp byte ptr [rbx+WG_OP],0
    je .Lwbr_y
    call wr_row_min
    jc .Lwbr_y
    mov al,[rbx+WR_CODE]
    mov esi,offset wbr_ops
3:  cmp al,[rsi]
    je 4f
    add esi,2
    cmp esi,offset wbr_end
    jb 3b
    ret
4:  cmp r15d,24
    jae .Lwbr_done
    mov al,[rsi+1]
    mov [rbx+WR_INPUTS],al
    mov eax,[rbp+8]
    add eax,[wr_count]
    lea eax,[rax+r15+9]           # after 4 pixel and 5 cache locals
    inc r15d
    jmp .Lwbr_set
.Lwbr_y:
    mov eax,[rbp+8]
    inc eax
.Lwbr_set:
    mov [rbx+WR_STEADY],eax
.Lwbr_next:
    add rbx,WG_SIZE
    cmp rbx,[wr_stop]
    jb .Lwbr_node
    mov [wbr_count],r15d
.Lwbr_done:
    ret

wbr_get:
    cmp byte ptr [r8+WG_OP],0x42
    jne 1f
    wb 0x41
    movsxd rax,dword ptr [r8+WG_BITS]
    jmp w_signed
1:  cmp byte ptr [r8+WR_STAGE],0
    jne 2f
    call wr_get
    wb 0xfd,0x1b,0                # lane zero of a frame invariant
    ret
2:  wb 0x20
    mov eax,[r8+WR_SLOT]          # follow any forwarded clamp
    sub eax,[wg_nodes+WR_SLOT]
    imul eax,WG_SIZE
    mov eax,[wg_nodes+rax+WR_STEADY]
    jmp w_unsigned

wbr_rows:
    mov ebx,offset wg_nodes
1:  cmp byte ptr [rbx+WR_STAGE],1
    jne 3f
    cmp dword ptr [rbx+WG_USES],0
    je 3f
    cmp byte ptr [rbx+WR_INPUTS],0
    je 3f
    mov r8,[rbx+WG_LEFT]
    call wbr_get
    mov r8,[rbx+WG_RIGHT]
    call wbr_get
    cmp byte ptr [rbx+WR_BIAS],0
    je 2f
    wb 0x41
    mov al,[rbx+WR_BIAS]
    call w_byte
    wb 0x74
2:  mov al,[rbx+WR_INPUTS]
    call w_byte
    wb 0x21
    mov eax,[rbx+WR_STEADY]
    call w_unsigned
3:  add rbx,WG_SIZE
    cmp rbx,[wr_stop]
    jb 1b
    mov r8,[wp_low+WP_ROW]
    call wbr_term
    wb 0x41
    mov eax,[wp_left]
    call w_byte
    wb 0x74,0x41,0xff,0xff,3,0x71
    mov r8,[wp_high+WP_ROW]
    call wbr_term
    wb 0x41
    mov eax,[wp_right]
    call w_byte
    wb 0x74,0x72,0xfd,0x11        # high half, or, splat
    ret

wbr_term:
    mov r12d,offset wq_plans
1:  cmp r12,[wq_end]
    jae wbr_get
    cmp r8,[r12+WQ_SUM]
    je wbr_quotient
    add r12,WQ_SIZE
    jmp 1b
