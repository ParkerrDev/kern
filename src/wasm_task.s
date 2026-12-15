.bss
.balign 8
ws_scaled_start: .quad 0
ws_scaled_end: .quad 0
ws_stride: .quad 0
ws_scaled_local: .quad 0
ws_store_end: .quad 0
.text
# Task arithmetic is checked at execution. The parser has already
# established equal operand types. Temporaries 0..2 have no user names.
w_task_positive:
    wt 0x22,0
    wb 0x42,0,0x53
    ws_trap
    wt 0x20,0
    ret
w_task_neg:
    wt 0x22,0
    mov rax,0x8000000000000000
    call w_const
    wb 0x51
    ws_trap
    wb 0x42,0
    wt 0x20,0
    wb 0x7d
    ret
w_task_binary:
    mov r11,r8                    # keep the right shape through opcode lookup
    mov r8,r13
    sub r8,offset operators+64
    shr r8,5
    cmp r8,10
    ja large
    movzx eax,byte ptr [w_ops+r8]
    cmp r8,6
    jae .Lws_math
    cmp r12,UWORD
    jne 1f
    cmp al,0x53
    jb 1f
    inc al
1:  call w_byte
    jmp ws_predicate
.Lws_math:
    cmp r8,9
    jb .Lws_product
    cmp r12,UWORD
    jne 1f
    inc al
    jmp w_byte
1:  cmp r8,9
    je w_byte                   # i64.div_s traps on MIN / -1
    # i64.rem_s does not trap on MIN % -1. Kern requires a fault.
    wt 0x21,1
    wt 0x22,0
    mov rax,0x8000000000000000
    call w_const
    wb 0x51
    wt 0x20,1
    wb 0x42,127,0x51,0x71
    ws_trap
    wt 0x20,0
    wt 0x20,1
    wb 0x81
    ret
.Lws_product:
    # Only use a literal when it spans the complete right expression.
    cmp r15,[w_atom_start]
    jne .Lws_general
    cmp rdi,[w_atom_end]
    jne .Lws_general
    cmp byte ptr [r15],0x42
    jne .Lws_general
    mov r9,[w_literal_value]
    cmp r8,8
    je .Lws_scale
    # Immediately after a checked indexed store, its local is below
    # the storage limit. Only the adjacent local.get, const 1 qualifies.
    cmp r8,6
    jne 1f
    cmp r9,1
    jne 1f
    mov rcx,[w_pair]
    test rcx,rcx
    jz 1f
    cmp rcx,[ws_store_end]
    jne 1f
    lea rdx,[rcx+2]
    cmp r15,rdx
    jne 1f
    cmp byte ptr [rcx],0x20
    jne 1f
    movzx eax,byte ptr [rcx+1]
    cmp rax,[ws_scaled_local]
    jne 1f
    wb 0x7c
    ret
1:  # For a fixed addend, checking the result against the original
    # word detects overflow. Reverse the comparison for subtraction
    # and for negative signed addends.
    mov rdi,r15
    test r9,r9
    jz .Lws_noop
    wt 0x22,0
    mov rax,r9
    call w_const
    mov al,[w_ops+r8]
    call w_byte
    push rdi
    wt 0x22,2
    wt 0x20,0
    mov al,0x53
    cmp r12,UWORD
    je 1f
    test r9,r9
    jns 2f
    add al,2
    jmp 2f
1:  inc al
2:  cmp r8,7
    jne 3f
    cmp al,0x55
    je 4f
    add al,2
    jmp 3f
4:  sub al,2
3:  call w_byte
    ws_trap
    wt 0x20,2
    pop rdx
    # The sum is already on the stack at the beginning of this check.
    # For nonnegative k, x + k fits if unsigned x <= MAX - k.
    cmp r8,6
    jne .Lws_noop
    test r9,r9
    js .Lws_noop
    mov rax,0x7fffffffffffffff
    cmp r12,UWORD
    jne 1f
    mov rax,-1
1:  sub rax,r9
    mov rsi,r15
    jmp ws_record_range
.Lws_noop:
    ret
.Lws_scale:
    test r9,r9
    jle .Lws_general
    mov rdi,r15
    cmp r9,1
    je .Lws_noop
    # For positive k the exact legal input interval [lo,hi] is
    # [MIN/k,MAX/k] with truncation toward zero. Modulo subtraction
    # reduces membership to one unsigned test, (x-lo) <= hi-lo.
    wt 0x22,0
    mov rax,-1
    xor r10d,r10d
    cmp r12,UWORD
    je 1f
    mov rax,0x8000000000000000
    cqo
    idiv r9
    mov r10,rax
    call w_const
    wb 0x7d
    mov rax,0x7fffffffffffffff
1:  xor edx,edx
    div r9
    sub rax,r10
    call w_const
    wb 0x56
    ws_trap
    wt 0x20,0
    mov rax,r9
    call w_const
    wb 0x7e
    # Retain the ordinary checked multiply unless a complete word
    # offset ends here. Require a single local read and a positive
    # signed stride representable as an i32.
    test r12,r12
    jnz 2f
    cmp r9,0x7fffffff
    ja 2f
    mov rcx,[w_pair]
    add rcx,2
    cmp rcx,r15
    jne 2f
    cmp byte ptr [r15-2],0x20
    jne 2f
    movzx eax,byte ptr [r15-1]
    mov [ws_scaled_local],rax
    mov [ws_stride],r9
    mov [ws_scaled_start],r15
    mov [ws_scaled_end],rdi
2:  ret
.Lws_general:
    # A nonnegative addend can only overflow above INT64_MAX. Compare
    # the wrapped sum with the other operand. Both operands are already
    # evaluated in source order, including any effects or traps.
    cmp r8,6
    jne .Lws_unproven
    test r12,r12
    jnz .Lws_unproven
    cmp r9,T_WASM_NONNEG
    je .Lws_left
    cmp r9,T_WASM_U32
    je .Lws_left
    cmp r11,T_WASM_NONNEG
    je .Lws_right
    cmp r11,T_WASM_U32
    jne .Lws_unproven
.Lws_right:
    wt 0x21,1
    wt 0x22,0
    wt 0x20,1
    wb 0x7c
    wt 0x22,2
    wt 0x20,0
    jmp .Lws_compare
.Lws_left:
    wt 0x22,1
    wb 0x7c
    wt 0x22,2
    wt 0x20,1
.Lws_compare:
    wb 0x53
    jmp .Lws_test
.Lws_unproven:
    # A known nonnegative right operand needs just a signed comparison
    # of the wrapped result against the left operand. Defer the decision
    # for private storage until every possible writer has been seen.
    mov r10d,-1
    cmp qword ptr [w_state],0
    je 1f
    cmp r8,8
    je 1f
    cmp r12,UWORD
    je 1f
    mov r10,[ws_word_slot]
    cmp rdi,[ws_word_end]
    je 1f
    mov r10,[ws_read_slot]
    cmp rdi,[ws_read_end]
    je 1f
    call ws_rhs_max
    mov r10d,-1
    test rcx,rcx
    js 1f
    mov r10d,4
1:  wt 0x21,1
    wt 0x22,0
    wt 0x20,1
    mov al,[w_ops+r8]
    call w_byte
    cmp r8,8
    jne .Lws_add
    wt 0x21,2
    # Product / right must recover left unless right was zero.
    wt 0x20,1
    wb 0x42,0,0x52,0x04,0x40
    wt 0x20,2
    wt 0x20,1
    mov al,0x7f
    cmp r12,UWORD
    jne 1f
    inc al
1:  call w_byte
    wt 0x20,0
    wb 0x52
    ws_trap
    call w_end
    jmp .Lws_result
.Lws_add:
    cmp qword ptr [w_state],0
    je 1f
    wt 0x22,2                    # tee the result for the check and return
    jmp 2f
1:  wt 0x21,2
    wt 0x20,2
2:  wt 0x20,0
    cmp r12,UWORD
    jne .Lws_signed
    mov al,0x54                  # addition wrapped if result < left
    cmp r8,6
    je 1f
    mov al,0x56                  # subtraction wrapped if result > left
1:  call w_byte
    jmp .Lws_test
.Lws_signed:
    push rdi
    # Overflow if result and left differ in sign, and either result
    # (addition) or left (subtraction) differs in sign from right.
    wb 0x85
    cmp r8,6
    jne 1f
    wt 0x20,2
    jmp 2f
1:  wt 0x20,0
2:  wt 0x20,1
    wb 0x85,0x83,0x42,0,0x53
    pop rdx
    cmp r10d,-1
    je .Lws_test
    mov eax,0x53                 # sum < left
    cmp r8,6
    je 1f
    mov eax,0x55                 # difference > left
1:  shl rax,32
    lea rcx,[rax+r10]
    mov rax,0x7fffffffffffffff
    call ws_queue_range
.Lws_test:
    ws_trap
.Lws_result:
    wt 0x20,2
    ret

# Return a fact only about this complete expression. In particular,
# shifting by zero preserves the sign and checked shl may be negative.
# A literal one has shape 7. Shape 8 holds a signed 32-bit literal.
w_task_word_shape:
    mov rax,r13
    test r13,r13
    jnz 3f
    cmp r12,T_BIT
    je 1f
    cmp r12,T_USHR
    jne 3f
    cmp r8,7
    je 2f
    cmp r8d,8
    jne 3f
    shr r8,32
    dec r8d
    cmp r8d,62
    jbe 2f
    jmp 3f
1:  cmp rbx,T_WASM_NONNEG
    je 2f
    cmp rbx,T_WASM_U32
    je 2f
    cmp r8,T_WASM_NONNEG
    je 2f
    cmp r8,T_WASM_U32
    jne 3f
2:  mov r8d,T_WASM_NONNEG
    ret
3:  xor r8d,r8d
    ret

w_task_complement:
    wb 0x42,127,0x85
    ret
w_task_word:
    cmp r12,T_SHL
    jb 3f
    cmp r12,T_USHR
    ja 3f
    wt 0x22,1
    wb 0x42,63,0x56
    ws_trap
    mov r9b,0x88
    cmp r13,UWORD
    je 1f
    cmp r12,T_USHR
    je 1f
    mov r9b,0x87
1:  cmp r12,T_SHL
    je 2f
    wt 0x20,1
    mov al,r9b
    jmp w_byte
2:  # Checked left shift round-trips through a same-signedness right shift.
    wt 0x22,0
    wt 0x20,1
    wb 0x86
    wt 0x22,2
    wt 0x20,1
    mov al,r9b
    call w_byte
    wt 0x20,0
    wb 0x52
    ws_trap
    jmp .Lws_result
3:  mov al,0x83
    cmp r12,T_BIT
    je ws_mask
    lea rcx,[r12-T_BOR]
    cmp rcx,5
    ja stream_policy
    mov al,[ws_word_ops+rcx]
    jmp w_byte
.section .rodata
ws_word_ops: .byte 0x84,0x85,0,0x7c,0x7d,0x7e
ws_loads: .byte 0x31,0x30,0x33,0x32,0x35,0x34,0x29,0x29
ws_stores: .byte 0x3c,0x3d,0x3e,0x37
ws_shift: .byte 56,56,48,48,32,32
.text
w_task_row_count:
    wt 0x22,0
    mov rax,[rbx+F_COUNT]
    call w_const
    wb 0x56                        # i64.gt_u
    ws_trap
    wt 0x20,0
    mov rax,[r12+L_SIZE]
    call w_const
    wb 0x7e                        # i64.mul
    ret
w_task_base:
    # An adapter receiving a pointer can potentially write any element.
    cmp qword ptr [rbx+T_KIND],T_WORDS
    jne 1f
    mov rax,[rbx+T_STORAGE]
    shr rax,1
    cmp rax,WS_WORD_SLOTS
    jae 1f
    mov qword ptr [ws_max+40+rax*8],-1
1:  mov rax,[rbx+F_CODE]
    jmp w_const
# Task libraries have no descriptors. Use the four free i64 stream
# globals for scalars in storage slots 0..3. Aliases inherit T_STORAGE
# (two permission bits per slot), so the same value has one location.
w_task_global:
    cmp qword ptr [w_state],0
    je 1f
    cmp qword ptr [rbx+T_STORAGE],8
    jae 1f
    wb 0x23
    mov rax,[rbx+T_STORAGE]
    shr rax,1
    call w_byte
    mov [ws_read_end],rdi
    mov [ws_read_slot],rax
    ret
1:  wb 0x41,0,0x29,3
    mov rax,[rbx+F_CODE]
    jmp w_unsigned
w_task_set:
    call wf_storage
    cmp qword ptr [w_state],0
    je 1f
    cmp qword ptr [rbx+T_STORAGE],8
    jae 1f
    call ws_track_write
    wb 0x24
    jmp w_byte
1:  wt 0x21,0
    wb 0x41,0
    wt 0x20,0
    wb 0x37,3
    mov rax,[rbx+F_CODE]
    jmp w_unsigned

# R8 = stride, R9 = exclusive index limit, R10 = static displacement,
# R11 = field kind (unsigned then signed at each width), RSI = store.
w_task_get:
    xor esi,esi
    call .Lws_buffer
    mov eax,4                     # byte loads are zero-extended
    cmp qword ptr [rbx+T_KIND],T_BUF
    je 1f
    mov rax,[rbx+T_STORAGE]
    shr rax,1
    cmp rax,WS_WORD_SLOTS
    jae 2f
    add rax,5
1:  mov [ws_word_slot],rax
    mov [ws_word_end],rdi
2:  ret
w_task_put:
    call wf_storage
    call ws_word_write
    mov esi,1
.Lws_buffer:
    mov r8d,1
    mov r9,[rbx+F_COUNT]
    mov r10,[rbx+F_CODE]
    xor r11d,r11d
    # For an indexed store r15 is the start of the RHS. Use the index
    # evaluated before it, even when the RHS changes the same variable.
    mov rax,rdi
    test esi,esi
    cmovnz rax,r15
    cmp qword ptr [rbx+T_KIND],T_BUF
    je .Lws_access
    mov r8d,8
    mov r11d,6
    jmp .Lws_access
w_task_field_read:
    xor esi,esi
    jmp .Lws_field
w_task_field_write:
    mov esi,1
.Lws_field:
    mov r8,[rbx+T_SORT]
    mov r8,[r8+L_SIZE]
    mov r9,[rbx+F_COUNT]
    mov r10,r14
    mov r11,r12
    xor eax,eax
    jmp .Lws_access
# For offset i*k and R valid starting positions, the exact test is
# unsigned i < ceil(R/k). A passing product fits the 512 MiB memory
# budget. The test consumes i, and the address re-reads the same local.
ws_scaled_check:
    mov rcx,[ws_stride]
    lea rax,[rcx+r13-1]
    xor edx,edx
    div rcx
    call w_const
    wb 0x5a
    ws_trap
    ret
ws_scaled_address:
    wb 0x20
    mov rax,[ws_scaled_local]
    call w_byte
    wb 0xa7,0x41
    mov rax,[ws_stride]
    call w_signed
    wb 0x6c
    mov r10,[rbx+F_CODE]
    mov r11d,4
    cmp r12,T_LOAD32
    jae 1f
    mov r11d,6
1:  ret

w_task_word_load:
    cmp rdi,[ws_scaled_end]
    jne 1f
    # Rewinding lets a later expression end at the old cursor.
    # Consume the candidate before shortening the checked offset.
    mov qword ptr [ws_scaled_end],0
    mov rdi,[ws_scaled_start]
    call ws_scaled_check
    call ws_scaled_address
    mov al,[ws_loads+r11]
    jmp .Lws_offset
1:  xor esi,esi
    jmp .Lws_word
w_task_word_store:
    cmp r15,[ws_scaled_end]
    jne .Lws_plain_store
    # The bounds test may precede only an effect-free RHS. Require
    # an entire local or literal, or a complete read-only count whose
    # three arguments were local reads. Preserve all other fault order.
    cmp r15,[w_atom_start]
    jne 1f
    cmp rdi,[w_atom_end]
    je .Lws_scaled_store
1:  cmp r14,T_WASM_U32
    jne .Lws_plain_store
    cmp rdi,[ws_simple_count]
    jne .Lws_plain_store
.Lws_scaled_store:
    # Replace just the signed multiplication sequence. The linker
    # omits its unused tail so helper and return sites never move.
    cmp qword ptr [ws_range_size],WS_RANGE_LIMIT
    jae .Lws_plain_store
    push rdi
    mov rdi,[ws_scaled_start]
    call ws_scaled_check
    mov rdx,rdi
    mov rdi,r15
    cmp rdx,rdi
    jae large
    mov ecx,4                     # unconditional, established here
    mov rax,-1
    call ws_queue_range
    pop rdi
    wt 0x21,1
    call ws_scaled_address
    mov esi,1
    cmp r14,T_WASM_U32
    jne 1f
    inc esi
1:  call .Lws_store
    mov [ws_store_end],rdi
    ret
.Lws_plain_store:
    mov esi,1
    # load32 zero extends. A checked count cannot exceed its buffer
    # (at most 512 MiB). Retain the target check for both shapes.
    cmp r14,T_WASM_U32
    jne .Lws_word
    mov esi,2
.Lws_word:
    mov r8d,1
    mov r9,r13
    mov r10,[rbx+F_CODE]
    mov r11d,4
    xor eax,eax
    cmp r12,T_LOAD32
    jae .Lws_access
    mov r11d,6
.Lws_access:
    # Perform both target and value checks after evaluating the RHS.
    # Store intent is preserved across wb, which overwrites RSI.
    push rsi
    push rax
    test esi,esi
    jz 1f
    wt 0x21,1
1:  push rdi
    wt 0x22,0
    mov rax,r9
    call w_const
    wb 0x5a
    ws_trap
    wt 0x20,0
    pop rdx
    pop rsi
    lea rax,[r9-1]
    call ws_record_range
    wb 0xa7
    cmp r8,1
    je 2f
    wb 0x41
    mov rax,r8
    call w_signed
    wb 0x6c
2:  pop rsi
    test esi,esi
    jnz .Lws_store
    mov al,[ws_loads+r11]
    jmp .Lws_offset
.Lws_store:
    cmp esi,2                     # result already fits store32
    je 1f
    cmp r11,6
    jae 1f
    wt 0x20,1
    movzx eax,byte ptr [ws_shift+r11]
    call w_const
    wb 0x86
    movzx eax,byte ptr [ws_shift+r11]
    call w_const
    mov al,0x88
    test r11b,1
    jz 2f
    dec al
2:  call w_byte
    wt 0x20,1
    wb 0x52
    ws_trap
1:  wt 0x20,1
    shr r11,1
    mov al,[ws_stores+r11]
.Lws_offset:
    call w_byte
    wb 0
    mov rax,r10
    jmp w_unsigned
