# Short private methods cannot be reentered. If every possible fault is
# an explicit trap, branch to one block that closes the instance before
# trapping. Normal returns only read the seal. A method called from Kern
# must retain its internal i64 signature and the normal guarded wrapper.
#
# Plan before type publication. Replay the ordinary checked linker into
# scratch in function order, without entry or exit code. A staged helper
# call still has opcode 0x10 here, so its eventual index is immaterial.
# Retain only complete rewrites, including both linker cursors after each.
.equ WL_LIMIT,4096
.bss
.balign 8
wl_mode: .skip F_MAX             # bit 0: i32, 1: cached, 2/3: f32/f64, 4: float SIMD
wl_next: .quad 0
wl_stop: .quad 0
wl_cache: .skip 262144
wl_end:
.text
wl_plan:
    save
    push rdi
    push qword ptr [w_bound]
    push qword ptr [ws_first]
    push qword ptr [ws_range_at]
    mov qword ptr [wl_next],offset wl_cache
    xor r14d,r14d
    mov ebx,offset w_meta
.Lwl_proc:
    cmp r14,r15                  # exclude the initializer and helpers
    jae .Lwl_done
    mov edi,offset image
    mov qword ptr [w_bound],offset image_end
    mov rsi,[rbx]
    mov r8,[rbx+16]
    xor r10d,r10d
    call ws_raw_body
    bt qword ptr [w_export_seen],r14
    jnc .Lwl_next
    bt qword ptr [ws_internal],r14
    jc .Lwl_next
    test byte ptr [wl_mode+r14],32  # u8 needs both argument and result guards
    jnz .Lwl_next
    mov r13,rdi
    sub rdi,offset image
    cmp rdi,WL_LIMIT
    ja .Lwl_next
    # Each two-byte parameter read can gain one byte. Reserve a header,
    # prologue, checked return and fault block before attempting a rewrite.
    lea rax,[rdi*2+80]
    add rax,[wl_next]
    cmp rax,offset wl_end
    ja .Lwl_next
    movzx ebp,byte ptr [wl_mode+r14]
    mov rdi,[wl_next]
    add rdi,16
    mov qword ptr [w_bound],offset wl_end
    push r15
    cmp ebp,4
    jb 1f
    call wl_float
    jmp 2f
1:  call wl_lower
2:  pop r15
.Lwl_next:
    inc r14
    add rbx,16
    jmp .Lwl_proc
.Lwl_done:
    mov rax,[wl_next]
    mov [wl_stop],rax
    pop qword ptr [ws_range_at]
    mov qword ptr [wl_next],offset wl_cache
    pop qword ptr [ws_first]
    pop qword ptr [w_bound]
    pop rdi
    done

wl_copy:
    mov rsi,[wl_next]
    lea rax,[rsi+16]
    cmp rax,[wl_stop]
    ja stream_policy
    mov rax,[rsi]
    mov [ws_first],rax
    mov eax,[rsi+8]
    mov [ws_range_at],rax
    mov ecx,[rsi+12]
    add rsi,16
    lea rax,[rsi+rcx]
    cmp rax,[wl_stop]
    ja stream_policy
    mov [wl_next],rax
    # The linker has consumed this body's range. Keep the checked entry
    # for the optional batch pass, which runs after all scalar bodies.
    mov [rbx],rsi
    jmp w_copy

# Shared whitelist of nontrapping operations without immediates.
.macro wl_numeric emit,skip
    cmp al,0x45
    jb \skip
    cmp al,0x6c
    jbe \emit
    cmp al,0x71
    jb \skip
    cmp al,0x7e
    jbe \emit
    cmp al,0x83
    jb \skip
    cmp al,0x8a
    jbe \emit
    cmp al,0xa7
    je \emit
    cmp al,0xac
    je \emit
    cmp al,0xad
    je \emit
    jmp \skip
.endm

# Decode only instructions produced by the task emitter. Fixed private
# memory covers all declared storage. The linker has retained each access
# check or proved it redundant. Reject calls, loops, division, remainder,
# conversions that can trap, and any unrecognized instruction or branch.
wl_lower:
    mov qword ptr [wa_fits],-1
    mov r15d,0             # final result still needs a width check
    wb 0x02,0x40,0x23
    call ws_seal_index
    wb 0x0d,0
    mov r12d,offset image
.Lwl_op:
    cmp r12,r13
    jae .Lwl_skip
    mov rsi,r12
    movzx eax,byte ptr [r12]
    inc r12
    cmp al,0x0b
    je .Lwl_finish
    cmp al,0x04
    je .Lwl_if
    cmp al,0x1a
    je .Lwl_emit
    cmp al,0x1b
    je .Lwl_emit
    cmp al,0x20
    jb .Lwl_skip
    cmp al,0x22
    jbe .Lwl_local
    cmp al,0x23
    je .Lwl_global
    cmp al,0x24
    je .Lwl_imm
    cmp al,0x28
    jb .Lwl_skip
    cmp al,0x3e
    jbe .Lwl_memory
    cmp al,0x41
    jb .Lwl_skip
    cmp al,0x42
    jbe .Lwl_imm
    wl_numeric .Lwl_emit,.Lwl_skip
.Lwl_skip:
    ret

.Lwl_global:
    call wa_try
    jc .Lwl_op
    # Only an actual final read of the proven global can skip narrowing.
    lea rax,[r12+2]
    cmp rax,r13
    jne .Lwl_imm
    movzx eax,byte ptr [r12]
    cmp rax,[wa_fits]
    sete r15b
    jmp .Lwl_imm

.Lwl_local:
    cmp r12,r13
    jae .Lwl_skip
    test ebp,ebp
    jz .Lwl_imm
    # Parameter indices are 0..31, so they always occupy a single byte.
    movzx edx,byte ptr [r12]
    cmp edx,[rbx+8]
    jae .Lwl_imm
    cmp al,0x20
    jne .Lwl_skip
    inc r12
    mov ecx,2
    call w_copy
    wb 0xac                      # i64.extend_i32_s
    jmp .Lwl_op

.Lwl_memory:
    # All alignments in the emitter are a one-byte exponent.
    cmp r12,r13
    jae .Lwl_skip
    cmp byte ptr [r12],3
    ja .Lwl_skip
    inc r12
.Lwl_imm:
    # Do not interpret any byte within a LEB as an instruction.
    cmp r12,r13
    jae .Lwl_skip
    inc r12
    test byte ptr [r12-1],0x80
    jnz .Lwl_imm
.Lwl_emit:
    mov rcx,r12
    sub rcx,rsi
    call w_copy
    jmp .Lwl_op

.Lwl_if:
    # There are no open blocks here except our outer fault target.
    lea rdx,[rsi+4]
    cmp rdx,r13
    ja .Lwl_skip
    cmp dword ptr [rsi],0x0b004004  # if void, unreachable, end
    jne .Lwl_early
    mov r12,rdx
    wb 0x0d,0
    jmp .Lwl_op
.Lwl_early:
    # A single-byte signed constant returned by a rejection guard
    # fits both result widths. Preserve its signed LEB exactly.
    add rdx,2
    cmp rdx,r13
    ja .Lwl_skip
    cmp word ptr [rsi],0x4004
    jne .Lwl_skip
    cmp byte ptr [rsi+2],0x42
    jne .Lwl_skip
    test byte ptr [rsi+3],0x80
    jnz .Lwl_skip
    cmp word ptr [rsi+4],0x0b0f
    jne .Lwl_skip
    mov r12,rdx
    mov ecx,6
    call w_copy
    sub byte ptr [rdi-4],bpl     # i64.const -> i32.const for Number
    jmp .Lwl_op

.Lwl_finish:
    cmp r12,r13
    jne .Lwl_skip
    test ebp,ebp
    jz .Lwl_exit
    # After evaluating the final expression the first temporary is
    # dead. Reuse it to compare the wrapped, sign-extended copy.
    mov eax,[rbx+8]
    test r15b,r15b
    jnz 1f
    wb 0x22
    call w_byte
    wb 0xa7,0xac,0x20
    call w_byte
    wb 0x52,0x0d,0,0x20
    call w_byte
1:  wb 0xa7
    add eax,W_ARITIES
    mov [rbx+8],eax
    cmp dword ptr [rbx+12],0
    jne .Lwl_exit
    mov dword ptr [rbx+12],1
.Lwl_exit:
    wb 0x0f,0x0b,0x41,1,0x24
    call ws_seal_index
    wb 0,0x0b
wl_save:
    mov rsi,[wl_next]
    mov rax,[ws_first]
    mov [rsi],rax
    mov eax,[ws_range_at]
    mov [rsi+8],eax
    mov rax,rdi
    sub rax,rsi
    sub eax,16
    mov [rsi+12],eax
    mov [wl_next],rdi
    or byte ptr [wl_mode+r14],2
    ret
