# Machine operations for the effectful task subset. The compiler never
# takes a code address or an instruction selector from a running program.
.bss
t_io: .quad 0
t_equal: .quad 0
t_error: .quad 0
t_bytes: .quad 0
t_main: .quad 0
t_fs: .quad 0
t_proc: .quad 0
allow_spawn: .quad 0
spawn_seen: .quad 0
t_files: .quad 0
allow_files: .quad 0
files_seen: .quad 0
t_copybytes: .quad 0
t_copyrows: .quad 0
t_findbyte: .quad 0
t_dispatch: .quad 0
t_rfindbyte: .quad 0
t_find_skip: .quad 0
t_wordspans: .quad 0
t_crcbytes: .quad 0
t_findrun: .quad 0
t_zstdseq: .quad 0
t_xxhstripes: .quad 0
t_huffread: .quad 0
t_dirrecord: .quad 0
t_searchdir: .quad 0
t_json_spans: .quad 0
t_json_compact: .quad 0
t_countbyte: .quad 0
t_dropbefore: .quad 0
t_findbytes: .quad 0
t_findpair: .quad 0
t_cmpbytes: .quad 0
t_sadbytes: .quad 0
t_utf8: .quad 0
t_sum64: .quad 0
t_wrap_sum64: .quad 0
t_parse64: .quad 0
t_parse64s: .quad 0
t_radix64: .quad 0
t_get32: .quad 0
t_get32s: .quad 0
t_count32: .quad 0
t_put32: .quad 0
t_put32s: .quad 0
t_reset32: .quad 0
t_status: .quad 0
t_errno: .quad 0
stream_mode: .quad 0
str stream_flag, "--stream"
.text
stream_policy:
    error "E70 --stream requires a standalone --io task using only read, write and memory operations"

# The single-use host supplies a private prefix, then zeroed task storage.
# A checked failure can unwind from any call depth via the host continuation.
stream_init:
    cmp qword ptr [t_status],2
    jne stream_policy
    mov qword ptr [t_bytes],80
    cmp qword ptr [wasm_target],0
    jne w_stream_init
    mov rax,[code_end]
    mov [t_error],rax
    dual SFAULT,0x41,0xff,0x67,8
    ret

# Both entries run under the same floating point wrapper and fault
# continuation. The host sends nonempty chunks, then a single EOF.
stream_chunk_entry:
    cmp qword ptr [ws_chunk_index],0
    je ws_chunks_usage
    mov rax,[t_main]
    mov rdx,[code_end]
    mov [t_main],rdx
    dual SSTEP,0x49,0x83,0x7f,40,0,0x0f,0x84    # cmp [r15+40],0 / je main
    call t_relative
    mov rax,[ws_chunk_index]
    cmp qword ptr [ws_direct_cap],0
    je t_jump

    # chunk(n) uses the bridge read with the declared input extent.
    # Check the complete transfer before passing n on the private stack.
    add qword ptr [stack_budget],16
    cmp qword ptr [stack_budget],1048576
    ja large
    mov rax,[ws_direct_base]
    cmp qword ptr [arm_target],0
    jne 1f
    emit 0x49,0x8d,0xb7                         # lea rsi,[r15+input]
    call imm32
    emit 0xba                                   # mov edx,capacity
    mov rax,[ws_direct_cap]
    call imm32
    emit 0x31,0xff,0x31,0xc9,0x4d,0x8b,0x47,40  # fd=offset=0, r8=length
    jmp 2f
1:  mov ecx,0xd2800001
    call arm_immediate
    mov rax,[ws_direct_cap]
    mov ecx,0xd2800002
    call arm_immediate
    arm SREADARG
2:  dual SREAD,0x41,0xff,0x57,16
    # Reject a read error independently of the host length word.
    dual TOK,0x48,0x85,0xc0,0x0f,0x88
    call t_long_reject
    dual SREADSIZE,0x49,0x3b,0x47,40,0x0f,0x85  # cmp rax,[r15+40] / jne fault
    call t_long_reject
    dual PUSH,0x50
    mov rax,[ws_chunk_index]
    call t_direct_call
    dual SRETURN,0x59,0xc3                     # discard argument and return
    ret

stream_finish:
    mov dword ptr [image],0x314d534b
    cmp qword ptr [w_chunks],0
    je 2f
    mov dword ptr [image],0x3143534b
    # Include the direct input capacity in the checksum. Zero means
    # the procedure consumes the input through ordinary checked reads.
    mov rax,[ws_direct_cap]
    call imm32
2:  mov eax,62
    cmp qword ptr [arm_target],0
    je 1f
    mov eax,183
1:  mov [image+4],eax
    mov eax,[t_bytes]
    mov [image+8],eax
    mov rax,[t_main]
    jmp seal_module

# Scalar and fixed-shift loop controls need the same I/O as the optimizer.
# The fixed-stream profile is the control for the argument scanner itself.
.ifndef HEAD_TEST
.ifndef FIXED_STREAM
    .set .Lcompact_io,1
.endif
.endif

.ifdef .Lcompact_io
# Keep the complete standalone adapter table for the direct backend.
# The compact x86 table is private to the optimizing compiler.
.pushsection .rodata
io_adapters tx_io_compact,0
tx_io_compact_end:
tx_open:
    io_open .Lopen_invalid
.Lopen_invalid:
    mov rax,-22
    ret
tx_open_end:
.popsection
.bss
t_open: .quad 0
t_signed_output: .quad 0
.text
.endif

task_init:
    add qword ptr [stack_budget],8192-320
    cmp qword ptr [stream_mode],0
    jne stream_init
    mov qword ptr [t_bytes],8
    mov rax,[code_end]
    mov [t_io],rax
    cmp qword ptr [arm_target],0
    jne 1f
    mov esi,offset io_begin
    mov ecx,io_end-io_begin
.ifdef .Lcompact_io
    cmp qword ptr [t_opt],0
    je 2f
    mov esi,offset tx_io_compact
    mov ecx,tx_io_compact_end-tx_io_compact
2:
.endif
    call append_code
    mov rax,[code_end]
    mov [t_equal],rax
    mov esi,offset tx_equal
    mov ecx,tx_end-tx_equal
    call append_code
    mov edx,tx_error-tx_equal
    add rdx,rax
    mov [t_error],rdx
    mov edx,tx_status-tx_equal
    mov ecx,[t_status]
    mov [rax+rdx],ecx
    ret
1:  arm TIO
    mov rax,[code_end]
    mov [t_equal],rax
    arm TEQUAL
    mov rax,[code_end]
    mov [t_error],rax
    arm TERROR
    mov rax,[code_end]
    arm TDIE
    cmp qword ptr [t_status],1
    jne 2f
    mov dword ptr [rax],0xd2800020
2:  ret

t_interrupt:
    cmp qword ptr [arm_target],0
    jne 1f
    mov esi,offset tx_interrupt
    mov ecx,tx_int_end-tx_interrupt
    call append_code
    jmp 2f
1:  arm TINT
2:  dual TOK,0x48,0x85,0xc0,0x0f,0x88
    jmp t_reject

# Process operations: spawn, reap and kill need --spawn. All six use
# a shared target-specific adapter table.
t_proc_init:
    cmp r12,T_KILL
    ja 1f
    cmp qword ptr [allow_spawn],1
    jne proc_policy
    mov qword ptr [spawn_seen],1
1:  cmp r12,T_SPAWN
    je 2f
    cmp r12,T_GETENV
    jne 3f
    # Both read the environment through the entry stack pointer.
2:  mov qword ptr [t_argv_used],1
3:  cmp qword ptr [t_proc],0
    jne 6f
    dual JMP,0xe9
    call t_hole
    push rax
    mov rax,[code_end]
    mov [t_proc],rax
    cmp qword ptr [arm_target],0
    jne 4f
    mov esi,offset proc_begin
    mov ecx,proc_end-proc_begin
    call append_code
    jmp 5f
4:  arm TPROC
5:  pop rdi
    call patch
6:  ret
proc_policy:
    error "E09 spawn, reap and kill need --io --spawn in a task without --net"

# File changes: create, resize, rename, unlink and mkdir need --files.
# seek, sync and lock work on descriptors and need only --io. All eight
# use the x86-64 adapter table. AArch64 has no adapter yet and fails closed.
t_files_init:
    cmp qword ptr [stream_mode],0
    jne stream_policy
    cmp qword ptr [arm_target],0
    jne files_target
    cmp r12,T_CREATE
    je 1f
    cmp r12,T_RESIZE
    jb 2f
1:  cmp qword ptr [allow_files],1
    jne files_policy
    mov qword ptr [files_seen],1
2:  cmp qword ptr [t_files],0
    jne 3f
    dual JMP,0xe9
    call t_hole
    push rax
    mov rax,[code_end]
    mov [t_files],rax
    mov esi,offset files_begin
    mov ecx,files_end-files_begin
    call append_code
    pop rdi
    call patch
3:  ret
files_policy:
    error "E09 create, resize, rename, unlink and mkdir need --io --files in a task without --net"
files_target:
    error "E09 file changes are not yet available on aarch64"

# Copy the filesystem adapters once, behind an unconditional jump.
# The code is shared even when the first use is in a skipped branch.
t_fs_init:
    cmp qword ptr [stream_mode],0
    jne stream_policy
    cmp qword ptr [t_fs],0
    jne 3f
    dual JMP,0xe9
    call t_hole
    push rax
    mov rax,[code_end]
    mov [t_fs],rax
    cmp qword ptr [arm_target],0
    jne 1f
    mov esi,offset fs_begin
    mov ecx,fs_end-fs_begin
    call append_code
    jmp 2f
1:  arm TFS
2:  pop rdi
    call patch
3:
    ret

# Calls go only to earlier procedures. Add the callee's bound (EAX)
# once per site, even across mutually exclusive arms. Stop accumulating
# once any procedure exceeds the limit, so a branching call graph cannot
# overflow. Loop detection needs only site counts, bounded by source size.
# EDX says whether this site may perform a forward search.
t_note_dispatch:
    mov rcx,[t_current]
    inc dword ptr [t_live_dispatches]
    cmp dword ptr [t_max_dispatches],T_SHORT_LIMIT
    ja 1f
    add eax,[rcx+T_DISPATCHES]
    mov [rcx+T_DISPATCHES],eax
    cmp eax,[t_max_dispatches]
    jbe 1f
    mov [t_max_dispatches],eax
1:  test edx,edx
    jz 3f
    inc dword ptr [t_live_searches]
    cmp dword ptr [rcx+T_SEARCH],0
    je 2f
    mov dword ptr [t_repeat_search],1
2:  mov dword ptr [rcx+T_SEARCH],1
3:  ret

# Only a standalone optimized task can replace the cache updates.
# No callbacks run between reading the feature byte and publishing it.
# Both templates use the same slots. Change F0 41 0F B0 to 66 90 41 88
# (two-byte NOP and MOV) and the XCHG opcode 86 to MOV 88. The register
# and address bits stay intact. Labels come from the emitted templates.
.equ T_CACHE_STORE,0x88419066
# In a bounded task a short call need not train a counter. A five-byte
# NOP leaves the cache cold. Long calls can still publish a decision.
.macro t_defer slot
    cmp dword ptr [t_max_dispatches],T_SHORT_LIMIT
    ja 3f
    mov dword ptr [rax+\slot],0x00441f0f
    mov byte ptr [rax+\slot+4],0
    jmp 4f
3:  mov dword ptr [rax+\slot],T_CACHE_STORE
4:
.endm
t_specialize_cache:
    cmp qword ptr [t_opt],0
    je 2f
    mov rcx,[arm_target]
    or rcx,[stream_mode]
    or rcx,[allow_net]
    or rcx,[allow_workers]
    jnz 2f
    mov rax,[t_cmpbytes]
    test rax,rax
    jz 1f
    t_defer tx_cmp_defer-tx_cmpbytes
    mov dword ptr [rax+tx_cmp_stage-tx_cmpbytes],T_CACHE_STORE
    mov byte ptr [rax+tx_cmp_done-tx_cmpbytes+1],0x88
1:  mov rax,[t_findbyte]
    test rax,rax
    jz 2f
    t_defer tx_scan_defer-tx_findbyte
    mov byte ptr [rax+tx_scan_done-tx_findbyte+1],0x88
    # One search can use the full allowance even if comparisons repeat.
    # Otherwise use the bound on all search and comparison calls.
    xor ecx,ecx
    cmp dword ptr [t_repeat_search],0
    je 3f
    mov ecx,[t_max_dispatches]
    dec ecx
    cmp ecx,T_SHORT_LIMIT-1
    ja 2f
3:  mov edx,[.Lt_search_limits+rcx*4]
    mov [rax+tx_search_limit-tx_findbyte],edx
2:  ret

# Divide the 128 KiB allowance at assembly time. The emitted helper
# tests the remaining length after the third 64-byte group.
.Lt_search_limits:
    .set .Lt_calls,1
    .rept T_SHORT_LIMIT
        .long (TX_ONCE_LIMIT+TX_SCAN_PREFIX-1)/.Lt_calls+1-TX_SCAN_PREFIX
        .set .Lt_calls,.Lt_calls+1
    .endr
.purgem t_defer

task_finish:
    call t_specialize_cache
    cmp qword ptr [w_chunks],0
    je 1f
    call stream_chunk_entry
1:  call t_float_entry
    cmp qword ptr [stream_mode],0
    jne stream_finish
    cmp qword ptr [allow_net],0
    jne t_module
    mov r9,[code_end]
    lea rax,[r9+16]
    sub rax,offset image
    mov [image+24],rax
    cmp qword ptr [arm_target],0
    jne 1f
    mov esi,offset tx_start
    mov ecx,tx_finish-tx_start
    call append_code
    neg eax
    sub eax,7
    mov [r9+19],eax
    jmp 2f
1:  arm TSTART
    mov word ptr [image+18],183
    mov qword ptr [image+112],65536
    add eax,4
    call arm_image_page
    or eax,3
    mov [r9+20],eax
2:  mov eax,[t_bytes]
    mov [r9],eax
    mov rax,[t_main]
    sub rax,offset image
    mov [r9+4],eax
    mov rax,[t_io]
    mov edx,[rax+32]
    add rax,rdx
    sub rax,offset image
    mov [r9+8],eax
    mov rax,[t_error]
    sub rax,offset image
    mov [r9+12],eax
    jmp seal_image

# A module has no ELF entry point. Its host binds the exact length,
# initializes the mapping and supplies the transport call address.
t_module:
    mov dword ptr [image],0x314d544b
    cmp qword ptr [arm_target],0
    je 1f
    mov word ptr [image+18],183
1:  mov rax,[t_main]
    sub rax,offset image
    mov [image+24],rax
    mov rax,[t_bytes]
    mov [image+32],rax
    emit 75,82,78,49
    jmp seal_image

# rax is the compiler's pointer to the beginning of an earlier block.
t_call:
    call t_clobber
t_direct_call:
    cmp qword ptr [arm_target],0
    jne 1f
    emit 0xe8
    jmp t_relative
1:  call arm_branch
    bts eax,31
    jmp imm32
t_jump:
    dual JMP,0xe9
t_relative:
    cmp qword ptr [arm_target],0
    jne 1f
    sub rax,[code_end]
    sub eax,4
    jmp imm32
1:  call arm_branch
    jmp imm32
t_reject:
    cmp qword ptr [t_opt],0
    je t_long_reject
    cmp qword ptr [arm_target],0
    jne t_opt_reject
t_long_reject:
    mov rax,[t_error]
    jmp t_relative
t_hole:
    mov rax,[code_end]
    push rax
    xor eax,eax
    call imm32
    pop rax
    ret
t_prologue:
    cmp qword ptr [wasm_target],0
    jne wasm_begin
    cmp qword ptr [w_chunks],0
    je 2f
    call stream_bind_chunk
2:  dual ENTER,0x55,0x48,0x89,0xe5,0x48,0x81,0xec
    call t_hole
    cmp qword ptr [arm_target],0
    je 1f
    arm FRAME
1:  ret
t_frame:
    mov rax,[framesize]
    add [stack_budget],rax
    add qword ptr [stack_budget],16
    cmp qword ptr [stack_budget],1048576
    ja large
    cmp qword ptr [wasm_target],0
    je 2f
    web finish
    ret
2:
    cmp qword ptr [arm_target],0
    je 1f
    shl eax,2
    or eax,0xd2800002
1:  mov [rdi],eax
    ret

# rbx points to the callee. The caller owns the argument slots.
t_proc_call:
    cmp qword ptr [rbx+T_SEARCH],0
    je 6f
    mov eax,[rbx+T_DISPATCHES]
    mov edx,[rbx+T_SEARCH]
    call t_note_dispatch
6:  cmp qword ptr [wasm_target],0
    je 5f
    web call
    ret
5:
.ifndef LEAF_ONLY
    xor esi,esi
    call t_transfer
    mov rax,[rbx+F_CODE]
    call t_direct_call
    mov esi,1
    call t_transfer
.else
    mov rax,[rbx+F_CODE]
    call t_call
.endif
    mov rax,[rbx+F_COUNT]
    test rax,rax
    jz 2f
    cmp qword ptr [arm_target],0
    jne 1f
    emit 0x48,0x81,0xc4
    shl eax,3
    jmp imm32
1:  shl eax,13
    or eax,0x9100039c
    jmp imm32
2:  ret

# Input in rbx. The buffer extent is always compiler-owned. The mapped
# base is callee-saved. No value in the task language can name a pointer.
t_address:
    mov rax,[rbx+F_CODE]
    cmp qword ptr [arm_target],0
    jne 1f
    emit 0x49,0x8d,0x97             # lea rdx,[r15+disp32]
    jmp imm32
1:  mov ecx,0xd2800002
    call arm_immediate
    arm TBASE
    ret
t_buf_args:
    web task_base
    call t_address
    dual TPTR,0x48,0x89,0xd0
    call push_result
    call t_extent
    cmp qword ptr [t_opt],0
    je 1f
    cmp qword ptr [arm_target],0
    je t_push_constant             # validated byte extent <= 2^29
1:  call literal
    jmp push_result

# Index is unsigned-checked for both loads and stores. Length is a
# count of elements, with the scale selected only from declaration kind.
# The task mapping is at most 512 MiB. Each offset therefore fits a
# signed disp32, so x86 can combine the base and index in the access.
t_get:
    web task_get
    mov rax,[rbx+F_COUNT]
    cmp qword ptr [arm_target],0
    jne 1f
    call t_byte_table
    jc 3f
    emit 0x48,0x3d
    call imm32
    emit 0x0f,0x83
    call t_reject
3:  mov rax,[rbx+F_CODE]
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne 2f
    emit 0x41,0x0f,0xb6,0x84,0x07   # movzx eax,byte ptr [r15+rax+disp32]
    jmp imm32
2:  emit 0x49,0x8b,0x84,0xc7        # mov rax,[r15+rax*8+disp32]
    jmp imm32
1:  call t_address
    mov rax,[rbx+F_COUNT]
    mov ecx,0xd2800003
    call arm_immediate
    arm TREAD
    call t_reject
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne 3f
    arm TGET
    ret
3:  arm INDEX
    ret
.equ T_SAVED_BYTE_BIT,33
t_put:
    web task_put
    bt r14,T_SAVED_BYTE_BIT
    jnc 5f
    emit 0x59                     # restore the saved byte index
    jmp .Lput_word
5:
    # Reload a deferred frame index directly into RCX. Keep the
    # check below after all effects of the right-hand side.
    test r14,r14
    jz 1f
    movsx eax,r14b
    cmp eax,r14d
    jne 2f
    shl eax,24
    or eax,0x4d8b48
    call imm32
    jmp 3f
2:  emit 0x48,0x8b,0x8d
    mov eax,r14d
    call imm32
    jmp 3f
1:  dual TPOP1,0x59
3:  mov rax,[rbx+F_COUNT]
    cmp qword ptr [arm_target],0
    jne 1f
    emit 0x48,0x81,0xf9
    call imm32
    emit 0x0f,0x83
    call t_reject
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne .Lput_word
    # Only the value check becomes redundant. The destination
    # index check above and all operand effects remain in order.
    cmp r8,T_CMP_BYTE
    je 3f
    emit 0x48,0x3d,255,0,0,0,0x0f,0x87
    call t_reject
3:  emit 0x41,0x88,0x84,0x0f        # mov [r15+rcx+disp32],al
    jmp 4f
.Lput_word:
    emit 0x49,0x89,0x84,0xcf        # mov [r15+rcx*8+disp32],rax
4:  mov rax,[rbx+F_CODE]
    jmp imm32
1:  call t_address
    mov rax,[rbx+F_COUNT]
    mov ecx,0xd2800003
    call arm_immediate
    arm TWRITE
    call t_reject
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne 3f
    arm TU8
    call t_reject
    arm TPUT
    ret
3:  arm TSET
    ret

# edi selects the adapter. esi is its machine arity including hidden
# extents. Pop the prepared operands in reverse evaluation order.
t_io_call:
    xor edx,edx
t_adapter:
.ifndef HEAD_TEST
    cmp qword ptr [t_mirrors],0
    je .Lplain_io
    cmp edi,1
    jbe .Lspill_io
    cmp edi,T_NUMBER-T_ARGC
    je .Lspill_io
    cmp edi,T_BYTE-T_ARGC
    je .Lspill_io
    cmp edi,TA_UNSIGNED_NUMBER
    je .Lspill_io
    cmp edi,T_WRITE-T_ARGC
    jne .Lplain_io
.Lspill_io:
    push rdi
    push rsi
    push rdx
    xor esi,esi
    call t_transfer
    pop rdx
    pop rsi
    pop rdi
    push [t_mirrors]
    mov qword ptr [t_mirrors],0
    call .Lplain_io
    pop [t_mirrors]
    mov esi,1
    jmp t_transfer
.Lplain_io:
.endif
    # AArch64 and Wasm already have compact checked moves.
    cmp edi,T_COPYROWS
    jne 1f
    mov rax,[arm_target]
    or rax,[wasm_target]
    jz 1f
    mov edi,16
1:  cmp qword ptr [wasm_target],0
    je 7f
    mov rax,rdi
    web stream_adapter
    ret
7:
    call t_clobber
    push rdx
    # Keep the nine operands and mode on the private stack. The scanner pops
    # them as a unit. The bounded recursion has the same budget as JSON.
    cmp edi,TA_JSON_SPANS
    je 2f
    cmp edi,TA_JSON_COMPACT
    jne 1f
2:  cmp qword ptr [stream_mode],0
    jne stream_policy
    add qword ptr [stack_budget],JS_STACK
    cmp qword ptr [stack_budget],1048576
    ja large
    cmp edi,TA_JSON_COMPACT
    je .Ladapter_json_compact
    jmp .Ladapter_json_spans
1:
    push rdi
    mov eax,esi
    cmp eax,8
    jb 8f
    dual TPOP7,0x41,0x5b
8:  cmp eax,7
    jb 9f
    dual TPOP6,0x41,0x5a
9:  cmp eax,6
    jb 7f
    dual TPOP5,0x41,0x59
7:
    cmp eax,5
    jb 1f
    dual TPOP4,0x41,0x58
1:  cmp eax,4
    jb 2f
    dual TPOP3,0x59
2:  cmp eax,3
    jb 3f
    dual TPOP2,0x5a
3:  cmp eax,2
    jb 4f
    dual TPOP1,0x5e
4:  test eax,eax
    jz 5f
    dual POP,0x5f
5:  pop rdi
    cmp edi,T_COPYROWS
    je .Ladapter_copyrows
    cmp edi,TA_ZSTDSEQ
    je .Ladapter_zstdseq
    cmp edi,TA_XXHSTRIPES
    je .Ladapter_xxhstripes
    cmp edi,TA_HUFFREAD
    je .Ladapter_huffread
    cmp edi,TA_SEARCHDIR
    je .Ladapter_searchdir
    cmp edi,TA_DIRRECORD
    je .Ladapter_dirrecord
    cmp edi,TA_FINDPAIR
    je .Ladapter_findpair
    cmp edi,TA_WORDSPANS
    je .Ladapter_wordspans
    cmp edi,TA_CRCBYTES
    je .Ladapter_crcbytes
    cmp edi,TA_FINDRUN
    je .Ladapter_findrun
    cmp edi,TA_DROPBEFORE
    je .Ladapter_dropbefore
    # These checked buffer operations need no host services.
    cmp edi,17
    je .Ladapter_findbyte
    cmp edi,TA_FIND_SKIP
    je .Ladapter_find_skip
    cmp edi,18
    je .Ladapter_rfindbyte
    cmp edi,19
    je .Ladapter_countbyte
    cmp edi,31
    je .Ladapter_parse64
    cmp edi,24                    # putnum with i64 or u64
    je .Ladapter_decimal
    cmp edi,25
    je .Ladapter_decimal
    cmp edi,20
    je .Ladapter_findbytes
    cmp edi,28
    je .Ladapter_cmpbytes
    cmp edi,29
    je .Ladapter_sum64
    cmp edi,30
    je .Ladapter_wrap_sum64
    cmp edi,34
    je .Ladapter_sadbytes
    cmp edi,35
    je .Ladapter_utf8
    cmp qword ptr [stream_mode],0
    je .Ladapter_regular
    cmp edi,16
    je .Ladapter_copybytes
    cmp edi,3
    jne 1f
    dual SREAD,0x41,0xff,0x57,16
    jmp .Ladapter_check
1:  cmp edi,4
    jne 1f
    dual SWRITE,0x41,0xff,0x57,24
    jmp .Ladapter_check
1:  cmp qword ptr [w_chunks],0
    je stream_policy
    cmp edi,T_BYTE-T_ARGC
    je .Lchunk_byte
    cmp edi,T_NUMBER-T_ARGC
    je .Lchunk_number
    cmp edi,TA_UNSIGNED_NUMBER
    jne stream_policy
.Lchunk_number:
    # KSC1 uses putnum and the bridge, never the OS descriptor table.
    # Save fd at scratch+24. Pass the value as putnum's fourth argument.
    push rdi
    dual SFORMAT,0x48,0x83,0xec,32,0x48,0x89,0x7c,0x24,24,0x48,0x89,0xf1,0x48,0x89,0xe7,0xbe,20,0,0,0,0x31,0xd2
    pop rdi
    cmp edi,TA_UNSIGNED_NUMBER
    sete dil
    movzx edi,dil
    add edi,24
    # As with an ordinary putnum, a failed conversion faults the task.
    call .Lemit_decimal
    call .Ladapter_required
    jmp .Lchunk_output
.Lchunk_byte:
    dual SBYTECHECK,0x48,0x81,0xfe,255,0,0,0,0x0f,0x87
    call t_reject
    dual SBYTE,0x48,0x83,0xec,32,0x48,0x89,0x7c,0x24,24,0x40,0x88,0x34,0x24,0xb8,1,0,0,0
.Lchunk_output:
    # Only the initialized prefix is written. The host callback checks
    # the descriptor and remaining capacity before advancing the cursor.
    dual SOUTPUT,0x49,0x89,0xc0,0x48,0x89,0xe6,0xba,20,0,0,0,0x31,0xc9,0x48,0x8b,0x7c,0x24,24
    dual SWRITE,0x41,0xff,0x57,24
    dual UPOP,0x48,0x83,0xc4,32
    jmp .Ladapter_check
.Ladapter_regular:
    cmp edi,TA_CMP_SHARED
    je .Ladapter_cmpbytes
    cmp edi,TA_CLAIMPAIR
    jne 1f
    call t_claim_operation
    jmp .Ladapter_check
1:  cmp edi,TA_WRITEBATCH
    jne 1f
    call t_batch_call
    jmp .Ladapter_check
1:  cmp edi,TA_DISKMETA
    jne 1f
    mov edi,7
    jmp .Ladapter_fs
1:  cmp edi,TA_CHILDDISK
    jne 1f
    mov edi,8
    jmp .Ladapter_fs
1:  cmp edi,TA_CHILDMETA
    jne 1f
    mov edi,6
    jmp .Ladapter_fs
1:
    cmp edi,42
    jb 2f
    sub edi,42
    mov rax,[t_files]
    jmp .Ladapter_table
2:  cmp edi,36
    jb 1f
    sub edi,36
    mov rax,[t_proc]
    jmp .Ladapter_table
1:
.ifdef .Lcompact_io
    cmp qword ptr [t_opt],0
    je 1f
    cmp edi,T_ARG-T_ARGC
    je .Ladapter_argscan
    cmp qword ptr [arm_target],0
    jne 1f
    cmp edi,T_OPEN-T_ARGC
    je .Ladapter_open
    cmp edi,T_NUMBER-T_ARGC
    je .Ladapter_signed_output
1:
.endif
    cmp edi,32
    je .Ladapter_parse64s
    cmp edi,33
    je .Ladapter_radix64
    cmp edi,26
    jb 1f
    call t_pool_operation
    jmp .Ladapter_check
1:  cmp edi,23
    jne 8f
    call t_word_output
    jmp .Ladapter_check
8:  cmp edi,14
    je .Ladapter_put
    cmp edi,15
    je .Ladapter_net
    cmp edi,16
    je .Ladapter_copybytes
    # dirmeta and childdir extend the filesystem table at indices 4 and 5.
    cmp edi,21
    jb 1f
    sub edi,17
    jmp .Ladapter_fs
1:
    mov rax,[t_equal]
    cmp edi,9
    je 6f
    mov rax,[t_io]
    jb 7f
    sub edi,10
.Ladapter_fs:
    mov rax,[t_fs]
7:
.Ladapter_table:
    mov edx,[rax+rdi*4]
    add rax,rdx
6:  call t_call
.Ladapter_check:
    pop rdx
    test edx,edx
    jnz 8f
.Ladapter_required:
    dual TOK,0x48,0x85,0xc0,0x0f,0x88
    jmp t_reject
8:  ret
.Ladapter_decimal:
    call .Lemit_decimal
    jmp .Ladapter_check
.Lemit_decimal:
    cmp edi,24
    jne 1f
    dual TSIGN,0x49,0x89,0xc8,0x49,0xc1,0xf8,63,0x4c,0x31,0xc1,0x4c,0x29,0xc1
    jmp 2f
1:  dual TPOS,0x45,0x31,0xc0
2:  jmp .Ladapter_digits
.Ladapter_put:
    cmp qword ptr [arm_target],0
    jne 1f
    mov esi,offset tx_put
    mov ecx,tx_put_end-tx_put
    call append_code
    jmp .Ladapter_check
1:  arm TCOPY
    jmp .Ladapter_check
.Ladapter_net:
    # Save the private expression stack across an aligned ABI call.
    dual TNET,0x49,0x89,0xe4,0x48,0x83,0xe4,0xf0,0x41,0xff,0xd5,0x4c,0x89,0xe4
    jmp .Ladapter_check

# First use of a local helper. RDI points to its cached code address.
# RSI and ECX describe the x86 bytes. EDX selects the Arm template.
# Jump over the body so later calls work even if this call is skipped.
.Lemit_local:
    push rbx
    mov rbx,rdi
    push rsi
    push rcx
.ifdef ENABLE_ARM
    push rdx
.endif
    dual JMP,0xe9
    call t_hole
.ifdef ENABLE_ARM
    pop rdx
.endif
    pop rcx
    pop rsi
    push rax
    mov rax,[code_end]
    mov [rbx],rax
.ifdef ENABLE_ARM
    cmp qword ptr [arm_target],0
    je 1f
    mov esi,edx
    call arm_emit
    jmp 2f
.endif
1:  call append_code
.ifdef .Lcompact_io
    cmp rbx,offset t_signed_output
    jne 2f
    # Both number and byte reserve 24 bytes. Tail-jump to the same
    # checked flush and stack restore used by the standalone table.
    emit 0xe9
    mov rax,[t_io]
    add rax,tx_compact_emit-tx_io_compact
    call t_relative
.endif
2:  pop rdi
    call patch
    mov rax,[rbx]
    pop rbx
    ret

# Dispatch 1 trains the shared feature byte on short scans. Dispatch 2
# uses a wider prefix only with --opt, x86-64 and room for that byte.
# Dispatch 3 puts the feature byte address in R11 after seven operands.
.macro byte_helper name,op=,finish=.Ladapter_check,dispatch=0
.Ladapter_\name:
    .ifc \name,cmpbytes
    push rdi
    .endif
    .if \dispatch==1
    mov eax,1
    xor edx,edx
    .ifc \name,findbyte
    inc edx
    .endif
    call t_note_dispatch
    .endif
    mov edi,offset t_\name
    mov rax,[rdi]
    test rax,rax
    jnz 3f
    .if \dispatch
    cmp qword ptr [arm_target],0
    jne 4f
    .if \dispatch==2
    cmp qword ptr [t_opt],0
    je 4f
    .endif
    # All declarations precede procedures. Reserve one hidden byte
    # beyond every global, once. Full-capacity tasks need no padding.
    cmp qword ptr [t_dispatch],0
    jne 4f
    mov rdx,[t_bytes]
    cmp edx,536870912
    jae 4f
    mov [t_dispatch],rdx
    inc qword ptr [t_bytes]
4:
    .endif
    mov esi,offset tx_\name
    mov ecx,tx_\name\()_end-tx_\name
    .if \dispatch==2
    cmp qword ptr [t_opt],0
    je 8f
    cmp qword ptr [t_dispatch],0
    je 8f
    mov esi,offset tx_wide_\name
    mov ecx,tx_\name\()_end-tx_wide_\name
8:
    .endif
.ifdef ENABLE_ARM
    .ifnb \op
    mov edx,arm_\op
    .endif
.endif
    call .Lemit_local
3:
    .ifc \name,copybytes
    # Normal tasks without workers can use the reserved pool word as
    # a destination hint. Stream hosts and pools own their prefixes.
    cmp qword ptr [arm_target],0
    jne 5f
    cmp qword ptr [stream_mode],0
    jne 6f
    cmp qword ptr [allow_workers],0
    jne 6f
    emit 0x4d,0x89,0xfb              # mov r11,r15
    jmp 7f
6:  emit 0x45,0x31,0xdb              # xor r11d,r11d
7:  mov rax,[t_\name]
5:
    .endif
    .if \dispatch==2
    cmp qword ptr [arm_target],0
    jne 5f
    cmp qword ptr [t_opt],0
    je 5f
    cmp qword ptr [t_dispatch],0
    je 5f
    emit 0x49,0x8d,0x87              # lea rax,[r15+private byte]
    mov rax,[t_dispatch]
    call imm32
    mov rax,[t_\name]
5:
    .elseif \dispatch
    cmp qword ptr [arm_target],0
    jne 5f
    cmp qword ptr [t_dispatch],0
    je 6f
    .ifc \name,findbyte
    emit 0x4d,0x8d,0x8f              # lea r9,[r15+private byte]
    .else
    emit 0x4d,0x8d,0x9f              # lea r11,[r15+private byte]
    .endif
    mov rax,[t_dispatch]
    call imm32
    jmp 7f
6:
    .ifc \name,findbyte
    emit 0x45,0x31,0xc9              # xor r9d,r9d
    .else
    emit 0x45,0x31,0xdb              # xor r11d,r11d
    .endif
7:  mov rax,[t_\name]
5:
    .endif
    .ifc \name,cmpbytes
    pop rcx
    cmp ecx,TA_CMP_SHARED
    jne 8f
    # Same helper and feature byte, with one shared range check.
    add rax,tx_cmpbytes_shared-tx_cmpbytes
8:
    .endif
    call t_call
    jmp \finish
.endm
.ifdef .Lcompact_io
.bss
t_argscan: .quad 0
.text
byte_helper argscan,TARGSCAN
byte_helper open
byte_helper signed_output
.endif
byte_helper copybytes,TCOPYBYTES
byte_helper copyrows,TCOPYBYTES
byte_helper findbyte,TFINDBYTE,.Ladapter_check,1
byte_helper rfindbyte,TRFINDBYTE
byte_helper find_skip,TFIND_SKIP
byte_helper wordspans,TWORDSPANS
byte_helper crcbytes,TCRCBYTES
byte_helper findrun,TFINDRUN,.Ladapter_check,3
byte_helper zstdseq,TZSTDSEQ
byte_helper xxhstripes,TXXHSTRIPES
byte_helper huffread,THUFFREAD
byte_helper dirrecord,TDIRRECORD
byte_helper searchdir,TSEARCHDIR
byte_helper json_spans,TJSON_SPANS
byte_helper json_compact,TJSON_COMPACT
byte_helper countbyte,TCOUNTBYTE,.Ladapter_check,2
byte_helper dropbefore,TDROPBEFORE
byte_helper findbytes,TFINDBYTES,.Ladapter_check,2
byte_helper findpair,TFINDPAIR,.Ladapter_check,2
# No address or count is live across evaluation of a task expression.
# Only the modifying operations need the declared capacity.
# The default form already has a value for an absent key, even if
# that value is -2 or -34. Check the key before the inlined probe.
t_map_default:
    cmp qword ptr [arm_target],0
    jne 1f
    call t_map_literal
1:
    call t_map_address
    cmp r15,T_FITS32
    je .Lmap_probe
    dual TCHECKKEY32,0x89,0xd0,0x48,0x39,0xd0,0x0f,0x85
    call t_reject
.Lmap_probe:
    cmp qword ptr [arm_target],0
    jne 1f
    mov esi,offset tx_default32
    mov ecx,tx_default32_end-tx_default32
    jmp append_code
1:  arm TDEFAULT32
    ret

# R14 starts the entire key save, fallback and register transfer.
# Only a single MOV of a literal can bypass the save. Keep the same
# sign extension and the original conservative task stack charge.
t_map_literal:
    mov rcx,[code_end]
    sub rcx,r14
    cmp rcx,12
    jne 1f
    cmp dword ptr [r14],0xc0c74850   # push rax / mov rax,imm32
    jne 3f
    mov eax,[r14+4]
    mov [r14+6],eax
    mov word ptr [r14+4],0xc2c7     # mov r10,sign_extended_imm32
    jmp 2f
1:  cmp rcx,15
    jne 3f
    mov eax,[r14]
    and eax,0xffffff
    cmp eax,0xb84850                # push rax / movabs rax,imm64
    jne 3f
    mov rax,[r14+3]
    mov [r14+5],rax
    mov byte ptr [r14+4],0xba       # movabs r10,imm64
2:  mov dword ptr [r14],0x49c28948  # mov rdx,rax and the R10 prefix
    sub qword ptr [code_end],2
3:  ret

t_map_address:
    call t_clobber
    cmp qword ptr [arm_target],0
    jne 1f
    emit 0x49,0x8d,0xbf
    mov rax,[rbx+F_CODE]
    call imm32
    cmp r12,T_GET32S
    je 2f
    cmp r12,T_PUT32
    jb 2f
    emit 0xbe
    mov rax,[rbx+F_COUNT]
    call imm32
    jmp 2f
1:  mov rax,[rbx+F_CODE]
    call arm_literal
    arm TMAPBASE
    cmp r12,T_GET32S
    je 2f
    cmp r12,T_PUT32
    jb 2f
    mov rax,[rbx+F_COUNT]
    mov ecx,0xd2800001
    call arm_immediate
2:  ret

t_map_call:
    call t_map_address
    push rbp
    cmp r12,T_GET32S
    jne 1f
    dual TROWARGS,0x48,0x89,0xe6      # mov rsi,rsp
    jmp .Ladapter_get32s
1:  cmp r12,T_GET32
    je .Ladapter_get32
    cmp r12,T_COUNT32
    je .Ladapter_count32
    cmp r12,T_PUT32
    je .Ladapter_put32
    cmp r12,T_PUT32S
    je .Ladapter_put32s
    jmp .Ladapter_reset32

byte_helper get32s,TGET32S,.Lqueries_cleanup
.Lqueries_cleanup:
    dual TROWCLEAN,0x48,0x83,0xc4,72
    jmp .Ladapter_check
byte_helper get32,TGET32
byte_helper count32,TCOUNT32
byte_helper put32,TPUT32
byte_helper put32s,TPUT32S
byte_helper radix64,TRADIX64
byte_helper reset32,TRESET32
byte_helper sadbytes,TSADBYTES,.Ladapter_slice
byte_helper utf8,TUTF8,.Ladapter_slice
byte_helper cmpbytes,TCMPBYTES,.Ladapter_slice,1
byte_helper sum64,TSUM64,.Ladapter_slice
byte_helper wrap_sum64,TWRAP_SUM64,.Ladapter_slice
byte_helper parse64,TPARSE64,.Ladapter_slice
byte_helper parse64s,TPARSE64S,.Ladapter_slice
.Ladapter_slice:
    # Separate status in edx or w1. Negative rejects a malformed range
    # unconditionally. A positive status can be handled by try let.
    pop rdx
    test edx,edx
    jnz 1f
    dual TSLICE_OK,0x85,0xd2,0x0f,0x85
    jmp t_reject
1:  dual TSLICE_RANGE,0x85,0xd2,0x0f,0x88
    jmp t_reject
.bss
t_digits: .quad 0
.text
byte_helper digits,TDIGITS,.Ldigits_ready
.Ldigits_ready:
    ret

# STRING is copied as non-executed data in the RX image. No runtime
# address escapes to user code. Append LF for say and fail (edi = 1).
t_string:
    save
    cmp qword ptr [tok],STRING
    jne task_syntax
    mov r12,rdi
    dual JMP,0xe9
    call t_hole
    mov r13,rax
    mov r14,[code_end]
    mov rsi,[lexeme]
    xor ecx,ecx
1:  cmp byte ptr [rsi+rcx],0
    je 2f
    inc ecx
    jmp 1b
2:  mov r15,rcx
    call append_code
    test r12,r12
    jz 3f
    emit 10
    inc r15
3:  mov rax,[code_end]
    sub rax,offset image
    test eax,3
    jz 4f
    emit 0
    jmp 3b
4:  mov rdi,r13
    call patch
    mov rax,r14
    cmp qword ptr [arm_target],0
    jne 5f
    emit 0x48,0x8d,0x05
    call t_relative
    jmp 6f
5:  sub rax,[code_end]
    sar eax,2
    and eax,0x7ffff
    shl eax,5
    or eax,0x10000000
    call imm32
6:  call push_result
    mov rax,r15
    call literal
    call push_result
    call next
    mov rax,r15
    done
