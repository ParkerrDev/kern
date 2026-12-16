# Direct WebAssembly binary lowering. A scalar expression leaves one i64
# on the operand stack. Arguments stay in source order, including calls.
# No host imports, writable static data, native stubs or runtime linker.
str target_wasm, "wasm32"
str w_export_flag, "--export"
str w_unknown, "E08 unknown wasm32 function at --export number "
str w_reserved, "E08 reserved wasm32 export name "
str w_duplicate, "E08 duplicate wasm32 export "
str w_wrong_proc, "E24 wasm32 task export requires matching proc parameters and result (i64 by default, f32 or f64 with suffix), rejected "
str w_wrong_type, "E24 wasm32 export requires fn with unrestricted i64 parameters and an i64 result, rejected "
str w_map_name, "v_map"
str w_render_name, "v_render"
str w_memory_name, "v_memory"
str batch_flag, "--batch"
str preserve_input_flag, "--preserve-input"
str simd_flag, "--simd"
str relaxed_flag, "--relaxed-simd"
str chunks_flag, "--chunks"
str chunk_proc, "v_chunk"
str chunk_input, "v_input"
.bss
.balign 8
wasm_target: .quad 0
w_state: .quad 0
w_export_count: .quad 0
w_export_names: .skip F_MAX*8
# One plus the function index when the public entry differs from F_CODE.
w_wrapper: .skip F_MAX*4
w_abi_mask: .quad 0
w_abi: .skip F_MAX               # 0 i64, 1 i32, 2 f32, 3 f64, 4 u8
w_map_float: .byte 0             # offset from integer load/store opcode
.balign 8
w_export_seen: .skip F_MAX/8
w_lookup: .skip 1027
.balign 8
w_batch: .quad 0
w_preserve: .quad 0              # store results after the packed input
w_grouped: .quad 0                # --opt on named task batches
w_rows: .quad 0                   # one map per explicit export in batch builds
w_simd: .quad 0
w_relaxed: .quad 0
w_chunks: .quad 0
ws_chunk_index: .quad 0
ws_direct_base: .quad 0
ws_direct_cap: .quad 0
w_active: .quad 0
w_count: .quad 0
w_arity: .quad 0
w_temps: .quad 0
w_bound: .quad 0
w_atom_start: .quad 0
w_atom_end: .quad 0
w_literal_value: .quad 0
w_pair: .quad 0
w_cmp_begin: .quad 0
w_cmp_end: .quad 0
w_short_pos: .quad 0
.section .rodata
# Byte exports reuse the i32 function type, with their own checked adapter.
w_valtypes: .byte 0x7e,0x7f,0x7d,0x7c
w_leaf_modes: .byte 0,1,4,8,32
w_widths: .byte 8,4,4,8,1
w_suffixes: .ascii ":i32:f32:f64"
.bss
# Keys are ABI * 33 + arity. The one-based type ids fit a byte, but
# indices from 128 up need two bytes in the WebAssembly output.
.equ W_ARITIES,33
.equ W_SIGNATURES,W_ARITIES*4
w_types: .skip W_SIGNATURES
.balign 8
# Body start, parameter count, additional local count. One sentinel.
w_meta: .skip (F_MAX+1)*16
w_bodies: .skip IMAGE_LIMIT
.text
w_export_usage:
    error "E08 --export requires a wasm32 library without --stream, --strict or --spec"
wasm_profile:
    cmp qword ptr [w_preserve],0
    je 1f
    cmp qword ptr [w_batch],1
    je 1f
    error "E08 --preserve-input requires --batch"
1:  cmp qword ptr [w_export_count],0
    je .Lwasm_chunks
    cmp qword ptr [wasm_target],1
    jne w_export_usage
    cmp qword ptr [mode],1
    ja w_export_usage
    mov rax,[stream_mode]
    or rax,[show_assumptions]
    or rax,[symbols_base]
    or rax,[strict_mode]
    jnz w_export_usage
    cmp qword ptr [allow_io],0
    je .Lwasm_chunks
    # Named tasks share the checked stream subset, without descriptors.
    cmp qword ptr [w_chunks],0
    jne w_export_usage
    mov qword ptr [w_state],1
    mov qword ptr [stream_mode],1
    cmp qword ptr [w_batch],0
    je .Lwasm_chunks
    # Consume the request here. Native task optimizations use a different
    # execution model and must stay disabled throughout Wasm lowering.
    mov rax,[t_opt]
    mov [w_grouped],rax
    mov qword ptr [t_opt],0
.Lwasm_chunks:
    cmp qword ptr [w_chunks],0
    je .Lwasm_profile
    cmp qword ptr [target_seen],1
    jne ws_chunks_usage
    cmp qword ptr [stream_mode],1
    jne ws_chunks_usage
    mov rax,[show_assumptions]
    or rax,[symbols_base]
    jnz ws_chunks_usage
.Lwasm_profile:
    cmp qword ptr [w_batch],0
    je 1f
    mov rax,[w_export_count]
    mov [w_rows],rax
1:  cmp qword ptr [w_simd],0
    je 3f
    cmp qword ptr [wasm_target],0
    je w_simd_usage
    cmp qword ptr [stream_mode],0
    jne 1f
    cmp qword ptr [w_batch],1
    jne w_simd_usage
1:  cmp qword ptr [mode],2
    je w_simd_usage
    mov rax,[show_assumptions]
    or rax,[symbols_base]
    jnz w_simd_usage
3:
    cmp qword ptr [wasm_target],0
    jne 1f
    cmp qword ptr [w_batch],0
    je 2f
    error "E08 --batch requires --target wasm32"
1:  mov rax,[module_mode]
    or rax,[mapping]
    cmp qword ptr [stream_mode],0
    je 4f
    cmp qword ptr [w_state],0
    jne 5f
    or rax,[w_batch]
    jmp 5f
4:
    or rax,[allow_io]
5:  or rax,[allow_raw]
    or rax,[allow_parallel]
    or rax,[allow_net]
    or rax,[allow_workers]
    or rax,[allow_spawn]
    or rax,[allow_files]
    or rax,[t_opt]
    jnz wasm_native_only
2:  ret
wasm_native_only:
    error "E08 wasm32 accepts pure functions or bounded --io tasks with --stream or --export and no native options"

wasm_init:
    mov qword ptr [code_end],offset w_bodies
    mov qword ptr [w_bound],offset w_bodies+IMAGE_LIMIT
    ret
wasm_begin:
    cmp qword ptr [w_state],0
    je 1f
    # main is last and takes no arguments. All procedure names are
    # visible here, before the parser checks for unused task bindings.
    cmp qword ptr [t_main],0
    je .Lwasm_begin
    call w_resolve_exports
    jmp .Lwasm_begin
1:  cmp qword ptr [w_chunks],0
    je .Lwasm_begin
    cmp qword ptr [task_mode],0
    je ws_chunks_usage
    call stream_bind_chunk
    jmp .Lwasm_begin

# Called at the procedure declaration, before unused binding checks.
# Record the native code address or Wasm function index, respectively.
stream_bind_chunk:
    mov rdi,[rbx]
    mov esi,offset chunk_proc
    call streq
    jne .Lchunk_done
    cmp qword ptr [rbx+T_SORT],0
    jnz ws_chunks_usage
    cmp qword ptr [rbx+F_COUNT],0
    je .Lws_record_chunk
    cmp qword ptr [rbx+F_COUNT],1
    jne ws_chunks_usage
    mov rax,[rbx+T_PARAMS]
    cmp qword ptr [rax],0
    jne ws_chunks_usage
    mov edi,offset chunk_input
    call t_find
    test rax,rax
    jz ws_chunks_usage
    cmp qword ptr [rax+T_KIND],T_BUF
    jne ws_chunks_usage
    mov rcx,[rax+F_CODE]
    mov [ws_direct_base],rcx
    mov rcx,[rax+F_COUNT]
    mov [ws_direct_cap],rcx
.Lws_record_chunk:
    mov rax,[rbx+F_CODE]
    cmp qword ptr [wasm_target],0
    cmovne rax,[w_count]
    mov [ws_chunk_index],rax
    mov qword ptr [rbx+T_USED],1
.Lchunk_done:
    ret
.Lwasm_begin:
    mov rax,[w_count]
    cmp rax,F_MAX
    jae large
    mov [rbx+F_CODE],rax
    shl rax,4
    mov rcx,[code_end]
    mov [w_meta+rax],rcx
    mov [ws_guard_start],rcx
    mov qword ptr [ws_guard_body],0
    mov qword ptr [ws_guard_return],0
    mov qword ptr [ws_guard_args],0
    mov rcx,[rbx+F_COUNT]
    mov [w_meta+rax+8],ecx
    mov [w_arity],rcx
    push rdi
    mov edi,offset ws_local_max
    mov ecx,128
    mov rax,-1
    rep stosq
    pop rdi
    mov qword ptr [w_temps],0
    mov qword ptr [w_active],1
    ret
w_finish:
    call wa_finish
    mov rax,[w_count]
    shl rax,4
    mov rcx,[framesize]
    shr rcx,3
    jz 1f
    add rcx,3                   # temporary registers precede frame slots
    jmp 2f
1:  mov rcx,[w_temps]
2:  mov [w_meta+rax+12],ecx
    cmp qword ptr [task_mode],0
    je 3f
    # A final return value is already the function result. Nested returns
    # have a later control delimiter and keep their branch. A terminal
    # void if already has an unreachable continuation in its parent.
    cmp rdi,[ws_return_end]
    jne 4f
    call ws_tail_write
    dec rdi
    jmp 4f
3:
    call w_schedule
4:  call w_end
    mov rax,[w_count]
    shl rax,4
    mov [w_meta+rax+16],rdi
    inc qword ptr [w_count]
    mov qword ptr [w_active],0
    ret

# rdi is the cursor. Bound every write in both staging and publication.
.macro wb bytes:vararg
    .pushsection .rodata
.Lwb\@: .byte \bytes
    .set .Lwn\@,.-.Lwb\@
    .popsection
    mov esi,offset .Lwb\@
    mov ecx,.Lwn\@
    call w_copy
.endm
w_copy:
    lea rdx,[rdi+rcx]
    cmp rdx,[w_bound]
    ja large
    rep movsb
    ret
w_byte:
    cmp rdi,[w_bound]
    jae large
    stosb
    ret
w_unsigned:
    mov rdx,rax
    and eax,127
    shr rdx,7
    jz w_byte
    or al,128
    call w_byte
    mov rax,rdx
    jmp w_unsigned
w_const:
    wb 0x42
# Signed LEB stops when the remaining bits are the sign extension of bit 6.
w_signed:
    mov rdx,rax
    and eax,127
    sar rdx,7
    mov ecx,eax
    shl ecx,25
    sar ecx,31
    movsxd rcx,ecx
    cmp rdx,rcx
    je w_byte
    or al,128
    call w_byte
    mov rax,rdx
    jmp w_signed

# Incoming frame offsets count back from the last argument at +16.
# The first negative slot is local arity+3.
w_local:
    sar rax,3
    neg rax
    js 1f
    add rax,2
    jmp 2f
1:  inc rax
2:  add rax,[w_arity]
    jmp w_unsigned
w_load:
    wb 0x20
    jmp w_local
w_store:
    wb 0x21
    jmp w_local
w_call:
    wb 0x10
    mov rax,[rbx+F_CODE]
    cmp qword ptr [w_state],0
    je w_unsigned
    cmp rax,[w_count]
    jae large
    inc qword ptr [wa_exits]
    bts qword ptr [ws_internal],rax
    jmp w_unsigned
.macro wt opcode,index
    wb \opcode
    cmp qword ptr [w_temps],\index+1
    jae .Ltmp\@
    mov qword ptr [w_temps],\index+1
.Ltmp\@:
    mov rax,[w_arity]
    add eax,\index
    call w_byte
.endm

.section .rodata
# Mirrors operators in expr.s, starting at equality.
w_ops: .byte 0x51,0x52,0x53,0x55,0x57,0x59,0x7c,0x7d,0x7e,0x7f,0x81
.text
# Track complete operand boundaries, never byte patterns inside LEBs.
# Two adjacent simple reads can be repeated for select without replaying
# calls, checks, array accesses or possibly trapping arithmetic.
w_number:
    call w_atom
    mov [w_literal_value],rax
    call w_const
    mov [w_atom_end],rdi
    ret
w_read:
    call w_atom
    call w_load
    mov [w_atom_end],rdi
    ret
w_atom:
    xor ecx,ecx
    cmp rdi,[w_atom_end]
    cmove rcx,[w_atom_start]
    mov [w_pair],rcx
    mov [w_atom_start],rdi
    ret
w_invalidate:
    mov qword ptr [w_atom_end],0
    mov qword ptr [w_cmp_end],0
    mov qword ptr [w_short_pos],0
    ret

w_binary:
    xor ecx,ecx
    cmp rdi,[w_atom_end]
    cmove rcx,[w_pair]
    mov [w_cmp_begin],rcx
    mov r8,r13
    sub r8,offset operators+64
    shr r8,5
    cmp r8,10
    ja large
    # Fold only a complete pair of local reads of the same value.
    # The ordinary arithmetic checker still proves a nonzero divisor.
    cmp r12,r14
    jne .Lw_normal_binary
    test rcx,rcx
    jz .Lw_normal_binary
    cmp byte ptr [rcx],0x20
    jne .Lw_normal_binary
    mov rsi,[w_atom_start]
    cmp byte ptr [rsi],0x20
    jne .Lw_normal_binary
    cmp r8d,7
    je .Lw_same
    cmp r8d,9
    jb .Lw_normal_binary
.Lw_same:
    mov rdi,rcx
    xor eax,eax
    cmp r8d,9
    sete al
    call w_const
    jmp w_invalidate
.Lw_normal_binary:
    cmp r8,9
    jae w_division
    cmp r8,2
    jb 1f
    cmp r8,5
    ja 1f
    mov rax,[tok]
    cmp eax,60
    je 2f
    cmp eax,62
    je 2f
    cmp eax,K_LE
    je 2f
    cmp eax,K_GE
    jne 1f
2:  mov qword ptr [w_cmp_begin],0
    wt 0x22,0                  # local.tee the shared comparison operand
1:  mov al,[w_ops+r8]
    call w_byte
    cmp r8,5
    ja 3f
    wb 0xad                     # normalize i32 predicate to a Kern word
    mov [w_cmp_end],rdi
3:  ret
# Only replace a complete positive literal. For unknown signs, a
# power-of-two divisor needs a bias to preserve truncation toward zero.
w_division:
    cmp rdi,[w_atom_end]
    jne 1f
    mov rsi,[w_atom_start]
    cmp byte ptr [rsi],0x42
    jne 1f
    cmp qword ptr [r14+KNOWN],0
    je 1f
    mov rax,[r14+LO]
    cmp rax,[r14+HI]
    jne 1f
    test rax,rax
    jle 1f
    cmp rax,[w_literal_value]
    jne 1f
    lea rcx,[rax-1]
    cmp qword ptr [r12+KNOWN],0
    je .Lw_maybe_signed
    cmp qword ptr [r12+LO],0
    jl .Lw_maybe_signed
    test rcx,rax
    jnz 2f
.Lw_unsigned_power:
    mov rdi,rsi
    cmp r8,9
    je 3f
    mov rax,rcx
    call w_const
    wb 0x83
    jmp w_invalidate
3:  bsf rax,rax
    call w_const
    wb 0x88
    jmp w_invalidate
2:  cmp r8,9
    je w_reciprocal
    mov al,[w_ops+r8]
    inc al                      # both operands nonnegative
    jmp w_byte
1:  mov al,[w_ops+r8]
    jmp w_byte

.Lw_maybe_signed:
    test rcx,rax
    jnz 1b
    test rcx,rcx
    jz .Lw_unsigned_power      # unit divisor, no shift by 64
    mov rdi,rsi
    mov r10,rcx                # divisor - 1
    bsf r9,rax                 # k in 1..62
    # Evaluate x once. Bias is 2^k - 1 for x < 0 and zero otherwise.
    wt 0x22,0
    wt 0x20,0
    wb 0x42,63,0x87,0x42
    mov eax,64
    sub eax,r9d
    call w_byte
    wb 0x88
    cmp r8,9
    je .Lw_biased_quotient
    wt 0x22,0
    wb 0x7c
    mov rax,r10
    call w_const
    wb 0x83
    wt 0x20,0
    wb 0x7d
    jmp w_invalidate
.Lw_biased_quotient:
    wb 0x7c,0x42
    mov eax,r9d
    call w_byte
    wb 0x87
    jmp w_invalidate

# Divide an interval-checked nonnegative word by a positive constant d.
# Let m = ceil(2^k / d), e = m*d - 2^k. If hi*e < 2^k, the rounding
# error for every input is below 1/d and cannot change the quotient.
# Also prove hi*m fits the unsigned word before emitting a multiply.
w_reciprocal:
    mov r9,rax
    mov r10,[r12+HI]
    # A positive even divisor d = 2^s * odd can use a smaller
    # reciprocal after a shift. This often keeps the product in 32 bits
    # for packed pixels. The original literal stays intact on failure.
    cmp qword ptr [w_simd],0
    je 1f
    bsf rcx,r9
    shr r9,cl
    shr r10,cl
1:  bsr rcx,r9
    mov r11d,1
    shl r11,cl
.Lrecip_try:
    mov rax,r11
    xor edx,edx
    div r9
    lea r8,[rax+1]               # d is not a power of two
    mov rax,r9
    sub rax,rdx
    mul r10
    test rdx,rdx
    jnz .Lrecip_next
    cmp rax,r11
    jb .Lrecip_check
.Lrecip_next:
    shl r11,1
    jnz .Lrecip_try
.Lrecip_fallback:
    mov al,0x80                  # i64.div_u
    jmp w_byte
.Lrecip_check:
    mov rax,r8
    mul r10
    test rdx,rdx
    jnz .Lrecip_fallback
    mov rdi,rsi
    cmp r9,[w_literal_value]
    je 1f
    bsf rax,[w_literal_value]
    call w_const
    wb 0x88
1:  mov rax,r8
    call w_const
    wb 0x7e
    bsf rax,r11
    call w_const
    wb 0x88
    jmp w_invalidate
w_middle:
    wt 0x20,0
    ret
w_negate:
    wb 0x42,0x7f,0x7e
    ret
w_not:
    wb 0x50,0xad
    mov qword ptr [w_cmp_begin],0
    mov [w_cmp_end],rdi
    ret
w_short:
    cmp rdi,[w_cmp_end]
    jne 2f
    lea rax,[rdi+6]
    mov [w_short_pos],rax
2:
    cmp dword ptr [r13],K_AND
    jne 1f
    wb 0x50,0x04,0x7e,0x42,0,0x05  # if !lhs then false else rhs
    ret
1:  wb 0xa7,0x04,0x7e,0x42,1,0x05
    ret
# Only speculate a comparison of two unconditionally safe atoms.
# Replace the left extension and six-byte conditional with i32.and/or.
# rax is this operator's own first RHS byte, even for nested conditions.
w_short_end:
    cmp rax,[w_short_pos]
    jne w_end
    cmp rax,[w_cmp_begin]
    jne w_end
    cmp rdi,[w_cmp_end]
    jne w_end
    mov rcx,rdi
    sub rcx,rax
    dec rcx
    mov rsi,rax
    lea rdi,[rax-7]
    call w_copy
    cmp dword ptr [r13],K_AND
    jne 1f
    wb 0x71,0xad
    jmp w_invalidate
1:  wb 0x72,0xad
    jmp w_invalidate
w_if:
    wb 0xa7,0x04,0x7e
    ret
# if predicate { 1 } else { 0 } already has a normalized i64.
# Check exact arm boundaries as well as instructions.
w_join:
    lea rax,[rsi+6]
    cmp rax,rbp
    jne w_end
    lea rax,[rbp+2]
    cmp rax,rdi
    jne w_end
    cmp word ptr [rsi+3],0x0142
    jne w_end
    cmp word ptr [rbp],0x0042
    jne w_end
    mov rdi,rsi
    jmp w_invalidate
w_else:
    wb 0x05
    ret
w_end:
    cmp rdi,[ws_guard_return]
    jne 1f
    mov rcx,[ws_guard_arg]
    bts qword ptr [ws_guard_args],rcx
    mov rdx,[ws_guard_limit]
    mov [ws_arg_max+rcx*8],rdx
    lea rcx,[rdi+1]
    mov [ws_guard_start],rcx
1:  wb 0x0b
    ret
w_drop:
    wb 0x1a
    ret
w_watch:
    wb 0x50,0x04,0x40,0x00,0x0b
    ret
# The subject can be overwritten inside a taken arm. All remaining
# tests live in the else path where that arm never ran.
w_subject:
    wt 0x21,0
    ret
w_case:
    mov r8,rax
    wt 0x20,0
    mov rax,r8
    call w_const
    wb 0x51,0x04,0x7e
    ret

w_extrema:
    mov r8b,0x53
    test ebx,ebx
    jz 1f
    mov r8b,0x55
1:  cmp rdi,[w_atom_end]
    jne w_choose
    mov rsi,[w_pair]
    test rsi,rsi
    jz 2f
    mov rcx,rdi
    sub rcx,rsi
    call w_copy
    jmp w_select
2:  # The left side is computed. Save it once before the simple right
    # operand (at most an opcode and ten bytes of signed LEB).
    mov rsi,[w_atom_start]
    mov r9,rdi
    sub r9,rsi
    cmp r9,11
    ja large
    sub rsp,16
    mov rdi,rsp
    mov rcx,r9
    rep movsb
    mov rdi,[w_atom_start]
    wt 0x22,0
    mov rsi,rsp
    mov rcx,r9
    call w_copy
    wt 0x20,0
    mov rsi,rsp
    mov rcx,r9
    call w_copy
    add rsp,16
    jmp w_select
w_min:
    mov r8b,0x53
    jmp w_choose
w_max:
    mov r8b,0x55
w_choose:
    wt 0x21,1
    wt 0x22,0
    wt 0x20,1
    wt 0x20,0
    wt 0x20,1
w_select:
    mov al,r8b
    call w_byte
    wb 0x1b
    ret
w_median:
    # max(min(a,b), min(max(a,b),c))
    wt 0x21,2
    call w_min
    wt 0x20,0
    wt 0x20,1
    call w_max
    wt 0x20,2
    call w_min
    jmp w_max
w_loop:
    wb 0x02,0x40,0x03,0x40
    ret
w_limit:
    mov rax,rbp
    call w_load
    wb 0x59,0x0d,1              # index >= limit exits the block
    ret
w_next:
    lea rax,[rbp-16]
    call w_load
    wb 0x42,1,0x7c
    lea rax,[rbp-16]
    call w_store
    wb 0x0c,0,0x0b,0x0b
    ret

# Dynamic indexing uses one branch table. A list contains constants,
# a moved frame array contains locals. Neither is writable via JS memory.
w_array:
    mov r9,[r13+LO]
    jmp w_index
w_list:
    xor r9d,r9d
w_index:
    test rbx,rbx
    jnz 1f
    wb 0
    ret
1:
    wt 0x21,0
    wt 0x20,0
    mov rax,rbx
    call w_const
    wb 0x5a,0x04,0x40,0,0x0b    # unsigned >= traps before narrowing
    wb 0x02,0x7e
    xor r8d,r8d
1:  wb 0x02,0x40
    inc r8
    cmp r8,rbx
    jb 1b
    wt 0x20,0
    wb 0xa7,0x0e
    lea rax,[rbx-1]
    call w_unsigned
    xor r8d,r8d
2:  mov rax,r8
    call w_unsigned
    inc r8
    cmp r8,rbx
    jb 2b
    xor r8d,r8d
3:  call w_end
    test r9,r9
    jz 4f
    lea rax,[r9+r8*8]
    call w_load
    jmp 5f
4:  mov rax,[r15+F_TYPES+r8*8]
    call w_const
5:  inc r8
    cmp r8,rbx
    je w_end
    wb 0x0c
    mov rax,rbx
    sub rax,r8
    call w_unsigned
    jmp 3b

# Reserve a maximum-width u32 and compact after writing the payload.
# Sections can contain length-prefixed bodies, but bodies never nest.
.macro w_open
    push rdi
    add rdi,5
    cmp rdi,[w_bound]
    ja large
.endm
.macro w_close
    mov rax,rdi
    pop rdi
    lea rsi,[rdi+5]
    sub rax,rsi
    mov rcx,rax
    call w_unsigned
    call w_copy
.endm

# Resolve explicit names in command order. Replace argv pointers with
# descriptors. The symbol table uses a v_ prefix.
w_resolve_exports:
    save
    xor r12d,r12d
.Lresolve_next:
    cmp r12,[w_export_count]
    jae .Lresolved
    mov r9,[w_export_names+r12*8]
    xor edx,edx
1:  cmp byte ptr [r9+rdx],0
    je 2f
    inc edx
    cmp edx,1028                 # identifier plus optional suffix
    jbe 1b
    jmp .Lexport_unknown
2:  cmp edx,3
    jbe 3f
    cmp dword ptr [r9+rdx-3],0x0038753a  # :u8 and the terminating zero
    jne .Lresolve_wide
    sub edx,3
    mov ecx,4
    jmp .Lresolve_abi
.Lresolve_wide:
    mov eax,[r9+rdx-4]
    mov ecx,3
1:  cmp eax,[w_suffixes+rcx*4-4]
    je 2f
    dec ecx
    jnz 1b
    jmp 3f
2:  sub edx,4
.Lresolve_abi:
    mov [w_abi+r12],cl
    bts qword ptr [w_abi_mask],rcx
3:  cmp edx,1024
    ja .Lexport_unknown
    mov word ptr [w_lookup],0x5f76
    mov edi,offset w_lookup+2
    mov rsi,r9
    mov ecx,edx
    rep movsb
    mov byte ptr [rdi],0
    .irp reserved,main_name,w_map_name,w_render_name,w_memory_name
        mov edi,offset w_lookup
        mov esi,offset \reserved
        call streq
        je .Lexport_reserved
    .endr
    mov edi,offset w_lookup
    cmp qword ptr [w_state],0
    jne .Lresolve_proc
    call find_function
    test rax,rax
    jz .Lexport_unknown
    mov rbx,rax
    test byte ptr [w_abi+r12],2   # float signatures require a task
    jnz .Lexport_type
    call word_entry
    jne .Lexport_type
    jmp .Lexport_index
.Lresolve_proc:
    call t_find
    test rax,rax
    jz .Lexport_unknown
    mov rbx,rax
    cmp qword ptr [rbx+T_KIND],T_PROC
    jne .Lexport_proc_type
    movzx eax,byte ptr [w_abi+r12]
    xor r8d,r8d                   # both integer adapters require signed words
    test eax,2
    jz 1f
    lea r8d,[rax+F32-2]
1:  cmp [rbx+T_SORT],r8
    jne .Lexport_proc_type
    mov rcx,[rbx+F_COUNT]
    mov rdx,[rbx+T_PARAMS]
1:  test rcx,rcx
    jz 2f
    dec rcx
    cmp [rdx+rcx*8],r8
    jne .Lexport_proc_type
    jmp 1b
2:  mov qword ptr [rbx+T_USED],1
.Lexport_index:
    mov rax,[rbx+F_CODE]
    cmp rax,[w_count]
    jae .Lexport_type
    bts qword ptr [w_export_seen],rax
    jc .Lexport_duplicate
    movzx ecx,byte ptr [w_abi+r12]
    mov cl,[w_leaf_modes+rcx]
    mov [wl_mode+rax],cl
    mov [w_export_names+r12*8],rbx
    inc r12
    jmp .Lresolve_next
.Lresolved:
    done
.Lexport_unknown:
    # Do not echo arbitrary command line bytes in terminal diagnostics.
    lea rdi,[r12+1]
    call decimal
    mov r8,rdi
    cat rax,w_unknown,r8
    mov rdi,rax
    jmp fail
.Lexport_reserved:
    mov eax,offset w_reserved
    jmp .Lexport_error
.Lexport_duplicate:
    mov eax,offset w_duplicate
    jmp .Lexport_error
.Lexport_proc_type:
    mov eax,offset w_wrong_proc
    jmp .Lexport_error
.Lexport_type:
    mov eax,offset w_wrong_type
.Lexport_error:
    cat rax,rax,w_lookup+2
    mov rdi,rax
    jmp fail

# rbp = main arity, r15 = main index, r12 = distinct scalar signatures,
# r13 = start or main helpers, r14 = total functions including named maps.
wasm_finish:
    cmp qword ptr [task_mode],0
    jne w_stream_finish
    save
    call w_resolve_exports
    cmp qword ptr [w_abi_mask],0
    je 1f
    mov rdi,[code_end]
    call w_adapters
1:  mov rax,[entry]
    test rax,rax
    jnz 1f
    cmp qword ptr [w_export_count],0
    je .Lneed_main
    # A pure library may supply its SIMD kernel through a named map.
    xor r13d,r13d
    jmp 2f
.Lneed_main:
    error "E05 build requires fn main"
1:  mov r15,[rax+F_CODE]
    mov rbp,[rax+F_COUNT]
    mov r13,[w_batch]
    test r13,r13
    jz 2f
    cmp rbp,2
    jb 2f
    inc r13
2:  mov r14,[w_count]
    add r14,r13
    add r14,[w_rows]
    mov edi,offset image
    mov qword ptr [w_bound],offset image_end
    wb 0,97,115,109,1,0,0,0
    call w_signatures
    call w_declarations
    call w_exports
    call w_code
    mov [code_end],rdi
    done

w_signatures:
    # An entry can replace its original word signature. Collect the
    # final keys once, so no unused original type reaches the module.
    xor ebx,ebx
1:  cmp rbx,[w_count]
    jae 2f
    mov rax,rbx
    shl rax,4
    mov eax,[w_meta+rax+8]
    cmp eax,W_SIGNATURES
    jae large
    mov byte ptr [w_types+rax],1
    inc ebx
    jmp 1b
2:  xor ebx,ebx
    xor r12d,r12d
1:  cmp byte ptr [w_types+rbx],0
    je 2f
    inc r12
    mov [w_types+rbx],r12b
2:  inc ebx
    cmp ebx,W_SIGNATURES
    jb 1b
    wb 1
    w_open
    mov rax,r12
    add rax,[w_state]            # start
    add rax,[w_batch]            # all maps share one signature
    cmp r13,2
    jb 1f
    inc rax                      # render
1:  call w_unsigned
    xor ebx,ebx
3:  cmp byte ptr [w_types+rbx],0
    je 4f
    wb 0x60
    mov eax,ebx
    xor edx,edx
    mov ecx,W_ARITIES
    div ecx
    mov r9b,[w_valtypes+rax]
    mov eax,edx
    call w_byte
    mov ecx,edx
    mov al,r9b
    call w_repeat_type
    wb 1
    mov al,r9b
    call w_byte
4:  inc ebx
    cmp ebx,W_SIGNATURES
    jb 3b
    cmp qword ptr [w_state],0
    je 6f
    wb 0x60,0,0                 # start() -> void
6:  cmp qword ptr [w_batch],0
    je 5f
    wb 0x60,1,0x7f,0            # map(count)
    cmp r13,2
    jb 5f
    wb 0x60
    mov rax,rbp
    call w_byte
    wb 0x7f,0x7f
    lea rcx,[rbp-2]
    call w_words
    wb 0                         # render(width,height,...uniforms)
5:  w_close
    ret
w_words:
    mov al,0x7e
w_repeat_type:
    lea rdx,[rdi+rcx]
    cmp rdx,[w_bound]
    ja large
    rep stosb
    ret
w_declarations:
    wb 3
    w_open
    mov rax,r14
    call w_unsigned
    xor ebx,ebx
1:  mov rax,rbx
    shl rax,4
    mov eax,[w_meta+rax+8]
    movzx eax,byte ptr [w_types+rax]
    dec eax
    call w_unsigned
    inc rbx
    cmp rbx,[w_count]
    jb 1b
    xor ebx,ebx
2:  cmp rbx,r13
    jae 3f
    lea rax,[r12+rbx]
    call w_unsigned
    inc ebx
    jmp 2b
3:  mov rcx,[w_rows]
4:  test rcx,rcx
    jz 5f
    mov rax,r12
    add rax,[w_state]
    call w_unsigned
    dec rcx
    jmp 4b
5:
    w_close
    ret
w_exports:
    cmp qword ptr [w_state],0
    jne 1f
    cmp qword ptr [w_batch],0
    je 1f
    # 1 initial page. The maximum keeps checked byte offsets below 2 GiB.
    wb 5,6,1,1,1,0xff,0xff,1
1:  wb 7
    w_open
    mov rax,[w_export_count]
    add rax,[w_rows]
    add rax,[w_batch]            # public scratch memory
    cmp qword ptr [entry],0
    je 2f
    lea rax,[rax+r13+1]
2:  call w_unsigned
    cmp qword ptr [entry],0
    je 2f
    wb 4,'m','a','i','n',0
    mov rax,r15
    call w_unsigned
2:  cmp qword ptr [w_batch],0
    je 3f
    wb 6,'m','e','m','o','r','y',2
    mov rax,[w_state]
    call w_byte
    cmp qword ptr [entry],0
    je 3f
    cmp qword ptr [w_preserve],0
    je 1f
    wb 7,'m','a','p','-','o','u','t',0
    jmp 2f
1:  wb 3,'m','a','p',0
2:  mov rax,[w_count]
    call w_unsigned
    cmp r13,2
    jb 3f
    wb 6,'r','e','n','d','e','r',0
    mov rax,[w_count]
    inc rax
    call w_unsigned
3:  xor ebx,ebx
4:  cmp rbx,[w_export_count]
    jae 5f
    call w_export_identifier
    mov ecx,edx
    mov eax,edx
    call w_unsigned
    mov rsi,r9
    call w_copy
    xor eax,eax                  # function export
    call w_byte
    call w_public_index
    call w_unsigned
    inc rbx
    jmp 4b
5:  xor ebx,ebx
6:  cmp rbx,[w_rows]
    jae 7f
    call w_export_identifier
    mov r10d,edx
    # Neither prefix can collide with source identifiers. A loader
    # expecting a compacted result must never see the separate ABI.
    cmp qword ptr [w_preserve],0
    je 1f
    lea eax,[rdx+8]
    call w_unsigned
    wb 'm','a','p','-','o','u','t','.'
    jmp 2f
1:  lea eax,[rdx+4]
    call w_unsigned
    wb 'm','a','p','.'
2:  mov rsi,r9
    mov ecx,r10d
    call w_copy
    wb 0
    lea rax,[rbx+r13]
    add rax,[w_count]
    call w_unsigned
    inc rbx
    jmp 6b
7:  w_close
    # JS exposes function arity but no portable type information.
    # Emit one list of NUL-terminated names per non-default ABI in use.
    mov r11d,1
4:  bt qword ptr [w_abi_mask],r11
    jnc 3f
    wb 0
    w_open
    cmp r11d,4
    jne .Labi_wide
    wb 7,'k','e','r','n','.','u','8'
    jmp .Labi_names
.Labi_wide:
    wb 8,'k','e','r','n','.'
    lea rsi,[w_suffixes+r11*4-3]
    mov ecx,3
    call w_copy
.Labi_names:
    xor ebx,ebx
1:  cmp [w_abi+rbx],r11b
    jne 2f
    call w_export_identifier
    lea ecx,[rdx+1]
    mov rsi,r9
    call w_copy
2:  inc rbx
    cmp rbx,[w_export_count]
    jb 1b
    w_close
3:  inc r11d
    cmp r11d,5
    jb 4b
    ret
w_export_identifier:
    mov r8,[w_export_names+rbx*8]
    mov r9,[r8]
    add r9,2                     # omit v_
    jmp name_length

# rbx is an export ordinal and r8 its descriptor. Bind batches to the
# same checked public entry, including adapters for internal callers.
w_public_index:
    mov eax,[w_wrapper+rbx*4]
    sub eax,1
    jnc 1f
    mov rax,[r8+F_CODE]
1:  ret

w_code:
    wb 10
    w_open
    mov rax,r14
    call w_unsigned
    mov ebx,offset w_meta
1:  w_open
    mov eax,[rbx+12]
    cmp rbx,[ws_inline_count]
    jne .Lw_regular_locals
    # Append the helper's five parameters to the i64 locals, then
    # declare the four groups checked in tools/wasm_ops.py.
    wb 5
    add eax,5
    call w_unsigned
    wb 0x7e,4,0x7f,5,0x7b,1,0x7f,1,0x7b
    jmp 3f
.Lw_regular_locals:
    cmp eax,-1                    # library bodies include their local groups
    je 3f
    test eax,eax
    jz 2f
    wb 1
    call w_unsigned
    wb 0x7e
    jmp 3f
2:  wb 0
3:  mov rsi,[rbx]
    mov r8,[rbx+16]
    call ws_publish_body
    w_close
    add rbx,16
    mov rax,[w_count]
    shl rax,4
    add rax,offset w_meta
    cmp rbx,rax
    jb 1b
    test r13,r13
    jz 4f
    cmp qword ptr [w_state],0
    je 5f
    call ws_start
    jmp 4f
5:  push r12
    push r13
    mov r13,[w_simd]
    mov r12d,8
    call w_map
    pop r13
    pop r12
    cmp r13,2
    jb 4f
    call w_render
4:  call w_named_maps
    w_close
    ret

w_named_maps:
    save
    mov qword ptr [wn_used],0
    xor r13d,r13d               # float and integer maps have separate SIMD paths
    xor ebx,ebx
1:  cmp rbx,[w_rows]
    jae 3f
    mov r8,[w_export_names+rbx*8]
    mov rbp,[r8+F_COUNT]
    call w_public_index
    mov r15,rax
    movzx eax,byte ptr [w_abi+rbx]
    movzx r12d,byte ptr [w_widths+rax]
    and al,2
    mov [w_map_float],al
    push rbx
    call wn_try
    jc 5f
    test byte ptr [wl_mode+r15],16
    jz 6f
    call w_float_map
    jmp 5f
6:  call wf_try
    jc 5f
    cmp rbp,1
    jne 4f
    call w_unary_map
    jmp 5f
4:  call w_map
5:  pop rbx
    inc rbx
    jmp 1b
3:  cmp qword ptr [w_rows],0
    je 1f
    cmp qword ptr [w_state],0
    jne 1f
    cmp qword ptr [entry],0
    jne 1f
    cmp qword ptr [w_simd],0
    je 1f
    cmp qword ptr [wn_used],0
    je w_simd_usage
1:  done

# Encode a naturally aligned load or store. Bit 6 introduces a memory
# index in the memarg. Task rows always use memory 1, never memory 0.
w_map_memarg:
    cmp r12d,1
    jne .Lmap_word
    cmp al,0x28
    mov eax,0x2d                  # i32.load8_u
    je 1f
    mov eax,0x3a                  # i32.store8
    jmp 1f
.Lmap_word:
    add al,[w_map_float]
    cmp r12d,8
    jne 1f
    inc eax                      # i32 opcode to i64
1:
# Wide accesses may keep the original alignment of the row.
w_map_opcode:
    call w_byte
    bsf eax,r12d                 # log2(element bytes)
    cmp qword ptr [w_state],0
    je w_byte
    or al,0x40
    call w_byte
    wb 1
    ret

# Most loops use local 1 for input and local 2 for output. After
# checking both regions, count * arity * width fits in a signed i32.
w_map_region:
    call w_check_region
    cmp qword ptr [w_preserve],0
    je 1f
    test rbp,rbp
    jz 1f
    wb 0x20,0,0x41
    mov rax,rbp
    imul rax,r12
    call w_signed
    wb 0x6c,0x21,2
1:  ret

# Check the entire region before any store, including separate output.
# Dividing capacity first also rejects negative JS i32 counts.
w_check_region:
    cmp qword ptr [w_state],0
    je 1f
    wb 0x23
    call ws_seal_index
    wb 4,0x40,0,0x0b             # even a zero-row call must respect a fault
1:  wb 0x20,0,0x45,0x04,0x40,0x0f,0x0b
    wb 0x20,0,0x3f
    mov rax,[w_state]
    call w_byte
    wb 0x41
    bsf ecx,r12d
    mov eax,16
    sub eax,ecx
    call w_byte
    wb 0x74                      # capacity in words, before arity division
    mov rax,rbp
    add rax,[w_preserve]
    cmp rax,1
    jbe 1f
    wb 0x41
    call w_signed
    wb 0x6e                     # i32.div_u
1:  wb 0x4b,0x04,0x40
    cmp qword ptr [w_state],0
    je 1f
    wb 0x41,1,0x24               # invalid raw extent closes a task
    call ws_seal_index
1:  wb 0,0x0b
    ret

# For single-cursor loops local 0 holds count * width in bytes.
# Add arity * that length only to the destination address.
w_cursor_store:
    wb 0x20,1
    cmp qword ptr [w_preserve],0
    je 2f
    test rbp,rbp
    jz 2f
    wb 0x20,0
    cmp rbp,1
    je 1f
    wb 0x41
    mov rax,rbp
    call w_signed
    wb 0x6c
1:  wb 0x6a
2:  ret

w_unary_map:
    w_open
    wb 1,1,0x7f
    call w_check_region
    wb 0x20,0,0x41
    bsf eax,r12d
    call w_byte
    wb 0x74,0x21,0,0x03,0x40
    call w_cursor_store
    wb 0x20,1
    mov eax,0x28
    call w_map_memarg
    wb 0,0x10
    mov rax,r15
    call w_unsigned
    mov eax,0x36
    call w_map_memarg
    wb 0,0x20,1,0x41
    mov rax,r12
    call w_byte
    wb 0x6a,0x22,1,0x20,0,0x49,0x0d,0,0x0b,0x0b
    w_close
    ret

w_map:
    w_open
    test r13,r13
    je .Lscalar_map
    call w_vector_locals
    jmp .Lmap_size
.Lscalar_map:
    wb 1,2,0x7f                  # source and destination byte offsets
.Lmap_size:
    call w_map_region
    test r13,r13
    je .Lmap_tail
    call w_vector_loop
.Lmap_tail:
    wb 0x03,0x40,0x20,2
    xor ebx,ebx
2:  cmp rbx,rbp
    jae 3f
    wb 0x20,1
    mov eax,0x28
    call w_map_memarg
    mov rax,rbx
    imul rax,r12
    call w_unsigned
    inc ebx
    jmp 2b
3:  wb 0x10
    mov rax,r15
    call w_unsigned
    mov eax,0x36
    call w_map_memarg
    wb 0
    test rbp,rbp
    jz 4f
    wb 0x20,1,0x41
    mov rax,rbp
    imul rax,r12
    call w_signed
    wb 0x6a,0x21,1
4:  wb 0x20,2,0x41
    mov rax,r12
    call w_byte
    wb 0x6a,0x21,2
    wb 0x20,0,0x41,1,0x6b,0x22,0,0x0d,0,0x0b,0x0b
    w_close
    ret

# A frame is width*height packed RGBA8 pixels. Widen both dimensions
# before multiplication. The last two loops have no host crossings.
.macro w_pixel_local op,n
    wb \op
    lea rax,[rbp+\n]
    call w_byte
.endm
w_render:
    call wr_plan
    w_open
    cmp dword ptr [wr_count],0
    je 1f
    mov eax,2
    cmp dword ptr [wr_saved],0
    je 3f
    inc eax
3:  call w_byte
    wb 4,0x7f                    # x, y, destination, end of full groups
    mov eax,[wr_count]
    call w_unsigned
    wb 0x7b
    cmp dword ptr [wr_saved],0
    je 2f
    mov eax,[wbr_count]
    add eax,5                    # cache cursors, bounds and scalar row values
    call w_unsigned
    wb 0x7f
    jmp 2f
1:  wb 1,3,0x7f                  # x, y, destination
2:  wb 0x20,0,0x45,0x20,1,0x45,0x72,0x04,0x40,0x0f,0x0b
    wb 0x20,0,0xad,0x20,1,0xad,0x7e
    wb 0x3f,0,0xad,0x42,14,0x86,0x56,0x04,0x40,0,0x0b
    call wr_frame
    wb 0x03,0x40,0x41,0
    w_pixel_local 0x21,0
    call wr_row
    call w_render_tail
    call wr_finish_rows
    wb 0x0b
    w_close
    ret

# Both the direct and cached row loops finish any scalar pixels here.
w_render_tail:
    wb 0x03,0x40
    w_pixel_local 0x20,2
    w_pixel_local 0x20,0
    wb 0xad
    w_pixel_local 0x20,1
    wb 0xad
    mov ebx,2
1:  cmp rbx,rbp
    jae 2f
    wb 0x20
    mov rax,rbx
    call w_byte
    inc ebx
    jmp 1b
2:  wb 0x10
    mov rax,r15
    call w_unsigned
    wb 0x3e,2,0                 # i64.store32
    w_pixel_local 0x20,2
    wb 0x41,4,0x6a
    w_pixel_local 0x21,2
    w_pixel_local 0x20,0
    wb 0x41,1,0x6a
    w_pixel_local 0x22,0
    wb 0x20,0,0x49,0x0d,0,0x0b
    cmp dword ptr [wr_count],0
    je 1f
    call w_end                   # remaining pixels
1:  w_pixel_local 0x20,1
    wb 0x41,1,0x6a
    w_pixel_local 0x22,1
    wb 0x20,1,0x49,0x0d,0,0x0b
    ret

w_bitwise:
    cmp r8,offset word_unary
    jne 1f
    wb 0x42,0x7f,0x85            # bnot(x) = x xor -1
    ret
1:  mov al,0x83
    cmp r8,offset word_ops
    je w_byte
    inc al
    cmp r8,offset word_ops+WORD_SIZE
    je w_blend
    cmp r8,offset word_ops+2*WORD_SIZE
    jne wasm_native_only
    inc al
    jmp w_byte

.include "src/wasm_stack.s"
.include "src/wasm_stream.s"

# (x & m) | (y & ~m) = ((x ^ y) & m) ^ y, independently in each bit.
# r11 marks the start of this call. Require exactly four local.get
# instructions with single-byte indices and two reads of the same mask.
w_blend:
    lea rdx,[r11+13]
    cmp rdi,rdx
    jne w_byte
    mov edx,[r11]
    and edx,0x80ff80ff
    cmp edx,0x00200020
    jne w_byte
    mov edx,[r11+5]
    and edx,0x80ff80ff
    cmp edx,0x00200020
    jne w_byte
    cmp byte ptr [r11+4],0x83
    jne w_byte
    cmp dword ptr [r11+9],0x83857f42
    jne w_byte
    mov dl,[r11+3]
    cmp dl,[r11+8]
    jne w_byte
    mov al,[r11+6]
    mov [r11+3],al
    mov byte ptr [r11+4],0x85
    mov [r11+6],dl
    mov byte ptr [r11+7],0x83
    mov byte ptr [r11+8],0x20
    mov [r11+9],al
    mov byte ptr [r11+10],0x85
    lea rdi,[r11+11]
    jmp w_invalidate
