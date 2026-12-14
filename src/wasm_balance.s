# Infer a bound for private totals updated by replacing one array element.
# Let D = total - sum(cells). Initially D = 0. A paired replacement leaves
# D unchanged. A zero assignment puts D in [-capacity, 0]. A procedure
# that may write cells freely can reestablish the same bound by zeroing
# total at its only exit, provided it cannot call back into user code.
# A fault closes the instance. For all other writers keep the checks.
#
# Count by storage identity. Each global gets a bitset of tables with
# one write outside such resets, and another for two or more writes.
.bss
.balign 8
wa_seen: .skip 4*8
wa_multiple: .skip 4*8
wa_nonzero: .skip 4*8
wa_base: .skip WS_WORD_SLOTS*8
wa_count: .skip WS_WORD_SLOTS*8
wa_pending: .quad 0
wa_repeated: .quad 0
wa_exits: .quad 0
wa_zero_end: .quad 0
wa_zero_slot: .quad 0
wa_table: .skip F_MAX             # one plus a candidate table index
wa_arg: .skip F_MAX
wa_pattern: .skip 128
wa_pattern_end:
wa_fits: .quad 0
.text
# RAX is a private scalar slot. Only a complete literal zero can reset it.
wa_scalar:
    lea rdx,[r15+2]
    cmp rdx,rdi
    jne 1f
    cmp word ptr [r15],0x0042
    jne 1f
    lea rdx,[rdi+2]               # global.set and single-byte index
    mov [wa_zero_end],rdx
    mov [wa_zero_slot],rax
    ret
1:  inc qword ptr [wa_nonzero+rax*8]
    ret

# RAX is the table slot before the five-slot bias in ws_max. Recording
# the last potential match limits optimization, never the writer audit.
wa_store:
    bts [wa_pending],rax
    jnc 1f
    bts [wa_repeated],rax
1:  mov rdx,[rbx+F_CODE]
    mov [wa_base+rax*8],rdx
    mov rdx,[rbx+F_COUNT]
    mov [wa_count+rax*8],rdx
    lea rdx,[r15+2]
    cmp rdx,rdi
    jne 2f
    cmp byte ptr [r15],0x20
    jne 2f
    mov rcx,[w_count]
    lea edx,[rax+1]
    mov [wa_table+rcx],dl
    mov dl,[r15+1]
    mov [wa_arg+rcx],dl
2:  ret

# An eligible reset has no calls, exactly one return and ends with
# global.set followed by a short constant and the final return site.
# A closing block, another statement or an early exit breaks the proof.
wa_finish:
    cmp qword ptr [w_state],0
    je 4f
    mov edx,-1
    cmp qword ptr [wa_exits],1
    jne 1f
    cmp rdi,[ws_return_end]
    jne 1f
    mov rax,[wa_zero_end]
    add rax,8                     # const (2), relocation (5), return
    cmp rdi,rax
    jne 1f
    cmp byte ptr [rdi-8],0x42
    jne 1f
    test byte ptr [rdi-7],0x80
    jnz 1f
    mov rdx,[wa_zero_slot]
    mov rax,[w_count]
    mov byte ptr [wa_table+rax],0 # never apply the rule inside a reset
1:  xor ecx,ecx
2:  cmp rcx,rdx
    je 3f
    mov rax,[wa_pending]
    and rax,[wa_seen+rcx*8]
    or rax,[wa_repeated]
    or [wa_multiple+rcx*8],rax
    mov rax,[wa_pending]
    or [wa_seen+rcx*8],rax
3:  inc ecx
    cmp ecx,4
    jb 2b
    mov qword ptr [wa_pending],0
    mov qword ptr [wa_repeated],0
    mov qword ptr [wa_exits],0
    mov qword ptr [wa_zero_end],0
4:  ret

# Called only at an instruction boundary in a candidate leaf. Compare
# the complete linked subsequence including arity-dependent temporaries,
# both displacements and both checks. No match can cross a call or join.
# R8 is the total, R9 the index, R10 the table and R11 the incoming word.
wa_try:
    movzx r10d,byte ptr [wa_table+r14]
    dec r10d
    js .Lwa_no
    lea rax,[r12+3]
    cmp rax,r13
    ja .Lwa_no
    movzx r8d,byte ptr [r12]
    cmp r8d,4
    jae .Lwa_no
    cmp qword ptr [wa_nonzero+r8*8],1
    jne .Lwa_no
    bt [wa_seen+r8*8],r10
    jnc .Lwa_no
    bt [wa_multiple+r8*8],r10
    jc .Lwa_no
    movzx r9d,byte ptr [r12+2]
    cmp r9d,4
    jae .Lwa_no
    cmp r9d,r8d
    je .Lwa_no
    mov rax,[wa_count+r10*8]
    cmp [ws_max+r9*8],rax
    jae .Lwa_no
    mul qword ptr [ws_max+40+r10*8]
    test rdx,rdx
    jnz .Lwa_no
    test rax,rax
    js .Lwa_no
    movzx r11d,byte ptr [wa_arg+r14]
    cmp r11d,[rbx+8]
    jae .Lwa_no
    push rax
    push rdi
    push qword ptr [w_bound]
    mov edi,offset wa_pattern
    mov qword ptr [w_bound],offset wa_pattern_end
    call wa_expected
    mov rcx,rdi
    sub rcx,offset wa_pattern
    pop qword ptr [w_bound]
    pop rdi
    pop rax
    lea rsi,[r12-1]
    lea rdx,[rsi+rcx]
    cmp rdx,r13
    ja .Lwa_no
    push rdi
    mov edi,offset wa_pattern
    repe cmpsb
    pop rdi
    jne .Lwa_no
    mov r12,rdx
    cmp rax,0x7fffffff
    ja 1f
    mov [wa_fits],r8
1:  call wa_replace
    stc
    ret
.Lwa_no:
    lea rsi,[r12-1]
    clc
    ret

wa_total:
    wb 0x23
    mov eax,r8d
    jmp w_byte
wa_index:
    wb 0x23
    mov eax,r9d
    jmp w_byte
wa_param:
    wb 0x20
    mov eax,r11d
    jmp w_byte
wa_offset:
    mov rax,[wa_base+r10*8]
    jmp w_unsigned
wa_load:
    call wa_total
    call wa_index
    wb 0xa7,0x41,8,0x6c,0x29,0
    jmp wa_offset
wa_assign:
    wb 0x24
    mov eax,r8d
    jmp w_byte

# Match the signed, nonnegative operand checks from w_task_binary.
.macro wa_checked op,comparison
    wb 0x21
    lea eax,[rbx+1]
    call w_byte
    wb 0x22
    mov eax,ebx
    call w_byte
    wb 0x20
    inc eax
    call w_byte
    wb \op,0x22
    inc eax
    call w_byte
    wb 0x20
    mov eax,ebx
    call w_byte
    wb \comparison,0x04,0x40,0,0x0b,0x20
    add eax,2
    call w_byte
.endm
wa_expected:
    push rbx
    mov ebx,[rbx+8]
    call wa_load
    wa_checked 0x7d,0x55
    call wa_param
    wa_checked 0x7c,0x53
    call wa_assign
    call wa_index
    call wa_param
    wb 0x21
    lea eax,[rbx+1]
    call w_byte
    wb 0xa7,0x41,8,0x6c,0x20
    call w_byte
    wb 0x37,0
    pop rbx
    jmp wa_offset

# Keep total and the old cell on the stack across the store. All addresses
# are private, the index is unchanged, and neither arithmetic step can trap.
wa_replace:
    call wa_load
    call wa_index
    wb 0xa7,0x41,8,0x6c
    call wa_param
    test ebp,ebp
    jz 1f
    wb 0xac
1:  wb 0x37,0
    call wa_offset
    wb 0x7d
    call wa_param
    test ebp,ebp
    jz 2f
    wb 0xac
2:  wb 0x7c
    jmp wa_assign
