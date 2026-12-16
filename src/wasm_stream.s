# Standalone stream modules share the checked task parser. All procedure
# parameters, slots and results are i64 words, including IEEE encodings.
# The linker emits private helpers only when called. The stream wrappers
# share the input and output cursors and quotas in globals 0..3.
# Global 4 is the storage end. Optional globals follow in order for signed
# errors, the chunk session seal and the direct input buffer's base and size.
.bss
ws_table_bytes: .quad 0
ws_last_list: .quad 0
ws_first: .quad 0
ws_last: .quad 0
ws_needed: .quad 0
# Inline variable lengths below this limit. The specialized helper
# requires at least 128 bytes. Any general call keeps the full helper.
.equ WS_COUNT_LIMIT,256
ws_general_count: .quad 0
ws_single_count: .quad 0         # candidate procedure, zero after a second site
ws_inline_count: .quad 0         # confirmed by the linker after all procedures
# Linker-only variant of write for a direct chunk's final statement.
.equ WS_TAIL_WRITE,TA_DROPBEFORE+1
ws_writes: .quad 0
ws_slice: .quad 0
.equ WS_RETURN,WS_TAIL_WRITE+1
ws_internal: .skip F_MAX/8
ws_indices: .skip (TA_FINDRUN+1)*4
.balign 8
ws_pack_table: .quad 0
# Native adapter IDs extend beyond the stream linker's 64-bit bitmap.
# Slots 57 and 58 are private to this linker, next to find_skip at 56.
.equ WS_CRCBYTES,57
.equ WS_WORDSPANS,58
ws_crc_address: .quad 0
ws_vectors: .quad 0
ws_errors: .quad 0
ws_return_end: .quad 0
ws_length_end: .quad 0
ws_literal_length: .quad 0
ws_length_local: .quad 0
ws_loop_depth: .quad 0
ws_local_max: .skip 128*8
ws_start_end: .quad 0
ws_start_max: .quad 0
ws_simple_count: .quad 0
.text
.macro ws_begin arity,locals=0
    mov rax,[w_count]
    cmp rax,F_MAX
    jae large
    shl rax,4
    mov [w_meta+rax],rdi
    mov edx,\arity
    mov [w_meta+rax+8],edx
    mov dword ptr [w_meta+rax+12],\locals
.endm
.macro ws_end
    call w_end
    inc qword ptr [w_count]
    mov rax,[w_count]
    shl rax,4
    mov [w_meta+rax],rdi
.endm
.macro ws_trap
    wb 0x04,0x40,0,0x0b
.endm
# A chunk procedure can now have index zero.
w_stream_init:
    mov qword ptr [ws_loop_depth],0
    cmp qword ptr [w_count],0
    jne stream_policy
    mov qword ptr [ws_chunk_index],-1
    ret

# A directly initialized let has its own frame slot for this procedure.
# Deferred bindings, mutable locals and parameters retain the full range.
# The short inline path can only reference single-byte local indices.
w_task_binding:
    cmp r12,LET
    jne 1f
    cmp rdi,[ws_mask_end]
    jne 1f
    neg rax
    shr rax,3
    add rax,[w_arity]
    add rax,2
    cmp rax,128
    jae 1f
    mov rcx,[ws_mask_max]
    mov [ws_local_max+rax*8],rcx
1:  ret

# t_builtin passes the start of each complete integer operand in rdi.
# countbyte is slot 18 in t_args. Its hidden extent makes the length
# operand four and the key five. A nested call in the key can overwrite
# this candidate, so insist on the original boundary after parsing it.
ws_argument:
    cmp r12,18
    jne push_result
    cmp r14,3
    je .Lws_start
    cmp r14,5
    je .Lws_key
    cmp r14,4
    jne push_result
    mov qword ptr [ws_length_end],0
    cmp rdi,[w_atom_start]
    jne push_result
    mov rax,[code_end]
    cmp rax,[w_atom_end]
    jne push_result
    mov qword ptr [ws_length_local],0
    cmp byte ptr [rdi],0x20          # local.get
    jne 1f
    lea rcx,[rdi+2]
    cmp rax,rcx
    jne push_result
    mov [ws_length_end],rax
    mov qword ptr [ws_length_local],1
    jmp push_result
1:  cmp byte ptr [rdi],0x42          # i64.const
    jne push_result
    mov [ws_length_end],rax
    mov rax,[w_literal_value]
    mov [ws_literal_length],rax
    jmp push_result
.Lws_start:
    mov qword ptr [ws_start_end],0
    cmp rdi,[w_atom_start]
    jne push_result
    lea rax,[rdi+2]
    cmp rax,[code_end]
    jne push_result
    cmp rax,[w_atom_end]
    jne push_result
    cmp byte ptr [rdi],0x20
    jne push_result
    mov [ws_start_end],rax
    movzx ecx,byte ptr [rdi+1]
    mov rax,[ws_local_max+rcx*8]
    mov [ws_start_max],rax
    jmp push_result
.Lws_key:
    cmp rdi,[ws_length_end]
    je push_result
    mov qword ptr [ws_length_end],0
    jmp push_result

# Count a fixed short slice in the caller. Preserve argument evaluation,
# check the entire slice and the byte key at full width before any load.
ws_short_count:
    inc qword ptr [ws_vectors]
    wt 0x21,2                       # key
    wt 0x21,0                       # length
    wt 0x21,1                       # start
    wt 0x20,0
    wb 0x7d                         # capacity - length, proven nonnegative
    wt 0x20,1
    wb 0x54                         # last valid start < start
    wt 0x20,2
    wb 0x42,0xff,1,0x56,0x72        # or key > 255
    ws_trap
    wt 0x20,1
    wb 0x7c
    wt 0x22,0                       # base + start
    xor r11d,r11d
    jmp .Lws_load
.Lws_group:
    wt 0x20,0
.Lws_load:
    wb 0xa7,0xfd,0,0                # wrap, v128.load align=1
    lea rax,[r10-16]
    cmp rax,r11
    cmova rax,r11                   # final partial group ends at length
    call w_byte                     # offset <= 112, one unsigned LEB byte
    wt 0x20,2
    wb 0xa7,0xfd,15,0xfd,35,0xfd,100 # splat, eq, bitmask
    add r11,16
    cmp r11,r10
    jbe 1f
    wb 0x41
    mov rax,r11
    sub rax,r10
    call w_byte
    wb 0x76                         # skip already counted low lanes
1:  wb 0x69                         # popcnt
    cmp r11,16
    je 2f
    wb 0x6a
2:  cmp r11,r10
    jb .Lws_group
    wb 0xad
    jmp w_invalidate

# A variable-length call inside a loop can reuse the length and key
# when both operands are single local reads. Reject longer encodings,
# nested expressions and all other instructions. The start, including
# any call that computes it, remains on the stack and runs exactly once.
ws_variable_count:
    cmp qword ptr [ws_loop_depth],0
    je .Lws_generic
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne .Lws_generic
    cmp qword ptr [rbx+F_COUNT],16
    jb .Lws_generic
    cmp qword ptr [rbx+F_CODE],16     # suffix uses base - 16
    jb .Lws_generic
    mov rcx,[ws_length_end]
    cmp rcx,[w_atom_start]
    jne .Lws_generic
    cmp rdi,[w_atom_end]
    jne .Lws_generic
    lea rdx,[rcx+2]
    cmp rdi,rdx
    jne .Lws_generic
    cmp byte ptr [rcx],0x20
    jne .Lws_generic
    movzx r10d,byte ptr [rcx-1]      # length local
    movzx r11d,byte ptr [rcx+1]      # key local
    lea rdi,[rcx-2]
    wt 0x21,0                        # start
    wb 0x1a,0x1a                     # known capacity and base
    # A buffer or length mask below 256 rules out a valid long field.
    # Check the length before subtracting it from capacity.
    mov r9,[ws_local_max+r10*8]
    cmp r9,WS_COUNT_LIMIT-1
    jbe .Lws_no_long
    cmp qword ptr [rbx+F_COUNT],WS_COUNT_LIMIT-1
    ja .Lws_dynamic_length
.Lws_no_long:
    inc qword ptr [ws_vectors]
    cmp r9,[rbx+F_COUNT]
    jbe .Lws_bounded
    mov r9,[rbx+F_COUNT]
    call ws_get_length
    lea rax,[r9+1]
    call w_const
    wb 0x5a
    ws_trap
.Lws_bounded:
    call ws_count_checks
    cmp r9,16
    jae 1f
    call ws_count_small
    jmp .Lws_count_done
1:  call ws_count_short
    jmp .Lws_count_done
.Lws_dynamic_length:
    # With capacity >= 256, one unsigned test of length - 16
    # selects exactly [16,255], before narrowing any operands.
    call ws_get_length
    wb 0x42,16,0x7d
    mov eax,WS_COUNT_LIMIT-16
    call w_const
    wb 0x5a,0x04,0x7e
    call ws_get_length
    mov eax,WS_COUNT_LIMIT
    call w_const
    wb 0x5a,0x04,0x7e              # unsigned length >= 256
    mov rax,[rbx+F_CODE]
    call w_const
    mov rax,[rbx+F_COUNT]
    call w_const
    wt 0x20,0
    call ws_get_length
    call ws_get_key
    xor eax,eax
    bt qword ptr [ws_needed],19
    jc 1f
    mov rax,[w_count]
    shl rax,4
    add rax,offset w_meta
1:  mov [ws_single_count],rax
    mov eax,19
    call .Lws_request                # unsigned length >= 256
    wb 0x05                       # outside [16,255] and below 256
    mov r9d,15
    call ws_count_checks
    call ws_count_small
    wb 0x0b,0x05
    mov r9d,WS_COUNT_LIMIT-1
    call ws_count_checks
    call ws_count_complete
    call ws_count_vectors
    wb 0x0b,0x0b
.Lws_count_done:
    mov rcx,[ws_start_end]
    add rcx,2
    cmp rcx,[ws_length_end]
    jne 1f
    mov [ws_simple_count],rdi        # three local reads and a pure count
1:  jmp w_invalidate

ws_count_checks:
    # Accept a proof only for the start immediately before this length.
    mov rax,[rbx+F_COUNT]
    mov rcx,[ws_start_end]
    add rcx,2
    cmp rcx,[ws_length_end]
    jne 1f
    mov rdx,rax
    sub rdx,r9                      # maximum valid length on this path
    cmp [ws_start_max],rdx
    jbe .Lws_check_key
1:  call w_const
    call ws_get_length
    wb 0x7d                          # capacity - length
    wt 0x20,0
    wb 0x54                          # last valid start < start
    ws_trap
.Lws_check_key:
    cmp qword ptr [ws_local_max+r11*8],255
    jbe 1f
    call ws_get_key
    wb 0x42,0xff,1,0x56             # key > 255
    ws_trap
1:  ret

ws_count_short:
    call ws_get_length
    wb 0xa7,0x41,16,0x49,0x04,0x7e    # length < 16, result i64
    call ws_count_small
    wb 0x05
    call ws_count_vectors
    wb 0x0b
    ret

ws_get_length:
    wb 0x20
    mov eax,r10d
    jmp w_byte
ws_get_key:
    wb 0x20
    mov eax,r11d
    jmp w_byte

# In the checked vector arm, only lengths 16, 32, 48 and 64 leave
# zero after clearing bits 4 and 5 of (length - 16). No suffix is
# needed. Each equality branch returns the accumulated count.
ws_count_complete:
    call ws_get_length
    wb 0x42,16,0x7d                 # length - 16
    mov rax,-49
    call w_const
    wb 0x83,0x50,0x04,0x7e          # and, eqz, if (result i64)
    wb 0x02,0x7f                    # block (result i32)
    xor r8d,r8d
1:  call ws_count_vector
    cmp r8d,64
    je 2f
    call ws_get_length
    mov eax,r8d
    call w_const
    wb 0x51,0x0d,0                  # length == bytes covered
    jmp 1b
2:  wb 0x0b,0xad,0x05               # end, extend, else
    ret

ws_count_vector:
    wt 0x20,0
    wb 0xa7,0xfd,0,0
    mov rax,[rbx+F_CODE]
    add rax,r8
    call w_unsigned
    call ws_get_key
    wb 0xa7,0xfd,15,0xfd,35,0xfd,100,0x69
    test r8d,r8d
    jz 1f
    wb 0x6a
1:  add r8d,16
    ret

# The length is in [16,255]. The first vector always fits. Stop
# before the first incomplete vector, leaving the running i32 count
# on the stack. All offsets are relative to the original start.
ws_count_vectors:
    wb 0x02,0x7f,0x02,0x7f           # result and full-vector blocks
    xor r8d,r8d
    jmp .Lws_whole
.Lws_next_vector:
    call ws_get_length
    lea rax,[r8+16]
    call w_const
    wb 0x54,0x0d,0                    # length < offset + 16
.Lws_whole:
    call ws_count_vector
    cmp r8d,WS_COUNT_LIMIT-16
    jae .Lws_vector_end
    lea rax,[r8+16]
    cmp rax,r9                       # omit loads beyond the proven length
    jbe .Lws_next_vector
.Lws_vector_end:
    wb 0x0b
    call ws_get_length
    wb 0xa7,0x41,15,0x71,0x45,0x0d,0 # no remainder
    # The final load ends at start + length. Drop the low lanes
    # already counted, (-length) & 15, before counting the rest.
    wt 0x20,0
    call ws_get_length
    wb 0x7c,0xa7,0xfd,0,0
    mov rax,[rbx+F_CODE]
    sub rax,16
    call w_unsigned
    call ws_get_key
    wb 0xa7,0xfd,15,0xfd,35,0xfd,100,0x41,0
    call ws_get_length
    wb 0xa7,0x6b,0x41,15,0x71,0x76,0x69,0x6a,0x0b,0xad
    ret

# For w <= n < 2w, place the first w bytes in lane 1 above
# the last w in lane 0. One byte comparison covers both loads.
# Discard padding, then shift away the 2w-n repeated low bytes.
.macro ws_count_pair width,last,first
    call ws_get_length
    wb 0xa7,0x41,\width,0x4f,0x04,0x7e
    wt 0x20,0
    wb 0xa7
    wt 0x20,0
    call ws_get_length
    wb 0x7c,0xa7,0xfd,\last,0
    mov rax,[rbx+F_CODE]
    sub rax,\width
    call w_unsigned
    wb 0xfd,\first,0
    mov rax,[rbx+F_CODE]
    call w_unsigned
    wb 1
    call ws_get_key
    wb 0xa7,0xfd,15,0xfd,35,0xfd,100
.if \width < 8
    wb 0x41
    mov eax,(1<<(2*\width))-1
    call w_signed
    wb 0x71
.endif
    wb 0x41,2*\width
    call ws_get_length
    wb 0xa7,0x6b,0x76,0x69,0xad
    wb 0x05
.endm
ws_count_small:
    ws_count_pair 8,0x5d,0x57
    ws_count_pair 4,0x5c,0x56
    ws_count_pair 2,0x08,0x55
    call ws_get_length
    wb 0xa7,0x41,1,0x71,0x04,0x7e
    wt 0x20,0
    wb 0xa7,0x31,0                   # i64.load8_u
    mov rax,[rbx+F_CODE]
    call w_unsigned
    call ws_get_key
    wb 0x51,0xad
    wb 0x05,0x42,0                  # empty field
    wb 0x0b,0x0b,0x0b,0x0b
    ret

# Each library call stages the adapter ID and a forward distance to
# the next site. Distances fit in 32 bits inside the 16 MiB body area.
# Keep the order explicit. A literal or table can contain any byte.
w_stream_adapter:
    cmp rax,TA_WORDSPANS
    jne 1f
    mov eax,WS_WORDSPANS
    jmp .Lws_request
1:  cmp rax,TA_CRCBYTES
    jne 1f
    mov eax,WS_CRCBYTES
    jmp .Lws_request
1:  cmp rax,19
    jne .Lws_generic
    cmp qword ptr [w_simd],0
    je .Lws_generic
    cmp qword ptr [ws_length_end],0
    je .Lws_generic
    cmp qword ptr [ws_length_local],0
    jne ws_variable_count
    mov r10,[ws_literal_length]
    cmp r10,16
    jb .Lws_generic
    cmp r10,128
    ja .Lws_generic
    # t_builtin retains the buffer binding in rbx while t_int parses
    # the three scalar arguments. t_extent emits exactly F_COUNT for it.
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne .Lws_generic
    cmp r10,[rbx+F_COUNT]
    jbe ws_short_count
.Lws_generic:
    cmp rax,19
    jne 1f
    mov qword ptr [ws_general_count],1
    jmp .Lws_request
1:  cmp rax,TA_FINDRUN
    je .Lws_request
    cmp rax,TA_FIND_SKIP
    je .Lws_request
    cmp rax,TA_DROPBEFORE
    ja stream_policy
.Lws_request:
    bts qword ptr [ws_needed],rax
ws_record_site:
    mov rcx,[ws_last]
    test rcx,rcx
    jnz 1f
    mov [ws_first],rdi
    jmp 2f
1:  mov r8,rdi
    sub r8,rcx
    cmp r8,5
    jb stream_policy
    mov [rcx+1],r8d
2:  mov [ws_last],rdi
    mov r8d,edx
    call w_byte
    wb 0,0,0,0
    cmp eax,3                      # read
    jne 1f
    test r8d,r8d
    jz w_task_positive
    ret
1:  cmp eax,4                      # write
    jne 4f
    inc qword ptr [ws_writes]
    jmp w_drop
4:  cmp eax,16                     # copybytes
    je w_drop
    cmp eax,6
    je w_drop
    cmp eax,7
    je w_drop
    cmp eax,23
    je w_drop
    cmp eax,29                     # sum64
    je 2f
    cmp eax,31                     # parse64
    jne 3f
2:  mov qword ptr [ws_errors],1
    test r8d,r8d
    jnz 3f
    wb 0x23,5
    ws_trap
3:  ret

# Called at a final return. Require the actual last call site, the
# complete literal operand and the top-level return to be consecutive.
# No later user code may overwrite the bytes between write and step exit.
ws_tail_write:
    cmp qword ptr [ws_direct_cap],0
    je 1f
    mov rax,[w_count]
    cmp rax,[ws_chunk_index]
    jne 1f
    mov rcx,[ws_last]
    shl rax,4
    cmp rcx,[w_meta+rax]
    jb 1f
    lea rax,[rcx+9]                # staged call, drop, i64.const 0, return
    cmp rax,rdi
    jne 1f
    cmp byte ptr [rcx],4
    jne 1f
    lea rax,[rcx+6]
    cmp rax,[w_atom_start]
    jne 1f
    add rax,2
    cmp rax,[w_atom_end]
    jne 1f
    cmp dword ptr [rcx+5],0x0f00421a  # drop, i64.const 0, return
    jne 1f
    mov byte ptr [rcx],WS_TAIL_WRITE
    mov qword ptr [ws_slice],1
    bts qword ptr [ws_needed],WS_TAIL_WRITE
    cmp qword ptr [ws_writes],1
    jne 1f
    btr qword ptr [ws_needed],4
1:  ret

# Emit each requested helper once, after all user procedures and the
# public entry point. Descriptors hold the adapter, arity and two
# (address, length) pairs. A zero SIMD address keeps the scalar body.
.include "src/wasm_ops.inc"

# Four reflected IEEE CRC-32 tables, indexed by the low byte first.
.pushsection .rodata
ws_crc:
    .irp steps,8,16,24,32
        .set .Lws_crc_i,0
        .rept 256
            .set .Lws_crc_t,.Lws_crc_i
            .rept \steps
                .set .Lws_crc_t,(.Lws_crc_t >> 1) ^ ((0 - (.Lws_crc_t & 1)) & 0xedb88320)
            .endr
            .long .Lws_crc_t
            .set .Lws_crc_i,.Lws_crc_i+1
        .endr
    .endr
.equ ws_crc_size,.-ws_crc
.popsection
ws_link:
    mov ebx,offset ws_library
.Lws_next:
    mov eax,[rbx]
    btr qword ptr [ws_needed],rax
    jnc .Lws_skip
    # A single long counter can use the caller's local space without
    # duplicating the loop. The highest new local must fit one byte.
    cmp eax,19
    jne .Lws_shared
    cmp qword ptr [ws_general_count],0
    jne .Lws_shared
    mov rdx,[ws_single_count]
    test rdx,rdx
    jz .Lws_shared
    mov ecx,[rdx+8]
    add ecx,[rdx+12]
    cmp ecx,128-16
    ja .Lws_shared
    mov [ws_inline_count],rdx
    inc qword ptr [ws_vectors]
    jmp .Lws_skip
.Lws_shared:
    mov ecx,[w_count]
    mov [ws_indices+rax*4],ecx
    ws_begin [rbx+4],-1
    mov esi,[rbx+8]
    mov ecx,[rbx+12]
    cmp qword ptr [w_simd],0
    je .Lws_emit
    cmp dword ptr [rbx+16],0
    je .Lws_emit
    inc qword ptr [ws_vectors]
    mov esi,[rbx+16]
    mov ecx,[rbx+20]
    cmp dword ptr [rbx],19
    jne .Lws_emit
    cmp qword ptr [ws_general_count],0
    jne .Lws_emit
    mov esi,offset ws_long_count
    mov ecx,ws_long_count_size
.Lws_emit:
    call w_copy                    # includes local groups and final end
    inc qword ptr [w_count]
    mov rax,[w_count]
    shl rax,4
    mov [w_meta+rax],rdi
.Lws_skip:
    add rbx,24
    cmp rbx,offset ws_library_end
    jb .Lws_next
    cmp qword ptr [ws_needed],0
    jne stream_policy
    ret

# Private i64 globals start at zero. Every write contributes to the
# unsigned maximum, including writes in later procedures and aliases.
# Unrecognized values contribute UINT64_MAX. Slot 4 represents a mask
# proved at the point of use and has no writes. Slots 5 and above
# track private word arrays by storage identity, including loans.
.equ WS_WORD_SLOTS,64
.bss
.balign 8
ws_max: .skip (5+WS_WORD_SLOTS)*8
ws_word_end: .quad 0
ws_word_slot: .quad 0
ws_guard_start: .quad 0
ws_guard_body: .quad 0
ws_guard_return: .quad 0
ws_guard_arg: .quad 0
ws_guard_args: .quad 0
ws_guard_limit: .quad 0
ws_arg_max: .skip 32*8
ws_read_end: .quad 0
ws_read_slot: .quad 0
ws_mask_end: .quad 0
ws_mask_max: .quad 0
ws_range_at: .quad 0
ws_range_size: .quad 0
.equ WS_RANGE_LIMIT,4096*32
ws_ranges: .skip WS_RANGE_LIMIT
.text
ws_mask:
    # R14 starts the second operand of bit(value, literal).
    cmp r14,[w_atom_start]
    jne w_byte
    cmp rdi,[w_atom_end]
    jne w_byte
    cmp byte ptr [r14],0x42
    jne w_byte
    call w_byte
    mov [ws_mask_end],rdi
    mov rax,[w_literal_value]
    mov [ws_mask_max],rax
    ret

# An immutable parameter is nonnegative after a leading rejection
# guard. Require a complete parameter/literal pair, a single return
# of an atom and an immediate end (never an else). No enclosing join
# or loop can bypass this prefix. The next guard may start at that end.
ws_guard:
    mov qword ptr [ws_guard_body],0
    cmp qword ptr [w_state],0
    je 9f
    cmp rdi,[w_cmp_end]
    jne 9f
    mov rax,[w_pair]
    cmp rax,[ws_guard_start]
    jne 9f
    lea rcx,[rax+2]
    cmp rcx,[w_atom_start]
    jne 9f
    mov rdx,[w_atom_end]
    add rdx,2
    cmp rdx,rdi
    jne 9f
    cmp byte ptr [rax],0x20          # local.get parameter
    jne 9f
    cmp byte ptr [rcx],0x42          # i64.const
    jne 9f
    movzx eax,byte ptr [rax+1]
    cmp rax,[w_arity]
    jae 9f
    mov rcx,[w_literal_value]
    mov dl,[rdi-2]
    cmp dl,0x53                      # x < k, k >= 0
    je 1f
    cmp dl,0x56                      # unsigned x > k, k <= INT64_MAX
    je 1f
    cmp dl,0x5a                      # unsigned x >= k, k <= INT64_MAX
    jne 9f
1:  test rcx,rcx
    js 9f
    # A signed lower bound only proves the sign. Unsigned rejection
    # gives an inclusive upper bound for the surviving inputs.
    cmp dl,0x53
    jne 2f
    mov rcx,0x7fffffffffffffff
    jmp 3f
2:  cmp dl,0x5a
    jne 3f
    test rcx,rcx
    jz 3f
    dec rcx
3:  mov [ws_guard_limit],rcx
    mov [ws_guard_arg],rax
    lea rax,[rdi+1]                  # remove extend, append if and type
    mov [ws_guard_body],rax
9:  ret

# RCX bounds the unsigned word ending here. R15 is the start of
# the right operand. An absent proof returns the full unsigned range.
ws_rhs_max:
    mov rcx,[ws_mask_max]
    cmp rdi,[ws_mask_end]
    je 9f
    mov rcx,-1
    cmp r15,[w_atom_start]
    jne 9f
    cmp rdi,[w_atom_end]
    jne 9f
    cmp byte ptr [r15],0x42
    jne 1f
    mov rcx,[w_literal_value]
    ret
1:  cmp byte ptr [r15],0x20
    jne 9f
    movzx edx,byte ptr [r15+1]
    cmp rdx,[w_arity]
    jae 9f
    bt qword ptr [ws_guard_args],rdx
    jnc 9f
    mov rcx,[ws_arg_max+rdx*8]
9:  ret

ws_track_write:
    mov rax,[rbx+T_STORAGE]
    shr rax,1
    call wa_scalar
    call ws_rhs_max
    jmp ws_raise_max
ws_word_write:
    cmp qword ptr [w_state],0
    je 2f
    cmp qword ptr [rbx+T_KIND],T_WORDS
    jne 2f
    mov rax,[rbx+T_STORAGE]
    shr rax,1
    cmp rax,WS_WORD_SLOTS
    jae 2f
    call wa_store
    add rax,5
    call ws_rhs_max
ws_raise_max:
    cmp rcx,[ws_max+rax*8]
    jbe 2f
    mov [ws_max+rax*8],rcx
2:  ret

# [rdx,rdi) checks the value ending at rsi against inclusive bound rax.
# Always emit the check first. Exhausting the optional table keeps all
# further checks. No check crosses a linker site or changes stack height.
ws_record_range:
    cmp qword ptr [w_state],0
    je 2f
    test rsi,rsi
    jz 2f
    mov rcx,[ws_read_slot]
    cmp rsi,[ws_read_end]
    je 1f
    cmp rsi,[ws_mask_end]
    jne 2f
    cmp [ws_mask_max],rax
    ja 2f
    mov ecx,4
1:
ws_queue_range:
    mov rsi,[ws_range_size]
    cmp rsi,WS_RANGE_LIMIT
    jae 2f
    mov [ws_ranges+rsi],rdx
    mov [ws_ranges+rsi+8],rdi
    mov [ws_ranges+rsi+16],rcx
    mov [ws_ranges+rsi+24],rax
    add qword ptr [ws_range_size],32
2:  ret

# Only the final linker knows every possible write. Walk the recorded
# spans once, in emission order. Never infer instructions from raw bytes.
ws_copy_checked:
    mov r11,[ws_range_at]
    cmp r11,[ws_range_size]
    jae w_copy
    lea rax,[rsi+rcx]
1:  mov rdx,[ws_ranges+r11]
    cmp rdx,rax
    jae 3f
    cmp rdx,rsi
    jb stream_policy
    cmp [ws_ranges+r11+8],rax
    ja stream_policy
    mov ecx,[ws_ranges+r11+16]
    mov rcx,[ws_max+rcx*8]
    cmp rcx,[ws_ranges+r11+24]
    ja 2f
    mov rcx,rdx
    sub rcx,rsi
    call w_copy
    mov rsi,[ws_ranges+r11+8]
    # A nonzero replacement changes a signed overflow test to one
    # comparison. Other proven spans disappear completely.
    cmp byte ptr [ws_ranges+r11+20],0
    je 2f
    push rax
    mov al,[ws_ranges+r11+20]
    call w_byte
    pop rax
2:  add r11,32
    cmp r11,[ws_range_size]
    jb 1b
3:  mov [ws_range_at],r11
    mov rcx,rax
    sub rcx,rsi
    jmp w_copy

# Consume the same five arguments and reset the scalar and vector
# totals each time around the caller's loop. Copy through w_copy before
# patching only the one-byte local operands identified by WABT.
ws_expand_count:
    push rdi
    mov esi,offset ws_long_init
    mov ecx,ws_long_init_size
    call w_copy
    mov esi,offset ws_long_count+9    # skip the four local groups
    mov ecx,ws_long_count_size-10     # and the function end
    call w_copy
    pop rdx
    mov eax,[rbx+8]
    add eax,[rbx+12]
    mov esi,offset ws_long_slots
1:  movzx ecx,word ptr [rsi]
    add [rdx+rcx],al
    add rsi,2
    cmp rsi,offset ws_long_slots_end
    jb 1b
    ret

# Copy [rsi,r8) into the published module, replacing each staged call
# with opcode 0x10 and the shortest unsigned LEB for its function index.
# Reuse a complete leaf rewrite when available. Other public bodies
# take the seal on entry and release it after evaluating the result.
ws_publish_body:
    xor r10d,r10d
    cmp qword ptr [w_state],0
    je 1f
    mov rax,rbx
    sub rax,offset w_meta
    shr rax,4
    test byte ptr [wl_mode+rax],2
    jnz wl_copy
    bt qword ptr [w_export_seen],rax
    jnc 1f
    mov r10d,1
    push rsi
    call ws_enter
    pop rsi
1:
ws_raw_body:
    mov r9,[ws_first]
.Lws_site:
    test r9,r9
    jz .Lws_remainder
    cmp r9,r8
    jae .Lws_remainder
    mov rcx,r9
    sub rcx,rsi
    jb stream_policy
    call ws_copy_checked
    lea rsi,[r9+5]
    cmp rsi,r8
    ja stream_policy
    cmp byte ptr [r9],WS_RETURN
    jne .Lws_call
    test r10d,r10d
    jz .Lws_advance
    push rsi
    call ws_leave
    pop rsi
    jmp .Lws_advance
.Lws_call:
    cmp rbx,[ws_inline_count]
    jne .Lws_normal_call
    cmp byte ptr [r9],19
    jne .Lws_normal_call
    push rsi
    call ws_expand_count
    pop rsi
    jmp .Lws_advance
.Lws_normal_call:
    # Append a compiler-owned address as argument six. Resolve it only
    # after every list has a location and before publishing the call.
    cmp byte ptr [r9],WS_CRCBYTES
    jne 2f
    push rsi
    mov rax,[ws_crc_address]
    call w_const
    pop rsi
2:  mov al,0x10
    call w_byte
    movzx eax,byte ptr [r9]
    cmp eax,TA_FINDRUN
    je 1f
    cmp eax,TA_FIND_SKIP
    je 1f
    cmp eax,WS_CRCBYTES
    je 1f
    cmp eax,WS_WORDSPANS
    je 1f
    cmp eax,WS_TAIL_WRITE
    ja stream_policy
1:  mov eax,[ws_indices+rax*4]
    call w_unsigned
.Lws_advance:
    mov ecx,[r9+1]
    test ecx,ecx
    jz 1f
    add r9,rcx
    jmp .Lws_site
1:  xor r9d,r9d
.Lws_remainder:
    mov [ws_first],r9
    mov rcx,r8
    sub rcx,rsi
    jb stream_policy
    jmp ws_copy_checked
ws_no_vector:
    error "E08 task SIMD requires a vector byte operation, wrap_sum64, an eligible floating-point batch or an optimized rolling window"
ws_chunks_usage:
    error "E08 --chunks requires an explicit --target, --io --stream and proc chunk() or proc chunk(n) with buf input"

# The optional i32 after the error slot blocks calls after a fault.
# The general path sets it on entry and clears it on success.
ws_seal_index:
    mov rax,[ws_errors]
    add eax,5
    jmp w_byte

w_stream_finish:
    save
    # Lists first, then the optional CRC table, then the optional
    # shuffle controls. The shuffle helper counts back from global 4.
    bt qword ptr [ws_needed],WS_CRCBYTES
    jnc 2f
    mov rax,[t_bytes]
    add rax,[ws_table_bytes]
    mov [ws_crc_address],rax
    add rax,ws_crc_size
    cmp rax,536870912
    ja large
    add qword ptr [ws_table_bytes],ws_crc_size
2:
    cmp qword ptr [w_simd],0
    je 1f
    bt qword ptr [ws_needed],TA_DROPBEFORE
    jnc 1f
    add qword ptr [ws_table_bytes],ws_pack_size
    mov rax,[t_bytes]
    add rax,[ws_table_bytes]
    cmp rax,536870912
    ja large
    mov qword ptr [ws_pack_table],1
1:
    mov rdi,[code_end]
    mov r15,[w_count]
    cmp qword ptr [w_state],0
    je 2f
    dec r15                       # task main is the private initializer
    call ws_methods
    jmp .Lws_link
2:  cmp qword ptr [ws_slice],0
    je 1f
    ws_begin 3                     # third word selects direct input or normal output
    jmp 2f
1:  ws_begin 2,1
2:  cmp qword ptr [w_chunks],0
    je .Lws_one_shot
    cmp qword ptr [ws_chunk_index],-1
    je ws_chunks_usage
    wb 0x23
    call ws_seal_index
    jmp .Lws_check_entry
.Lws_one_shot:
    # One shot. The input cursor is nonzero for the rest of the
    # instance's life, even on a later trap during user code.
    wb 0x23,0,0x42,0,0x52
.Lws_check_entry:
    ws_trap
    mov rax,[ws_direct_cap]
    test rax,rax
    jnz 1f
    mov eax,536870912
1:
    wb 0x20,0
    call w_const
    wb 0x56,0x20,1
    mov eax,536870912
    call w_const
    wb 0x56,0x72
    ws_trap
    # Direct input already fits inside storage. Widen before adding.
    wb 0x23,4,0xad
    cmp qword ptr [ws_direct_cap],0
    jne 1f
    wb 0x20,0,0x7c
1:  wb 0x20,1,0x7c
    wb 0x3f,0,0xad,0x42,16,0x86,0x56
    ws_trap
    cmp qword ptr [w_chunks],0
    je .Lws_tables
    wb 0x41,1,0x24
    call ws_seal_index
    # A nonzero input cursor means the passive data was already copied.
    cmp qword ptr [ws_table_bytes],0
    je .Lws_io
    wb 0x23,0,0x50,0x04,0x40
    call ws_init_tables
    call w_end
    jmp .Lws_io
.Lws_tables:
    call ws_init_tables
.Lws_io:
    cmp qword ptr [ws_direct_cap],0
    je .Lws_reader
    # A direct step receives the valid byte count in its argument.
    # Reads see EOF and the output starts after all private storage.
    cmp qword ptr [ws_slice],0
    je 1f
    # Only stepSlice on nonempty input offers its buffer to the final
    # write. Both cursors are valid for a zero-length read at EOF.
    wb 0x23,4,0xad
    mov rax,[ws_direct_base]
    call w_const
    wb 0x20,2,0x50,0x1b,0x24,0
    wb 0x23,4,0xad,0x24,2,0x20,1,0x24,3
    jmp .Lws_dispatch
1:  wb 0x23,4,0xad,0x24,0,0x23,0,0x24,2,0x20,1,0x24,3
    jmp .Lws_dispatch
.Lws_reader:
    wb 0x23,4,0xad,0x24,0,0x20,0,0x24,1
    wb 0x23,0,0x20,0,0x7c,0x24,2,0x20,1,0x24,3
    cmp qword ptr [w_chunks],0
    je .Lws_main
.Lws_dispatch:
    wb 0x20,0,0x50,0x04,0x7e                  # zero length means EOF
.Lws_main:
    wb 0x10
    lea rax,[r15-1]                            # final procedure is main
    call w_unsigned
    cmp qword ptr [w_chunks],0
    je .Lws_status
    wb 0x05
    cmp qword ptr [ws_direct_cap],0
    je 1f
    wb 0x20,0
1:  wb 0x10
    mov rax,[ws_chunk_index]
    call w_unsigned
    call w_end
.Lws_status:
    wb 0x22,2
    mov eax,255
    call w_const
    wb 0x56
    ws_trap
    cmp qword ptr [w_chunks],0
    je .Lws_output
    wb 0x20,2,0x50,0x04,0x40
    # An apparently successful step must consume the entire input.
    wb 0x23,1,0x50,0x45
    ws_trap
    wb 0x20,0,0x50,0x24
    call ws_seal_index
    call w_end
.Lws_output:
    # A negative result is -status. A nonnegative result is byte count.
    wb 0x20,1,0x23,3,0x7d,0x42,0,0x20,2,0x7d,0x20,2,0x50,0x1b
    ws_end
    cmp qword ptr [ws_slice],0
    je .Lws_link
    # Keep step's fixed destination. stepSlice returns the slice's
    # offset in the upper word for positive counts. Errors stay negative.
    ws_begin 2
    wb 0x20,0,0x20,1,0x42,0,0x10
    mov rax,r15
    call w_unsigned
    ws_end
    ws_begin 2
    wb 0x20,0,0x20,1,0x20,0,0x10
    mov rax,r15
    call w_unsigned
    wb 0x22,0,0x42,0,0x55,0x04,0x7e   # if result > 0
    wb 0x23,2,0x20,0,0x7d,0x42,32,0x86,0x20,0,0x84
    wb 0x05,0x20,0,0x0b
    ws_end
    inc r15
.Lws_link:
    call ws_link
    mov r13,[w_state]             # extra void start function for named tasks
    mov r14,[w_count]
    add r14,r13
    add r14,[w_rows]
    mov edi,offset image
    mov qword ptr [w_bound],offset image_end
    wb 0,97,115,109,1,0,0,0
    call w_signatures
    call w_declarations
    test r13,r13
    jz 1f
    call ws_private_memory
    jmp 2f
1:  wb 5,6,1,1,1,0xff,0xff,1
2:  wb 6
    w_open
    mov rax,[ws_errors]
    add rax,[w_chunks]
    add rax,r13
    add eax,5
    cmp qword ptr [ws_direct_cap],0
    je 1f
    add eax,2
1:
    call w_byte
    .rept 4
        wb 0x7e,1,0x42,0,0x0b
    .endr
    wb 0x7f,0,0x41
    mov rax,[t_bytes]
    add rax,[ws_table_bytes]
    call w_signed
    call w_end
    cmp qword ptr [ws_errors],0
    je 1f
    wb 0x7f,1,0x41,0,0x0b
1:
    mov rax,[w_chunks]
    or rax,r13
    jz 1f
    wb 0x7f,1,0x41,0,0x0b
    cmp qword ptr [ws_direct_cap],0
    je 1f
    wb 0x7f,0,0x41
    mov rax,[ws_direct_base]
    call w_signed
    call w_end
    wb 0x7f,0,0x41
    mov rax,[ws_direct_cap]
    call w_signed
    call w_end
1:
    w_close
    test r13,r13
    jz 1f
    call w_exports
    wb 8
    w_open
    mov rax,[w_count]
    call w_unsigned
    w_close
    jmp .Lws_code
1:  wb 7
    w_open
    cmp qword ptr [ws_direct_cap],0
    je .Lws_buffered
    mov rax,[ws_slice]
    add eax,5
    call w_byte
    wb 6,'m','e','m','o','r','y',2,0
    wb 11,'i','n','p','u','t','O','f','f','s','e','t',3
    mov rax,[ws_errors]
    add eax,6
    call w_byte
    wb 13,'i','n','p','u','t','C','a','p','a','c','i','t','y',3
    inc eax
    call w_byte
    wb 12,'o','u','t','p','u','t','O','f','f','s','e','t',3,4
    jmp .Lws_export_step
.Lws_buffered:
    wb 3,6,'m','e','m','o','r','y',2,0
    wb 11,'i','n','p','u','t','O','f','f','s','e','t',3,4
    cmp qword ptr [w_chunks],0
    je .Lws_export_run
.Lws_export_step:
    wb 4,'s','t','e','p',0
    jmp .Lws_export_entry
.Lws_export_run:
    wb 3,'r','u','n',0
.Lws_export_entry:
    mov rax,r15
    call w_unsigned
    cmp qword ptr [ws_slice],0
    je 1f
    wb 9,'s','t','e','p','S','l','i','c','e',0
    lea rax,[r15+1]
    call w_unsigned
1:  w_close
    cmp qword ptr [ws_table_bytes],0
    je 1f
    wb 12,1,1                              # data count for memory.init
1:
.Lws_code:
    call w_code
    # Named task batches can emit vectors after helper linking.
    cmp qword ptr [w_simd],0
    je 1f
    cmp qword ptr [ws_vectors],0
    je ws_no_vector
1:
    mov rax,[wl_next]
    cmp rax,[wl_stop]
    jne stream_policy
    mov rax,[ws_range_at]
    cmp rax,[ws_range_size]
    jne stream_policy
    cmp qword ptr [ws_first],0
    jne stream_policy
    call ws_data
    mov [code_end],rdi
    done

ws_enter:
    wb 0x23
    call ws_seal_index
    ws_trap
    wb 0x41,1,0x24
    jmp ws_seal_index
ws_leave:
    wb 0x41,0,0x24
    jmp ws_seal_index

# An export also called from Kern needs a separate guarded entry.
# Internal calls go straight to the original unguarded procedure.
ws_methods:
    # read, write, number, byte and unsigned number require a stream.
    test qword ptr [ws_needed],(1<<3)|(1<<4)|(1<<6)|(1<<7)|(1<<23)
    jz 1f
    error "E70 wasm32 task libraries have no input or output descriptors"
1:  call wl_plan
w_adapters:
    xor ebp,ebp
.Lws_method:
    cmp rbp,[w_export_count]
    jae .Lws_methods_done
    mov rbx,[w_export_names+rbp*8]
    mov rax,[rbx+F_CODE]
    test byte ptr [wl_mode+rax],2
    jz 1f
    cmp byte ptr [w_abi+rbp],0
    je .Lws_next_method
    inc eax
    mov [w_wrapper+rbp*4],eax
    jmp .Lws_next_method
1:  cmp byte ptr [w_abi+rbp],0
    jne .Lws_number
    cmp qword ptr [w_state],0
    je .Lws_next_method
    bt qword ptr [ws_internal],rax
    jnc .Lws_next_method
    btr qword ptr [w_export_seen],rax
    ws_begin [rbx+F_COUNT]
    jmp .Lws_guard
.Lws_number:
    # Keep internal calls on the full-width body. A stateful entry
    # stays sealed through the narrowing check, even after a mutation.
    btr qword ptr [w_export_seen],rax
    ws_begin [rbx+F_COUNT],1
    movzx ecx,byte ptr [w_abi+rbp]
    cmp ecx,4
    jne 1f
    mov ecx,1                     # :u8 has the same Wasm type as :i32
1:  imul ecx,ecx,W_ARITIES
    add edx,ecx
    mov [w_meta+rax+8],edx
    mov rax,[w_count]
    inc eax
    mov [w_wrapper+rbp*4],eax
    cmp qword ptr [w_state],0
    je 1f
.Lws_guard:
    call ws_enter
1:  xor eax,eax
2:  cmp rax,[rbx+F_COUNT]
    jae 3f
    wb 0x20
    call w_byte
    cmp byte ptr [w_abi+rbp],1
    jb 4f
    ja .Lws_narrow_arg
    wb 0xac                      # i64.extend_i32_s
4:  inc eax
    jmp 2b
.Lws_narrow_arg:
    cmp byte ptr [w_abi+rbp],4
    jne .Lws_float_arg
    wb 0x41,0xff,1,0x4b           # unsigned argument > 255, including negatives
    ws_trap
    wb 0x20
    call w_byte
    wb 0xad                       # i64.extend_i32_u
    jmp 4b
.Lws_float_arg:
    # Internal task calls carry raw bits in one word per argument.
    cmp byte ptr [w_abi+rbp],2
    jne 1f
    wb 0xbc,0xad                 # i32.reinterpret_f32, i64.extend_i32_u
    jmp 4b
1:  wb 0xbd                      # i64.reinterpret_f64
    jmp 4b
3:  call w_call
    cmp byte ptr [w_abi+rbp],1
    jb 5f
    ja .Lws_narrow_result
    mov rax,[rbx+F_COUNT]        # the one extra local holds the i64 result
    wb 0x22
    call w_byte
    wb 0xa7,0xac,0x20           # sign_extend(wrap(result)) != result
    call w_byte
    wb 0x52
.Lws_check_result:
    ws_trap
    wb 0x20
    call w_byte
    wb 0xa7
    cmp qword ptr [w_state],0
    je 6f
    jmp 7f
.Lws_narrow_result:
    cmp byte ptr [w_abi+rbp],4
    jne .Lws_float_result
    mov rax,[rbx+F_COUNT]
    wb 0x22
    call w_byte
    wb 0x42,0xff,1,0x56           # check the full i64 before wrapping
    jmp .Lws_check_result
.Lws_float_result:
    # A caller can inspect raw batch memory. Normalize NaNs just as
    # to_bits does, including for identity functions and signed NaNs.
    movzx r9d,byte ptr [w_abi+rbp]
    sub r9d,2
    mov rax,[rbx+F_COUNT]
    mov [w_arity],rax
    call wf_canonical
    call wf_decode
    jmp 7f
5:  mov rax,[w_count]
    mov [rbx+F_CODE],rax
7:  call ws_leave
6:  ws_end
.Lws_next_method:
    inc rbp
    jmp .Lws_method
.Lws_methods_done:
    ret

# Allocate zeroed storage and table bytes once. No memory export, growth
# or imported callback can expose or replace the instance's private state.
ws_private_memory:
    wb 5
    w_open
    mov rax,[w_batch]
    inc eax
    call w_byte
    wb 1
    mov rbx,[t_bytes]
    add rbx,[ws_table_bytes]
    add rbx,65535
    shr rbx,16
    mov rax,rbx
    call w_unsigned
    mov rax,rbx
    call w_unsigned
    cmp qword ptr [w_batch],0
    je 1f
    wb 1,1,0xff,0xff,1            # only memory 1 is growable and public
1:  w_close
    ret

# Start runs after active data initialization, before any export can be
# called. A nonzero task status rejects the whole instance.
ws_start:
    w_open
    wb 0,0x10
    mov rax,r15
    call w_unsigned
    call w_task_require_zero
    call w_end
    w_close
    ret

# Small tables stay in code. Larger ones share one data segment outside
# every task buffer. Streams initialize it after reserving their regions.
# Named tasks have fixed memory, so their segment can be active.
w_task_list:
    cmp rbx,8
    jb w_list
    mov r10,[r15+LIST_FIXUP]
    test r10,r10
    jnz .Lws_table_ready
    mov r10,[t_bytes]
    add r10,[ws_table_bytes]
    lea rax,[r10+rbx*8]
    cmp rax,536870912
    ja w_list
    sub rax,[t_bytes]
    mov [ws_table_bytes],rax
    mov [r15+LIST_FIXUP],r10
    mov qword ptr [r15+LIST_LINK],0
    mov rax,[ws_last_list]
    test rax,rax
    jnz 1f
    mov [used_lists],r15
    jmp 2f
1:  mov [rax+LIST_LINK],r15
2:  mov [ws_last_list],r15
.Lws_table_ready:
    wt 0x22,0
    mov rax,rbx
    call w_const
    wb 0x5a
    ws_trap
    wt 0x20,0
    wb 0xa7,0x41,3,0x74,0x29,0
    mov rax,r10
    jmp w_unsigned
ws_init_tables:
    cmp qword ptr [ws_table_bytes],0
    je 1f
    wb 0x41
    mov rax,[t_bytes]
    call w_signed
    wb 0x41,0,0x41
    mov rax,[ws_table_bytes]
    call w_signed
    wb 0xfc,8,0,0,0xfc,9,0
1:  ret
ws_data:
    cmp qword ptr [ws_table_bytes],0
    je .Lws_no_data
    wb 11
    w_open
    cmp qword ptr [w_state],0
    je 1f
    wb 1,0,0x41
    mov rax,[t_bytes]
    call w_signed
    call w_end
    jmp 2f
1:  wb 1,1
2:  mov rax,[ws_table_bytes]
    call w_unsigned
    mov rbx,[used_lists]
    test rbx,rbx
    jz 3f
1:  mov rcx,[rbx+F_COUNT]
    shl rcx,3
    lea rsi,[rbx+F_TYPES]
    call w_copy
    mov rbx,[rbx+LIST_LINK]
    test rbx,rbx
    jnz 1b
3:  cmp qword ptr [ws_crc_address],0
    je 5f
    mov esi,offset ws_crc
    mov ecx,ws_crc_size
    call w_copy
5:  cmp qword ptr [ws_pack_table],0
    je 4f
    mov esi,offset ws_pack
    mov ecx,ws_pack_size
    call w_copy
4:  w_close
.Lws_no_data:
    ret

w_task_return:
    cmp qword ptr [w_state],0
    je 1f
    inc qword ptr [wa_exits]
    # As with adapter calls, use an explicit site, never a byte scan.
    # The largest replacement is i32.const 0, global.set seal (4 bytes).
    mov rax,[ws_guard_body]
    cmp rax,[w_atom_start]
    jne 2f
    cmp rdi,[w_atom_end]
    jne 2f
    lea rax,[rdi+6]                 # five-byte site followed by return
    mov [ws_guard_return],rax
2:  mov eax,WS_RETURN
    call ws_record_site
1:  wb 0x0f
    mov [ws_return_end],rdi
    ret
# A void if ends the validator's unreachable region even when both
# branches returned. Mark the impossible continuation in the parent.
w_unreachable:
    wb 0x00
    ret
w_task_require_zero:
    wb 0x42,0,0x52
    ws_trap
    ret
ws_predicate:
    wb 0xad
    mov [w_cmp_end],rdi
    ret
# Branch on the comparison's i32 directly when it is the entire last
# value. The saved boundary comes from the emitter, never a byte search.
ws_condition:
    cmp rdi,[w_cmp_end]
    je .Lws_unextend
    wb 0xa7
    ret
ws_inverted:
    cmp rdi,[w_cmp_end]
    je 1f
    wb 0x50
    ret
1:  call .Lws_unextend
    wb 0x45
    ret
.Lws_unextend:
    dec rdi
    mov qword ptr [w_cmp_end],0
    ret
w_task_if:
    call ws_guard
    call ws_condition
    wb 0x04,0x40
    ret
w_task_loop:
    inc qword ptr [ws_loop_depth]
    wb 0x02,0x40,0x03,0x40
    ret
w_task_guard:
    call ws_inverted
    wb 0x0d,1
    ret
w_task_repeat:
    dec qword ptr [ws_loop_depth]
    wb 0x0c,0,0x0b,0x0b
    ret
w_task_catch:
    cmp r12,T_SUM64
    je 1f
    cmp r12,T_PARSE64
    je 1f
    mov rax,r14
    call w_load
    wb 0x42,0,0x53,0x04,0x40
    ret
1:  wb 0x23,5,0x04,0x40
    ret
w_task_short:
    cmp r14d,1
    je 1f
    call ws_inverted
    wb 0x04,0x7e,0x42,0,0x05     # false && rhs
    ret
1:  call ws_condition
    wb 0x04,0x7e,0x42,1,0x05     # true || rhs
    ret

.include "src/wasm_balance.s"
.include "src/wasm_leaf.s"
.include "src/wasm_batch.s"
.include "src/wasm_task.s"
.include "src/wasm_float.s"
