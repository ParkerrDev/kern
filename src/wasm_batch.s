# Keep private scalars in locals across rows of a call-free task method.
# Only a complete wl_lower entry qualifies. It has no loops, calls, or
# exits except explicit guards, short constant returns and a final word.
# No host can observe the private globals until a successful return.
.equ WF_LIMIT,192
.bss
.balign 8
wf_reads: .long 0
wf_writes: .long 0
wf_size: .quad 0
wf_code: .skip 2*WF_LIMIT
wf_end:
.text

# r15 is the guarded export index. Its metadata points at the checked
# bytes after wl_copy. Keep the ordinary loop if the rewrite is partial,
# there is no read/write overlap, or the module is near the image limit.
wf_try:
    cmp qword ptr [w_state],0
    je .Lwf_no
    cmp byte ptr [w_map_float],0
    jne .Lwf_no
    test byte ptr [wl_mode+r15],2
    jz .Lwf_no
    mov rax,[w_rows]
    sub rax,rbx
    shl rax,10                     # room for remaining maps, up to 32 args
    add rax,[ws_table_bytes]
    lea rax,[rdi+rax+4096]
    cmp rax,[w_bound]
    ja .Lwf_no
    mov rax,r15
    shl rax,4
    mov r8,[w_meta+rax]
    mov edx,[r8-4]                 # checked cache length
    cmp edx,WF_LIMIT
    ja .Lwf_no
    cmp edx,14                     # seal test (6) and fault suffix (8)
    jbe .Lwf_no
    lea r9,[r8+rdx-8]
    add r8,6
    mov eax,[w_meta+rax+12]
    cmp eax,32
    ja .Lwf_no
    save
    lea r13,[rax+rbp]              # original parameter and local count
    push rdi
    push qword ptr [w_bound]
    mov edi,offset wf_code
    mov qword ptr [w_bound],offset wf_end
    call wf_scan
    pop qword ptr [w_bound]
    pop rdi
    jnc 1f
    call wf_emit
    stc
1:  done
.Lwf_no:
    clc
    ret

# Translate into bounded scratch before publishing any code. A row-local
# read must follow an assignment on every path reaching it. Only forward
# exits are allowed, so all earlier writes dominate a surviving read.
wf_scan:
    mov dword ptr [wf_reads],0
    mov dword ptr [wf_writes],0
    xor r11d,r11d
.Lwf_next:
    cmp r8,r9
    je .Lwf_finish
    mov rsi,r8
    movzx eax,byte ptr [r8]
    inc r8
    cmp al,4
    je .Lwf_return
    cmp al,0x0d
    je .Lwf_fault
    cmp al,0x1a
    je .Lwf_copy
    cmp al,0x1b
    je .Lwf_copy
    cmp al,0x20
    jb .Lwf_no
    cmp al,0x22
    jbe .Lwf_local
    cmp al,0x24
    jbe .Lwf_global
    cmp al,0x28
    jb .Lwf_no
    cmp al,0x3e
    jbe .Lwf_memory
    cmp al,0x41
    jb .Lwf_no
    cmp al,0x42
    jbe .Lwf_leb
    wl_numeric .Lwf_copy,.Lwf_no
.Lwf_copy:
    mov rcx,r8
    sub rcx,rsi
    call w_copy
    jmp .Lwf_next
.Lwf_memory:
    cmp r8,r9
    jae .Lwf_no
    cmp byte ptr [r8],3            # only fixed private memory 0
    ja .Lwf_no
    inc r8
.Lwf_leb:
    cmp r8,r9
    jae .Lwf_no
    inc r8
    test byte ptr [r8-1],0x80
    jnz .Lwf_leb
    jmp .Lwf_copy

.Lwf_local:
    cmp r8,r9
    jae .Lwf_no
    movzx ecx,byte ptr [r8]
    inc r8
    cmp rcx,r13
    jae .Lwf_no
    cmp al,0x20
    jne 1f
    cmp rcx,rbp
    jb 2f
    bt r11,rcx
    jnc .Lwf_no
    jmp 2f
1:  bts r11,rcx
2:  call w_byte
    lea eax,[rcx+3]                # reserve count, output and input cursors
    call w_byte
    jmp .Lwf_next

.Lwf_global:
    cmp r8,r9
    jae .Lwf_no
    movzx ecx,byte ptr [r8]
    inc r8
    cmp ecx,4
    jae .Lwf_no
    cmp al,0x23
    jne 1f
    bts [wf_reads],ecx
    jmp 2f
1:  bts [wf_writes],ecx
2:  sub al,3                       # global.get/set to local.get/set
    call w_byte
    lea eax,[r13+rcx+3]
    call w_byte
    jmp .Lwf_next

.Lwf_return:
    lea rdx,[rsi+6]
    cmp rdx,r9
    ja .Lwf_no
    cmp byte ptr [rsi+1],0x40
    jne .Lwf_no
    movzx eax,byte ptr [rsi+2]
    sub eax,0x41
    cmp eax,1
    ja .Lwf_no
    test byte ptr [rsi+3],0x80
    jnz .Lwf_no
    cmp word ptr [rsi+4],0x0b0f
    jne .Lwf_no
    mov r8,rdx
    mov ecx,4
    call w_copy
    wb 0x0c,1,0x0b                 # leave only this row's result block
    jmp .Lwf_next

.Lwf_fault:
    cmp r8,r9
    jae .Lwf_no
    cmp byte ptr [r8],0
    jne .Lwf_no
    inc r8
    ws_trap                        # instance is already sealed
    jmp .Lwf_next
.Lwf_finish:
    mov eax,[wf_reads]
    test eax,[wf_writes]
    jz .Lwf_no
    # An early return can skip every write to a write-only slot.
    or eax,[wf_writes]
    mov [wf_reads],eax
    sub rdi,offset wf_code
    mov [wf_size],rdi
    stc
    ret

# Local 0 is the end byte. Local 1 is the destination and doubles as
# input for unary maps. Local 2 advances by the full multiword stride.
wf_emit:
    xor r14d,r14d                  # byte offset within a group
    movzx r10d,byte ptr [wa_table+r15]  # candidate private word table plus one
    call wf_match_guard
    call wf_window_try             # R10 is now the table slot or -1
    w_open
    xor eax,eax
    test r15,r15
    setnz al
    add eax,2
    cmp r10d,-1
    je 1f
    cmp r12d,4
    je 1f
    add eax,2
1:  call w_byte
    mov eax,2
    cmp r12d,4
    jne 1f
    add eax,ebp
1:  call w_byte
    wb 0x7f
    lea ecx,[r13+6]
    sub ecx,eax
    mov eax,ecx
    call w_byte
    wb 0x7e
    test r15,r15
    jz 1f
    # Miss count and checked loop end. A matched window
    # adds three more inputs, one acceptance bit and a byte cursor.
    cmp r10d,-1
    je 2f
    cmp r12d,4
    jne 3f
    wb 7,0x7f
    jmp 1f
3:  wb 2,0x7f,3,0x7e
2:  wb 2,0x7f
1:  call w_check_region
    wb 0x41,1,0x24
    call ws_seal_index
    xor ebx,ebx
1:  bt [wf_reads],ebx
    jnc 2f
    wb 0x23
    mov eax,ebx
    call w_byte
    wb 0x21
    lea eax,[r13+rbx+3]
    call w_byte
2:  inc ebx
    cmp ebx,4
    jb 1b
    wb 0x20,0,0x41
    bsf eax,r12d
    call w_byte
    wb 0x74,0x21,0
    cmp qword ptr [w_grouped],0
    je .Lwf_single
    cmp rbp,1
    jne .Lwf_single
    # Five copies, including the tail, fit the per-map reservation.
    cmp qword ptr [wf_size],128
    ja .Lwf_single
    call wf_groups
    jmp .Lwf_commit
.Lwf_single:
    wb 0x03,0x40
    call wf_row
    wb 0x20,1,0x41
    mov rax,r12
    call w_byte
    wb 0x6a,0x22,1,0x20,0,0x49,0x0d,0,0x0b
.Lwf_commit:
    xor ebx,ebx
1:  bt [wf_writes],ebx
    jnc 2f
    wb 0x20
    lea eax,[r13+rbx+3]
    call w_byte
    wb 0x24
    mov eax,ebx
    call w_byte
2:  inc ebx
    cmp ebx,4
    jb 1b
    call ws_leave
    call w_end
    w_close
    ret

# For a unary map local 2 is free. Round the checked byte end down
# to a multiple of four strides. Only the group check reads ahead.
# Updates stay in row order, and a trap skips the state commit.
# Only proven rejections can combine adjacent results.
wf_groups:
    wb 0x20,0,0x41
    mov rax,r12
    shl rax,2
    neg rax
    call w_signed
    wb 0x71,0x22,2,0x04,0x40
    cmp r10d,-1
    je 3f
    # Keep a matched window cursor in bytes until the scalar tail.
    call wf_cursor
    wb 0xa7,0x41,3,0x74
    call wf_set_byte
    wb 0x42,0,0x21                 # reuse the old cursor for retry state
    mov eax,r9d
    call w_byte
3:  wb 0x03,0x40
    test r15,r15
    jz 1f
    call wf_guarded
    jmp 2f
1:  call wf_four
2:
    wb 0x20,1,0x20,2,0x49,0x0d,0,0x0b
    cmp r10d,-1
    je 3f
    call wf_get_byte
    wb 0x41,3,0x76,0xad,0x21
    mov eax,r9d
    call w_byte
3:  wb 0x0b
    # Only one to three complete rows can remain.
    wb 0x20,1,0x20,0,0x49,0x04,0x40,0x03,0x40
    call wf_step
    wb 0x20,1,0x20,0,0x49,0x0d,0,0x0b,0x0b
    ret

# Recognize only a complete initial unsigned range rejection translated
# by wf_scan. A prefix has no effects, and reads only the row argument.
# R15 is the length through the early exit, or zero for ordinary rows.
wf_match_guard:
    xor r15d,r15d
    cmp qword ptr [w_grouped],0
    je 9f
    cmp rbp,1
    jne 9f
    mov rcx,[wf_size]
    cmp rcx,64                     # nine copies including both paths and tail
    ja 9f
    cmp rcx,14
    jb 9f
    cmp word ptr [wf_code],0x0320  # local.get 3
    jne 9f
    mov eax,2
    cmp r12d,8
    je 1f
    cmp r12d,4
    jne 9f
    cmp byte ptr [wf_code+2],0xac  # i64.extend_i32_s
    jne 9f
    inc eax
1:  cmp byte ptr [wf_code+rax],0x42
    jne 9f
    sub rcx,8                      # compare and seven-byte return
2:  inc rax
    cmp rax,rcx
    jae 9f
    test byte ptr [wf_code+rax],0x80
    jnz 2b
    inc rax
    mov dl,[wf_code+rax]
    cmp dl,0x56                    # i64.gt_u
    je 3f
    cmp dl,0x5a                    # i64.ge_u
    jne 9f
3:  cmp word ptr [wf_code+rax+1],0x4004
    jne 9f
    mov dl,[wf_code+rax+3]
    sub dl,0x41
    cmp dl,1                       # single-byte i32 or i64 constant
    ja 9f
    test byte ptr [wf_code+rax+4],0x80
    jnz 9f
    cmp word ptr [wf_code+rax+5],0x010c
    jne 9f
    cmp byte ptr [wf_code+rax+7],0x0b
    jne 9f
    lea r15,[rax+8]
9:  ret

# Reduce four input words with OR (upper bound) or AND (lower bound).
# Both bounds survive sign extension to a task word.
wf_reduce:
    xor ebx,ebx
1:  cmp r14d,0x71                  # only matched windows use AND
    jne 5f
    wb 0x20
    call wf_lane
    jmp 4f
5:  wb 0x20,1
    mov eax,0x28
    call w_map_memarg
    mov rax,rbx
    imul rax,r12
    call w_byte
    cmp r10d,-1
    je 4f
    wb 0x22                        # save the inputs during the OR
    call wf_lane
4:  test ebx,ebx
    jz 2f
    mov eax,r14d
    cmp r12d,4
    je 3f
    add eax,0x12                   # i32.and/or to i64.and/or
3:  call w_byte
2:  inc ebx
    cmp ebx,4
    jb 1b
    xor r14d,r14d
wf_compare:
    mov esi,offset wf_code+2
    lea rcx,[r15-9]                # reuse extension, literal and comparison
    jmp w_copy

wf_guarded:
    mov r14d,0x72
    call wf_reduce
    wb 4,0x40
    cmp r10d,-1
    je 2f
    call wf_window
    jmp 1f
2:
    push r15
    xor r15d,r15d
    call wf_checked_groups
    pop r15
1:  wb 5
    cmp r10d,-1
    je 3f
    call wf_accept
    jmp 4f
3:  wb 0x41,0,0x21
    lea eax,[r13+7]                # ordinary guards count consecutive misses
    call w_byte
    .rept 4
    call wf_row
    add r14,r12
    .endr
4:  call wf_advance
    wb 0x0b
    xor r15d,r15d                  # tail uses the full body
    ret

wf_advance:
    wb 0x20,1,0x41
    mov rax,r14
    call w_byte
    wb 0x6a,0x21,1
    xor r14d,r14d
    ret

# After three consecutive misses run the ordinary checked loop to
# the rounded end. Otherwise test the next complete group again.
wf_checked_groups:
    wb 0x20,2,0x20,1,0x41
    mov rax,r12
    shl rax,2
    call w_byte
    wb 0x6a
    call wf_misses
    wb 0x41,3,0x4f,0x1b,0x21
    lea eax,[r13+8]
    call w_byte
    wb 3,0x40
    call wf_four
    wb 0x20,1,0x20
    lea eax,[r13+8]
    call w_byte
    wb 0x49,0x0d,0,0x0b
    ret

wf_misses:
    call wf_get_bits
    wb 0x41,1,0x6a,0x22
    jmp wf_bit_local

wf_four:
    .rept 3
    call wf_step
    .endr
wf_step:
    call wf_row
    wb 0x20,1,0x41
    mov rax,r12
    call w_byte
    wb 0x6a,0x21,1
    ret

wf_row:
    xor ebx,ebx
1:  cmp rbx,rbp
    jae 3f
    wb 0x20
    mov eax,1
    cmp rbp,1
    je 2f
    inc eax
2:  call w_byte
    mov eax,0x28
    call w_map_memarg
    mov rax,rbx
    imul rax,r12
    add rax,r14
    call w_unsigned
    wb 0x21
    lea eax,[rbx+3]
    call w_byte
    inc ebx
    jmp 1b
3:  call w_cursor_store
    wb 0x02
    mov eax,0x7e
    cmp r12d,8
    je 4f
    inc eax
4:  call w_byte
    lea rsi,[wf_code+r15]
    mov rcx,[wf_size]
    sub rcx,r15
    call w_copy
    wb 0x0b
    mov eax,0x36
    call w_map_memarg
    mov rax,r14
    call w_byte
    cmp rbp,1
    jbe 5f
    wb 0x20,2,0x41
    mov rax,rbp
    imul rax,r12
    call w_signed
    wb 0x6a,0x21,2
5:  ret

# A guarded replacement can keep its old cell on rejection. Require
# distinct scalar locals, a private table and a cursor that every writer
# keeps inside both the table and the low-bit mask. In particular, the
# address must be safe even when the original guard would skip the load.
# R8 is the total local, R9 the cursor local, R10 the table, R11 the mask.
wf_window_try:
    test r15,r15
    jz .Lwf_other
    dec r10d
    cmp r10d,WS_WORD_SLOTS
    jae .Lwf_other
    cmp r13,3                      # locals 4 and 5 are available for words
    jb .Lwf_other
    lea rax,[r15+4]
    cmp rax,[wf_size]
    ja .Lwf_other
    movzx r8d,byte ptr [wf_code+r15+1]
    movzx r9d,byte ptr [wf_code+r15+3]
    cmp r8d,r9d
    je .Lwf_other
    lea edx,[r13+3]
    mov eax,r8d
    sub eax,edx
    cmp eax,4
    jae .Lwf_other
    mov eax,r9d
    sub eax,edx
    cmp eax,4
    jae .Lwf_other
    mov r11,[ws_max+rax*8]
    cmp r11,[wa_count+r10*8]
    jae .Lwf_other
    cmp r11,0x1fffffff             # eight times the mask fits an i32
    ja .Lwf_other
    lea rax,[r11+1]
    test rax,r11
    jnz .Lwf_other
    # Compare the entire suffix, including both private offsets, the
    # mask and any narrowing. A second return or a fault keeps its checks.
    push rdi
    push qword ptr [w_bound]
    mov edi,offset wa_pattern
    mov qword ptr [w_bound],offset wa_pattern_end
    call wf_window_pattern
    mov rcx,rdi
    sub rcx,offset wa_pattern
    pop qword ptr [w_bound]
    pop rdi
    lea rax,[rcx+r15]
    cmp rax,[wf_size]
    jne .Lwf_other
    lea rsi,[wf_code+r15]
    push rdi
    mov edi,offset wa_pattern
    repe cmpsb
    pop rdi
    jne .Lwf_other
    ret
.Lwf_other:
    mov r10d,-1
    ret

wf_window_pattern:
    call wf_sum
    call wf_cell
    call wf_address
    call wf_input
    wb 0x37,0
    call wa_offset
    wb 0x7d
    call wf_input
    wb 0x7c,0x21
    mov eax,r8d
    call w_byte
    call wf_cursor
    wb 0x22,4,0x42,1,0x7c
    call wf_wrap
    jmp wf_result

wf_sum:
    wb 0x20
    mov eax,r8d
    jmp w_byte
wf_cursor:
    wb 0x20
    mov eax,r9d
    jmp w_byte
wf_address:
    call wf_cursor
    wb 0xa7,0x41,8,0x6c
    ret
wf_cell:
    call wf_address
    wb 0x29,0
    jmp wa_offset
wf_input:
    wb 0x20,3
    cmp r12d,8
    je 1f
    wb 0xac
1:  ret
wf_wrap:
    mov rax,r11
    call w_const
    wb 0x83,0x21
    mov eax,r9d
    jmp w_byte
wf_result:
    call wf_sum
    cmp r12d,8
    je 1f
    wb 0xa7
1:  ret

# The four readings are live only on the successful OR path. The first
# stays in local 3. The other three follow the two group control locals.
wf_lane:
    lea eax,[r13+rbx+8]
    test ebx,ebx
    jnz w_byte
    mov eax,3
    jmp w_byte

# Compute each index from the initial cursor. Even when the mask is
# zero or one, the previous store must precede the next private load.
wf_accept:
    xor ebx,ebx
1:  call wf_get_byte
    test ebx,ebx
    jz 2f
    wb 0x41
    lea eax,[rbx*8]
    call w_byte
    call wf_mask_byte
2:  wb 0x22
    lea eax,[r13+8]
    call w_byte
    call wf_limit
    wb 0x29,0
    call wa_offset
    wb 0x21,4,0x20
    call wf_lane
    cmp r12d,4
    jne 3f
    wb 0xac
3:  call wf_update
    call wf_store
    inc ebx
    cmp ebx,4
    jb 1b
    call wf_get_byte
    wb 0x41,32
    call wf_mask_byte
    jmp wf_set_byte

# The OR failed. If even the AND fails, no row can update the window.
# After a mixed group, try again after four rows. A second miss advances
# to the next 16-row boundary and a third to the next 256-row boundary.
# For 2048 rows after a sustained run, a pair of misses suffices to
# advance to the next 2048-row boundary. Clamp all spans to full groups.
wf_window:
    mov r14d,0x71
    call wf_reduce
    wb 4,0x40
    call wf_rejected
    wb 5
    # Group starts are multiples of 16 or 32 bytes. A mark at or
    # below this position is expired. Otherwise it is position +1 or +2.
    call wf_mark
    wb 0x20,1,0x4d,4,0x7f,0x20,1,0x41
    lea eax,[r12*4]
    call w_byte
    wb 0x6a
    mov ebx,1
    call wf_save_tag
    wb 5
    call wf_mark
    wb 0x20,1,0x41,1,0x6a,0x46     # mark == position + 1
    call wf_deadline
    wb 0x4f,0x71,4,0x7f           # and no recent sustained run
    wb 0x20,1,0x41
    mov rax,r12
    shl rax,4
    dec rax
    call w_signed
    wb 0x72,0x41,1,0x6a
    mov ebx,2
    call wf_save_tag
    wb 5
    call wf_extend
    wb 0x0b,0x0b,0x22
    lea eax,[r13+8]
    call w_byte
    wb 0x20,2
    call wf_limit
    wb 0x20,2,0x49,0x1b,0x21
    lea eax,[r13+8]
    call w_byte
    wb 3,0x40
    .rept 4
    call wf_replace
    .endr
    wb 0x20,1,0x41
    mov rax,r14
    call w_byte
    xor r14d,r14d
    wb 0x6a,0x22,1
    call wf_limit
    wb 0x49,0x0d,0,0x0b,0x0b
    ret

# Read the already matched unsigned upper-bound test. Only nonnegative
# signed LEBs of at most nine bytes qualify. The mask rejects values
# above the smallest all-ones bound covering the accepted range. When
# the threshold is not a power of two this can miss some rejections.
wf_high_mask:
    lea rsi,[wf_code+3]            # local.get 3, i64.const, then its payload
    cmp r12d,4
    jne 1f
    inc rsi                        # i64.extend_i32_s
1:  lea rdx,[wf_code+r15-8]       # comparison opcode
    sub rdx,rsi
    jbe .Lwf_no_mask
    cmp rdx,9
    ja .Lwf_no_mask
    test byte ptr [rsi+rdx-1],64
    jnz .Lwf_no_mask
    xor eax,eax
2:  dec edx
    movzx ecx,byte ptr [rsi+rdx]
    and ecx,127
    shl rax,7
    or rax,rcx
    test edx,edx
    jnz 2b
    cmp byte ptr [wf_code+r15-8],0x56
    je 3f
    sub rax,1                      # >= k accepts through k-1
    jc .Lwf_no_mask
3:  cmp r12d,4
    jne 4f
    cmp rax,0x7fffffff
    ja .Lwf_no_mask
4:  mov rbx,rax
    not rbx
    xor ecx,ecx
    test rax,rax
    jz 5f
    bsr rcx,rax
    inc ecx
5:  mov rax,-1
    shl rax,cl
    xor rbx,rax                     # zero only when the exact bound is a low mask
    stc
    ret
.Lwf_no_mask:
    clc
    ret

# Save the aligned scan start in the validity local. A rounded bound
# can only prove rejections. An exact bound also identifies valid rows.
wf_vector_prefix:
    mov r14,rax
    inc qword ptr [ws_vectors]
    wb 0x20,1,0x21
    lea eax,[r13+12]
    call w_byte
    wb 2,0x40,3,0x40
    test rbx,rbx
    jnz 1f
    # Scan whole blocks of eight rows. Reuse the inner loop on empty
    # blocks until the first hit, then again past the proposed stop.
    wb 2,0x40,3,0x40
    call wf_vector_end
    wb 0x20,2,0x4b,0x0d,3          # partial block exits both loops
    call wf_vector_bits
    wb 0x20,1
    call wf_valid
    wb 0x49,0x72,0x0d,1            # any hit or still before the marker
    call wf_eight_fill
    call wf_eight_next
    wb 6,0x0b,0x0b                 # exact end exits both retry choices
    call wf_vector_updates
    call wf_eight_next
    wb 4,0x0b,0x0b
    call wf_vector_end
    jmp 2f
1:  wb 0x20,1,0x41,32,0x6a,0x20,2,0x4b,0x0d,1
    call wf_vector_skip
    wb 0x20,1,0x41,32,0x6a,0x22,1,0x20,2,0x49,0x0d,0,0x0c,4,0x0b,0x0b
    wb 0x20,1,0x41,32,0x6a
2:  xor r14d,r14d
    call wf_limit
    wb 0x20,1
    call wf_valid
    wb 0x47,0x1b                    # short retry or the proposed scalar stop
    ret

wf_eight_next:
    call wf_vector_end
    wb 0x22,1,0x20,2,0x49,0x0d,0,0x0c
    ret
wf_vector_end:
    wb 0x20,1,0x41
    lea eax,[r12*8]
    call w_signed
    wb 0x6a
    ret

# Leave the comparison mask on the stack for i64. For i32, keep
# the loaded vector so the skip loop can compare paired minima.
wf_vector_source:
    wb 0x20,1,0xfd,0,0x44,1
    mov eax,ebx
    jmp w_byte
wf_vector_read:
    call wf_vector_source
    cmp r12d,4
    je 1f
    mov rax,r14
    call w_const
    wb 0xfd,0x12,0xfd,0x4e
    wb 0x42,0,0xfd,0x12,0xfd,0xd6,1
1:  ret

wf_vector_mask32:
    wb 0x41
    mov rax,r14
    not rax
    call w_signed
    wb 0xfd,0x11,0xfd,0x3e
    ret

wf_vector_skip:
    xor ebx,ebx
    call wf_vector_read
    mov ebx,16
    call wf_vector_read
    cmp r12d,4
    jne 1f
    wb 0xfd,0xb7,1                 # i32x4.min_u
    call wf_vector_mask32
    jmp 2f
1:  wb 0xfd,0x50                   # v128.or
2:  wb 0xfd,0x53,0x0d,1            # v128.any_true
    mov ebx,32
    jmp wf_vector_fill
wf_eight_fill:
    lea ebx,[r12*8]
    cmp r12d,4
    je wf_vector_fill
    # The matcher admitted a single signed LEB byte. Extend its sign
    # from bit six and repeat the exact word for a v128.const fill.
    movzx eax,byte ptr [wf_code+r15-4]
    shl rax,57
    sar rax,57
    push rax
    push rax
1:  call w_cursor_store
    wb 0xfd,0x0c
    mov rsi,rsp
    mov ecx,16
    call w_copy
    call wf_store_vector
    test ebx,ebx
    jnz 1b
    add rsp,16
    ret
wf_vector_fill:
1:  call w_cursor_store
    call wf_rejection
    wb 0xfd
    mov eax,0x11
    cmp r12d,4
    je 2f
    inc eax
2:  call w_byte
    call wf_store_vector
    test ebx,ebx
    jnz 1b
    ret
wf_store_vector:
    wb 0xfd,0x0b,0x44,1
    sub ebx,16
    mov eax,ebx
    jmp w_byte

# Assemble one bit per reading, in input order. Each half has four
# rows regardless of the public word width.
wf_vector_bits:
    xor ebx,ebx
    call wf_four_bits
    lea ebx,[r12*4]
    call wf_four_bits
    wb 0x41,4,0x74,0x72,0x22
    jmp wf_bit_local
wf_four_bits:
    cmp r12d,4
    jne 1f
    call wf_vector_read
    call wf_vector_mask32
    jmp 2f
1:  call wf_two_flags
    add ebx,16
    call wf_two_flags
    # Each flag is all zeros or all ones. Take its low 32 bits.
    wb 0xfd,0x0d,0,1,2,3,8,9,10,11,16,17,18,19,24,25,26,27
2:  wb 0xfd,0xa4,1                 # i32x4.bitmask
    ret
wf_two_flags:
    call wf_vector_source
    wb 0x41
    bsf rax,r14                    # exact high mask is nonzero
    call w_byte
    wb 0xfd,0xcd,1                 # i64x2.shr_u by the accepted bit count
    wb 0x42,0,0xfd,0x12,0xfd,0xd6,1
    ret

# Handle three adjacent matches directly. Other masks with more than
# two bits still leave the whole block for the individual loop.
wf_vector_updates:
    call wf_get_bits
    wb 0x69,0x41,2,0x4b,4,0x40
    call wf_get_bits
    call wf_get_bits
    wb 0x68,0x76,0x41,7,0x47,0x0d,2
    # Keep the first two addresses and results on the Wasm stack.
    # Each replacement must be visible to the next private lookup.
    wb 0x20,1
    call wf_get_bits
    wb 0x68
    call wf_vector_load
    call wf_pending_result
    call wf_following_row
    call wf_pending_result
    call wf_following_row
    call wf_last_result
    call wf_vector_store
    call wf_vector_store
    wb 5
    wb 0x20,1
    call wf_get_bits
    wb 0x68,0x41,7,0x71            # ctz(0) & 7 selects row zero
    call wf_vector_load
    call wf_vector_cell
    wb 0x20,4
    call wf_get_bits
    wb 0x1b                        # empty block writes the old cell back
    call wf_save_cell
    call wf_new_sum
    call wf_rejection
    call wf_get_bits
    wb 0x1b
    call wf_get_byte
    wb 0x41,8,0x41,0
    call wf_get_bits
    wb 0x1b                        # advance by eight bytes or zero
    call wf_mask_byte
    call wf_set_byte
    call wf_get_bits
    wb 0x69,0x41,2,0x46,4,0x40
    wb 0x20,1,0x41,31
    call wf_get_bits
    wb 0x67,0x6b                   # last set bit = 31 - clz(bits)
    call wf_vector_load
    call wf_last_result
    wb 5
    call wf_eight_fill
    wb 0x0b
    call wf_vector_store
    wb 0x0b
    # The last byte before the proposed stop is odd. It cannot be
    # mistaken for the aligned start when choosing a short retry.
    call wf_limit
    wb 0x41,1,0x6b,0x21
    lea eax,[r13+12]
    jmp w_byte

wf_pending_result:
    call wf_commit_row
    jmp wf_step_row
wf_last_result:
    call wf_eight_fill
    call wf_commit_row
    call wf_vector_store
wf_step_row:
    call wf_get_byte
    wb 0x41,8
    call wf_mask_byte
    jmp wf_set_byte
wf_commit_row:
    call wf_vector_cell
    call wf_save_cell
    jmp wf_new_sum

wf_following_row:
    call wf_valid
    wb 0x41
    mov eax,r12d
    call w_byte
    jmp wf_row_address

# All input loads precede the public fill. A split map writes one
# input length further on. The marker is free until the block finishes.
wf_vector_load:
    wb 0x41
    bsf eax,r12d
    call w_byte
    wb 0x74
wf_row_address:
    wb 0x6a,0x22
    lea eax,[r13+12]
    call w_byte
    mov eax,0x28
    call w_map_memarg
    wb 0,0x21,3
    call wf_valid
    cmp qword ptr [w_preserve],0
    je 1f
    wb 0x20,0,0x6a
1:  ret
wf_vector_cell:
    call wf_get_byte
    wb 0x29,0
    call wa_offset
    wb 0x21,4
    call wf_get_byte
    jmp wf_input
wf_vector_store:
    mov eax,0x36
    call w_map_memarg
    wb 0
    ret

wf_get_bits:
    wb 0x20
wf_bit_local:
    lea eax,[r13+7]
    jmp w_byte

# The original cursor local is free between the two conversions.
# High half is the tagged next position, low half is the deadline.
wf_mark:
    call wf_cursor
    wb 0x42,32,0x88,0xa7
    ret
wf_deadline:
    wb 0x20,1
    call wf_cursor
    wb 0xa7
    ret

# Preserve the deadline. A clamped span has no successor.
wf_save_tag:
    wb 0x22
    lea eax,[r13+8]
    call w_byte
    wb 0x41
    mov eax,ebx
    call w_byte
    wb 0x6a,0xad,0x42,32,0x86
    call wf_cursor
    wb 0xa7,0xad,0x84
    call wf_remember
    jmp wf_limit
wf_remember:
    wb 0x21
    mov eax,r9d
    jmp w_byte

# Round to the next 256 or 2048 rows and start a fresh deadline.
# The zero extension also clears the old mark in the high half.
wf_extend:
    wb 0x20,1,0x41
    mov rax,r12
    shl rax,11
    dec rax
    call w_signed
    wb 0x41
    mov rax,r12
    shl rax,8
    dec rax
    call w_signed
    call wf_deadline
    wb 0x49,0x1b,0x72,0x41,1,0x6a,0x22
    lea eax,[r13+8]
    call w_byte
    wb 0x41
    mov rax,r12
    shl rax,11
    call w_signed
    wb 0x6a,0xad
    call wf_remember
    cmp qword ptr [w_simd],0
    je wf_limit
    call wf_high_mask
    jnc wf_limit
    jmp wf_vector_prefix

# The four rejected rows have no remaining effects. Write two i32
# results per store or one i64. Then check another 32 bytes at a time
# with AND alone. Exit without consuming a group on any uncertainty.
wf_rejected:
    lea r14,[r12*4]
    call wf_reject_stores
    wb 2,0x40,3,0x40
    wb 0x20,1,0x41,32,0x6a,0x20,2,0x4b,0x0d,1
    xor ebx,ebx
1:  wb 0x20,1
    mov eax,0x29
    call w_map_opcode
    mov eax,ebx
    call w_byte
    test ebx,ebx
    jz 2f
    wb 0x83
2:  add ebx,8
    cmp ebx,32
    jb 1b
    cmp r12d,4
    jne 1f
    # AND the low and high halves before the original sign extension.
    wb 0x22,4,0x20,4,0x42,32,0x88,0x83,0xa7
1:  call wf_compare
    wb 0x45,0x0d,1
    mov r14d,32
    call wf_reject_stores
    wb 0x0c,0,0x0b,0x0b
    ret

wf_reject_stores:
    mov ebx,r14d
1:  call w_cursor_store
    cmp r12d,4
    jne 2f
    # The guard matcher admitted a single signed LEB byte. Extend
    # from bit six to bit 31, then repeat the exact low word twice.
    movzx eax,byte ptr [wf_code+r15-4]
    shl eax,25
    sar eax,25
    mov edx,eax
    shl rax,32
    or rax,rdx
    call w_const
    jmp 3f
2:  call wf_rejection
3:  mov eax,0x37
    call w_map_opcode
    sub ebx,8
    mov eax,ebx
    call w_byte
    test ebx,ebx
    jnz 1b
    jmp wf_advance

# Keep the private offset in bytes throughout the loop. A rejected
# reading stores back its old cell and advances by zero. Complement
# the comparison itself, preserving the sign extension and literal.
wf_replace:
    call wf_get_byte
    wb 0x20,1
    mov eax,0x28
    call w_map_memarg
    mov rax,r14
    call w_byte
    wb 0x22,3
    cmp r12d,4
    jne 1f
    wb 0xac
1:  call wf_get_byte
    wb 0x29,0
    call wa_offset
    wb 0x22,4,0x20,3
    mov esi,offset wf_code+2
    lea rcx,[r15-10]
    call w_copy
    mov eax,0x58                   # i64.gt_u becomes i64.le_u
    cmp byte ptr [wf_code+r15-8],0x56
    je 2f
    mov eax,0x54                   # i64.ge_u becomes i64.lt_u
2:  call w_byte
    wb 0x22
    lea eax,[r13+12]
    call w_byte
    wb 0x1b
    call wf_update
    call wf_rejection
    call wf_valid
    wb 0x1b
    call wf_store
    call wf_get_byte
    call wf_valid
    wb 0x41,3,0x74
    call wf_mask_byte
wf_set_byte:
    wb 0x21
    jmp wf_byte_local
wf_mask_byte:
    wb 0x6a,0x41
    lea rax,[r11*8]
    movsxd rax,eax
    call w_signed
    wb 0x71
    ret
wf_get_byte:
    wb 0x20
wf_byte_local:
    lea eax,[r13+13]
    jmp w_byte

# With the private address and new word on the stack, commit the cell
# and leave the output address and updated total ready for the caller.
wf_save_cell:
    wb 0x22,5,0x37,0
    jmp wa_offset
wf_update:
    call wf_save_cell
    call w_cursor_store
wf_new_sum:
    call wf_sum
    wb 0x20,5,0x20,4,0x7d,0x7c,0x22
    mov eax,r8d
    call w_byte
    cmp r12d,4
    je 1f
    ret
1:  wb 0xa7
    ret
wf_store:
    mov eax,0x36
    call w_map_memarg
    mov rax,r14
    call w_byte
    add r14,r12
    ret
wf_limit:
    wb 0x20
    lea eax,[r13+8]
    jmp w_byte
wf_valid:
    wb 0x20
    lea eax,[r13+12]
    jmp w_byte
wf_rejection:
    lea rsi,[wf_code+r15-5]
    mov ecx,2
    jmp w_copy
