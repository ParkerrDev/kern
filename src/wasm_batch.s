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
    call wf_match_guard
    w_open
    xor eax,eax
    test r15,r15
    setnz al
    add eax,2
    call w_byte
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
    wb 2,0x7f                      # consecutive misses and checked loop end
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
# Stores stay in row order, and a trap skips the state commit.
wf_groups:
    wb 0x20,0,0x41
    mov rax,r12
    shl rax,2
    neg rax
    call w_signed
    wb 0x71,0x22,2,0x04,0x40,0x03,0x40
    test r15,r15
    jz 1f
    call wf_guarded
    jmp 2f
1:  call wf_four
2:
    wb 0x20,1,0x20,2,0x49,0x0d,0,0x0b,0x0b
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

# Each unsigned word is at most their OR, also after sign extension.
# Reuse the exact extension, literal and comparison. Failed tests say
# nothing about individual rows. Keep all their original guards.
wf_guarded:
    xor ebx,ebx
1:  wb 0x20,1
    mov eax,0x28
    call w_map_memarg
    mov rax,rbx
    imul rax,r12
    call w_byte
    test ebx,ebx
    jz 2f
    mov eax,0x72                   # i32.or or i64.or
    cmp r12d,4
    je 3f
    mov eax,0x84
3:  call w_byte
2:  inc ebx
    cmp ebx,4
    jb 1b
    mov esi,offset wf_code+2
    lea rcx,[r15-9]
    call w_copy
    wb 4,0x40
    push r15
    xor r15d,r15d
    call wf_checked_groups
    pop r15
    wb 5,0x41,0,0x21
    lea eax,[r13+7]                # a successful test resets the miss count
    call w_byte
    .rept 4
    call wf_row
    add r14,r12
    .endr
    wb 0x20,1,0x41
    mov rax,r14
    call w_byte
    wb 0x6a,0x21,1,0x0b
    xor r14d,r14d
    xor r15d,r15d                  # tail uses the full body
    ret

# After three consecutive misses run the ordinary checked loop to
# the rounded end. Otherwise test the next complete group again.
wf_checked_groups:
    wb 0x20,2,0x20,1,0x41
    mov rax,r12
    shl rax,2
    call w_byte
    wb 0x6a,0x20
    lea eax,[r13+7]
    call w_byte
    wb 0x41,1,0x6a,0x22
    lea eax,[r13+7]
    call w_byte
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
