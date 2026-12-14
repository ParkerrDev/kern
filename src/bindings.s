# A crit-bit tree per namespace. A leaf is an aligned descriptor.
# An odd link points one byte past a branch header. All links point
# inside the compiler's static low-address tables, never into source.
# Each declaration owns at most one branch and one reversible splice.
.equ IDX_SPLIT,0
.equ IDX_ZERO,4
.equ IDX_ONE,8
.equ IDX_SLOT,12
.equ IDX_OLD,16
.equ IDX_NEW,20
.equ IDX_SIZE,24

# Reserve the splice before parsing a function, publish it only after
# checking the body. Scope-local entries can publish immediately.
.macro prepare_name root,record,field
    push rsi
    push rdx
    push rcx
    push r10
    push r11
    mov esi,offset \root
    mov r8,\record
    lea r11,[r8+\field]
    call name_prepare
    pop r11
    pop r10
    pop rcx
    pop rdx
    pop rsi
.endm
.macro splice_name record,field,which
    mov r8d,[\record+\field+IDX_SLOT]
    mov edx,[\record+\field+\which]
    mov [r8],edx
.endm

.text
# r9 holds the query. Its trailing zero is implicit, even when a
# compressed path skips beyond the end of a shorter, absent key.
name_length:
    xor edx,edx
1:  cmp byte ptr [r9+rdx],0
    je 2f
    inc edx
    cmp edx,1026                  # 1024 identifier bytes plus v_
    jbe 1b
    jmp large
2:  ret

# Stop before the first split at or above r10d, returning both the
# containing slot in rsi and its link in r8. Bits run high to low in
# each byte. Splits increase strictly, at most 8208 tests per path.
name_walk:
    mov r8d,[rsi]
    test r8b,1
    jz 1f
    mov ecx,[r8-1+IDX_SPLIT]
    cmp ecx,r10d
    jae 1f
    mov eax,ecx
    shr eax,3
    lea rsi,[r8-1+IDX_ZERO]
    cmp eax,edx
    jae name_walk
    movzx eax,byte ptr [r9+rax]
    and ecx,7
    xor ecx,7
    bt eax,ecx
    jnc name_walk
    add rsi,IDX_ONE-IDX_ZERO
    jmp name_walk
1:  ret

# A compressed path can end at a nonmatching leaf. Always compare
# complete, terminated names. Keep the input in r9 for prelude lookup.
name_find:
    mov r9,rdi
    mov r8d,[rsi]
    test r8b,1
    jz .Lname_leaf
    push rdx
    push rcx
    push r10
    call name_length
    mov r10d,-1
    call name_walk
    pop r10
    pop rcx
    pop rdx
.Lname_leaf:
    xor eax,eax
    test r8d,r8d
    jz 1f
    mov rsi,[r8]
    call streq
    mov eax,0
    cmove rax,r8
1:  ret

# At capacity, keep duplicate diagnostics ahead of the storage error.
# No new descriptor or branch can be written on this path.
name_full:
    call name_find
    test rax,rax
    jnz shadow
    jmp large

# rdi = name, rsi = root slot, r8 = new descriptor, r11 = header.
# The first differing bit separates the new leaf from an entire old
# subtree. Rerun just the common path to locate the single link to edit.
name_prepare:
    save
    mov r9,rdi
    mov rbx,r8
    mov rbp,rsi
    cmp dword ptr [rsi],0
    jne .Lname_branch
    mov [r11+IDX_NEW],ebx
    xor r8d,r8d
    jmp .Lname_slot
.Lname_branch:
    call name_length
    mov r10d,-1
    call name_walk
    mov rsi,[r8]
    call streq
    je shadow
    xor al,[rsi]
    movzx eax,al
    bsr ecx,eax
    movzx r12d,byte ptr [rdi]
    shr r12d,cl
    and r12d,1
    xor ecx,7
    sub rdi,r9
    lea r10d,[rcx+rdi*8]
    mov [r11+IDX_SPLIT],r10d
    mov rsi,rbp
    call name_walk
    mov [r11+IDX_ZERO+r12*4],ebx
    xor r12d,1
    mov [r11+IDX_ZERO+r12*4],r8d
    lea eax,[r11+1]
    mov [r11+IDX_NEW],eax
.Lname_slot:
    mov [r11+IDX_SLOT],esi
    mov [r11+IDX_OLD],r8d
    mov rax,rbx
    done

# Frame slots are relative to rbp. Positive offsets are caller arguments.
.equ B_VAL,8
.equ B_SLOT,16
.equ B_USED,24
.equ B_MOVED,32
.equ B_LINE,40
.equ B_KEEP,48
.equ B_GHOST,56
.equ B_INDEX,64
.equ B_SIZE,B_INDEX+IDX_SIZE
.bss
b_root: .quad 0
bindings: .skip B_SIZE*4096
bind_end: .quad 0
.text
find_binding:
    mov esi,offset b_root
    jmp name_find
# rdi name, rsi value, rcx frame offset
bind:
    mov rax,[bind_end]
    cmp rax,offset bindings+B_SIZE*4096
    jb 1f
    mov esi,offset b_root
    jmp name_full
1:
    prepare_name b_root,rax,B_INDEX
    splice_name rax,B_INDEX,IDX_NEW
    mov [rax],r9
    mov [rax+B_VAL],rsi
    mov [rax+B_SLOT],rcx
    mov qword ptr [rax+B_USED],0
    mov qword ptr [rax+B_MOVED],0
    mov qword ptr [rax+B_KEEP],0
    mov rdx,[ghost]
    mov [rax+B_GHOST],rdx
    mov rdx,[here]
    mov [rax+B_LINE],rdx
    add qword ptr [bind_end],B_SIZE
    ret
shadow:
    error "E15 duplicate name or shadowing"
# No unused bindings, including parameters.
unwind:
    mov rax,[bind_end]
1:  cmp rax,rdi
    jbe 2f
    sub rax,B_SIZE
    call symbol_binding
    splice_name rax,B_INDEX,IDX_OLD
    cmp qword ptr [rax+B_USED],0
    jne 1b
    mov rdx,[rax+B_LINE]
    mov [here],rdx
    error "E16 unused binding"
2:  mov [bind_end],rdi
    ret
slot:
    add qword ptr [framesize],8
    cmp qword ptr [framesize],65536
    ja large
    mov rax,[framesize]
    neg rax
    ret
store_slot:
    web store
    cmp qword ptr [arm_target],0
    jne arm_store
    emit 0x48,0x89,0x85
    jmp imm32
load_slot:
    web read
    cmp qword ptr [arm_target],0
    jne arm_load
    emit 0x48,0x8b,0x85
    jmp imm32
variable:
    save
    call find_binding
    test rax,rax
    je list_subscript
    mov r12,rax
    cmp qword ptr [rax+B_MOVED],0
    jne moved
    mov qword ptr [rax+B_USED],1
    mov r13,[rax+B_VAL]
    cmp qword ptr [tok],91
    je .Lindex
    cmp qword ptr [r13+SORT],ENUM_BASE
    jae 1f
    cmp qword ptr [r13+SORT],1
    jbe 1f
    cmp qword ptr [nesting],0
    jne move_scope
    cmp qword ptr [ghost],0
    jne move_scope
    mov qword ptr [r12+B_MOVED],1
    # A move transfers compile-time frame metadata. No pointer is copied.
    mov rax,r13
    done
1:  mov rax,[r12+B_SLOT]
    cmp qword ptr [r12+B_KEEP],0
    je 2f
    cmp qword ptr [arm_target],0
    je 3f
    call arm_address
    jmp 4f
3:  emit 0x48,0x8d,0x95
    call imm32
4:  cmp qword ptr [r12+B_KEEP],4
    je .Lfour
    call emit_vote
    mov rax,r13
    done
.Lfour:
    call emit_vote4
    mov rax,r13
    done
2:
    call load_slot
    mov rax,r13
    done
missing:
    error "E17 unknown name or forward call"
moved:
    error "E18 use after move"
move_scope:
    error "E19 array moves require unconditional runtime code"
str idx_low, "(and (<= 0 "
str idx_high, ") (< "
str select_, "(select "
str idx_msg, "E20 index may be out of bounds"
.Lindex:
    mov rbx,[r13+SORT]
    cmp rbx,ENUM_BASE
    jae type_error
    dec rbx
    jle type_error
    call next
    inc qword ptr [nesting]
    call expr
    dec qword ptr [nesting]
    call is_int
    mov r14,rax
    want 93
    call check_index
    web array
    cmp qword ptr [arm_target],0
    je 3f
    mov rax,[r13+LO]
    call arm_address
    arm INDEX
    jmp 4f
3:
    emit 0x48,0x8b,0x84,0xc5
    mov rax,[r13+LO]
    call imm32
4:
    mov r8,[r13]
    mov r9,[r14]
    cat rax,select_,r8,space,r9,shut
    call integer
    done

# Both static lists and frame arrays use an exclusive bound in rbx.
check_index:
    cmp qword ptr [r14+KNOWN],0
    je 1f
    cmp qword ptr [r14+LO],0
    jl 1f
    cmp [r14+HI],rbx
    jl 2f
1:  mov rdi,rbx
    call decimal
    mov r8,rdi
    mov r9,[r14]
    cat rax,idx_low,r9,idx_high,r9,space,r8,close2
    mov edi,offset idx_msg
    call prove
2:  # One unsigned check rejects negative indices and addresses past the end.
    # Trap before loading the array base. Keep this independent of the SMT proof.
    cmp qword ptr [arm_target],0
    je 3f
    mov eax,ebx
    shl eax,10
    or eax,0xf100001f              # cmp x0,#length
    call imm32
    arm GUARD
    ret
3:
    emit 0x48,0x3d
    mov rax,rbx
    call imm32
    emit 0x72,0x02,0x0f,0x0b,0x0f,0xae,0xe8
    ret

length_of:
    save
    call next
    want 40
    call name
    mov rdi,rax
    call find_binding
    test rax,rax
    jz list_length
    cmp qword ptr [rax+B_MOVED],0
    jne moved
    mov qword ptr [rax+B_USED],1
    mov rax,[rax+B_VAL]
    mov r12,[rax+SORT]
    cmp r12,ENUM_BASE
    jae type_error
    dec r12
    jle type_error
    want 41
known_length:
    mov rax,r12
    call literal
    mov rdi,r12
    call decimal
    mov r8,rdi
    cat rax,r8
    call integer
    mov qword ptr [rax+KNOWN],1
    mov [rax+LO],r12
    mov [rax+HI],r12
    done

str const_array, "((as const (Array Int Int)) 0)"
str store_, "(store "
array_literal:
    save
    cmp qword ptr [ghost],0
    jne type_error
    call next
    xor ebx,ebx
    mov r12,offset const_array
1:  cmp ebx,256
    jae large
    call expr
    call is_int
    mov r13,[rax]
    call push_result
    mov rdi,rbx
    call decimal
    mov r8,rdi
    cat r12,store_,r12,space,r8,space,r13,shut
    inc ebx
    cmp qword ptr [tok],44
    jne 2f
    call next
    jmp 1b
2:  want 93
    mov r14,rbx
3:  call slot
    dual POP,0x58
    call store_slot
    dec r14
    jnz 3b
    lea rdx,[rbx+1]
    mov rax,r12
    call value
    mov rdx,[framesize]
    neg rdx
    mov [rax+LO],rdx
    done

# A monitor has one decision tree per ISA. Only the failure exit varies.
.macro monitor name,armop,body
emit_\name:
    cmp qword ptr [arm_target],0
    jne 1f
    mov esi,offset .Lnative\@
    mov ecx,.Lmodule\@-.Lnative\@
    cmp qword ptr [module_mode],0
    je append_code
    mov esi,offset .Lmodule\@
    mov ecx,.Lend\@-.Lmodule\@
    jmp append_code
1:  mov esi,arm_\armop
    cmp qword ptr [module_mode],0
    je arm_emit
    mov esi,arm_MODULE_\armop
    jmp arm_emit
.Lnative\@:
    \body
.Lmodule\@:
    \body 1
.Lend\@:
.endm
monitor vote,VOTE,recover_word
monitor vote4,VOTE4,recover_four
monitor watch,WATCH,watch_bool
str watch_msg, "E49 watch can fail on a valid execution"
bad_monitor:
    error "E50 keep and watch require safe runtime code and scalar values"
monitor_context:
    # Native monitor failures use a different continuation from KSM1.
    cmp qword ptr [stream_mode],0
    jne stream_policy
    cmp qword ptr [ghost],0
    jne bad_monitor
    cmp qword ptr [raw_fn],0
    jne bad_monitor
    ret
block:
    save
    mov r12,[bind_end]
    want 123
.Lstmt:
    cmp qword ptr [tok],PROVE
    je .Lproof
    cmp qword ptr [tok],WATCH
    je .Lwatch
    xor ebx,ebx
    cmp qword ptr [tok],KEEP
    jne 2f
    call monitor_context
    cmp qword ptr [wasm_target],0
    jne wasm_native_only
    mov ebx,3
    call next
    cmp qword ptr [tok],91
    jne .Llocal_name
    call next
    cmp qword ptr [tok],NUM
    jne .Lreplica_count
    mov r8,[lexeme]
    cmp word ptr [r8],52           # exactly "4" and its terminator
    jne .Lreplica_count
    call next
    want 93
    mov ebx,4
    jmp .Llocal_name
.Lreplica_count:
    error "E50 use keep or keep[4] for a protected scalar"
2:
    cmp qword ptr [tok],LET
    jne .Lresult
.Llocal:
    call next
.Llocal_name:
    call name
    mov r13,rax
    want 61
    call expr
    mov r14,rax
    xor r15d,r15d
    test ebx,ebx
    jz 2f
    cmp qword ptr [rax+SORT],ENUM_BASE
    jae 4f
    cmp qword ptr [rax+SORT],1
    ja bad_monitor
4:
    cmp ebx,4
    jne 4f
    call slot
    call store_slot
4:
    call slot
    call store_slot
    call slot
    call store_slot
    jmp 3f
2:
    # A proof-local binding has no location in the native frame.
    cmp qword ptr [ghost],0
    jne 1f
    cmp qword ptr [rax+SORT],ENUM_BASE
    jae 3f
    cmp qword ptr [rax+SORT],1
    ja 1f
3:
    call slot
    mov r15,rax
    call store_slot
1:  mov rdi,r13
    mov rsi,r14
    mov rcx,r15
    call bind
    mov [rax+B_KEEP],rbx
    want 59
    jmp .Lstmt
.Lwatch:
    call monitor_context
    call next
    call expr
    call is_bool
    mov rax,[rax]
    mov edi,offset watch_msg
    call prove
    web watch
    call emit_watch
    want 59
    jmp .Lstmt
.Lproof:
    call next
    inc qword ptr [ghost]
    call expr
    dec qword ptr [ghost]
    call is_bool
    mov rax,[rax]
    mov edi,offset prove_msg
    call prove
    want 59
    jmp .Lstmt
.Lresult:
    call expr
    mov r13,rax
    mov rdi,r12
    call unwind
    want 125
    mov rax,r13
    done
