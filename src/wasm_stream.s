# Standalone stream modules share the checked task parser. All procedure
# parameters, slots and results are i64 words, including IEEE encodings.
# Indices 0..2 are private read, write and copy helpers. Only the stream
# wrapper is exported. Globals 0..3 hold input/output cursors and quotas.
# Global 4 is the storage end. Optional globals follow in order for signed
# errors, the chunk session seal and the direct input buffer's base and size.
.bss
ws_table_bytes: .quad 0
ws_last_list: .quad 0
ws_calls: .skip 36*8
ws_vectors: .quad 0
ws_errors: .quad 0
.text
.macro ws_begin arity,locals=0
    mov rax,[w_count]
    cmp rax,F_MAX
    jae large
    shl rax,4
    mov [w_meta+rax],rdi
    mov dword ptr [w_meta+rax+8],\arity
    mov dword ptr [w_meta+rax+12],\locals
    mov byte ptr [w_types+\arity],1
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
# length <= capacity - start, only after start <= capacity.
# Both tests are unsigned so negative inputs cannot wrap into range.
.macro ws_slice cap,start,len
    wb 0x20,\start,0x20,\cap,0x56
    wb 0x20,\len,0x20,\cap,0x20,\start,0x7d,0x56,0x72
.endm
.macro ws_addr base,index
    wb 0x20,\base,0x20,\index,0x7c,0xa7
.endm
.macro ws_advance cursor,left
    wb 0x23,\cursor,0x20,4,0x7c,0x24,\cursor
    wb 0x23,\left,0x20,4,0x7d,0x24,\left
.endm

w_stream_init:
    cmp qword ptr [w_count],0
    jne stream_policy
    mov rdi,[code_end]
    # (fd, base, capacity, start, count) -> transferred or -errno.
    ws_begin 5
    ws_slice 2,3,4
    wb 0x04,0x40,0x42,106,0x0f,0x0b             # -22, invalid slice
    wb 0x20,0,0x42,0,0x52,0x04,0x40,0x42,119,0x0f,0x0b  # -9, wrong fd
    wb 0x20,4,0x23,1,0x20,4,0x23,1,0x54,0x1b,0x21,4
    ws_addr 1,3
    wb 0x23,0,0xa7,0x20,4,0xa7,0xfc,10,0,0
    ws_advance 0,1
    wb 0x20,4
    ws_end
    ws_begin 5
    ws_slice 2,3,4
    wb 0x20,0,0x42,1,0x52,0x72,0x20,4,0x23,3,0x56,0x72
    ws_trap
    wb 0x23,2,0xa7
    ws_addr 1,3
    wb 0x20,4,0xa7,0xfc,10,0,0
    ws_advance 2,3
    wb 0x42,0
    ws_end
    # (dst, capacity, offset, src, capacity, offset, count)
    ws_begin 7
    ws_slice 1,2,6
    ws_slice 4,5,6
    wb 0x72
    ws_trap
    ws_addr 0,2
    ws_addr 3,5
    wb 0x20,6,0xa7,0xfc,10,0,0                 # overlap-safe memory.copy
    wb 0x42,0
    ws_end
    mov [code_end],rdi
    ret

w_stream_adapter:
    cmp eax,3
    jne 1f
    test edx,edx
    jnz 2f
    wb 0x10,0
    jmp w_task_positive
2:  wb 0x10,0
    ret
1:  cmp eax,4
    jne 3f
    wb 0x10,1,0x1a
    ret
3:  cmp eax,16
    jne ws_reference
    wb 0x10,2,0x1a
    ret

# Relocate calls once the last user procedure has an index. The fourth
# LEB byte leaves room for a temporary 32-bit link into the staging area.
ws_reference:
    cmp eax,35
    ja stream_policy
    mov r8d,edx
    wb 0x10,0,0,0,0
    mov ecx,[ws_calls+rax*8]
    mov [rdi-4],ecx
    lea rcx,[rdi-4]
    sub rcx,offset w_bodies
    mov [ws_calls+rax*8],rcx
    cmp eax,29                     # sum64
    je 2f
    cmp eax,31                     # parse64
    je 2f
    cmp eax,6
    je 1f
    cmp eax,7
    je 1f
    cmp eax,23
    jne 3f
1:  jmp w_drop
2:  mov qword ptr [ws_errors],1
    test r8d,r8d
    jnz 3f
    wb 0x23,5
    ws_trap
3:  ret

# Helper bodies have all-i64 signatures but may use mixed local groups.
# Each carries its encoded locals and final end instruction.
.macro ws_library index,arity,vector
    mov rbx,[ws_calls+8*\index]
    test rbx,rbx
    jz .Lnext_op\@
    ws_begin \arity,-1
    mov r8,[w_count]
    lea r9,[w_bodies+rbx]
.Lfix_op\@:
    mov ebx,[r9]
    mov rax,r8
    .irp k,0,1,2
        mov cl,al
        or cl,128
        mov [r9+\k],cl
        shr rax,7
    .endr
    mov [r9+3],al
    lea r9,[w_bodies+rbx]
    test ebx,ebx
    jnz .Lfix_op\@
    mov qword ptr [ws_calls+8*\index],0
    mov esi,offset ws_op_\index
    mov ecx,ws_len_\index
    .if \vector
        cmp qword ptr [w_simd],0
        je .Lemit_op\@
        inc qword ptr [ws_vectors]
        mov esi,offset ws_vec_\index
        mov ecx,ws_vec_len_\index
    .endif
.Lemit_op\@:
    call w_copy
    inc qword ptr [w_count]
    mov rax,[w_count]
    shl rax,4
    mov [w_meta+rax],rdi
.Lnext_op\@:
.endm

ws_link:
    .include "src/wasm_ops.inc"
    xor eax,eax
1:  cmp qword ptr [ws_calls+8*rax],0
    jne stream_policy
    inc eax
    cmp eax,36
    jb 1b
    cmp qword ptr [w_simd],0
    je 2f
    cmp qword ptr [ws_vectors],0
    je ws_no_vector
2:  ret
ws_no_vector:
    error "E08 stream SIMD requires a vector byte operation or wrap_sum64"
ws_chunks_usage:
    error "E08 --chunks requires --target wasm32 --io --stream and proc chunk() or proc chunk(n) with buf input"

# The optional i32 after the error slot seals the instance before
# entering user code. Only a successful nonempty step can reopen it.
ws_seal_index:
    mov rax,[ws_errors]
    add eax,5
    jmp w_byte

w_stream_finish:
    save
    mov rdi,[code_end]
    mov r15,[w_count]
    ws_begin 2,1
    cmp qword ptr [w_chunks],0
    je .Lws_one_shot
    cmp qword ptr [ws_chunk_index],0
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
    je 1f
    # A direct step receives the valid byte count in its argument.
    # Reads see EOF and the output starts after all private storage.
    wb 0x23,4,0xad,0x24,0,0x23,0,0x24,2,0x20,1,0x24,3
    jmp .Lws_dispatch
1:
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
    call ws_link
    xor r13d,r13d
    mov r14,[w_count]
    mov edi,offset image
    mov qword ptr [w_bound],offset image_end
    wb 0,97,115,109,1,0,0,0
    call w_signatures
    call w_declarations
    wb 5,6,1,1,1,0xff,0xff,1
    wb 6
    w_open
    mov rax,[ws_errors]
    add rax,[w_chunks]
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
    cmp qword ptr [w_chunks],0
    je 1f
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
    wb 7
    w_open
    cmp qword ptr [ws_direct_cap],0
    je .Lws_buffered
    wb 5,6,'m','e','m','o','r','y',2,0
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
    w_close
    cmp qword ptr [ws_table_bytes],0
    je 1f
    wb 12,1,1                              # data count for memory.init
1:
    call w_code
    call ws_data
    mov [code_end],rdi
    done

# Small tables stay in code. Larger ones share a passive data segment
# outside every task buffer. Initialize it inside the single-use entry
# after checking the entire allocation. There are no imported callbacks.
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
    mov rbx,[used_lists]
    test rbx,rbx
    jz 2f
    wb 11
    w_open
    wb 1,1
    mov rax,[ws_table_bytes]
    call w_unsigned
1:  mov rcx,[rbx+F_COUNT]
    shl rcx,3
    lea rsi,[rbx+F_TYPES]
    call w_copy
    mov rbx,[rbx+LIST_LINK]
    test rbx,rbx
    jnz 1b
    w_close
2:  ret

w_task_return:
    wb 0x0f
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
w_task_if:
    wb 0xa7,0x04,0x40
    ret
w_task_loop:
    wb 0x02,0x40,0x03,0x40
    ret
w_task_guard:
    wb 0x50,0x0d,1
    ret
w_task_repeat:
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
    wb 0x50,0x04,0x7e,0x42,0,0x05     # false && rhs
    ret
1:  wb 0xa7,0x04,0x7e,0x42,1,0x05     # true || rhs
    ret

.include "src/wasm_task.s"
.include "src/wasm_float.s"
